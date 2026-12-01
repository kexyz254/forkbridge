"""Operator-run verifier for a public GitHub pull request."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from forkbridge.core import EXIT, MAX_CONFIG, Unknown, VerificationError, entry, git, oid, verify
from forkbridge.reporting import summarize


REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}")
COMMIT = re.compile(r"[0-9a-f]{40}")
MAX_PR_RESPONSE = 1024 * 1024
POLICY_PATH = ".github/forkbridge-policy.json"


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def pull_request(repository, number):
    request = Request(
        f"https://api.github.com/repos/{repository}/pulls/{number}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "ForkBridge-Hosted-Pilot"},
    )
    try:
        with build_opener(RejectRedirects()).open(request, timeout=15) as response:
            data = response.read(MAX_PR_RESPONSE + 1)
        if len(data) > MAX_PR_RESPONSE:
            raise VerificationError("pull_request_response_too_large")
        payload = json.loads(data)
        base, head = payload["base"], payload["head"]
        if (
            payload["number"] != number
            or base["repo"]["full_name"].lower() != repository.lower()
            or base["repo"]["private"] is not False
            or not all(isinstance(ref["sha"], str) and COMMIT.fullmatch(ref["sha"]) for ref in (base, head))
        ):
            raise VerificationError("unexpected_pull_request_metadata")
        return base["sha"], head["sha"]
    except (URLError, TimeoutError, KeyError, AttributeError, TypeError, ValueError, RecursionError) as exc:
        raise VerificationError("public_pull_request_unavailable") from exc


def fetch(repository, number, repo, base, head):
    git(None, "init", "--bare", "--template=", str(repo))
    # Supply a clean Git environment and no credentials. Do not follow a renamed remote.
    env = {
        "PATH": os.environ["PATH"],
        "GIT_ALLOW_PROTOCOL": "https",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "LC_ALL": "C",
    }
    for name in ("https_proxy", "HTTPS_PROXY", "no_proxy", "NO_PROXY", "SSL_CERT_FILE", "SSL_CERT_DIR"):
        if name in os.environ:
            env[name] = os.environ[name]
    command = [
        "git", "-C", str(repo), "-c", "http.followRedirects=false", "fetch",
        "--no-tags", "--no-recurse-submodules", "--no-auto-maintenance",
        f"https://github.com/{repository}.git",
        f"{base}:refs/heads/base", f"refs/pull/{number}/head:refs/heads/incoming",
    ]
    try:
        subprocess.run(command, env=env, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=90, check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise VerificationError("public_pull_request_fetch_failed") from exc
    if oid(repo, "refs/heads/base") != base or oid(repo, "refs/heads/incoming") != head:
        raise VerificationError("pull_request_changed_during_fetch")


def write_policy(repo, base, policy, required_file):
    if required_file is not None:
        policy.write_text(json.dumps({"version": 1, "contracts": [
            {"id": "pilot-required-file", "kind": "exists", "path": required_file}
        ]}), encoding="utf-8")
        return

    blob = entry(repo, base, POLICY_PATH)
    if blob is None:
        raise VerificationError("base_policy_missing")
    if int(git(repo, "cat-file", "-s", blob).stdout) > MAX_CONFIG:
        raise VerificationError("base_policy_too_large")
    policy.write_bytes(git(repo, "cat-file", "blob", blob).stdout)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", help="Public GitHub repository in OWNER/REPO form")
    parser.add_argument("pull_request", type=int, help="GitHub pull request number")
    parser.add_argument("--require-file", help="Use a single file-presence rule for this run")
    args = parser.parse_args(argv)
    if not REPOSITORY.fullmatch(args.repository) or args.repository.split("/")[1] in {".", ".."}:
        parser.error("expected an OWNER/REPO identifier")
    if not 0 < args.pull_request < 2**31:
        parser.error("expected a positive pull request number")

    evidence = {"repository": args.repository, "pull_request": args.pull_request}
    try:
        base, head = pull_request(args.repository, args.pull_request)
        evidence.update(base_oid=base, head_oid=head)
        evidence["policy_source"] = "operator_file_rule" if args.require_file is not None else "base_commit"
        with tempfile.TemporaryDirectory(prefix="forkbridge-pilot-") as directory:
            repo, policy = Path(directory) / "source.git", Path(directory) / "policy.json"
            fetch(args.repository, args.pull_request, repo, base, head)
            write_policy(repo, base, policy, args.require_file)
            result = summarize(verify(repo, base, head, policy))
    except (VerificationError, Unknown, OSError, ValueError, RecursionError) as exc:
        result = summarize({"schema_version": 1, "status": "error"})
        evidence["reason"] = str(exc) if type(exc) is VerificationError else type(exc).__name__
    evidence["report"] = result
    print(json.dumps(evidence, sort_keys=True, ensure_ascii=True, allow_nan=False))
    return EXIT[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())

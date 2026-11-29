"""Compare immutable Git trees using declarative, non-executable contracts."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Any

from .conflicts import parse_conflicts

MAX_BLOB = 2 * 1024 * 1024
MAX_CONFIG = 256 * 1024
MAX_CONTRACTS = 256
EXIT = {"verified": 0, "regression": 10, "conflict": 11,
        "inconclusive": 12, "error": 2}
KINDS = {"exists", "contains", "sha256", "json_equals"}

class VerificationError(Exception):
    """Invalid input or Git infrastructure failure."""

class Unknown(Exception):
    """Evidence unavailable; never treat as a pass."""


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _constant(value):
    raise ValueError("non-finite JSON number: " + value)


def parse_json(data):
    return json.loads(data, object_pairs_hook=_unique, parse_constant=_constant)


def load_contracts(path: Path) -> tuple[list[dict], str]:
    with path.open("rb") as f:
        raw = f.read(MAX_CONFIG + 1)
    if len(raw) > MAX_CONFIG:
        raise VerificationError("contract file exceeds size limit")
    try:
        spec = parse_json(raw)
        if (not isinstance(spec, dict) or set(spec) != {"version", "contracts"}
                or type(spec["version"]) is not int or spec["version"] != 1):
            raise ValueError("expected version 1 and contracts")
        contracts = spec["contracts"]
        if not isinstance(contracts, list) or not 1 <= len(contracts) <= MAX_CONTRACTS:
            raise ValueError("expected 1–256 contracts")
        seen = set()
        for c in contracts:
            if not isinstance(c, dict):
                raise ValueError("contract must be an object")
            cid, kind, p = c.get("id"), c.get("kind"), c.get("path")
            if not isinstance(cid, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", cid) or cid in seen:
                raise ValueError("invalid or duplicate contract id")
            seen.add(cid)
            if not isinstance(kind, str) or kind not in KINDS:
                raise ValueError(f"{cid}: unsupported contract kind")
            if (not isinstance(p, str) or not p or p.startswith("/") or "\\" in p
                    or any(ord(ch) < 32 for ch in p) or any(part in {"", ".", "..", ".git"} for part in p.split("/"))):
                raise ValueError(f"{cid}: expected canonical relative file path")
            expected_keys = {"id", "kind", "path"} | ({"value"} if kind != "exists" else set()) | ({"pointer"} if kind == "json_equals" else set())
            if set(c) != expected_keys:
                raise ValueError(f"{cid}: unexpected or missing fields")
            if kind == "contains" and (not isinstance(c["value"], str) or not c["value"]):
                raise ValueError(f"{cid}: expected nonempty text")
            if kind == "sha256" and (not isinstance(c["value"], str) or not re.fullmatch(r"[0-9a-f]{64}", c["value"])):
                raise ValueError(f"{cid}: expected lowercase SHA-256")
            if kind == "json_equals":
                ptr = c["pointer"]
                if not isinstance(ptr, str) or (ptr and not ptr.startswith("/")) or re.search(r"~(?![01])", ptr):
                    raise ValueError(f"{cid}: invalid JSON pointer")
        return contracts, hashlib.sha256(raw).hexdigest()
    except (ValueError, TypeError, RecursionError) as e:
        raise VerificationError(f"invalid contracts: {e}") from e


def _git_env():
    # Remove Git environment overrides and disable user/system config.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", GIT_ALLOW_PROTOCOL="file",
               GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1", LC_ALL="C")
    return env


def git(repo: Path | None, *args: str, allowed=(0,)) -> subprocess.CompletedProcess:
    cmd = ["git", "-c", "core.hooksPath=" + os.devnull, "-c", "protocol.ext.allow=never",
           "-c", "protocol.file.allow=always", "-c", "core.fsmonitor=false"]
    if repo is not None:
        cmd += ["-C", str(repo)]
    try:
        p = subprocess.run(cmd + list(args), env=_git_env(), stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise VerificationError(f"Git invocation failed: {type(e).__name__}") from e
    if p.returncode not in allowed:
        # Avoid echoing potentially sensitive repository diagnostics into agent output.
        raise VerificationError(f"Git {args[0]} failed (exit {p.returncode})")
    return p


def oid(repo, ref):
    if not ref or ref.startswith("-") or any(ord(c) < 32 for c in ref):
        raise VerificationError("invalid Git ref")
    result = git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").stdout.strip().decode("ascii")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", result):
        raise VerificationError("invalid resolved object ID")
    return result


def entry(repo, tree, path):
    raw = git(repo, "ls-tree", "-z", "--full-tree", tree, "--", ":(literal)" + path).stdout
    if not raw:
        return None
    rows = raw.rstrip(b"\0").split(b"\0")
    if len(rows) != 1:
        raise Unknown("ambiguous tree entry")
    meta, name = rows[0].split(b"\t", 1)
    mode, typ, obj = meta.decode("ascii").split()
    if name != path.encode("utf-8") or mode not in {"100644", "100755"} or typ != "blob":
        raise Unknown("not a regular file")
    return obj


def json_pointer(value, pointer):
    if not pointer:
        return value
    for token in pointer.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        if isinstance(value, dict) and token in value:
            value = value[token]
        elif isinstance(value, list) and re.fullmatch(r"0|[1-9][0-9]*", token) and len(token) < 12 and int(token) < len(value):
            value = value[int(token)]
        else:
            raise KeyError(token)
    return value


def evaluate(repo, tree, c):
    evidence = {"state": "unknown", "blob_oid": None, "reason": "unavailable"}
    try:
        obj = entry(repo, tree, c["path"])
        evidence["blob_oid"] = obj
        if obj is None:
            return dict(evidence, state="fail", reason="missing_file")
        if c["kind"] == "exists":
            return dict(evidence, state="pass", reason="regular_file_exists")
        size = int(git(repo, "cat-file", "-s", obj).stdout)
        if size > MAX_BLOB:
            raise Unknown("blob exceeds size limit")
        raw = git(repo, "cat-file", "blob", obj).stdout
        if c["kind"] == "sha256":
            actual = hashlib.sha256(raw).hexdigest() == c["value"]
        elif c["kind"] == "contains":
            actual = c["value"] in raw.decode("utf-8")
        else:
            try:
                val = json_pointer(parse_json(raw), c["pointer"])
            except KeyError:
                return dict(evidence, state="fail", reason="missing_json_pointer")
            # Compare JSON types as well as values (true != 1).
            actual = json.dumps(val, sort_keys=True, ensure_ascii=True) == json.dumps(c["value"], sort_keys=True, ensure_ascii=True)
        return dict(evidence, state="pass" if actual else "fail", reason="matched" if actual else "mismatch")
    except (Unknown, UnicodeError, ValueError, RecursionError) as exc:
        return dict(evidence, reason=str(exc) if isinstance(exc, Unknown) else "invalid_or_unsupported_content")


def verify(
    repo: Path, fork: str, upstream: str, config: Path, *, resolution: str | None = None
) -> dict[str, Any]:
    contracts, digest = load_contracts(config)
    source = repo.resolve(strict=True)
    if not source.is_dir():
        raise VerificationError("repository must be a local directory")
    # A disposable mirror has no checkout, no inherited local merge drivers or hooks,
    # and no writes to the original repository. Inputs must still be trusted local Git repos.
    with tempfile.TemporaryDirectory(prefix="forkbridge-") as tmp:
        mirror = Path(tmp) / "repo.git"
        git(None, "clone", "--mirror", "--no-local", "--", str(source), str(mirror))
        a, b = oid(mirror, fork), oid(mirror, upstream)
        base = git(mirror, "merge-base", a, b, allowed=(0, 1))
        report = {"schema_version": 1, "status": "inconclusive", "fork_oid": a,
                  "upstream_oid": b, "merge_base_oid": base.stdout.decode("ascii").strip() or None,
                  "candidate_tree_oid": None, "contracts_sha256": digest, "contracts": [],
                  "limitations": ["static_contracts_only", "no_runtime_execution", "committed_content_only"]}
        if base.returncode == 1:
            report["reason"] = "unrelated_histories"
            return report
        if resolution is None:
            merged = git(mirror, "merge-tree", "--write-tree", "-z", a, b, allowed=(0, 1))
            if merged.returncode == 1:
                report.update(status="conflict", reason="git_merge_conflict",
                              conflict_details=parse_conflicts(merged.stdout))
                return report
            tree = merged.stdout.partition(b"\0")[0].decode("ascii")
        else:
            resolved = oid(mirror, resolution)
            parents = git(mirror, "show", "-s", "--format=%P", resolved).stdout.decode("ascii").split()
            if parents != [a, b]:
                report["reason"] = "resolution_parents_mismatch"
                return report
            tree = git(mirror, "rev-parse", resolved + "^{tree}").stdout.strip().decode("ascii")
            report["resolution_oid"] = resolved
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", tree):
            raise VerificationError("unexpected merge-tree output")
        report["candidate_tree_oid"] = tree
        for c in contracts:
            old = evaluate(mirror, a, c)
            new = evaluate(mirror, tree, c)
            state = ("regression" if old["state"] == "pass" and new["state"] == "fail" else
                     "preserved" if old["state"] == new["state"] == "pass" else "inconclusive")
            report["contracts"].append({"id": c["id"], "kind": c["kind"], "path": c["path"],
                                        "baseline": old, "candidate": new, "status": state})
        states = {c["status"] for c in report["contracts"]}
        report["status"] = "regression" if "regression" in states else "verified" if states == {"preserved"} else "inconclusive"
        return report

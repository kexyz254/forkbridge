import json
from pathlib import Path
import subprocess

import pytest

from hosted import public_pr


def test_pilot_uses_base_policy_and_reports_exact_commits(tmp_path, monkeypatch, capsys):
    repo = tmp_path / "source"
    repo.mkdir()

    def git(*args):
        command = ["git", "-C", str(repo), "-c", "user.name=Pilot", "-c", "user.email=pilot@example.invalid"]
        return subprocess.check_output(command + list(args), text=True).strip()

    git("init")
    (repo / ".github").mkdir()
    policy = repo / public_pr.POLICY_PATH
    policy.write_text(json.dumps({"version": 1, "contracts": [
        {"id": "required", "kind": "exists", "path": "required.txt"}
    ]}))
    (repo / "required.txt").write_text("preserve me")
    git("add", ".")
    git("commit", "-m", "base")
    base = git("rev-parse", "HEAD")

    (repo / "required.txt").unlink()
    (repo / "replacement.txt").write_text("replacement")
    policy.write_text(policy.read_text().replace("required.txt", "replacement.txt"))
    git("add", "-A")
    git("commit", "-m", "remove requirement and rewrite policy")
    head = git("rev-parse", "HEAD")

    monkeypatch.setattr(public_pr, "pull_request", lambda *args: (base, head))
    def clone_fixture(repository, number, dest, base, head):
        git("clone", "--bare", ".", str(dest))

    monkeypatch.setattr(public_pr, "fetch", clone_fixture)
    assert public_pr.main(["example/repo", "1"]) == 10
    result = json.loads(capsys.readouterr().out)
    assert (result["base_oid"], result["head_oid"]) == (base, head)
    assert result["policy_source"] == "base_commit"
    assert result["report"]["status"] == "regression"
    assert "required.txt" not in json.dumps(result)


def test_pilot_rejects_pr_head_that_changed(monkeypatch, tmp_path):
    base, head, moved = "a" * 40, "b" * 40, "c" * 40
    monkeypatch.setattr(public_pr, "git", lambda *_: None)
    monkeypatch.setattr(public_pr.subprocess, "run", lambda *_, **__: None)
    monkeypatch.setattr(public_pr, "oid", lambda _, ref: base if ref.endswith("base") else moved)

    with pytest.raises(public_pr.VerificationError, match="^pull_request_changed_during_fetch$"):
        public_pr.fetch("example/repo", 1, Path(tmp_path), base, head)

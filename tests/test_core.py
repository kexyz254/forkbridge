import hashlib
import json
import os
from pathlib import Path
import subprocess
import pytest
from forkbridge.core import verify, load_contracts, VerificationError
from forkbridge.cli import main


def g(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], stderr=subprocess.PIPE).decode().strip()


def commit(repo, name, content):
    (repo / name).write_text(content, encoding="utf-8")
    g(repo, "add", "--", name)
    g(repo, "commit", "-m", "change " + name)


@pytest.fixture
def history(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    g(repo, "init", "-b", "main")
    g(repo, "config", "user.name", "Fixture")
    g(repo, "config", "user.email", "fixture@example.invalid")
    commit(repo, "config.json", '{"enabled": true}')
    g(repo, "branch", "upstream")
    commit(repo, "custom.txt", "fork behavior")
    config = tmp_path / "contracts.json"
    config.write_text(json.dumps({"version": 1, "contracts": [{"id": "enabled", "kind": "json_equals", "path": "config.json", "pointer": "/enabled", "value": True}]}))
    return repo, config


def update(repo, content):
    g(repo, "switch", "upstream")
    commit(repo, "config.json", content)
    g(repo, "switch", "main")


def test_clean_merge_regression(history):
    repo, config = history
    update(repo, '{"enabled": false}')
    before = g(repo, "rev-parse", "HEAD")
    objects = g(repo, "count-objects", "-v")
    (repo / "dirty.txt").write_text("do not touch")
    r = verify(repo, "main", "upstream", config)
    assert r["status"] == "regression" and r["candidate_tree_oid"]
    assert r["contracts"][0]["baseline"]["state"] == "pass"
    assert r["contracts"][0]["candidate"]["state"] == "fail"
    assert g(repo, "rev-parse", "HEAD") == before
    assert g(repo, "count-objects", "-v") == objects
    assert (repo / "dirty.txt").read_text() == "do not touch"
    assert verify(repo, "main", "upstream", config) == r


def test_preserved(history):
    repo, config = history
    update(repo, '{"enabled": true, "other": 2}')
    assert verify(repo, "main", "upstream", config)["status"] == "verified"


def test_baseline_failure(history):
    repo, config = history
    commit(repo, "config.json", '{"enabled": false}')
    assert verify(repo, "main", "upstream", config)["status"] == "inconclusive"


def test_conflict(history):
    repo, config = history
    commit(repo, "config.json", '{"enabled": true, "fork": 1}')
    update(repo, '{"enabled": false}')
    report = verify(repo, "main", "upstream", config)
    assert report["status"] == "conflict"
    details = report["conflict_details"]
    if details["available"]:
        assert details["total"] == 1
        assert details["records"] == [{"kind": "content", "paths": ["config.json"], "omitted_paths": 0}]
    else:
        assert details["staged_paths"] == ["config.json"]
    assert report["candidate_tree_oid"] is None


def test_json_boolean_not_integer(history):
    repo, config = history
    update(repo, '{"enabled": 1}')
    assert verify(repo, "main", "upstream", config)["status"] == "regression"


def test_invalid_json_unknown(history):
    repo, config = history
    update(repo, '{"enabled": true, "enabled": false}')
    assert verify(repo, "main", "upstream", config)["status"] == "inconclusive"


def test_contract_path_traversal(history):
    _, config = history
    config.write_text('{"version":1,"contracts":[{"id":"x","kind":"exists","path":"../secret"}]}')
    with pytest.raises(VerificationError):
        load_contracts(config)


def test_cli_json_exit(history, capsys):
    repo, config = history
    update(repo, '{"enabled": false}')
    code = main(["verify", "--repo", str(repo), "--fork", "main", "--upstream", "upstream", "--contracts", str(config)])
    assert code == 10
    assert json.loads(capsys.readouterr().out)["status"] == "regression"
    assert main(["verify"]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "error"


def test_other_kinds(history):
    repo, config = history
    config.write_text(json.dumps({"version":1,"contracts":[
        {"id":"x","kind":"exists","path":"custom.txt"},
        {"id":"y","kind":"contains","path":"custom.txt","value":"fork"},
        {"id":"z","kind":"sha256","path":"custom.txt","value":hashlib.sha256(b"fork behavior").hexdigest()}
    ]}))
    assert verify(repo, "main", "upstream", config)["status"] == "verified"


def test_symlink_unknown(history):
    repo, config = history
    if os.name == "nt":
        pytest.skip("symlink creation may need elevated privileges")
    g(repo, "switch", "upstream")
    (repo / "config.json").unlink()
    (repo / "config.json").symlink_to("/etc/passwd")
    g(repo, "add", "config.json")
    g(repo, "commit", "-m", "symlink")
    g(repo, "switch", "main")
    assert verify(repo, "main", "upstream", config)["status"] == "inconclusive"


def test_report_schema(history):
    import jsonschema
    repo, config = history
    schema = json.loads((Path(__file__).resolve().parents[1] / "docs/report.schema.json").read_text())
    for report in (verify(repo, "main", "upstream", config), {"schema_version": 1, "status": "error", "reason": "invalid"}):
        jsonschema.validate(report, schema)


@pytest.mark.parametrize(
    ("mode", "expected", "exit_code"),
    [
        ("unchanged", "verified", 0),
        ("regression", "regression", 10),
        ("invalid", "error", 2),
    ],
)
def test_action_outputs(history, tmp_path, mode, expected, exit_code):
    from forkbridge.action import main as action_main
    from pytest import MonkeyPatch

    repo, policy = history
    if mode == "regression":
        update(repo, '{"enabled": false}')
    if mode == "invalid":
        policy.unlink()
    output = tmp_path / "github-output"
    summary = tmp_path / "github-summary"
    with MonkeyPatch.context() as env:
        env.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[1] / "src"))
        env.setenv("FORKBRIDGE_REPO", str(repo))
        env.setenv("FORKBRIDGE_FORK", "main")
        env.setenv("FORKBRIDGE_UPSTREAM", "upstream")
        env.setenv("FORKBRIDGE_CONTRACTS", str(policy))
        env.setenv("RUNNER_TEMP", str(tmp_path))
        env.setenv("GITHUB_OUTPUT", str(output))
        env.setenv("GITHUB_STEP_SUMMARY", str(summary))
        assert action_main() == exit_code

    outputs = dict(line.split("=", 1) for line in output.read_text().splitlines())
    assert outputs["status"] == expected
    assert f"ForkBridge · {expected.upper()}" in summary.read_text(encoding="utf-8")
    assert json.loads(Path(outputs["report"]).read_bytes())["status"] == expected


def test_mcp_stdio_verification(history):
    import asyncio
    import sys

    mcp = pytest.importorskip("mcp")
    from mcp.client import Client

    repo, policy = history
    update(repo, '{"enabled": false}')
    fork_oid = g(repo, "rev-parse", "main")
    upstream_oid = g(repo, "rev-parse", "upstream")
    expected = verify(repo, fork_oid, upstream_oid, policy)

    async def call_tools():
        params = mcp.StdioServerParameters(
            command=sys.executable,
            args=["-P", "-m", "forkbridge.mcp_server", "--repo", str(repo), "--contracts", str(policy)],
            env={"PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")},
        )
        async with Client(params, read_timeout_seconds=30) as client:
            tools = (await client.list_tools()).tools
            assert [tool.name for tool in tools] == ["verify_merge"]
            assert tools[0].annotations.read_only_hint is True
            assert set(tools[0].input_schema["properties"]) == {"fork_oid", "upstream_oid", "resolution_oid", "detail"}
            result = await client.call_tool("verify_merge", {"fork_oid": fork_oid, "upstream_oid": upstream_oid})
            assert not result.is_error
            assert result.structured_content == expected
            compact = await client.call_tool("verify_merge", {
                "fork_oid": fork_oid, "upstream_oid": upstream_oid, "detail": "summary",
            })
            assert compact.structured_content["next_action"] == "review_failed_contracts"
            assert "contracts" not in compact.structured_content
            invalid = await client.call_tool("verify_merge", {"fork_oid": "HEAD", "upstream_oid": upstream_oid})
            assert invalid.structured_content["status"] == "error"

    asyncio.run(call_tools())


def test_verify_resolution_requires_exact_parents(history):
    repo, config = history
    commit(repo, "config.json", '{"enabled": true, "fork": 1}')
    update(repo, '{"enabled": false}')
    fork = g(repo, "rev-parse", "main")
    upstream = g(repo, "rev-parse", "upstream")
    attempt = subprocess.run(["git", "-C", str(repo), "merge", "--no-commit", upstream], capture_output=True)
    assert attempt.returncode == 1
    commit(repo, "config.json", '{"enabled": true, "fork": 1, "resolved": true}')
    resolved = g(repo, "rev-parse", "HEAD")
    assert verify(repo, fork, upstream, config)["status"] == "conflict"
    report = verify(repo, fork, upstream, config, resolution=resolved)
    assert report["status"] == "verified"
    assert report["resolution_oid"] == resolved
    assert report["candidate_tree_oid"] == g(repo, "rev-parse", "HEAD^{tree}")

    wrong = verify(repo, fork, upstream, config, resolution=upstream)
    assert wrong["status"] == "inconclusive"
    assert wrong["reason"] == "resolution_parents_mismatch"

    tree = g(repo, "rev-parse", "upstream^{tree}")
    failing = g(repo, "commit-tree", tree, "-p", fork, "-p", upstream, "-m", "Incomplete resolution")
    g(repo, "branch", "failing-resolution", failing)
    assert verify(repo, fork, upstream, config, resolution=failing)["status"] == "regression"


def test_conflicts_include_stage_less_and_hide_raw_messages():
    from forkbridge.conflicts import parse_conflicts

    output = b"tree\0\0" + b"1\0folder\0CONFLICT (directory rename suggested)\0PRIVATE\0" * 40
    details = parse_conflicts(output)
    assert details["available"] is True
    assert details["total"] == 40
    assert len(details["records"]) == 32
    assert details["records"][0] == {"kind": "directory_rename", "paths": ["folder"], "omitted_paths": 0}
    assert "PRIVATE" not in json.dumps(details)
    assert parse_conflicts(output[:-1])["available"] is False
    legacy = b"tree\0" + b"100644 oid 2\tconfig.json\0" + b"\0raw PRIVATE message\n"
    assert parse_conflicts(legacy) == {
        "available": False, "total": None, "records": [], "staged_paths": ["config.json"],
    }


def test_summary_is_bounded_and_action_summary_escapes_paths(history, capsys):
    import jsonschema
    from forkbridge.reporting import render_markdown

    repo, config = history
    update(repo, '{"enabled": false}')
    contracts = [
        {"id": f"check-{i}", "kind": "json_equals", "path": "config.json",
         "pointer": "/enabled", "value": True}
        for i in range(15)
    ]
    config.write_text(json.dumps({"version": 1, "contracts": contracts}), encoding="utf-8")
    args = ["verify", "--repo", str(repo), "--fork", "main", "--upstream", "upstream", "--contracts", str(config)]
    assert main([*args, "--summary"]) == 10
    report = json.loads(capsys.readouterr().out)
    schema = json.loads((Path(__file__).resolve().parents[1] / "docs/summary.schema.json").read_text())
    jsonschema.validate(report, schema)
    assert report["contract_counts"]["regression"] == 15
    assert len(report["attention"]) == 10
    assert report["omitted_attention"] == 5
    assert "config.json" not in json.dumps(report)

    full = verify(repo, "main", "upstream", config)
    full["contracts"][0]["path"] = "</pre>\n@someone"
    human = render_markdown(full)
    assert "&lt;/pre&gt;\\n@someone" in human
    assert human.count("</pre>") == 1
    assert "5 additional contract findings" in human


def test_cli_errors_do_not_echo_argument_or_policy_text(history, capsys):
    repo, config = history
    assert main(["capabilities", "PRIVATE_ARGUMENT"]) == 2
    assert "PRIVATE_ARGUMENT" not in capsys.readouterr().out
    config.write_text('{"PRIVATE_POLICY_KEY":0,"PRIVATE_POLICY_KEY":1}', encoding="utf-8")
    assert main(["verify", "--repo", str(repo), "--fork", "main", "--upstream", "upstream",
                 "--contracts", str(config)]) == 2
    assert "PRIVATE_POLICY_KEY" not in capsys.readouterr().out


def test_verification_ignores_git_replace_refs(history):
    repo, config = history
    update(repo, '{"enabled": false}')
    upstream = g(repo, "rev-parse", "upstream")
    g(repo, "replace", upstream, g(repo, "rev-parse", "main"))
    assert verify(repo, "main", upstream, config)["status"] == "regression"

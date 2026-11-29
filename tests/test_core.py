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
    assert verify(repo, "main", "upstream", config)["status"] == "conflict"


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
    with MonkeyPatch.context() as env:
        env.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[1] / "src"))
        env.setenv("FORKBRIDGE_REPO", str(repo))
        env.setenv("FORKBRIDGE_FORK", "main")
        env.setenv("FORKBRIDGE_UPSTREAM", "upstream")
        env.setenv("FORKBRIDGE_CONTRACTS", str(policy))
        env.setenv("RUNNER_TEMP", str(tmp_path))
        env.setenv("GITHUB_OUTPUT", str(output))
        assert action_main() == exit_code

    outputs = dict(line.split("=", 1) for line in output.read_text().splitlines())
    assert outputs["status"] == expected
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
            assert set(tools[0].input_schema["properties"]) == {"fork_oid", "upstream_oid"}
            result = await client.call_tool("verify_merge", {"fork_oid": fork_oid, "upstream_oid": upstream_oid})
            assert not result.is_error
            assert result.structured_content == expected
            invalid = await client.call_tool("verify_merge", {"fork_oid": "HEAD", "upstream_oid": upstream_oid})
            assert invalid.structured_content["status"] == "error"

    asyncio.run(call_tools())

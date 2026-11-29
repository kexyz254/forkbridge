# ForkBridge

**A clean merge is not evidence that your fork still meets its requirements.**

ForkBridge is an experimental, dependency-free CLI that checks explicit file and configuration contracts against both a Git fork and a hypothetical upstream merge. It reports reproducible evidence for humans, CI pipelines and AI coding agents, without checking out or executing project code.

## Quick start

Requires Python 3.11+ and Git 2.38+ with `merge-tree --write-tree` support. Use a trusted local repository with complete history and both refs already available.

```sh
python -m pip install .
forkbridge capabilities
forkbridge verify --repo /path/to/repo --fork HEAD --upstream upstream/main --contracts /path/to/contracts.json
```

The contract file is external policy: do not allow the candidate update to rewrite it. See [example contracts](examples/contracts.json) and [agent integration](AGENTS.md).

```json
{"version":1,"contracts":[{"id":"sqlite-enabled","kind":"json_equals","path":"config.json","pointer":"/database/sqlite","value":true}]}
```

| Contract | What it verifies |
| --- | --- |
| `exists` | Regular tracked file exists |
| `contains` | UTF-8 file contains a literal string |
| `sha256` | Exact file bytes match a SHA-256 digest |
| `json_equals` | JSON pointer resolves to the expected typed JSON value (numbers use Python JSON representation) |

## Agent and CI protocol

`verify` emits one JSON object on stdout. It includes resolved fork and upstream commit IDs, merge base, candidate tree ID, contract digest and per-contract baseline/candidate blob IDs and outcomes. A passing result means only that the listed static contracts are preserved. Unknown data, a failing baseline, or unrelated histories cannot produce a pass.

| Exit | Status | Action |
| --- | --- | --- |
| 0 | `verified` | Listed contracts preserved; continue normal review |
| 10 | `regression` | Block update and investigate failed contracts |
| 11 | `conflict` | Resolve merge conflict separately |
| 12 | `inconclusive` | Investigate missing or invalid evidence |
| 2 | `error` | Correct inputs or infrastructure |

ForkBridge never fetches remote upstream refs itself, pushes, merges into the source repository, or executes contract commands. It uses a temporary bare mirror and native Git merge-tree. It may read committed secrets in the selected files, but reports only identifiers, paths and verdicts, not file contents. Contract literals and paths are not intended for secrets.

## See the difference

```sh
python examples/demo.py
```

This generates a synthetic Git fork whose upstream change merges cleanly yet disables a required feature. Expected exit status: `10`. The example prints the full JSON report.

## Development

```sh
python -m pip install -e '.[test]'
pytest -q
```

## Boundaries

This is a **0.1.0 prototype**, not a security certification or a behavior-testing system. It checks committed content only; no runtime tests, dependency analysis, network fetching, automatic remediation, GitHub Marketplace listing, or MCP server yet. The candidate merge uses native default Git semantics in a disposable mirror; custom merge drivers and local configuration may yield a different result in an actual merge. Trusted local repositories only; use OS/container isolation when processing untrusted repositories. Timeouts and blob/config limits are not a complete resource-exhaustion defense. Shallow/partial histories, large repositories, non-UTF-8 paths and exotic Git layouts may fail or be inconclusive. Linux has been tested locally; CI is configured for Windows and macOS, but those runs are not yet verified.

See [security](SECURITY.md), [contributing](CONTRIBUTING.md), [protocol](docs/protocol.md), and [roadmap](docs/ROADMAP.md). Apache-2.0 licensed. No affiliation with GitHub.

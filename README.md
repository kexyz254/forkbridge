# ForkBridge

**Catch fork regressions before you merge upstream.**

An upstream change can merge cleanly and still remove a workflow your fork relies on or change a required setting. ForkBridge checks the proposed merge against rules you define and shows you what survived, what broke, or where Git needs a conflict resolved.

[Run the demo](#try-the-regression-demo) · [Check your fork](#quick-start) · [Add a GitHub PR check](docs/pr-review.md) · [Connect an AI agent](AGENTS.md)

```sh
python -m pip install forkbridge
```

**See it catch a regression in this repository.** In [PR #6](https://github.com/kexyz254/forkbridge/pull/6), we deliberately removed the protocol documentation protected by our base branch policy. ForkBridge flagged the removal. Restoring the file produced a passing verdict on the new commit. [Inspect the failed run](https://github.com/kexyz254/forkbridge/actions/runs/46386755548) · [Inspect the passing run](https://github.com/kexyz254/forkbridge/actions/runs/46386867221)

Reviewers get a readable verdict and findings in GitHub. Agents and CI get versioned JSON, fixed exit codes, and the exact commits checked. Local verification needs no model API key and runs without checking out or executing candidate code.

[PyPI](https://pypi.org/project/forkbridge/) · [GitHub Marketplace](https://github.com/marketplace/actions/forkbridge) · [Get help checking your first upstream update](https://github.com/kexyz254/forkbridge/issues/3)

## Free and hosted

**Free and self-managed.** Run the Apache-2.0 CLI, local MCP server, or GitHub Actions workflows in your own environment. [Get started](#quick-start)

**Hosted pilot.** Request a managed check for a public upstream-sync PR. We're developing a paid service for teams that want ForkBridge to run checks and deliver evidence for them. [Compare plans and request a pilot](docs/plans.md)

## Quick start

Requires Python 3.11+ and Git 2.38+ with `merge-tree --write-tree` support. Start in a trusted local checkout of your fork with complete history. Pick one tracked file your fork depends on, such as a workflow or config file.

```sh
python -m pip install forkbridge
```

Save this policy as `forkbridge-policy.json` outside your checkout. Replace `path/to/required-file` with the file's path relative to your repository root.

```json
{
  "version": 1,
  "contracts": [
    {"id": "required-file", "kind": "exists", "path": "path/to/required-file"}
  ]
}
```

From your fork checkout, check your current branch against the incoming update. Replace `UPSTREAM_URL`, `UPSTREAM_BRANCH`, and `/path/to/forkbridge-policy.json` with your upstream URL, branch name, and policy path. The fetch stores the incoming commit in a dedicated local ref. If the update already has a local branch or remote-tracking ref, skip the fetch and pass that ref to `--upstream`.

```sh
git fetch --no-tags UPSTREAM_URL +refs/heads/UPSTREAM_BRANCH:refs/forkbridge/pilot-upstream
forkbridge verify --repo . --fork HEAD --upstream refs/forkbridge/pilot-upstream --contracts "/path/to/forkbridge-policy.json" --summary
```

Run the verification after the fetch succeeds. Read `status` and `next_action` in the JSON output. `verified` means the file is present in the proposed merge, `regression` means the policy failed on the candidate tree, and `conflict` means Git needs a resolution. A passing file check covers presence. Use normal CI to check behavior.

If you get a verdict or get stuck, [share what happened in the pilot](https://github.com/kexyz254/forkbridge/issues/3). You can describe a private fork in general terms. If you want to try a known case first, [run the regression demo](#try-the-regression-demo).

See [example contracts](examples/contracts.json) for stricter checks and [agent integration](AGENTS.md) for handling results in an agent.

| Contract | What it verifies |
| --- | --- |
| `exists` | Regular tracked file exists |
| `contains` | UTF-8 file contains a literal string |
| `sha256` | Exact file bytes match a SHA-256 digest |
| `json_equals` | JSON pointer resolves to the expected typed JSON value (numbers use Python JSON representation) |

## Run in GitHub Actions

This workflow checks upstream on demand from your fork's default branch. Set the two upstream values for your project, and commit a contract file at `.github/forkbridge.json` on your fork. Policy comes from the selected fork commit.

```yaml
name: Verify upstream update
on:
  workflow_dispatch:
permissions:
  contents: read
jobs:
  verify:
    runs-on: ubuntu-latest
    env:
      UPSTREAM_URL: https://github.com/UPSTREAM_OWNER/UPSTREAM_REPO.git
      UPSTREAM_REF: refs/heads/main
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5
        with:
          python-version: '3.11'
      - name: Fetch upstream and extract the fork policy
        run: |
          git fetch --no-tags "$UPSTREAM_URL" "$UPSTREAM_REF:refs/forkbridge/upstream"
          git show HEAD:.github/forkbridge.json > "$RUNNER_TEMP/forkbridge-policy.json"
      - uses: kexyz254/forkbridge@v0.4.0
        id: verify
        with:
          fork: HEAD
          upstream: refs/forkbridge/upstream
          contracts: ${{ runner.temp }}/forkbridge-policy.json
      - uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4
        if: always() && steps.verify.outputs.report != ''
        with:
          name: forkbridge-report
          path: ${{ steps.verify.outputs.report }}
```

The action fails the job for regressions, merge conflicts, inconclusive results and errors. Open the uploaded report to see the commit IDs and per-contract evidence. On self-hosted runners, use the action with a trusted local checkout and Python 3.11+ and Git 2.38+ on the path.

## Review an upstream pull request

The [PR review workflow](docs/pr-review.md) puts the ForkBridge verdict on the pull request and links to a readable summary and a SHA-pinned JSON report. The manual workflow above still works for rehearsals before a PR exists.

## Review conflicts and recheck a resolution

If Git reports a conflict, the JSON report includes structured conflict records with paths and kinds when Git supplies them. The Action also writes a short job summary with the verdict, commit IDs, findings, and a next step.

Resolve the merge on a review branch through your normal Git workflow. Point ForkBridge at the resulting merge commit to check the resolution against the same policy.

```sh
forkbridge verify --repo . --fork FORK_COMMIT --upstream UPSTREAM_COMMIT \
  --contracts /path/to/trusted-policy.json --resolution RESOLUTION_COMMIT
```

The first parent must be the selected fork commit and the second must be the selected upstream commit. Fetch or reference all three commits locally. The result describes the policy checks on the resolution tree. Review its full diff and run normal CI before merging. In the GitHub Action, pass the same merge commit as the optional `resolution` input.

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

For a smaller response, add `--summary` to `verify`. It retains the verdict, commit IDs, contract counts, up to ten findings, and a machine-readable next action. The summary leaves out file paths and policy values. See the [full report schema](docs/report.schema.json) and [summary schema](docs/summary.schema.json).

## Connect an MCP client

Install the optional MCP adapter with `python -m pip install "forkbridge[mcp]"`. In your client's local stdio server configuration, set the command to the absolute path of the installed `forkbridge-mcp` executable and pass these arguments.

```json
{
  "command": "/absolute/path/to/forkbridge-mcp",
  "args": ["--repo", "/path/to/local/fork", "--contracts", "/path/to/trusted/policy.json"]
}
```

The server exposes `verify_merge(fork_oid, upstream_oid)` and returns the same structured evidence as the CLI. Pass `detail: "summary"` to limit context or `resolution_oid` to verify an existing merge commit. Both arguments are full Git commit IDs already present in the configured checkout. The operator selects the one checkout and the policy file outside it at startup. Run the server with a trusted local repository and complete history.

## Try the regression demo

This demo creates its own scratch Git repository. It does not touch your own fork. **The demo is supposed to report `regression` and exit with code `10`.** That means ForkBridge caught the intentional break, not that installation failed.

With Python 3.11+ and Git 2.38+ available, run these from a directory that does not already contain a `forkbridge` checkout. Install in a virtual environment if your system Python is externally managed.

```sh
python -m pip install forkbridge
git clone --depth 1 https://github.com/kexyz254/forkbridge.git
cd forkbridge
python examples/demo.py
```

In the JSON output, look for the top-level `status: regression` and the `feature-enabled` contract in `config.json`. Its baseline is `pass`, but its candidate is `fail`: Git can merge cleanly, yet the proposed merge changes `enabled` from `true` to `false`.

Next, [check one file or setting in your own fork](#quick-start). If you try it, [share your first verdict or where you got stuck](https://github.com/kexyz254/forkbridge/issues/3).

For real-world examples, see the [trading-platform case study](docs/trading-platform-case-study.md) and the [yt-dlp case study](docs/case-study.md).

## Development

```sh
python -m pip install -e '.[test,mcp]'
pytest -q
```

## Boundaries

ForkBridge checks committed content using static policies. Runtime behavior, dependency analysis and automatic remediation are outside the current release. The candidate merge uses native default Git semantics in a disposable mirror; custom merge drivers and local configuration may yield a different result in an actual merge. Trusted local repositories only; use OS/container isolation when processing untrusted repositories. Timeouts and blob/config limits are not a complete resource-exhaustion defense. Shallow/partial histories, large repositories, non-UTF-8 paths and exotic Git layouts may fail or be inconclusive. CI tests the CLI and MCP adapter on Linux, Windows and macOS, and exercises the Action and Python distributions on Linux.

See [security](SECURITY.md), [contributing](CONTRIBUTING.md), [protocol](docs/protocol.md), [roadmap](docs/ROADMAP.md), and [publishing](docs/distribution.md). Apache-2.0 licensed. No affiliation with GitHub.

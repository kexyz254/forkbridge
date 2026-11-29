# Reviewing real branch history with ForkBridge

The trading-analysis-platform repository uses ForkBridge v0.4.0 to review changes against `master`. The first GitHub Actions run compared `master` with `main`, returned `verified`, and uploaded the JSON verdict. The committed policy protects the Python dependency manifest, the CI dependency-install step, the Dockerfile, and the Docker build workflow. [Merged integration](https://github.com/kexyz254/trading-analysis-platform/pull/15) · [First live run](https://github.com/kexyz254/trading-analysis-platform/actions/runs/46267271672)

| Comparison | Observed result |
| --- | --- |
| Live `master` review against `main` | `verified`. All four repository policy checks passed. |
| Historical dashboard branches | `conflict`. Git reported a content conflict in `webapp/pro_static/app.js`. |
| Local resolution of those dashboard commits | `verified`. A scratch merge commit kept the baseline version of the conflicted file. The compact report returned `continue_review`. |
| Reuse that resolution with a different candidate | `inconclusive`. The parents no longer matched, so the compact report returned `select_resolution_for_current_commits`. |
| Historical C++-only branch change | `regression` under a Python replay policy. Git could merge cleanly, and the historical commit deliberately removed `requirements.txt`. |

This is a first-party integration and a replay on public history. The watched requirements are static. The scratch resolution illustrates the verification loop and needs normal code review and application tests before any operational use.

## Reproduce the conflict and recheck

Install [ForkBridge v0.4.0](https://github.com/kexyz254/forkbridge/releases/tag/v0.4.0) with Python 3.11+ and use Git 2.38+. Run this in a POSIX shell. The commands use a temporary clone and create a local demonstration commit.

```sh
set -eu
case_dir=$(mktemp -d)
git clone https://github.com/kexyz254/trading-analysis-platform.git "$case_dir/platform"
cd "$case_dir/platform"

fork=537453d797fa108f7afe88202779f5740784a81c
candidate=2fb0a819bfcfd395a6cd54df836b2bc1db5b7a60
live_policy=6a982531fd339006118093613ae567fe254d5af0
git show "$live_policy:.github/forkbridge-policy.json" > "$case_dir/policy.json"

code=0
forkbridge verify --repo . --fork "$fork" --upstream "$candidate" \
  --contracts "$case_dir/policy.json" || code=$?
test "$code" -eq 11

git switch --detach "$fork"
git config user.name 'ForkBridge replay'
git config user.email 'forkbridge@example.invalid'
code=0
git merge --no-commit --no-ff "$candidate" || code=$?
test "$code" -eq 1
test "$(git diff --name-only --diff-filter=U)" = webapp/pro_static/app.js
git checkout --ours -- webapp/pro_static/app.js
git add webapp/pro_static/app.js
git -c core.hooksPath=/dev/null commit -m 'Demonstrate a local conflict resolution'
resolution=$(git rev-parse HEAD)

forkbridge verify --repo . --fork "$fork" --upstream "$candidate" \
  --contracts "$case_dir/policy.json" --resolution "$resolution" --summary
```

The first report should identify the conflicting path. The last report should have `status: verified`, four preserved requirements, and `next_action: continue_review`. Use newer Git for logical conflict types. ForkBridge can show staged paths when older Git cannot supply the structured type.

## Reproduce the clean-merge regression

From the same scratch clone, run the following comparison. The policy describes a branch that still needs Python dependencies.

```sh
cat > "$case_dir/python-policy.json" <<'JSON'
{"version":1,"contracts":[{"id":"python-dependencies","kind":"exists","path":"requirements.txt"}]}
JSON

code=0
forkbridge verify --repo . --fork 2739cec9c3cceef6f6aad4fa9593f15b1ca2c229 \
  --upstream fc53642898b9b8a903842e4ad087f659336c8432 \
  --contracts "$case_dir/python-policy.json" || code=$?
test "$code" -eq 10
```

The candidate's reason should be `missing_file`. This historical removal was intentional. A maintainer in that situation can update the policy through review if it no longer describes the branch.

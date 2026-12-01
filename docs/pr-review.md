# Review upstream PRs with ForkBridge

The reusable GitHub Actions workflow adds a `forkbridge/preflight` status to the exact PR head commit. The status links to the job summary and a JSON report with the base, head, and policy digest. Start with one repository and one requirement.

## Set up one check

Commit `.github/forkbridge-policy.json` to your default branch. Pick a committed file or setting that matters to your fork. The example below protects the dependency manifest.

```json
{
  "version": 1,
  "contracts": [
    {"id": "python-dependencies", "kind": "exists", "path": "requirements.txt"}
  ]
}
```

Add `.github/workflows/forkbridge-preflight.yml` on the same branch. Replace `main` with your base branch where needed. The example pins the reusable workflow to the reviewed ForkBridge commit.

```yaml
name: ForkBridge Preflight
on:
  pull_request_target:
    branches: [main]
    types: [opened, reopened, synchronize, edited]

concurrency:
  group: forkbridge-pr-${{ github.event.pull_request.number }}
  cancel-in-progress: true

permissions: {}

jobs:
  preflight:
    permissions:
      contents: read
      pull-requests: read
      statuses: write
    uses: kexyz254/forkbridge/.github/workflows/pr-review.yml@78ae1c32cdf48811d9d9ea38993501629546611e
```

Open or update an upstream-sync PR targeting that branch. In the PR checks, open **forkbridge/preflight** to see the verdict and download **forkbridge-pr-report**. Test it first on an update that preserves the requirement, then try it on a scratch PR that removes the file.

## Review policy and workflow changes

The job summary asks for maintainer review when the incoming diff touches `.github/forkbridge-policy.json`, `.github/workflows/`, `.github/actions/`, or any GitHub `CODEOWNERS` location. The check compares the head against each common merge base reported by Git. A passing preflight that detects these changes also mentions the review in the PR status description. The contract verdict still uses the policy from the checked base commit.

The separate **forkbridge-review-controls** artifact records `schema_version`, `base_oid`, `head_oid`, and a `status` of `unchanged`, `review_required`, or `unavailable`. When automating review, check that both commit IDs match the PR and route `review_required` to a maintainer before proceeding. If the control result is missing or unavailable, investigate before relying on it.

To enforce human approval, add entries to your existing base-branch `CODEOWNERS` file or create `.github/CODEOWNERS`. Replace `@your-maintainer` with a maintainer who has write access to the fork. Put these after any broader rules that would otherwise override them.

```text
/.github/forkbridge-policy.json @your-maintainer
/.github/workflows/ @your-maintainer
/.github/actions/ @your-maintainer
/.github/CODEOWNERS @your-maintainer
/CODEOWNERS @your-maintainer
/docs/CODEOWNERS @your-maintainer
```

In the branch protection rule for the target branch, enable required pull request reviews and required code owner approval. Test with a scratch PR that changes the policy, using a reviewer other than the PR author. GitHub handles approval. ForkBridge reports the technical verdict and the need for review. See [GitHub's CODEOWNERS guide](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

## Permissions and freshness

The caller runs from the trusted base repository using `pull_request_target`. The verifier job fetches Git objects into a bare repository, tests the event's exact commits, and reads policy from the event's base commit. It uses a pinned evaluator with read-only contents access. Keep this workflow free of candidate checkouts, candidate scripts, and custom secrets.

The status publisher runs separately. It reads the current PR to check whether the base and head still match, then writes a status for the verified head. It takes a fixed verdict from the verifier rather than consuming artifacts or code from the candidate. The job has permission to read PR metadata and write commit statuses.

Start with advisory review. A commit status is associated with a head SHA. A head shared by multiple PRs can reuse that status, and the base can change after evaluation. Before considering this status for required checks, evaluate those limitations, require the branch to be up to date, and restrict the expected status source where available. Keep code owner approval separate from the preflight result. This workflow handles PR events on GitHub.com. It does not provide merge-queue checks. Keep the [manual review](../README.md#run-in-github-actions) for upstream refs that do not have a PR.

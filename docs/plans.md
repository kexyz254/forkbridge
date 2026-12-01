# ForkBridge plans

| | Free and self-managed | Hosted |
| --- | --- | --- |
| Availability | Available now | Public-repository pilot requests open |
| Price | Free under Apache 2.0. Your runner costs depend on your environment. | Pilot check is free. Proposed launch price is US$19/month per team for up to three repositories, subject to pilot feedback. |
| Where verification runs | On your machine or your CI runners | ForkBridge operates the runner for you |
| Setup | Use the CLI, MCP server, or GitHub Action | Share a public PR and a requirement you want to preserve for the pilot |
| Evidence | JSON reports and optional GitHub PR status | A commit-pinned JSON summary delivered by the pilot operator |

## Start with the free tools

Use the [quick start](../README.md#quick-start) for a local check, the [GitHub Actions guide](pr-review.md) for a PR status, or [agent integration](../AGENTS.md) for MCP and the report protocol.

## Request a hosted pilot

[Request a managed check](https://github.com/kexyz254/forkbridge/issues/new?template=hosted-pilot.yml) on one public upstream-sync PR. The initial pilot is operator-run and advisory. Share a public PR link and one file the fork must keep. We'll run a check, share the exact commits and verdict, and ask whether the result changed how you reviewed the update.

See a [public Helm fork replay](helm-fork-case-study.md) for a worked example of what the pilot returns and how it verifies a real conflict resolution.

The request is public. Use the form for public repository information. Private-repository access, automatic PR checks from a hosted GitHub App, subscriptions, and checkout are planned for the paid service. The pilot form does not take payment.

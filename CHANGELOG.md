# Changelog

## 0.4.0

- Include structured Git conflict records in the JSON report and a readable verdict in the GitHub Actions job summary.
- Recheck an existing resolution merge commit against the exact fork and upstream parents from the requested comparison.
- Offer a bounded, path-free report with stable next actions through the CLI and MCP.
- Restrict verifier Git processes to the local file protocol, disable lazy remote fetches and replace refs, and remove input values from argument and duplicate-key errors.

## 0.3.0

- Add an optional local MCP server that compares commit IDs under an operator-provided policy.
- Document a reproducible yt-dlp and youtube-dl case study.
- Prepare a PyPI trusted publishing workflow for GitHub release assets.

## 0.2.0

- Add a composite GitHub Action with a JSON report path, machine-readable status and fail-closed exit codes.
- Build and validate the wheel and source distribution in CI and smoke-test the installed CLI and Action.

## 0.1.0 — prototype

- Read-only candidate merge analysis in a temporary bare mirror.
- Four declarative file/configuration contract types.
- Baseline/candidate verdicts, object IDs and policy hash.
- Versioned JSON output, capability discovery and deterministic exit codes.
- Synthetic regression demonstration and local integration tests.

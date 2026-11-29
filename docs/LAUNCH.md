# Launch plan (not published)

## Audience

Maintainers of long-lived forks, platform engineers, CI maintainers and AI-agent developers. Ask maintainers for consent before testing private forks; use public or synthetic fixtures for published reports.

## Release gates

Confirm name/package availability and rights, publish public repository, run CI, review security boundaries, verify installation in a clean environment, and produce at least one reproducible real-world case study before broader outreach. Do not claim runtime verification or guaranteed merge safety. Publish source and checksums; use PyPI trusted publishing and signed provenance where available. A Marketplace Action is a later release, not part of the current CLI.

## Draft launch post (after public repository is verified)

**Show HN: ForkBridge — verify the requirements behind a Git fork before merging upstream**

Git can merge two branches cleanly even when the update removes a setting your fork depends on. I built an experimental CLI that checks explicit file and configuration contracts against the current fork and a temporary candidate merge, without executing project code. It emits versioned JSON with commit IDs and baseline/candidate verdicts, so CI and coding agents can consume the same evidence.

The prototype is Apache-2.0 and has a synthetic reproduction. I'm looking for maintainers of long-lived forks who can describe the invariants they wish upstream updates would preserve. Runtime checks and an MCP interface are roadmap items, not shipped functionality.

## Distribution

1. Public repository with README, protocol, tests and issue reporting.
2. Tag an audited source release and distribute a wheel through PyPI after package-name validation and account setup.
3. Publish a reproducible case study; seek feedback in communities where project announcements are welcome.
4. Ship the GitHub Action after CI and security review, then pursue Marketplace listing.

Track verified installations, repeat usage, reported false positives, useful contracts and contributor retention. Stars are secondary. Avoid unsolicited promotional comments on unrelated issues.

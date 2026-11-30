# Protocol v1

The CLI accepts local repository paths, refs and a JSON policy. `verify` returns a single JSON object per invocation; `--help` and `--version` are human-facing exceptions. Errors return a short reason and exit 2. `capabilities` returns a separate discovery object.

Policies have exactly `version: 1` and `contracts`, a list of 1–256 uniquely identified entries. Each has `id`, `kind`, `path`; `contains`, `sha256`, `json_equals` also require `value`. `json_equals` requires `pointer` (RFC 6901-style JSON pointer). Paths are canonical relative POSIX file paths. Config limit 256 KiB; file content limit 2 MiB (except existence checks). Symlinks, submodules and unsupported content yield unknown evidence. Policy SHA-256 hashes raw bytes, not canonicalized JSON.

A contract is `preserved` only when both baseline and candidate pass, `regression` only when baseline passes and candidate fails; otherwise it is `inconclusive`. Overall regression takes precedence over inconclusive, and `verified` requires every contract to be preserved. Merge conflicts and unrelated histories stop before contract evaluation. A candidate tree ID identifies objects in a disposable mirror, not an available tree in the source repository. Reproduce using the same commits, policy and Git implementation.

`report.schema.json` describes verification output, including errors, not capability discovery. Consumers should fail closed on unsupported versions.


## Conflict evidence and resolution commits

For a Git conflict, `conflict_details.available` indicates whether structured logical conflict records were decoded. `total` counts all decoded conflict records. The report retains up to 32 records, with up to eight UTF-8 paths of at most 512 bytes in each. Each record gives a stable ForkBridge `kind` and an `omitted_paths` count. Unknown conflict kinds map to `other`. Git's free-form diagnostic text is excluded. Unavailable details leave the overall result at `conflict`. Older Git versions can provide up to 32 `staged_paths` even when logical conflict types are unavailable.

With `--resolution`, the verifier checks an existing local two-parent merge commit. Parent one must be the specified fork commit and parent two the specified upstream commit. A mismatch returns `inconclusive` with reason `resolution_parents_mismatch`; contract checks are skipped. A matching report includes `resolution_oid` and the actual tree ID. This checks the listed policies against that tree. Review the full diff and normal CI before approval.

## Compact responses

CLI `verify --summary` and MCP `verify_merge` with `detail: "summary"` return the [compact schema](summary.schema.json). The default response and its exit codes are unchanged. The compact form retains the verdict, available commit and policy identifiers, counts, a stable `next_action`, and at most ten non-passing contract entries in policy order. If Git conflict details are unavailable, `conflict_count` is null. Compact responses omit paths, free-form explanations, blob IDs, file content, and policy values. This bounds report context without requiring model calls or estimating provider-specific token counts.

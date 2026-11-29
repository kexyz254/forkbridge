# Protocol v1

The CLI accepts local repository paths, refs and a JSON policy. `verify` returns a single JSON object per invocation; `--help` and `--version` are human-facing exceptions. Errors return a short reason and exit 2. `capabilities` returns a separate discovery object.

Policies have exactly `version: 1` and `contracts`, a list of 1–256 uniquely identified entries. Each has `id`, `kind`, `path`; `contains`, `sha256`, `json_equals` also require `value`. `json_equals` requires `pointer` (RFC 6901-style JSON pointer). Paths are canonical relative POSIX file paths. Config limit 256 KiB; file content limit 2 MiB (except existence checks). Symlinks, submodules and unsupported content yield unknown evidence. Policy SHA-256 hashes raw bytes, not canonicalized JSON.

A contract is `preserved` only when both baseline and candidate pass, `regression` only when baseline passes and candidate fails; otherwise it is `inconclusive`. Overall regression takes precedence over inconclusive, and `verified` requires every contract to be preserved. Merge conflicts and unrelated histories stop before contract evaluation. A candidate tree ID identifies objects in a disposable mirror, not an available tree in the source repository. Reproduce using the same commits, policy and Git implementation.

`report.schema.json` describes verification output, including errors, not capability discovery. Consumers should fail closed on unsupported versions.

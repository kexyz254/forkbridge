# Roadmap and release gates

- [x] Prototype static contracts, stable JSON, synthetic regression demo.
- [ ] Validate name and package availability, trademark and upstream dependencies.
- [ ] Run public CI across platforms, test unusual histories, file encodings and resource limits.
- [ ] Benchmark against documented real-world forks; measure false positives and false negatives.
- [ ] Add sandboxed differential runtime tests with pinned runner images, no network or credentials, and explicit opt-in.
- [ ] Add read-only MCP adapter with structured inputs/outputs and no arbitrary command execution.
- [ ] Publish GitHub release and PyPI via trusted publishing after release gates pass.
- [ ] Package GitHub Action; use read-only permissions, pinned actions, no untrusted PR execution.
- [ ] Publish measured case study and request feedback from willing maintainers.

No marketplace listing, runtime verifier or MCP server is shipped in 0.1.0.

# Upstream provenance

- Repository: https://github.com/rapidfuzz/strsim-rs
- Crate release: `strsim 0.11.1`
- Commit: `76c5a900e6e12cfc605eee5ab6e36300384c8682`
- Published VCS metadata: https://docs.rs/crate/strsim/0.11.1/source/.cargo_vcs_info.json
- Source: `src/lib.rs`, `StrSimError`, `HammingResult`, `generic_hamming`, and `hamming`
- Source snapshot: https://github.com/rapidfuzz/strsim-rs/blob/76c5a900e6e12cfc605eee5ab6e36300384c8682/src/lib.rs
- Tests: the upstream Hamming tests embedded in `src/lib.rs`
- License: MIT (the upstream `LICENSE` is retained beside this file)

The commit is the exact `git.sha1` recorded in the published crate's
`.cargo_vcs_info.json`. This fixture retains the upstream empty, identical,
ASCII-difference, multibyte, and unequal-length behavior while extracting only
the Hamming implementation into a dependency-free offline crate.

For repair evaluation, exactly one defect is injected: `hamming` iterates UTF-8
bytes instead of Unicode scalar values. ASCII cases still pass, while the
pinned multibyte case returns `DifferentLengthArgs` instead of distance `2`.
Verification uses `cargo test --locked --offline`; it does not clone the repository,
download crates, or modify the original project.

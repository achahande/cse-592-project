# SMT-COMP benchmarks

Real-world `QF_NIA` instances from the SMT-LIB 2025 release (CC BY 4.0), with their SMT-COMP history 2022–2026.

- `index.csv`: every QF_NIA instance with its status, size, competition attempts, solves and tier (`scripts/index_smtcomp.py`).
- `screen-z3.csv`: one quick Z3 run per VeryMax candidate (`scripts/screen_z3.py`).
- One folder per subset (`scripts/import_smtcomp.py`), in the same format as `benchmarks/synth/`.

See HANDOFF.md, section "SMT-COMP benchmarks", for how the set was built, the subsets and their results, the extra `meta.json` fields and the caveats.

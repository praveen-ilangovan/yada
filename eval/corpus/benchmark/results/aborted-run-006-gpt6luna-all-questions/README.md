# Aborted run (2026-11-26): not a benchmark result

The first attempt at run-006 on gpt-6-luna (no reasoning) was started without `--questions`, and the runner, which then
defaulted to all 50 questions, asked 32 of them before it was stopped (about $0.17). It has no `run.json` (the runner
writes it at the end) and lacks X3 and U4, so it is **not** part of run-006 or of any comparison. It is kept as the
evidence for that incident (`../run-006-comparison.md`, "Corrections and incidents"). Since 583fa16 the runner requires
`--questions` or `--all-questions`.

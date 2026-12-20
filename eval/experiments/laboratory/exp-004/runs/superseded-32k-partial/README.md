# Superseded: a partial run with the 32K evaluation profiles (2026-12-20)

This run started under an instruction to use the 32K evaluation profiles (`eval/profiles/*-32k.toml`). The
reviewers then replaced that instruction with the garden configurations, unchanged (262K windows for three of the
local models), and the run was stopped.

**Completed before it was stopped:** `gemma4-31b` at 32K, Q1 and Q2 (`runs.jsonl`). Q3 was interrupted mid-run;
its container was removed when the harness was killed.

Kept for the record. It is **not** part of the evaluation: see `../eval-001/`.

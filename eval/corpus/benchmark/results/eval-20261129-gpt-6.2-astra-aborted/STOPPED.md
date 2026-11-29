# Stopped: started by mistake (2026-11-29, 14:45–14:46 UTC)

The queue (`run.sh local`, then `run.sh frontier`) was launched at f2a3e64. `run.sh local` failed at once: with `set -u`,
bash 3.2 (macOS) refuses the empty `LIMIT` array, so the frontier run started first. It was stopped by hand after
GPT-6.2 Astra had answered W3 and begun R4; the runner was terminated, so this folder has no `run.json` and R4 has no
files. The R4 session (`6gfdme2cjlzcc5d75mant`) is left interrupted in the evaluation's data.

- W3: answered, session `z14pkx7o1b3zwpr2hj3p8`, $0.6015.
- R4: interrupted after its first model calls, $0.0031.

Both costs stay in the frontier spending ledger (`frontier-spending.json`), under this run's ID, so the $50 limit
counts them. The evaluation's own GPT-6.2 Astra run is `eval-20261129-gpt-6.2-astra`.

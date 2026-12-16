#!/bin/bash
# The table-indexing regression's frontier half: `eval-2026-11-29/run.sh frontier`, unchanged apart from the data
# directory (the benchmark copy re-ingested with table FEUs), the run IDs and the spend limit ($15, approved
# 2026-12-16). Prices: run-006-prices.json, as on 2026-11-29. OpenAI also bills uncached input as cache writes at
# 1.25x the input rate, which these prices do not count, so the billed cost is about 1.25x the ledger (REPORT.md).
#
#   eval/corpus/benchmark/evaluations/regression-2026-12-16/run-frontier.sh
#
# Needs YADA_LLM_API_KEY (environment or the repository's .env; never written here) and Ollama.
set -u
REPO=$(cd "$(dirname "$0")/../../../../.." && pwd)
DATA=$HOME/.local/share/yada-benchmark-tables-20261215
LOGS=$DATA/logs
QUESTIONS="W3 R4 M4 X3 U4 N1 H3 X2 C8 U2"
FRONTIER=(gpt-6.2-astra gpt-6.2-sol gpt-5.6-luna gpt-6-luna)
OLLAMA_LOG=/opt/homebrew/var/log/ollama.log
PRICES=eval/corpus/benchmark/results/run-006-prices.json
SPEND_LIMIT=15
PREFIX=regression-20261216-tables

cd "$REPO" || exit 1
[ -d "$DATA" ] || { echo "missing $DATA" >&2; exit 1; }
mkdir -p "$LOGS"
git rev-parse HEAD > "$LOGS/harness-commit-frontier.txt"
if [ -z "${YADA_LLM_API_KEY:-}" ] && ! grep -q '^YADA_LLM_API_KEY=.' .env 2>/dev/null; then
  echo "YADA_LLM_API_KEY is not set (environment or .env)" >&2; exit 1
fi

for profile in "${FRONTIER[@]}"; do
  run=$PREFIX-$profile
  echo "$(date -u +%FT%TZ) start $run" >> "$LOGS/progress.log"
  YADA_LLM_PROFILE=$profile YADA_CURATOR_MODEL=gemma4:31b YADA_CURATOR_CONTEXT_WINDOW=262144 \
    caffeinate -dims uv run python eval/run_benchmark.py --run-id "$run" --questions $QUESTIONS --data-dir "$DATA" \
    --resumes 3 --ollama-log "$OLLAMA_LOG" --prices "$PRICES" \
    --spend-limit "$SPEND_LIMIT" --spend-ledger "$LOGS/frontier-spending.json" > "$LOGS/$run.log" 2>&1
  echo "$(date -u +%FT%TZ) end $run exit $?" >> "$LOGS/progress.log"
done
echo "$(date -u +%FT%TZ) frontier done" >> "$LOGS/progress.log"

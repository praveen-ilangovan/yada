#!/bin/bash
# Workstream A's regression check: `eval-2026-11-29/run.sh local` unchanged (three local models at 262,144; curator
# gemma4:31b at 262,144; 8 steps, up to 3 resumes; the same ten questions) on the re-ingested benchmark copy used by
# the 2026-12-16 table regression, with the Workstream A toolbox. Only the data directory and run IDs differ.
#
#   eval/corpus/benchmark/evaluations/workstream-a-2026-12-16/run-local.sh
set -u
REPO=$(cd "$(dirname "$0")/../../../../.." && pwd)
DATA=$HOME/.local/share/yada-benchmark-tables-20261215
LOGS=$DATA/logs
QUESTIONS="W3 R4 M4 X3 U4 N1 H3 X2 C8 U2"
LOCAL=(qwen3.6-35b-a3b gemma4-31b qwen3.8-27b)
OLLAMA_LOG=/opt/homebrew/var/log/ollama.log
PREFIX=wsa-20261216
PRICES=eval/corpus/benchmark/results/run-006-prices.json

cd "$REPO" || exit 1
[ -d "$DATA" ] || { echo "missing $DATA" >&2; exit 1; }
mkdir -p "$LOGS"
git rev-parse HEAD > "$LOGS/harness-commit-wsa.txt"
git diff --stat > "$LOGS/harness-diff-wsa.txt"
if [ -f "$OLLAMA_LOG" ] && [ "$(stat -f %z "$OLLAMA_LOG")" -gt 1073741824 ]; then
  echo "Ollama's log is over 1 GB: empty it first (eval/model-runtime-options.md)" >&2; exit 1
fi
for profile in "${LOCAL[@]}"; do
  run=$PREFIX-$profile
  echo "$(date -u +%FT%TZ) start $run" >> "$LOGS/progress.log"
  YADA_LLM_PROFILE=$profile YADA_CURATOR_MODEL=gemma4:31b YADA_CURATOR_CONTEXT_WINDOW=262144 \
    caffeinate -dims uv run python eval/run_benchmark.py --run-id "$run" --questions $QUESTIONS --data-dir "$DATA" \
    --resumes 3 --ollama-log "$OLLAMA_LOG" --prices "$PRICES" > "$LOGS/$run.log" 2>&1
  echo "$(date -u +%FT%TZ) end $run exit $?" >> "$LOGS/progress.log"
done
echo "$(date -u +%FT%TZ) wsa local done" >> "$LOGS/progress.log"

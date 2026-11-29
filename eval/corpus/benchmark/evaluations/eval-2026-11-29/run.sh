#!/bin/bash
# The evaluation of 2026-11-29: ten questions, three local models at 256K and four frontier configurations, one
# sample each (70 investigations). Curation by gemma4:31b at 262,144 tokens; 8 steps per run, up to 3 resumes (paused
# or interrupted). Each configuration runs in turn; one that fails does not stop the next.
#
#   eval/corpus/benchmark/evaluations/eval-2026-11-29/run.sh smoke     # one question per frontier configuration
#   eval/corpus/benchmark/evaluations/eval-2026-11-29/run.sh local     # the three local configurations
#   eval/corpus/benchmark/evaluations/eval-2026-11-29/run.sh frontier  # the four frontier configurations
#
# Frontier runs need YADA_LLM_API_KEY, in the environment or the repository's .env (never written here). All runs need Ollama (embeddings,
# the curator, and the local models).
set -u
MODE=${1:?usage: run.sh smoke|local|frontier}
REPO=$(cd "$(dirname "$0")/../../../../.." && pwd)
SOURCE=$HOME/.local/share/yada-benchmark            # the benchmark data: never written
DATA=$HOME/.local/share/yada-benchmark-eval-20261129  # this evaluation's copy
LOGS=$DATA/logs
QUESTIONS="W3 R4 M4 X3 U4 N1 H3 X2 C8 U2"
SMOKE_QUESTION=C8
LOCAL=(qwen3.6-35b-a3b gemma4-31b qwen3.8-27b)
FRONTIER=(gpt-6.2-astra gpt-6.2-sol gpt-5.6-luna gpt-6-luna)
OLLAMA_LOG=/opt/homebrew/var/log/ollama.log
PRICES=eval/corpus/benchmark/results/run-006-prices.json   # OpenAI's prices (USD per 1M tokens), read 2026-11-26
SPEND_LIMIT=50                                            # USD, across all frontier runs (smoke runs not counted)

cd "$REPO" || exit 1
[ -d "$DATA" ] || cp -R "$SOURCE" "$DATA" || exit 1
mkdir -p "$LOGS"
git rev-parse HEAD > "$LOGS/harness-commit-$MODE.txt"
if [ -f "$OLLAMA_LOG" ] && [ "$(stat -f %z "$OLLAMA_LOG")" -gt 1073741824 ]; then
  echo "Ollama's log is over 1 GB: empty it first (eval/model-runtime-options.md)" >&2; exit 1
fi
if [ "$MODE" != local ] && [ -z "${YADA_LLM_API_KEY:-}" ] && ! grep -q '^YADA_LLM_API_KEY=.' .env 2>/dev/null; then
  echo "YADA_LLM_API_KEY is not set (environment or .env): frontier runs need it" >&2; exit 1
fi

LIMIT=()
case $MODE in
  smoke) PROFILES=("${FRONTIER[@]}"); ASK="$SMOKE_QUESTION"; PREFIX=smoke-20261129 ;;
  local) PROFILES=("${LOCAL[@]}"); ASK="$QUESTIONS"; PREFIX=eval-20261129 ;;
  frontier) PROFILES=("${FRONTIER[@]}"); ASK="$QUESTIONS"; PREFIX=eval-20261129
    LIMIT=(--spend-limit "$SPEND_LIMIT" --spend-ledger "$LOGS/frontier-spending.json") ;;
  *) echo "usage: run.sh smoke|local|frontier" >&2; exit 2 ;;
esac

for profile in "${PROFILES[@]}"; do
  run=$PREFIX-$profile
  echo "$(date -u +%FT%TZ) start $run" >> "$LOGS/progress.log"
  YADA_LLM_PROFILE=$profile YADA_CURATOR_MODEL=gemma4:31b YADA_CURATOR_CONTEXT_WINDOW=262144 \
    caffeinate -dims uv run python eval/run_benchmark.py --run-id "$run" --questions $ASK --data-dir "$DATA" \
    --resumes 3 --ollama-log "$OLLAMA_LOG" --prices "$PRICES" ${LIMIT[@]+"${LIMIT[@]}"} > "$LOGS/$run.log" 2>&1
  echo "$(date -u +%FT%TZ) end $run exit $?" >> "$LOGS/progress.log"
done
echo "$(date -u +%FT%TZ) $MODE done" >> "$LOGS/progress.log"

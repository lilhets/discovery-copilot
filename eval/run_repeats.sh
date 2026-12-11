#!/usr/bin/env bash
# Run the current step 1 config N times on a split, to measure the score and its noise.
# Usage: eval/run_repeats.sh <split> <N>   (settings come from the environment: LLM_MODEL, RETRY, SAMPLES...)
# STEP=2 runs step 2 (clarifying questions) instead of step 1.
set -u
split=${1:-dev}; n=${2:-3}
for i in $(seq 1 "$n"); do
  echo "##### repeat $i/$n"
  if [ "${STEP:-1}" = "2" ]; then python eval/run_step2_split.py "$split"; else python eval/run_split.py "$split"; fi
done
echo "##### DONE"

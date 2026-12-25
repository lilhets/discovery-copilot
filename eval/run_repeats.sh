#!/usr/bin/env bash
# Run the current step 1 config N times on a split, to measure the score and its noise.
# Usage: eval/run_repeats.sh <split> <N>   (settings come from the environment: LLM_MODEL, RETRY, SAMPLES...)
# STEP=2 runs step 2 (clarifying questions), STEP=3 step 3 (deployment model), STEP=4 step 4 (architecture), instead of step 1.
set -u
split=${1:-dev}; n=${2:-3}
for i in $(seq 1 "$n"); do
  echo "##### repeat $i/$n"
  case "${STEP:-1}" in
    2) python eval/run_step2_split.py "$split" ;;
    3) python eval/run_step3_split.py "$split" ;;
    4) python eval/run_step4_split.py "$split" ;;
    *) python eval/run_split.py "$split" ;;
  esac
done
echo "##### DONE"

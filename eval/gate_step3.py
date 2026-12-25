"""Decide if step 3 may be measured on a held-out set (test, then stress): the rule is fixed before seeing the scores.

Usage: python eval/gate_step3.py [N] [split]   (default 3 dev)
Reads the last N runs of each transcript. Exit code 0 (pass) when each of the N repeats
reaches the minimum (dev 7/8, tune 14/16), else 1. On tune, an invalid run is not correct. The held-out set stays unseen until then.
"""
import json
import sys

from score_step3 import ROOT, report

MIN = {"dev": 7, "tune": 14}
n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
split = sys.argv[2] if len(sys.argv) > 2 else "dev"
MIN_CORRECT = MIN[split]
names = json.loads((ROOT / "eval" / "splits.json").read_text())[split]
runs = {name: sorted((ROOT / "eval" / "runs").glob(f"*_{name}_step3.json"))[-n:] for name in names}
if any(len(r) < n for r in runs.values()):
    raise SystemExit(f"not enough {split} runs")
scores = []
for i in range(n):
    print(f"== {split} repeat {i + 1}")
    scores.append(sum(row[5] and (row[4] or split == "dev") for row in report([runs[name][i] for name in names])))
passed = min(scores) >= MIN_CORRECT
print(f"{split} scores {scores}, minimum required {MIN_CORRECT}/{len(names)}: {'PASS, running the held-out set' if passed else 'STOP, the held-out set is not run'}")
sys.exit(0 if passed else 1)

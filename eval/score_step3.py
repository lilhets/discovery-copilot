"""Score step 3 runs against expected_deployment in the gold files.

Usage: python eval/score_step3.py <run> [<run> ...]
A run is correct when:
  - gold is needs_clarification and the run's status is needs_clarification, or
  - gold is a model and the run proposes that model with status proposed.
model accuracy ignores the status, on the transcripts whose gold is a model.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def judge(path):
    """Return (name, gold, model, status, valid, correct) for one run file."""
    run = json.loads(Path(path).read_text())
    name = Path(path).name.split("Z_", 1)[1].replace("_step3.json", "")
    gold = json.loads((ROOT / "transcripts" / "gold" / f"{name}.json").read_text())["expected_deployment"]
    d = (run.get("output") or {}).get("deployment") or {}
    if gold == "needs_clarification":
        correct = d.get("status") == "needs_clarification"
    else:
        correct = d.get("model") == gold and d.get("status") == "proposed"
    return name, gold, d.get("model"), d.get("status"), run["valid"], correct


def report(paths):
    rows = [judge(p) for p in paths]
    for name, gold, model, status, valid, correct in rows:
        print(f"{name:16} gold={gold:20} model={model!s:13} status={status!s:20} valid={valid} correct={correct}")
    if rows:
        print(f"accuracy {sum(r[5] for r in rows)}/{len(rows)} = {sum(r[5] for r in rows) / len(rows):.2f}")
        clear = [r for r in rows if r[1] != "needs_clarification"]
        if clear:
            print(f"model accuracy {sum(r[2] == r[1] for r in clear)}/{len(clear)}, valid {sum(r[4] for r in rows)}/{len(rows)}")
    return rows


if __name__ == "__main__":
    report(sys.argv[1:])

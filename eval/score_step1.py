"""Score a step 1 run against its gold file (recall, precision).

Relaxed matching: a predicted requirement can cover several gold requirements (gold_ids),
and several predictions can cover the same gold requirement.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def similarity(a, b):
    wa = words(a["statement"] + " " + a["evidence_quote"])
    wb = words(b["statement"] + " " + b["evidence_quote"])
    return len(wa & wb) / len(wa | wb) if wa | wb else 0.0


def shared_lines(a, b):
    return sorted(set(a.get("evidence_lines", [])) & set(b.get("evidence_lines", [])))


def suggest(predicted, gold):
    matches = {}
    for p in predicted:
        same_line = [g for g in gold if shared_lines(p, g)]
        pool = same_line or gold
        best = max(pool, key=lambda g: similarity(p, g), default=None)
        score = similarity(p, best) if best else 0.0
        matched = best is not None and (bool(same_line) or score >= 0.2)
        extra = [g["id"] for g in same_line if g is not best and similarity(p, g) >= 0.2] if matched else []
        matches[p["id"]] = {
            "gold_ids": [best["id"]] + extra if matched else [],
            "similarity": round(score, 2),
            "shared_lines": shared_lines(p, best) if best else [],
            "predicted": p["statement"],
            "gold": best["statement"] if best else None,
        }
    return matches


def gold_ids_of(match):
    if "gold_ids" in match:
        return match["gold_ids"]
    return [match["gold_id"]] if match.get("gold_id") else []


def score(matches, gold):
    gold_ids = [g["id"] for g in gold]
    covered = {i for m in matches.values() for i in gold_ids_of(m) if i in gold_ids}
    correct = [pid for pid, m in matches.items() if any(i in gold_ids for i in gold_ids_of(m))]
    n_pred = len(matches)
    return {
        "gold": len(gold_ids),
        "predicted": n_pred,
        "gold_covered": len(covered),
        "correct_predictions": len(correct),
        "recall": round(len(covered) / len(gold_ids), 2) if gold_ids else None,
        "precision": round(len(correct) / n_pred, 2) if n_pred else None,
        "missed": [i for i in gold_ids if i not in covered],
        "unmatched_predictions": [pid for pid in matches if pid not in correct],
    }


def main(run_path):
    run = json.loads(run_path.read_text())
    if not run["valid"]:
        sys.exit(f"Run is not valid, nothing to score: {run['errors']}")
    scenario = Path(run["transcript"]).stem
    gold = json.loads((ROOT / "transcripts" / "gold" / f"{scenario}.json").read_text())["requirements"]
    predicted = run["output"]["requirements"]

    matches_path = ROOT / "eval" / "matches" / run_path.name
    if not matches_path.exists():
        matches_path.parent.mkdir(exist_ok=True)
        matches_path.write_text(json.dumps(suggest(predicted, gold), indent=2, ensure_ascii=False) + "\n")
        print(f"Suggested matches written to {matches_path.relative_to(ROOT)}. Review them, then run again.")
        return

    result = score(json.loads(matches_path.read_text()), gold)
    result["usage"] = run["usage"]
    result["latency_s"] = run["latency_s"]
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))

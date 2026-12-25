"""Score a step 2 run against the planted gaps (missing_info) of the gold file.

Two passes, like step 1:
  1. python eval/score_step2.py <run>   writes eval/matches/<run>.json with suggested links
     (gold_ids) for each question, to be checked by a human.
  2. the same command again: prints the scores from the checked match file.

In the match file, each question gets:
  gold_ids  planted gaps (M1, M2...) the question asks about
  label     matched | extra_useful | already_answered | off_topic
            (extra_useful: a real gap the gold file does not list;
             already_answered: the customer answered it clearly in the call)
Metrics:
  coverage            share of planted gaps asked about by at least one question
  blocking_coverage   same, for the blocking gaps only
  blocking_agreement  among matched questions, same blocking flag as the gold gap
  already_answered    share of questions about something already answered (the bad ones)
  quantified          share of questions expecting a value (number, range, choice or yes/no), not free text
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from transcript import number_turns  # noqa: E402

STOP = {"the", "a", "an", "of", "and", "or", "to", "for", "is", "what", "how", "do", "you", "your", "in", "on", "it", "be", "are", "with", "which"}


def words(t):
    return set(re.findall(r"[a-z0-9]+", t.lower())) - STOP


def gold_lines(gap, lines):
    q = (gap.get("evidence_quote") or "").lower().strip(" .")
    return {i for i, (_, text) in lines.items() if q and q in text.lower()}


def suggest(run, gold, lines):
    gaps = gold["missing_info"]
    out = {}
    for q in run["output"]["questions"]:
        qw = words(q["question"] + " " + q["missing_info"])
        best = []
        for g in gaps:
            gw = words(g["missing_info"] + " " + g.get("why_it_matters", ""))
            sim = len(qw & gw) / len(qw | gw) if qw | gw else 0
            shared = sorted(set(q.get("evidence_lines", [])) & gold_lines(g, lines))
            best.append((sim + 0.3 * bool(shared), g["id"], round(sim, 2), shared))
        best.sort(reverse=True)
        score, gid, sim, shared = best[0]
        ids = [gid] if score >= 0.15 else []
        out[q["id"]] = {"gold_ids": ids, "label": "matched" if ids else "unreviewed", "similarity": sim, "shared_lines": shared}
    return out


def score(matches, run, gold):
    gaps = {g["id"]: g for g in gold["missing_info"]}
    qs = {q["id"]: q for q in run["output"]["questions"]}
    covered = {i for m in matches.values() if m["label"] == "matched" for i in m["gold_ids"]}
    blocking = {i for i, g in gaps.items() if g["blocking"]}
    agree = [qs[q]["blocking"] == gaps[i]["blocking"] for q, m in matches.items() if m["label"] == "matched" for i in m["gold_ids"]]
    labels = [m["label"] for m in matches.values()]
    n = len(labels)
    return {
        "gaps": len(gaps), "questions": n,
        "coverage": round(len(covered & set(gaps)) / len(gaps), 3) if gaps else 1.0,
        "blocking_coverage": round(len(covered & blocking) / len(blocking), 3) if blocking else 1.0,
        "blocking_agreement": round(sum(agree) / len(agree), 3) if agree else None,
        "already_answered": round(labels.count("already_answered") / n, 3) if n else 0.0,
        "quantified": round(sum(q.get("answer_format", {}).get("type") != "text" for q in qs.values()) / n, 3) if n else 0.0,
        "extra_useful": labels.count("extra_useful"), "off_topic": labels.count("off_topic"),
        "unreviewed": labels.count("unreviewed"),
        "missed": sorted(set(gaps) - covered),
    }


if __name__ == "__main__":
    run_path = Path(sys.argv[1])
    run = json.loads(run_path.read_text())
    name = run_path.name.split("Z_", 1)[1].replace("_step2.json", "")
    gold = json.loads((ROOT / "transcripts" / "gold" / f"{name}.json").read_text())
    match_path = ROOT / "eval" / "matches" / run_path.name
    if not match_path.exists():
        _, lines = number_turns((ROOT / "transcripts" / "scenarios" / f"{name}.txt").read_text())
        match_path.parent.mkdir(parents=True, exist_ok=True)
        match_path.write_text(json.dumps(suggest(run, gold, lines), indent=2, ensure_ascii=False) + "\n")
        print(f"suggested matches written to {match_path.relative_to(ROOT)}: check them, then run again")
    else:
        print(json.dumps(score(json.loads(match_path.read_text()), run, gold), indent=2))

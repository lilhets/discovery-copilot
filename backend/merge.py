"""Merge requirements from several extractions of the same transcript.

Two requirements are the same fact when they cite overlapping customer lines
and use many of the same words. Matching is one-to-one: a requirement already
kept can absorb at most one requirement from each new extraction, and the most
similar pairs are matched first. So two different facts said in the same line
(e.g. "book appointments" and "download results") are never merged together.
Thresholds were chosen on the dev runs (pairs of predictions linked to the
same gold requirement): lines >= 0.3 and words >= 0.4.
"""
import re

from transcript import PRESALES

LINE_THRESHOLD = 0.3
WORD_THRESHOLD = 0.4


def _words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def _customer_lines(req, lines):
    return {i for i in req["evidence_lines"] if lines[i][0] != PRESALES}


def similarity(a, b, lines):
    """None if not the same fact, otherwise a score (higher = more similar)."""
    lj = _jaccard(_customer_lines(a, lines), _customer_lines(b, lines))
    wj = _jaccard(_words(a["statement"]), _words(b["statement"]))
    if lj >= LINE_THRESHOLD and wj >= WORD_THRESHOLD:
        return lj + wj
    return None


def is_duplicate(a, b, lines):
    return similarity(a, b, lines) is not None


def merge_samples(outputs, lines):
    merged = [dict(r) for r in outputs[0]["requirements"]]
    for output in outputs[1:]:
        new = output["requirements"]
        pairs = []
        for i, req in enumerate(new):
            for j, kept in enumerate(merged):
                score = similarity(req, kept, lines)
                if score is not None:
                    pairs.append((score, i, j))
        matched_new, matched_kept = set(), set()
        for score, i, j in sorted(pairs, reverse=True):
            if i not in matched_new and j not in matched_kept:
                matched_new.add(i)
                matched_kept.add(j)
        merged += [dict(r) for i, r in enumerate(new) if i not in matched_new]
    for n, req in enumerate(merged, 1):
        req["id"] = f"R{n}"
    return {"requirements": merged}

"""Merge requirements from several extractions of the same transcript."""
import re

from transcript import PRESALES


def _words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def _customer_lines(req, lines):
    return {i for i in req["evidence_lines"] if lines[i][0] != PRESALES}


def is_duplicate(a, b, lines):
    """Same fact: they cite overlapping customer lines and say much the same thing."""
    same_lines = _jaccard(_customer_lines(a, lines), _customer_lines(b, lines)) >= 0.5
    return same_lines and _jaccard(_words(a["statement"]), _words(b["statement"])) >= 0.3


def merge_samples(outputs, lines):
    merged = []
    for output in outputs:
        for req in output["requirements"]:
            if not any(is_duplicate(req, kept, lines) for kept in merged):
                merged.append(dict(req))
    for n, req in enumerate(merged, 1):
        req["id"] = f"R{n}"
    return {"requirements": merged}

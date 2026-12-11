"""Deterministic fixes applied to the model's output before validation.

Each fix is logged, so a run file shows what the code changed.
1. Unknown category: map a known synonym (e.g. security -> compliance), otherwise "other".
2. Presales-only evidence: when the presales restates a need and the customer
   answers in the very next turn, that customer turn is added as evidence.
3. Anything still broken in a requirement (a line that does not exist,
   presales-only with no customer answer): that requirement is dropped.
"""
import json
from pathlib import Path

from transcript import PRESALES

SCHEMA = Path(__file__).resolve().parents[1] / "schemas" / "requirements.schema.json"
CATEGORY_SYNONYMS = {
    "security": "compliance", "privacy": "compliance", "regulatory": "compliance", "legal": "compliance",
    "performance": "latency", "capacity": "scale", "scalability": "scale", "storage": "data",
    "reliability": "availability", "resilience": "availability", "cost": "budget", "schedule": "timeline",
    "deadline": "timeline", "functional": "feature", "functionality": "feature", "interoperability": "integration",
}


def _allowed_categories():
    schema = json.loads(SCHEMA.read_text())
    return set(schema["$defs"]["requirement"]["properties"]["category"]["enum"])


def _line_number(line_id):
    return int(line_id[1:])


def repair_requirements(data, lines):
    """Return (data, log). Works in place on a copy; never raises on odd input."""
    log = []
    if not isinstance(data, dict) or not isinstance(data.get("requirements"), list):
        return data, log
    allowed = _allowed_categories()
    kept = []
    for r in data["requirements"]:
        if not isinstance(r, dict):
            continue
        rid = r.get("id", "?")
        cat = r.get("category")
        if isinstance(cat, str) and cat not in allowed:
            new = CATEGORY_SYNONYMS.get(cat.lower(), "other")
            log.append(f"{rid}: category '{cat}' -> '{new}'")
            r["category"] = new
        ev = r.get("evidence_lines")
        if not isinstance(ev, list):
            kept.append(r)
            continue
        missing = [i for i in ev if i not in lines]
        if missing:
            log.append(f"{rid}: dropped, cites lines that do not exist ({', '.join(missing)})")
            continue
        if ev and all(lines[i][0] == PRESALES for i in ev):
            nxt = f"L{max(_line_number(i) for i in ev) + 1}"
            if nxt in lines and lines[nxt][0] != PRESALES:
                r["evidence_lines"] = ev + [nxt]
                log.append(f"{rid}: presales-only evidence, added the customer's answer {nxt}")
            else:
                log.append(f"{rid}: dropped, presales-only evidence with no customer answer")
                continue
        kept.append(r)
    data["requirements"] = kept
    return data, log

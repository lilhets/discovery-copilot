"""Step 3 helpers: deterministic repair, and status derived in code from what the model reports."""
from transcript import PRESALES
from validation import quote_in_transcript

MODELS = {"public_cloud", "hybrid", "on_premises"}
# Reasons that force a part to stay on site, and reasons that do not.
FORCING = {"works_offline", "low_latency", "vendor_only", "no_cloud_support", "data_rule"}  # no_cloud_support: vendor_only, renamed in v6
NOT_FORCING = {"connected_only", "out_of_project", "leaving"}
STRENGTHS = ("must", "wish", "none")
# Location rules (prompt v4): only "unclear" leaves the deployment open.
RULE_TYPES = {"region", "own_sites", "certification", "unclear"}
# What an unclear rule could change (rule version 3).
COULD_CHANGE = ("none", "region", "provider", "on_site")

# What the second call checks for each reason that forces a system to stay.
CLAIM_QUESTIONS = {
    "works_offline": "Does the customer say that this machine, server or site system must keep working when the internet connection is down?",
    "low_latency": "Does the customer give a reaction time of a few milliseconds that this system must meet?",
    "vendor_only": "Does the customer say that the vendor of this software supports it only on premises?",
    "no_cloud_support": "Does the customer say that the vendor of this software supports it only on premises?",
    "data_rule": "Does the customer say that this data must stay on the customer's own premises, so that it is not allowed in a cloud?",
}


def reject_unproven(data, lines, ask):
    """Drop each forcing reason that its cited line does not prove. ask(system, question, before, line) returns True or False.

    Return the feedback for the retry, one message per rejected reason.
    """
    systems = data.get("on_site_systems") if isinstance(data, dict) else None
    feedback = []
    for item in systems if isinstance(systems, list) else []:
        if not isinstance(item, dict) or not _is_forced(item, 3) or item.get("line") not in lines:
            continue
        line, reason = item["line"], item["reason_type"]
        if lines[line][0] == PRESALES:
            continue  # reported by the line check
        before = lines.get(f"L{int(line[1:]) - 1}")
        if not ask(str(item.get("system")), CLAIM_QUESTIONS[reason], before, lines[line]):
            item.update(reason_type="connected_only", rejected_reason=reason)
            feedback.append(f"on_site_systems: {line} does not prove {reason} for {item.get('system')}. Read the other customer lines: if one "
                            "proves it, keep the reason, cite that line and copy its words. Otherwise set reason_type to one of "
                            f"{', '.join(sorted(NOT_FORCING | {'offline_app'}))}, with empty words and the strength none")
    return feedback


def repair_deployment(data):
    """Fix what code can fix, and log it. Never raises on odd input."""
    log = []
    d = data.get("deployment") if isinstance(data, dict) else None
    if not isinstance(d, dict):
        return data, log
    parts = d.get("on_premises_parts")
    if parts is None or isinstance(parts, str):
        d["on_premises_parts"] = [parts] if parts and parts.strip() else []
        log.append("on_premises_parts: turned into a list")
    return data, log


def apply_question_review(data, question_ids):
    """Pop question_review and set status and blocking_question_ids from it.

    A question blocks the deployment only if another answer would change the model.
    Return (review, errors).
    """
    if not isinstance(data, dict) or not isinstance(data.get("deployment"), dict):
        return None, []  # reported by the schema check
    d = data["deployment"]
    review = data.pop("question_review", None)
    if not isinstance(review, list):
        return None, ["question_review is missing"]
    errors, seen, blocking = [], set(), []
    for n, entry in enumerate(review, 1):
        qid = entry.get("question_id") if isinstance(entry, dict) else None
        if not isinstance(qid, str) or qid not in question_ids:
            errors.append(f"question_review entry {n}: unknown question {qid}")
            continue
        if qid in seen:
            errors.append(f"question_review: {qid} appears twice")
        seen.add(qid)
        then = entry.get("model_then")
        if not isinstance(then, str) or then not in MODELS:
            errors.append(f"question_review {qid}: model_then must be one of {', '.join(sorted(MODELS))}")
        elif then != d.get("model"):
            blocking.append(qid)
    missing = sorted(question_ids - seen, key=lambda q: int(q[1:]))
    if missing:
        errors.append(f"question_review: missing {', '.join(missing)}")
    d["blocking_question_ids"] = list(dict.fromkeys(blocking))
    d["status"] = "needs_clarification" if blocking else "proposed"
    return review, errors


def _line_errors(where, ids, lines):
    if not isinstance(ids, list) or not ids:
        return [f"{where}: no line cited"]
    errors = []
    for i in ids:
        if not isinstance(i, str) or i not in lines:
            errors.append(f"{where}: {i} does not exist in the transcript")
        elif lines[i][0] == PRESALES:
            errors.append(f"{where}: {i} is a presales line, cite the customer")
    return errors


def _conflicts_from_rules(rules, contradictions, lines, rule_version=2, forced=False):
    """Prompt v4: turn typed location rules and contradictions into location conflicts.

    Rule version 3: an unclear rule blocks only if it could change the provider, or force
    something on site when nothing is there yet. A Region alone does not block.
    """
    if not isinstance(rules, list) or not isinstance(contradictions, list):
        return None, []
    conflicts, errors = [], []
    for n, item in enumerate(rules, 1):
        item = item if isinstance(item, dict) else {}
        where = f"location_rules {n}"
        errors += _line_errors(where, [item.get("line")], lines)
        kind = item.get("rule_type")
        if not isinstance(kind, str) or kind not in RULE_TYPES:
            errors.append(f"{where}: unknown rule_type {kind}")
        elif kind == "unclear" and rule_version >= 3 and item.get("could_change") not in COULD_CHANGE:
            errors.append(f"{where}: could_change must be one of {', '.join(sorted(COULD_CHANGE))}")
        elif kind == "unclear" and rule_version >= 3 and (item["could_change"] in ("none", "region") or (item["could_change"] == "on_site" and forced)):
            continue
        elif kind == "unclear":
            conflicts.append({"kind": "unclear_rule", "lines": [item.get("line")], "explanation": item.get("rule"),
                              "question_ids": item.get("question_ids")})
    conflicts += [{**(c if isinstance(c, dict) else {}), "kind": "contradiction"} for c in contradictions]
    return conflicts, errors


def _is_forced(item, rule_version):
    """Rule version 3: a wish does not force a system to stay."""
    reason = item.get("reason_type") if isinstance(item, dict) else None
    return isinstance(reason, str) and reason in FORCING and (rule_version < 3 or item.get("strength") == "must")


def apply_evidence(data, lines, question_ids, check_words=True, rule_version=2):
    """Prompts v3 to v6: check the cited lines, then derive the model and the status from the facts.

    hybrid: at least one on-site system with a forcing reason.
    needs_clarification: any location conflict (see _conflicts_from_rules for version 3). It can leave the provider or the Region open
    even when an on-site system already makes the project hybrid.
    Return (evidence, errors).
    """
    if not isinstance(data, dict) or not isinstance(data.get("deployment"), dict):
        return None, []  # reported by the schema check
    d = data["deployment"]
    evidence = {k: data.pop(k) for k in ("on_site_systems", "location_rules", "contradictions", "location_conflicts") if k in data}
    systems, errors, forced = evidence.get("on_site_systems"), [], []
    if "location_rules" in evidence:
        any_forced = isinstance(systems, list) and any(_is_forced(s, rule_version) for s in systems)
        conflicts, errors = _conflicts_from_rules(evidence["location_rules"], evidence.get("contradictions"), lines, rule_version, any_forced)
    else:
        conflicts = evidence.get("location_conflicts")
    if not isinstance(systems, list) or not isinstance(conflicts, list):
        return evidence, ["on_site_systems and the location lists must all be present, and be lists"]

    not_forcing = NOT_FORCING | {"offline_app"} if rule_version >= 3 else NOT_FORCING
    for n, item in enumerate(systems, 1):
        item = item if isinstance(item, dict) else {}
        where = f"on_site_systems {n}"
        errors += _line_errors(where, [item.get("line")], lines)
        reason = item.get("reason_type")
        if not isinstance(reason, str) or reason not in FORCING | not_forcing:
            errors.append(f"{where}: unknown reason_type {reason}, use one of {', '.join(sorted(FORCING - {'vendor_only'} | not_forcing))}" if rule_version >= 3
                          else f"{where}: unknown reason_type {reason}")
        elif rule_version >= 3 and item.get("strength") not in STRENGTHS:
            errors.append(f"{where}: strength must be must, wish or none")
        elif reason in FORCING:
            if _is_forced(item, rule_version):
                forced.append(item)
            line = item.get("line")
            if check_words and isinstance(line, str) and line in lines:
                words = item.get("words")
                if not isinstance(words, str) or not quote_in_transcript(words, lines[line][1]):
                    errors.append(f"{where}: words must be copied from {line} and say that it must stay. If no customer line "
                                  f"says so, use {', '.join(sorted(not_forcing))}")

    kept = []
    for n, item in enumerate(conflicts, 1):
        item = item if isinstance(item, dict) else {}
        where = f"location_conflicts {n}"
        found = _line_errors(where, item.get("lines"), lines)
        if item.get("kind") not in ("contradiction", "unclear_rule"):
            found.append(f"{where}: kind must be contradiction or unclear_rule")
        elif item["kind"] == "contradiction" and not found and len(set(item["lines"])) < 2:
            found.append(f"{where}: a contradiction needs two different customer lines")
        if not (isinstance(item.get("explanation"), str) and item["explanation"].strip()):
            found.append(f"{where}: explanation is missing")
        errors += found
        if not found:
            ids = item.get("question_ids")
            ids = [q for q in ids if isinstance(q, str) and q in question_ids] if isinstance(ids, list) else []
            kept.append({"kind": item["kind"], "lines": item["lines"], "explanation": item["explanation"], "question_ids": ids})

    expected = "hybrid" if forced else "public_cloud"
    if d.get("model") in ("hybrid", "public_cloud") and d["model"] != expected and (rule_version >= 3 or not errors):
        why = "no on-site system has a reason that forces it to stay" if forced == [] else "an on-site system has a reason that forces it to stay"
        fix = "or fix on_site_systems" if rule_version < 3 else "with a matching summary. Change on_site_systems only if a customer line proves it wrong"
        errors.append(f"model is {d['model']} but {why}: the model should be {expected}, {fix}")

    d["location_conflicts"] = kept
    d["status"] = "needs_clarification" if kept else "proposed"
    d["blocking_question_ids"] = list(dict.fromkeys(q for c in kept for q in c["question_ids"])) if d["status"] == "needs_clarification" else []
    return evidence, errors

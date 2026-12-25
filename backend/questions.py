"""Step 2 helpers: topic hints, deterministic repair, merging several samples."""
import re

# Topics an architect always checks. They match step 1 categories.
CHECKLIST = {
    "users": "number of users",
    "scale": "load, peaks and growth",
    "availability": "availability, acceptable data loss and recovery time",
    "latency": "response time",
    "data": "data volume, data kinds and growth",
    "compliance": "security, compliance and data location",
    "integration": "integrations with existing systems",
    "budget": "budget",
    "timeline": "deadline",
}


ANSWER_TYPES = {"number", "range", "choice", "yes_no", "text"}


def empty_topics(requirements):
    """Checklist topics with no requirement at all."""
    seen = {r["category"] for r in requirements}
    return [f"{cat} ({label})" for cat, label in CHECKLIST.items() if cat not in seen]


def repair_questions(data, lines, requirement_ids):
    """Fix what code can fix, and log it. Never raises on odd input."""
    log = []
    if not isinstance(data, dict) or not isinstance(data.get("questions"), list):
        return data, log
    kept = []
    for q in data["questions"]:
        if not isinstance(q, dict):
            continue
        qid = q.get("id", "?")
        q.setdefault("status", "open")
        q.pop("answered_in", None) if q.get("status") == "open" else None
        fmt = q.get("answer_format")
        if isinstance(fmt, str) or fmt is None:
            q["answer_format"] = {"type": "text"}
            log.append(f"{qid}: answer_format was {'missing' if fmt is None else 'a sentence'}, set to text")
        elif isinstance(fmt, dict):
            fixed = {k: v for k, v in fmt.items() if k in ("type", "unit", "options")}
            if not (isinstance(fixed.get("unit"), str) and fixed["unit"].strip()):
                fixed.pop("unit", None)
            if isinstance(fixed.get("options"), list):
                fixed["options"] = [o for o in fixed["options"] if isinstance(o, str) and o.strip()]
            if fixed.get("type") not in ANSWER_TYPES:
                fixed["type"] = "choice" if isinstance(fixed.get("options"), list) and len(fixed["options"]) >= 2 else "text"
            if fixed.get("type") != "choice" or len(fixed.get("options", [])) < 2:
                fixed.pop("options", None)
                if fixed.get("type") == "choice":
                    fixed["type"] = "text"
            if fixed != fmt:
                log.append(f"{qid}: answer_format cleaned")
            q["answer_format"] = fixed
        if isinstance(q.get("requirement_ids"), list):
            bad = [r for r in q["requirement_ids"] if r not in requirement_ids]
            if bad:
                q["requirement_ids"] = [r for r in q["requirement_ids"] if r in requirement_ids]
                log.append(f"{qid}: removed unknown requirement ids {', '.join(map(str, bad))}")
        if isinstance(q.get("evidence_lines"), list):
            bad = [i for i in q["evidence_lines"] if i not in lines]
            if bad:
                q["evidence_lines"] = [i for i in q["evidence_lines"] if i in lines]
                log.append(f"{qid}: removed lines that do not exist {', '.join(map(str, bad))}")
        kept.append(q)
    data["questions"] = kept
    return data, log


def _words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower())) - {"the", "a", "an", "of", "and", "or", "to", "for", "is", "what", "how", "do", "you", "your", "in", "on"}


def _jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def similarity(a, b):
    return _jaccard(_words(a["missing_info"] + " " + a["question"]), _words(b["missing_info"] + " " + b["question"]))


def merge_question_samples(outputs, threshold=0.35):
    """Union of the samples, one-to-one matching, first sample's order kept."""
    merged = [dict(q) for q in outputs[0]["questions"]]
    for output in outputs[1:]:
        pairs = sorted(((similarity(q, k), i, j) for i, q in enumerate(output["questions"]) for j, k in enumerate(merged)), reverse=True)
        used_new, used_kept = set(), set()
        for score, i, j in pairs:
            if score < threshold:
                break
            if i not in used_new and j not in used_kept:
                used_new.add(i)
                used_kept.add(j)
        merged += [dict(q) for i, q in enumerate(output["questions"]) if i not in used_new]
    order = {"high": 0, "medium": 1, "low": 2}
    merged.sort(key=lambda q: (not q.get("blocking", False), order.get(q.get("priority"), 3)))
    for n, q in enumerate(merged, 1):
        q["id"] = f"Q{n}"
    return {"questions": merged}

"""Step output checks: JSON schema, unique IDs, cited lines."""
import json
import re
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from transcript import PRESALES

SCHEMAS_DIR = Path(__file__).resolve().parents[1] / "schemas"
_EDGE_CHARS = " .,;:!?\"'«»()[]-…"


def _registry():
    registry = Registry()
    for path in SCHEMAS_DIR.glob("*.schema.json"):
        schema = json.loads(path.read_text())
        registry = registry.with_resource(schema["$id"], Resource.from_contents(schema))
    return registry


def _normalize(text):
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", text).lower()


def quote_in_transcript(quote, transcript):
    """Verbatim match, ignoring case, whitespace and punctuation at the quote's edges."""
    q = _normalize(quote).strip(_EDGE_CHARS)
    return bool(q) and q in _normalize(transcript)


def validate_requirements(data, lines):
    schema = json.loads((SCHEMAS_DIR / "requirements.schema.json").read_text())
    validator = Draft202012Validator(schema, registry=_registry())
    errors = [f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in validator.iter_errors(data)]
    if errors:
        return errors

    ids = [r["id"] for r in data["requirements"]]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        errors.append(f"duplicate ids: {', '.join(duplicates)}")
    for r in data["requirements"]:
        missing = [i for i in r["evidence_lines"] if i not in lines]
        for line_id in missing:
            errors.append(f"{r['id']}: {line_id} does not exist in the transcript")
        if not missing and all(lines[i][0] == PRESALES for i in r["evidence_lines"]):
            cited = ", ".join(r["evidence_lines"])
            errors.append(f"{r['id']}: cites only presales lines ({cited}), no customer line")
    return errors


def validate_questions(data, lines, requirement_ids):
    """Step 2 checks: JSON schema, unique IDs, known requirement IDs, existing lines."""
    schema = json.loads((SCHEMAS_DIR / "questions.schema.json").read_text())
    validator = Draft202012Validator(schema, registry=_registry())
    errors = [f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in validator.iter_errors(data)]
    if errors:
        return errors
    ids = [q["id"] for q in data["questions"]]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        errors.append(f"duplicate ids: {', '.join(duplicates)}")
    for q in data["questions"]:
        for rid in q["requirement_ids"]:
            if rid not in requirement_ids:
                errors.append(f"{q['id']}: requirement {rid} does not exist")
        for line_id in q.get("evidence_lines", []):
            if line_id not in lines:
                errors.append(f"{q['id']}: {line_id} does not exist in the transcript")
    return errors


def validate_deployment(data, requirement_ids, question_ids):
    """Step 3 checks: JSON schema, known requirement and question IDs."""
    schema = json.loads((SCHEMAS_DIR / "deployment.schema.json").read_text())
    validator = Draft202012Validator(schema, registry=_registry())
    errors = [f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in validator.iter_errors(data)]
    if errors:
        return errors
    d = data["deployment"]
    for n, driver in enumerate(d["drivers"], 1):
        for rid in driver["requirement_ids"]:
            if rid not in requirement_ids:
                errors.append(f"driver {n}: requirement {rid} does not exist")
    cited_q = list(d["blocking_question_ids"]) + [q for a in d["assumptions"] for q in a["question_ids"]]
    for qid in cited_q:
        if qid not in question_ids:
            errors.append(f"question {qid} does not exist")
    if d["status"] == "needs_clarification" and not d["blocking_question_ids"] and not d.get("location_conflicts"):
        errors.append("status is needs_clarification but no blocking question or location conflict is listed")
    return errors


def validate_architecture(data):
    """Step 4 schema check. The other rules are in architecture.check_design."""
    schema = json.loads((SCHEMAS_DIR / "architecture.schema.json").read_text())
    validator = Draft202012Validator(schema, registry=_registry())
    return [f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in validator.iter_errors(data)]

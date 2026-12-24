"""Step 4 helpers: checks on the plan and the design, citations and diagram built in code."""
import re

LOCATIONS = {"aws": "AWS", "on_premises": "Customer site", "external": "Existing systems and partners"}


def repair_services(data):
    """The model sometimes writes "null" or "" instead of null."""
    for c in (data.get("components") or []) if isinstance(data, dict) else []:
        if isinstance(c, dict) and isinstance(c.get("service"), str) and c["service"].strip().lower() in ("null", "none", ""):
            c["service"] = None



def repair_not_covered(data):
    """A requirement answered by a component does not belong in not_covered."""
    if not isinstance(data, dict) or not isinstance(data.get("not_covered"), list):
        return
    covered = {r for c in data.get("components") or [] if isinstance(c, dict) for r in c.get("requirement_ids") or [] if isinstance(r, str)}
    data["not_covered"] = [n for n in data["not_covered"] if not (isinstance(n, dict) and str(n.get("requirement_id")) in covered)]


def check_plan(data, requirement_ids, services):
    components = data.get("components") if isinstance(data, dict) else None
    if not isinstance(components, list) or not components:
        return ["components must be a non-empty list"]
    errors = []
    for n, c in enumerate(components, 1):
        if not isinstance(c, dict):
            errors.append(f"component {n}: must be an object")
            continue
        service, location = c.get("service"), c.get("location")
        if location not in ("aws", "on_premises", "external"):
            errors.append(f"component {n}: location must be aws, on_premises or external")
        if service is not None and service not in services:
            errors.append(f"component {n}: {service} is not in the catalogue")
        if location == "aws" and service is None:
            errors.append(f"component {n}: an aws component needs a service from the catalogue")
        if service is not None and not (isinstance(c.get("query"), str) and c["query"].strip()):
            errors.append(f"component {n}: query is missing")
        ids = c.get("requirement_ids")
        unknown = [str(i) for i in ids if i not in requirement_ids] if isinstance(ids, list) else ["(none)"]
        if unknown:
            errors.append(f"component {n}: unknown requirement {', '.join(unknown)}")
    return errors


def add_sources(data, passages):
    """Turn the cited IDs into full citations. The model never writes a quote or a URL."""
    for c in data.get("architecture", {}).get("components") or []:
        if isinstance(c, dict) and isinstance(c.get("citations"), list):
            ids = [i["passage_id"] if isinstance(i, dict) and "passage_id" in i else i for i in c["citations"]]
            found = [passages.get(str(i), {}) for i in ids]
            c["citations"] = [{"passage_id": str(i), "quote": p.get("text", "unknown"), "url": p.get("url", "unknown")} for i, p in zip(ids, found)]


def check_design(arch, requirement_ids, question_ids, passages, deployment):
    """Rules the JSON schema cannot express. Call it once the schema check has passed."""
    errors, covered, ids = [], set(), [c["id"] for c in arch["components"]]
    if len(set(ids)) < len(ids):
        errors.append("two components have the same id")
    for c in arch["components"]:
        cid = c["id"]
        covered |= set(c["requirement_ids"])
        errors += [f"{cid}: requirement {r} does not exist" for r in c["requirement_ids"] if r not in requirement_ids]
        if c["service"] is None:
            if c["location"] == "aws":
                errors.append(f"{cid}: an aws component needs a service")
            if c["citations"]:
                errors.append(f"{cid}: no service, so citations must be []")
            continue
        if not c["citations"]:
            errors.append(f"{cid}: {c['service']} has no citation")
        if not c["requirement_ids"]:
            errors.append(f"{cid}: {c['service']} answers no requirement, remove it or link it")
        for cite in c["citations"]:
            passage = passages.get(cite["passage_id"])
            if passage is None:
                errors.append(f"{cid}: passage {cite['passage_id']} was not provided")
            elif passage["service"] != c["service"]:
                errors.append(f"{cid}: passage {cite['passage_id']} is about {passage['service']}, not {c['service']}")

    places, model = {c["location"] for c in arch["components"]}, deployment["model"]
    if model == "public_cloud" and "on_premises" in places:
        errors.append("the model is public_cloud: no component can be on_premises (an existing system is external)")
    if model == "hybrid" and not {"on_premises", "aws"} <= places:
        errors.append("the model is hybrid: at least one component on_premises and one aws")
    if model == "on_premises" and "aws" in places:
        errors.append("the model is on_premises: no component can be aws")

    linked = set()
    for link in arch["connections"]:
        linked |= {link["from"], link["to"]}
        errors += [f"connection to unknown component {i}" for i in (link["from"], link["to"]) if i not in ids]
    if len(ids) > 1:
        errors += [f"{i} appears in no connection" for i in ids if i not in linked]

    skipped = {n["requirement_id"] for n in arch["not_covered"]}
    errors += [f"not_covered: {r} does not exist" for r in sorted(skipped - requirement_ids)]
    missing = sorted(requirement_ids - covered - skipped, key=lambda r: int(r[1:]))
    if missing:
        errors.append(f"requirements in no component and not in not_covered: {', '.join(missing)}")
    both = sorted(covered & skipped, key=lambda r: int(r[1:]))
    if both:
        errors.append(f"requirements both in a component and in not_covered: {', '.join(both)}")
    errors += [f"options: question {q} does not exist" for o in arch["options"] for q in o["question_ids"] if q not in question_ids]
    if deployment["status"] == "needs_clarification" and not arch["options"]:
        errors.append("the deployment needs clarification: give at least one option")
    return errors



def citation_items(arch):
    """Numbered (component, citation) pairs for the verification call."""
    pairs = [(c, cite) for c in arch["components"] for cite in c["citations"]]
    return pairs, [{"n": n, "service": c["service"], "purpose": c["purpose"], "sentence": cite["quote"]} for n, (c, cite) in enumerate(pairs, 1)]


def check_verdicts(data, count):
    checks = data.get("checks") if isinstance(data, dict) else None
    if not isinstance(checks, list) or not all(isinstance(c, dict) for c in checks):
        return ["checks must be a list of objects"]
    if sorted(c["n"] for c in checks if isinstance(c.get("n"), int)) != list(range(1, count + 1)):
        return [f"give each item from 1 to {count} exactly once"]
    return [f"item {c['n']}: answer must be yes or no" for c in checks if c.get("answer") not in ("yes", "no")]


def apply_verdicts(arch, pairs, checks):
    """Drop the citations that prove nothing. A service left without proof is kept, but with a low confidence.

    Return the number of citations kept.
    """
    verdict = {c["n"]: c["answer"] == "yes" for c in checks}
    rejected = [id(cite) for n, (_, cite) in enumerate(pairs, 1) if not verdict[n]]
    for c in arch["components"]:
        if c["citations"]:
            c["citations"] = [cite for cite in c["citations"] if id(cite) not in rejected]
            if not c["citations"]:
                c["confidence"] = {"level": "low", "reason": "No sentence found in the AWS documentation proves this use: to check by the architect."}
    return len(pairs) - len(rejected)


def _label(text):
    return re.sub(r'[\[\]{}|<>"`\n]', " ", str(text)).strip()


def mermaid(arch):
    """Diagram from the data, so it always matches the components."""
    out = ["flowchart LR"]
    for place, title in LOCATIONS.items():
        members = [c for c in arch["components"] if c["location"] == place]
        if members:
            out.append(f'  subgraph {place}["{title}"]')
            for c in members:
                service = f"<br/>{_label(c['service'])}" if c["service"] else ""
                out.append(f'    {c["id"]}["{_label(c["name"])}{service}"]')
            out.append("  end")
    out += [f'  {x["from"]} -->|"{_label(x["label"])}"| {x["to"]}' for x in arch["connections"]]
    return "\n".join(out)

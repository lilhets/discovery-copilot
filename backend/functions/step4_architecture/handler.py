"""Step 4: cited architecture, from the requirements, the open questions and the deployment model.

Usage: python backend/functions/step4_architecture/handler.py <step 3 run file>

Four stages: the model plans components, the code searches the AWS documentation for each one,
the model writes the design and cites sentence IDs, then one call checks that each sentence proves the choice.
The quotes, links and diagram are added in code.

Switches (environment variables):
  PLAN_VERSION    prompt file of the plan (default step4_plan.v3)
  PROMPT_VERSION  prompt file of the design (default step4_architecture.v3)
  VERIFY_VERSION  prompt file of the citation check (default step4_verify.v2, 0 = off)
  PASSAGES        sentences of the documentation given per component (default 8)
  RETRY           1 = one retry per stage with the validation errors (default 1)
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from architecture import (  # noqa: E402
    add_sources, apply_verdicts, check_design, check_plan, check_verdicts, citation_items, mermaid, repair_not_covered,
    repair_services)
from llm import call_llm, extract_json  # noqa: E402
from retrieval import catalogue, search  # noqa: E402
from validation import validate_architecture  # noqa: E402


def config_from_env():
    return {
        "plan_version": os.environ.get("PLAN_VERSION", "step4_plan.v3"),
        "prompt_version": os.environ.get("PROMPT_VERSION", "step4_architecture.v3"),
        "verify_version": os.environ.get("VERIFY_VERSION", "step4_verify.v2"),
        "passages": int(os.environ.get("PASSAGES", "8")),
        "retry": os.environ.get("RETRY", "1") == "1",
    }


def _block(name, value):
    return f"<{name}>\n{json.dumps(value, indent=1, ensure_ascii=False)}\n</{name}>"


def generate(prompt, user, check, retry, totals):
    """One call, plus one retry with the errors. check(data) returns the list of errors."""
    system = (ROOT / "prompts" / f"{prompt}.md").read_text()
    messages = [{"role": "user", "content": [{"text": user}]}]
    first_errors = []
    for attempt in (1, 2):
        result = call_llm(system, messages=messages)
        totals["input_tokens"] += result.input_tokens
        totals["output_tokens"] += result.output_tokens
        totals["latency_s"] += result.latency_s
        totals["calls"] += 1
        totals["model"] = result.model
        try:
            data = extract_json(result.text)
            repair_services(data)
            repair_not_covered(data)
            errors = check(data)
        except (json.JSONDecodeError, IndexError) as e:
            data, errors = None, [f"invalid JSON: {e}"]
        if not errors or not retry or attempt == 2:
            return data, errors, first_errors
        first_errors = errors
        messages += [{"role": "assistant", "content": [{"text": result.text}]},
                     {"role": "user", "content": [{"text": "Your answer has these errors:\n- " + "\n- ".join(errors)
                                                   + "\nFix them and return the full corrected JSON object, and nothing else."}]}]


def run_step4(requirements, questions, deployment, cfg=None):
    cfg = cfg or config_from_env()
    services = catalogue()
    req_ids, q_ids = {r["id"] for r in requirements}, {q["id"] for q in questions}
    reqs = [{k: r[k] for k in ("id", "category", "statement")} for r in requirements]
    qs = [{k: q[k] for k in ("id", "question", "assumption")} for q in questions]
    choice = {k: deployment[k] for k in ("model", "status", "summary", "on_premises_parts", "regions")}
    totals = {"input_tokens": 0, "output_tokens": 0, "latency_s": 0.0, "calls": 0, "model": None}

    user = "\n\n".join([_block("requirements", reqs), _block("deployment", choice), f"<catalogue>\n{chr(10).join(services)}\n</catalogue>"])
    plan, errors, plan_retry = generate(cfg["plan_version"], user, lambda d: check_plan(d, req_ids, services), cfg["retry"], totals)

    passages, output, retry_errors, citations = {}, None, [], {}
    if errors:
        errors = [f"plan: {e}" for e in errors]
    else:
        for c in plan["components"]:
            if c["service"]:
                passages |= {d["id"]: d for d in search(c["query"], c["service"], cfg["passages"])}
        shown = [{k: d[k] for k in ("id", "service", "heading", "text")} for d in passages.values()]
        user = "\n\n".join([_block("requirements", reqs), _block("questions", qs), _block("deployment", choice),
                            _block("plan", plan["components"]), _block("passages", shown)])

        def check(data):
            # The model returns the design alone: the code adds the quotes, the links and the diagram.
            if not isinstance(data, dict) or not isinstance(data.get("components"), list):
                return ["components must be a list"]
            wrapped = {"architecture": {**data, "diagram": "x"}}
            add_sources(wrapped, passages)
            return validate_architecture(wrapped) or check_design(data, req_ids, q_ids, passages, deployment)

        design, errors, retry_errors = generate(cfg["prompt_version"], user, check, cfg["retry"], totals)
        if isinstance(design, dict):
            output = {"architecture": design}
            if not errors:
                design["diagram"] = mermaid(design)
                pairs, items = citation_items(design)
                if pairs and cfg["verify_version"] != "0":
                    verdicts, bad, _ = generate(cfg["verify_version"], _block("items", items), lambda d: check_verdicts(d, len(items)), cfg["retry"], totals)
                    if bad:
                        errors = [f"citation check: {e}" for e in bad]
                    else:
                        citations = {"cited": len(pairs), "proven": apply_verdicts(design, pairs, verdicts["checks"]),
                                     "rejected": [i for i, v in zip(items, sorted(verdicts["checks"], key=lambda c: c["n"])) if v["answer"] == "no"]}
    return {
        "step": "step4_architecture", "prompt_version": cfg["prompt_version"], "config": cfg, "provider": "bedrock",
        "model": totals["model"], "usage": {k: totals[k] for k in ("input_tokens", "output_tokens")},
        "latency_s": round(totals["latency_s"], 2), "calls": totals["calls"], "valid": not errors, "errors": errors,
        "plan_retry_errors": plan_retry, "retry_errors": retry_errors, "plan": plan, "passage_ids": list(passages), "citations": citations, "output": output,
    }


if __name__ == "__main__":
    step3_path = Path(sys.argv[1])
    step3 = json.loads(step3_path.read_text())
    step2 = json.loads((ROOT / step3["step2_run"]).read_text())
    step1 = json.loads((ROOT / step2["step1_run"]).read_text())
    run = run_step4(step1["output"]["requirements"], step2["output"]["questions"], step3["output"]["deployment"])
    run["transcript"] = step3["transcript"]
    run["step3_run"] = str(step3_path.resolve().relative_to(ROOT))

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "eval" / "runs" / f"{stamp}_{Path(step3['transcript']).stem}_step4.json"
    out.write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n")
    arch = (run["output"] or {}).get("architecture") or {}
    print(f"valid={run['valid']} components={len(arch.get('components') or [])} calls={run['calls']} "
          f"tokens in/out={run['usage']['input_tokens']}/{run['usage']['output_tokens']} latency={run['latency_s']}s -> {out.relative_to(ROOT)}")
    for e in run["errors"]:
        print("  -", e)

"""Step 2: clarifying questions, from the transcript and the step 1 requirements.

Usage: python backend/functions/step2_questions/handler.py <step 1 run file>

Switches (environment variables):
  PROMPT_VERSION  prompt file in prompts/ (default step2_questions.v5; v3 adds a checklist review)
  HINTS           1 = give the model the checklist topics with no requirement (default 0: no gain measured)
  RETRY           1 = one retry with the validation errors (default 1)
  SAMPLES         number of generations merged (default 1)
  TEMPERATURE     default 0, or 0.5 when SAMPLES > 1
  REPAIR          1 = deterministic fixes before validation (default 1)
  REFINE          1 = a second call reviews the list and adds missed gaps (self-refine, default 1)
  REFINE_VERSION  prompt file of the review call (default step2_refine.v2)
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from llm import call_llm, extract_json  # noqa: E402
from questions import empty_topics, merge_question_samples, repair_questions  # noqa: E402
from transcript import number_turns  # noqa: E402
from validation import validate_questions  # noqa: E402


def config_from_env():
    samples = int(os.environ.get("SAMPLES", "1"))
    return {
        "prompt_version": os.environ.get("PROMPT_VERSION", "step2_questions.v5"),
        "hints": os.environ.get("HINTS", "0") == "1",
        "retry": os.environ.get("RETRY", "1") == "1",
        "samples": samples,
        "temperature": float(os.environ.get("TEMPERATURE", "0.5" if samples > 1 else "0")),
        "repair": os.environ.get("REPAIR", "1") == "1",
        "refine": os.environ.get("REFINE", "1") == "1",
        "refine_version": os.environ.get("REFINE_VERSION", "step2_refine.v2"),
    }


def build_user_message(numbered, requirements, cfg):
    reqs = [{k: r[k] for k in ("id", "category", "statement", "evidence_lines")} for r in requirements]
    parts = [f"<transcript>\n{numbered}\n</transcript>",
             f"<requirements>\n{json.dumps(reqs, indent=1, ensure_ascii=False)}\n</requirements>"]
    if cfg["hints"]:
        topics = empty_topics(requirements)
        parts.append("<topics_with_no_requirement>\n" + ("\n".join(f"- {t}" for t in topics) or "(none)") + "\n</topics_with_no_requirement>")
    return "\n\n".join(parts)


def generate_once(system, user, lines, req_ids, cfg, totals):
    messages = [{"role": "user", "content": [{"text": user}]}]
    for attempt in (1, 2):
        result = call_llm(system, messages=messages, temperature=cfg["temperature"])
        for k in ("input_tokens", "output_tokens"):
            totals[k] += getattr(result, k)
        totals["latency_s"] += result.latency_s
        totals["calls"] += 1
        totals["model"] = result.model
        try:
            output = extract_json(result.text)
            if isinstance(output, dict) and "review" in output:
                # Prompt v3+: the checklist review is kept in the run file, not in the questions.
                totals["reviews"].append(output.pop("review"))
            if cfg["repair"]:
                output, log = repair_questions(output, lines, req_ids)
                totals["repairs"] += log
            errors = validate_questions(output, lines, req_ids)
        except json.JSONDecodeError as e:
            output, errors = None, [f"invalid JSON: {e}"]
        if not errors or not cfg["retry"] or attempt == 2:
            return output, errors, result.text, attempt
        feedback = "Your answer has these errors:\n- " + "\n- ".join(errors)
        feedback += "\nFix them and return the full corrected JSON object, and nothing else."
        messages += [{"role": "assistant", "content": [{"text": result.text}]},
                     {"role": "user", "content": [{"text": feedback}]}]


def run_step2(transcript, requirements, cfg=None):
    cfg = cfg or config_from_env()
    system = (ROOT / "prompts" / f"{cfg['prompt_version']}.md").read_text()
    numbered, lines = number_turns(transcript)
    req_ids = {r["id"] for r in requirements}
    user = build_user_message(numbered, requirements, cfg)

    totals = {"input_tokens": 0, "output_tokens": 0, "latency_s": 0.0, "calls": 0, "model": None, "repairs": [], "reviews": []}
    samples = [generate_once(system, user, lines, req_ids, cfg, totals) for _ in range(cfg["samples"])]
    valid = [out for out, errs, _, _ in samples if not errs]
    if valid:
        output = merge_question_samples(valid) if len(valid) > 1 else valid[0]
        errors = validate_questions(output, lines, req_ids)
    else:
        output, errors = samples[0][0], samples[0][1]

    first_pass = None
    if cfg["refine"] and output and not errors:
        # Self-refine: a second call reviews the list against targeted checks and returns the full list.
        refine_system = (ROOT / "prompts" / f"{cfg['refine_version']}.md").read_text()
        refine_user = user + f"\n\n<questions>\n{json.dumps(output, indent=1, ensure_ascii=False)}\n</questions>"
        refined, refine_errors, _, _ = generate_once(refine_system, refine_user, lines, req_ids, cfg, totals)
        if refined and not refine_errors:
            first_pass = output
            output, errors = refined, []

    return {
        "step": "step2_questions",
        "prompt_version": cfg["prompt_version"],
        "config": cfg,
        "provider": "bedrock",
        "model": totals["model"],
        "usage": {"input_tokens": totals["input_tokens"], "output_tokens": totals["output_tokens"]},
        "latency_s": round(totals["latency_s"], 2),
        "calls": totals["calls"],
        "repairs": totals["repairs"],
        "review": totals["reviews"][-1] if totals["reviews"] else None,
        "samples": [{"valid": not errs, "errors": errs, "attempts": a} for _, errs, _, a in samples],
        "valid": not errors,
        "errors": errors,
        "output": output,
        "first_pass": first_pass,
        "raw_text": None if output else samples[0][2],
    }


if __name__ == "__main__":
    step1_path = Path(sys.argv[1])
    step1 = json.loads(step1_path.read_text())
    transcript_path = Path(step1["transcript"])
    if not transcript_path.is_absolute():
        transcript_path = ROOT / transcript_path
    run = run_step2(transcript_path.read_text(), step1["output"]["requirements"])
    run["transcript"] = str(transcript_path.relative_to(ROOT)) if transcript_path.is_relative_to(ROOT) else str(transcript_path)
    resolved = step1_path.resolve()
    run["step1_run"] = str(resolved.relative_to(ROOT)) if resolved.is_relative_to(ROOT) else str(step1_path)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "eval" / "runs" / f"{stamp}_{transcript_path.stem}_step2.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n")
    c = run["config"]
    print(f"valid={run['valid']} questions={len(run['output']['questions']) if run['output'] else 0} calls={run['calls']} "
          f"tokens in/out={run['usage']['input_tokens']}/{run['usage']['output_tokens']} latency={run['latency_s']}s "
          f"[{c['prompt_version'][-2:]} hints={int(c['hints'])} samples={c['samples']}] repairs={len(run['repairs'])} -> {out.relative_to(ROOT)}")
    for e in run["errors"]:
        print("  -", e)

"""Step 3: deployment model, from the transcript, the requirements and the open questions.

Usage: python backend/functions/step3_deployment/handler.py <step 2 run file>

Switches (environment variables):
  PROMPT_VERSION  prompt file in prompts/ (default step3_deployment.v7)
  CHECK_WORDS     1 = a reason to stay on site needs the customer's exact words (default 1, prompt v5+)
  VERIFY_PROMPT   second call that checks each reason to stay on site (default step3_verify.v1, 0 = off)
  RETRY           1 = one retry with the validation errors (default 1)
  REPAIR          1 = deterministic fixes before validation (default 1)
  RULE_VERSION    3 = a wish or an open Region does not block (default, prompts v6 and v7), 2 = rules of prompts v3 to v5
  STATUS_RULE     how the status is set (default evidence):
                  evidence = in code, from the customer lines the model cites (prompts v3 to v7)
                  review   = in code, from the model's what-if review of each question (prompt v2)
                  model    = by the model itself (prompt v1)
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from deployment import apply_evidence, apply_question_review, reject_unproven, repair_deployment  # noqa: E402
from llm import call_llm, extract_json  # noqa: E402
from transcript import number_turns  # noqa: E402
from validation import validate_deployment  # noqa: E402


def config_from_env():
    return {
        "prompt_version": os.environ.get("PROMPT_VERSION", "step3_deployment.v7"),
        "verify_prompt": os.environ.get("VERIFY_PROMPT", "step3_verify.v1"),
        "retry": os.environ.get("RETRY", "1") == "1",
        "repair": os.environ.get("REPAIR", "1") == "1",
        "status_rule": os.environ.get("STATUS_RULE", "evidence"),
        "check_words": os.environ.get("CHECK_WORDS", "1") == "1",
        "rule_version": int(os.environ.get("RULE_VERSION", "3")),  # 1 = an on-site system could hide a location conflict (runs of v3 and v4)
    }


def build_user_message(numbered, requirements, questions, cfg):
    reqs = [{k: r[k] for k in ("id", "category", "statement")} for r in requirements]
    # Step 2's blocking flag is hidden, except from v1: it means "changes the design", not "changes the model".
    fields = ("id", "question", "assumption") if cfg["status_rule"] != "model" else ("id", "question", "blocking", "assumption")
    qs = [{k: q[k] for k in fields} for q in questions]
    return (f"<transcript>\n{numbered}\n</transcript>\n\n"
            f"<requirements>\n{json.dumps(reqs, indent=1, ensure_ascii=False)}\n</requirements>\n\n"
            f"<questions>\n{json.dumps(qs, indent=1, ensure_ascii=False)}\n</questions>")


def make_checker(prompt, usage, log):
    """Return ask(): one short model call per claim, remembered so a retry does not pay twice."""
    known = {}

    def ask(system_name, question, before, line):
        key = (system_name, question, line)
        if key not in known:
            context = f"{before[0]}: {before[1]}" if before else "(none)"
            result = call_llm(prompt, user=f"System: {system_name}\nQuestion: {question}\n\nLine before: {context}\n"
                                           f"Customer's line: {line[0]}: {line[1]}", max_tokens=300)
            usage["input_tokens"] += result.input_tokens
            usage["output_tokens"] += result.output_tokens
            try:
                verdict = extract_json(result.text)
                known[key] = str(verdict.get("answer")).strip().lower() == "yes"
            except (json.JSONDecodeError, AttributeError, IndexError):
                verdict, known[key] = {"reason": f"unreadable: {result.text[:100]}"}, True  # keep the claim
            log.append({"system": system_name, "question": question, "proven": known[key], "reason": verdict.get("reason"),
                        "latency_s": result.latency_s})
        return known[key]
    return ask


def run_step3(transcript, requirements, questions, cfg=None):
    cfg = cfg or config_from_env()
    system = (ROOT / "prompts" / f"{cfg['prompt_version']}.md").read_text()
    numbered, lines = number_turns(transcript)
    req_ids = {r["id"] for r in requirements}
    q_ids = {q["id"] for q in questions}
    messages = [{"role": "user", "content": [{"text": build_user_message(numbered, requirements, questions, cfg)}]}]
    usage = {"input_tokens": 0, "output_tokens": 0}
    latency, calls, model, repairs, facts = 0.0, 0, None, [], None
    retry_errors, checks = [], []
    ask = None
    if cfg["status_rule"] == "evidence" and cfg["rule_version"] >= 3 and cfg["verify_prompt"] != "0":
        ask = make_checker((ROOT / "prompts" / f"{cfg['verify_prompt']}.md").read_text(), usage, checks)
    for attempt in (1, 2):
        result = call_llm(system, messages=messages)
        usage["input_tokens"] += result.input_tokens
        usage["output_tokens"] += result.output_tokens
        latency += result.latency_s
        calls += 1
        model = result.model
        try:
            output = extract_json(result.text)
            if cfg["repair"]:
                output, log = repair_deployment(output)
                repairs += log
            rule_errors, rejected = [], reject_unproven(output, lines, ask) if ask else []
            if cfg["status_rule"] == "evidence":
                facts, rule_errors = apply_evidence(output, lines, q_ids, cfg["check_words"], cfg["rule_version"])
            elif cfg["status_rule"] == "review":
                facts, rule_errors = apply_question_review(output, q_ids)
            errors = validate_deployment(output, req_ids, q_ids) + rule_errors
            if errors:
                errors += rejected  # tells the model why its choice no longer holds
        except json.JSONDecodeError as e:
            output, facts, errors = None, None, [f"invalid JSON: {e}"]
        if not errors or not cfg["retry"] or attempt == 2:
            break
        retry_errors = errors
        feedback = "Your answer has these errors:\n- " + "\n- ".join(errors)
        feedback += "\nFix them and return the full corrected JSON object, and nothing else."
        messages += [{"role": "assistant", "content": [{"text": result.text}]},
                     {"role": "user", "content": [{"text": feedback}]}]
    return {
        "step": "step3_deployment", "prompt_version": cfg["prompt_version"], "config": cfg,
        "provider": "bedrock", "model": model, "usage": usage, "latency_s": round(latency + sum(c["latency_s"] for c in checks), 2), "calls": calls + len(checks), "checks": checks,
        "valid": not errors, "errors": errors, "retry_errors": retry_errors, "repairs": repairs, "output": output, "facts": facts,
        "raw_text": None if output else result.text,
    }


if __name__ == "__main__":
    step2_path = Path(sys.argv[1])
    step2 = json.loads(step2_path.read_text())
    step1 = json.loads((ROOT / step2["step1_run"]).read_text())
    transcript_path = ROOT / step2["transcript"]
    run = run_step3(transcript_path.read_text(), step1["output"]["requirements"], step2["output"]["questions"])
    run["transcript"] = step2["transcript"]
    run["step2_run"] = str(step2_path.resolve().relative_to(ROOT))

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "eval" / "runs" / f"{stamp}_{transcript_path.stem}_step3.json"
    out.write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n")
    d = run["output"]["deployment"] if run["output"] else {}
    print(f"valid={run['valid']} model={d.get('model')} status={d.get('status')} calls={run['calls']} "
          f"tokens in/out={run['usage']['input_tokens']}/{run['usage']['output_tokens']} latency={run['latency_s']}s -> {out.relative_to(ROOT)}")
    for e in run["errors"]:
        print("  -", e)

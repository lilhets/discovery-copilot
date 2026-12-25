"""Step 1: extract requirements from a transcript.

Switches (environment variables), for the ablation study:
  PROMPT_VERSION     prompt file in prompts/ (default step1_requirements.v5)
  STRUCTURED_OUTPUT  1 = Bedrock enforces the JSON schema (default 0)
  RETRY              1 = one retry with the validation errors (default 0)
  SAMPLES            number of extractions merged (default 1)
  TEMPERATURE        default 0, or 0.5 when SAMPLES > 1
  REPAIR             1 = deterministic fixes before validation, see backend/repair.py (default 1)
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from llm import call_llm, extract_json  # noqa: E402
from merge import merge_samples  # noqa: E402
from repair import repair_requirements  # noqa: E402
from transcript import number_turns, quote_from_lines  # noqa: E402
from validation import validate_requirements  # noqa: E402


def config_from_env():
    samples = int(os.environ.get("SAMPLES", "1"))
    return {
        "prompt_version": os.environ.get("PROMPT_VERSION", "step1_requirements.v5"),
        "structured_output": os.environ.get("STRUCTURED_OUTPUT", "0") == "1",
        "retry": os.environ.get("RETRY", "0") == "1",
        "samples": samples,
        "temperature": float(os.environ.get("TEMPERATURE", "0.5" if samples > 1 else "0")),
        "repair": os.environ.get("REPAIR", "1") == "1",
    }


def parse_and_check(text, lines, repair=False, repairs=None):
    try:
        output = extract_json(text)
    except json.JSONDecodeError as e:
        return None, [f"invalid JSON: {e}"]
    if repair:
        output, log = repair_requirements(output, lines)
        if repairs is not None:
            repairs.extend(log)
    return output, validate_requirements(output, lines)


def extract_once(system, user, lines, cfg, schema, totals):
    """One extraction, with at most one retry if validation fails."""
    messages = [{"role": "user", "content": [{"text": user}]}]
    for attempt in (1, 2):
        result = call_llm(system, messages=messages, temperature=cfg["temperature"], output_schema=schema)
        totals["input_tokens"] += result.input_tokens
        totals["output_tokens"] += result.output_tokens
        totals["latency_s"] += result.latency_s
        totals["calls"] += 1
        totals["model"] = result.model
        output, errors = parse_and_check(result.text, lines, cfg.get("repair"), totals["repairs"])
        if not errors or not cfg["retry"] or attempt == 2:
            return output, errors, result.text, attempt
        feedback = "Your answer has these errors:\n- " + "\n- ".join(errors)
        feedback += "\nFix them and return the full corrected JSON object, and nothing else."
        messages += [{"role": "assistant", "content": [{"text": result.text}]},
                     {"role": "user", "content": [{"text": feedback}]}]


def run_step1(transcript, cfg=None):
    cfg = cfg or config_from_env()
    system = (ROOT / "prompts" / f"{cfg['prompt_version']}.md").read_text()
    schema = json.loads((ROOT / "schemas" / "requirements.bedrock.json").read_text()) if cfg["structured_output"] else None
    numbered, lines = number_turns(transcript)
    user = f"<transcript>\n{numbered}\n</transcript>"

    totals = {"input_tokens": 0, "output_tokens": 0, "latency_s": 0.0, "calls": 0, "model": None, "repairs": []}
    samples = [extract_once(system, user, lines, cfg, schema, totals) for _ in range(cfg["samples"])]

    valid_outputs = [out for out, errs, _, _ in samples if not errs]
    if valid_outputs:
        output = merge_samples(valid_outputs, lines) if len(valid_outputs) > 1 else valid_outputs[0]
        errors = validate_requirements(output, lines)
    else:
        output, errors = samples[0][0], samples[0][1]
    if output and not errors:
        for r in output["requirements"]:
            r["evidence_quote"] = quote_from_lines(r["evidence_lines"], lines)

    return {
        "step": "step1_requirements",
        "prompt_version": cfg["prompt_version"],
        "config": cfg,
        "provider": "bedrock",
        "model": totals["model"],
        "usage": {"input_tokens": totals["input_tokens"], "output_tokens": totals["output_tokens"]},
        "latency_s": round(totals["latency_s"], 2),
        "calls": totals["calls"],
        "repairs": totals["repairs"],
        "samples": [{"valid": not errs, "errors": errs, "attempts": attempts} for _, errs, _, attempts in samples],
        "valid": not errors,
        "errors": errors,
        "output": output,
        "raw_text": None if output else samples[0][2],
    }


def lambda_handler(event, context):
    return run_step1(event["transcript"])


if __name__ == "__main__":
    transcript_path = Path(sys.argv[1])
    run = run_step1(transcript_path.read_text())
    resolved = transcript_path.resolve()
    run["transcript"] = str(resolved.relative_to(ROOT)) if resolved.is_relative_to(ROOT) else str(transcript_path)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "eval" / "runs" / f"{stamp}_{transcript_path.stem}_step1.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n")

    c = run["config"]
    print(f"valid={run['valid']} calls={run['calls']} tokens in/out={run['usage']['input_tokens']}/{run['usage']['output_tokens']} "
          f"latency={run['latency_s']}s [{c['prompt_version'][-2:]} so={int(c['structured_output'])} retry={int(c['retry'])} "
          f"samples={c['samples']} repair={int(c.get('repair', 0))}] repairs={len(run['repairs'])} -> {out.relative_to(ROOT)}")
    for e in run["errors"]:
        print("  -", e)

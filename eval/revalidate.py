"""Re-run the step 1 checks on saved runs, without calling the model again.

With --update, write the new verdict into each run file (the model's answer is kept).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from transcript import number_turns, quote_from_lines  # noqa: E402
from validation import validate_requirements  # noqa: E402

update = "--update" in sys.argv
for run_path in map(Path, [a for a in sys.argv[1:] if a != "--update"]):
    run = json.loads(run_path.read_text())
    if run["output"] is None:
        print(f"{run_path.name}: no readable output, skipped")
        continue
    _, lines = number_turns((ROOT / run["transcript"]).read_text())
    errors = validate_requirements(run["output"], lines)
    print(f"valid={not errors} {run['prompt_version']} {run['model']} {run_path.name}")
    for e in errors:
        print("  -", e)
    if update:
        run["valid"], run["errors"] = not errors, errors
        if not errors:
            for r in run["output"]["requirements"]:
                r["evidence_quote"] = quote_from_lines(r["evidence_lines"], lines)
        run["revalidated"] = True
        run_path.write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n")

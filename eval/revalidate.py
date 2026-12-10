"""Re-run the step 1 checks on saved runs, without calling the model again."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from transcript import number_turns  # noqa: E402
from validation import validate_requirements  # noqa: E402

for run_path in map(Path, sys.argv[1:]):
    run = json.loads(run_path.read_text())
    if run["output"] is None:
        print(f"{run_path.name}: no readable output, skipped")
        continue
    _, lines = number_turns((ROOT / run["transcript"]).read_text())
    errors = validate_requirements(run["output"], lines)
    print(f"valid={not errors} {run['prompt_version']} {run['model']} {run_path.name}")
    for e in errors:
        print("  -", e)

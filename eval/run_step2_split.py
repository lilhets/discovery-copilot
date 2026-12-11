"""Run step 2 on every transcript of a split, from the frozen step 1 runs in eval/step1_frozen.json."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HANDLER = ROOT / "backend" / "functions" / "step2_questions" / "handler.py"

split = sys.argv[1] if len(sys.argv) > 1 else "dev"
for name, step1_run in json.loads((ROOT / "eval" / "step1_frozen.json").read_text())[split].items():
    print(f"== {name}", flush=True)
    subprocess.run([sys.executable, str(HANDLER), str(ROOT / step1_run)], cwd=ROOT)

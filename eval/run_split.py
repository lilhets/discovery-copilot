"""Run step 1 on every transcript of a split (dev or test) listed in eval/splits.json."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HANDLER = ROOT / "backend" / "functions" / "step1_requirements" / "handler.py"

split = sys.argv[1] if len(sys.argv) > 1 else "dev"
for name in json.loads((ROOT / "eval" / "splits.json").read_text())[split]:
    print(f"== {name}", flush=True)
    subprocess.run([sys.executable, str(HANDLER), str(ROOT / "transcripts" / "scenarios" / f"{name}.txt")], cwd=ROOT)

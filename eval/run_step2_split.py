"""Run step 2 on every transcript of a split.

Input: the frozen step 1 runs in eval/step1_frozen.json when the split is listed there,
otherwise the most recent valid step 1 run of each transcript in eval/runs/.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HANDLER = ROOT / "backend" / "functions" / "step2_questions" / "handler.py"

def latest_step1(name):
    for path in sorted((ROOT / "eval" / "runs").glob(f"*_{name}_step1.json"), reverse=True):
        if json.loads(path.read_text()).get("valid"):
            return str(path.relative_to(ROOT))
    raise SystemExit(f"no valid step 1 run for {name}: run step 1 first")


split = sys.argv[1] if len(sys.argv) > 1 else "dev"
frozen = json.loads((ROOT / "eval" / "step1_frozen.json").read_text())
names = json.loads((ROOT / "eval" / "splits.json").read_text())[split]
inputs = frozen[split] if split in frozen else {name: latest_step1(name) for name in names}
for name, step1_run in inputs.items():
    print(f"== {name}", flush=True)
    subprocess.run([sys.executable, str(HANDLER), str(ROOT / step1_run)], cwd=ROOT)

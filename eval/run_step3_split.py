"""Run step 3 on every transcript of a split.

Input: the frozen step 2 runs in eval/step2_frozen.json when the split is listed there,
otherwise the most recent valid step 2 run of each transcript in eval/runs/.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HANDLER = ROOT / "backend" / "functions" / "step3_deployment" / "handler.py"


def latest_step2(name):
    for path in sorted((ROOT / "eval" / "runs").glob(f"*_{name}_step2.json"), reverse=True):
        if json.loads(path.read_text()).get("valid"):
            return str(path.relative_to(ROOT))
    raise SystemExit(f"no valid step 2 run for {name}: run step 2 first")


split = sys.argv[1] if len(sys.argv) > 1 else "dev"
names = json.loads((ROOT / "eval" / "splits.json").read_text())[split]
frozen = json.loads((ROOT / "eval" / "step2_frozen.json").read_text())
inputs = frozen[split] if split in frozen else {name: latest_step2(name) for name in names}
for name, step2_run in inputs.items():
    print(f"== {name}", flush=True)
    subprocess.run([sys.executable, str(HANDLER), str(ROOT / step2_run)], cwd=ROOT)

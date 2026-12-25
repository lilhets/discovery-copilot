"""Run step 4 on every transcript of a split, 3 at a time.

Input: the step 3 runs in eval/step3_frozen.json when the split is listed there,
otherwise the most recent valid step 3 run of each transcript in eval/runs/.
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HANDLER = ROOT / "backend" / "functions" / "step4_architecture" / "handler.py"


def latest_step3(name):
    for path in sorted((ROOT / "eval" / "runs").glob(f"*_{name}_step3.json"), reverse=True):
        if json.loads(path.read_text()).get("valid"):
            return str(path.relative_to(ROOT))
    raise SystemExit(f"no valid step 3 run for {name}: run step 3 first")


def run(item):
    name, step3_run = item
    done = subprocess.run([sys.executable, str(HANDLER), str(ROOT / step3_run)], cwd=ROOT, capture_output=True, text=True)
    return f"== {name}\n{done.stdout}{done.stderr[-600:]}", done.returncode


split = sys.argv[1] if len(sys.argv) > 1 else "dev"
frozen = json.loads((ROOT / "eval" / "step3_frozen.json").read_text())
names = json.loads((ROOT / "eval" / "splits.json").read_text())[split]
inputs = frozen[split] if split in frozen else {name: latest_step3(name) for name in names}
failed = 0
with ThreadPoolExecutor(3) as pool:
    for text, code in pool.map(run, inputs.items()):
        print(text, end="", flush=True)
        failed += code != 0
sys.exit(1 if failed else 0)

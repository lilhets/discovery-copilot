"""Share of quantity questions that expect a number or a range with a unit (step 2).

Usage: python eval/check_units.py <run> [<run> ...]
A quantity question is found by keywords in missing_info, so read the list before trusting the share.
"""
import json
import re
import sys
from pathlib import Path

QUANTITY = re.compile(r"\b(rpo|rto|data loss|recovery time|volumes?|size|sizing|number of|budget|cost|traffic|load|growth|"
                      r"retention|response times?|speed|bandwidth|downtime|availability target|orders per)\b", re.I)

total = good = 0
for arg in sys.argv[1:]:
    name = Path(arg).name.split("Z_", 1)[1].replace("_step2.json", "")
    for q in (json.loads(Path(arg).read_text()).get("output") or {}).get("questions", []):
        if not QUANTITY.search(q["missing_info"]):
            continue
        fmt = q["answer_format"]
        ok = fmt["type"] in ("number", "range") and bool(fmt.get("unit"))
        total, good = total + 1, good + ok
        if not ok:
            print(f"{name:12} {q['id']:4} {fmt['type']:7} {q['missing_info']}")
if total:
    print(f"quantities with a value and a unit: {good}/{total} = {good / total:.2f}")

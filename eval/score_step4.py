"""Automatic checks on step 4 runs. They do not say if the design is good: that needs an architect.

Usage: python eval/score_step4.py <run> [<run> ...]
  valid      schema and rules respected (IDs, deployment model, every requirement placed)
  proven     cited sentences that the check accepts as a source, out of all cited sentences
  no proof   AWS components left without any accepted source (their confidence is low)
  covered    requirements answered by a component, out of all requirements
"""
import json
import sys
from pathlib import Path

proven = cited = valid = 0
for path in sys.argv[1:]:
    run = json.loads(Path(path).read_text())
    arch = (run["output"] or {}).get("architecture") or {}
    components = arch.get("components") or []
    covered = {r for c in components for r in c["requirement_ids"]}
    skipped = {n["requirement_id"] for n in arch.get("not_covered") or []}
    alone = [c["id"] for c in components if c["service"] and not c["citations"]]
    c = run["citations"]
    valid, proven, cited = valid + run["valid"], proven + c.get("proven", 0), cited + c.get("cited", 0)
    print(f"{Path(path).name.split('Z_', 1)[1][:-11]:16} valid={run['valid']!s:5} components={len(components):2} "
          f"proven={c.get('proven', 0)}/{c.get('cited', 0)} no proof={','.join(alone) or '-'} covered={len(covered)}/{len(covered | skipped)}")
if cited:
    print(f"valid {valid}/{len(sys.argv) - 1}, proven citations {proven}/{cited} = {proven / cited:.2f}")

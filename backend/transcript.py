"""Transcript speaker turns, numbered L1, L2, ... so the model can cite lines instead of copying text."""
import re

_TURN = re.compile(r"^\[([^\]]+)\]\s*(.*)$")
PRESALES = "Presales"


def number_turns(transcript):
    """Return (numbered text for the model, {line_id: (speaker, text)})."""
    lines, out, n = {}, [], 0
    for raw in transcript.splitlines():
        if n == 0 and raw.startswith("Type:"):
            continue  # dataset label, it can give the answer away
        m = _TURN.match(raw)
        if m:
            n += 1
            line_id = f"L{n}"
            lines[line_id] = (m.group(1), m.group(2).strip())
            out.append(f"{line_id} {raw}")
        else:
            out.append(raw)
    return "\n".join(out), lines


def quote_from_lines(line_ids, lines):
    return " / ".join(f"{lines[i][0]}: {lines[i][1]}" for i in line_ids)

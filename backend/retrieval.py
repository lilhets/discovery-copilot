"""Local search (BM25) in the AWS documentation passages. To be replaced by a Bedrock Knowledge Base."""
import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

PASSAGES = Path(__file__).resolve().parents[1] / "corpus" / "passages.jsonl"
STOP = set("a an and are as at be by can for from in is it its of on or that the this to with you your".split())
K1, B = 1.2, 0.75


def _tokens(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words if w not in STOP]


@lru_cache(maxsize=1)
def _index():
    if not PASSAGES.exists():
        raise SystemExit("corpus/passages.jsonl is missing: run python corpus/fetch.py")
    docs = [json.loads(line) for line in PASSAGES.read_text().splitlines()]
    counts = [Counter(_tokens(f"{d['heading']} {d['text']}")) for d in docs]
    df = Counter(t for c in counts for t in c)
    return docs, counts, df, sum(sum(c.values()) for c in counts) / len(docs)


def catalogue():
    """Service names the architecture may use."""
    return sorted({d["service"] for d in _index()[0]})


def search(query, service=None, k=2):
    """Best k passages for the query, inside one service when given."""
    docs, counts, df, average = _index()
    scored = []
    for doc, count in zip(docs, counts):
        if service and doc["service"] != service:
            continue
        length = sum(count.values())
        score = 0.0
        for t in set(_tokens(query)):
            if count[t]:
                idf = math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5))
                score += idf * count[t] * (K1 + 1) / (count[t] + K1 * (1 - B + B * length / average))
        scored.append((score, doc))
    scored.sort(key=lambda x: -x[0])
    return [d for s, d in scored[:k] if s > 0 or service]

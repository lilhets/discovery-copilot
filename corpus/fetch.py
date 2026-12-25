"""Download the public AWS pages of sources.json and cut them into sentences that can be cited.

Usage: python corpus/fetch.py   -> corpus/passages.jsonl (not committed: the text belongs to AWS)
"""
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
MIN_WORDS, MAX_WORDS = 8, 60
# Sentences that send the reader elsewhere prove nothing.
POINTER = re.compile(r"^(for (more|additional|a list|details|information|help|instructions)|see |to learn|to get started|if you are a first|we recommend that (you|first))|\\bsee (the )?[A-Z]|following (topics|sections|table|diagram)|primary web page|was renamed|is billed|are billed", re.I)
BLOCKS = {"p", "li", "td", "th", "dt", "dd"}
HEADINGS = {"h1", "h2", "h3"}
SKIP = {"script", "style", "awsdocs-note-title", "pre"}


class Page(HTMLParser):
    """Collect (heading, paragraph) pairs from the main column."""

    def __init__(self):
        super().__init__()
        self.depth, self.skip, self.heading, self.buffer, self.in_heading = 0, 0, "", [], False
        self.blocks = []

    def flush(self):
        text = re.sub(r"\s+", " ", "".join(self.buffer)).strip()
        self.buffer = []
        if not text:
            return
        if self.in_heading:
            self.heading = text
        else:
            self.blocks.append((self.heading, text))

    def handle_starttag(self, tag, attrs):
        if tag == "div" and (self.depth or dict(attrs).get("id") == "main-col-body"):
            self.depth += 1
        if not self.depth:
            return
        if tag in SKIP:
            self.skip += 1
        if tag in BLOCKS or tag in HEADINGS:
            self.flush()
            self.in_heading = tag in HEADINGS

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if tag in SKIP and self.skip:
            self.skip -= 1
        if tag in BLOCKS or tag in HEADINGS:
            self.flush()
            self.in_heading = False
        if tag == "div":
            self.depth -= 1

    def handle_data(self, data):
        if self.depth and not self.skip:
            self.buffer.append(data)


def passages(html):
    """(heading, sentence) pairs, without menus, titles and pointers to other pages."""
    page = Page()
    page.feed(html)
    page.flush()
    out = []
    for heading, text in page.blocks:
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text):
            if sentence.endswith(".") and MIN_WORDS <= len(sentence.split()) <= MAX_WORDS and not POINTER.search(sentence):
                out.append((heading, sentence))
    return list(dict.fromkeys(out))


def fetch(source):
    for attempt in range(3):
        try:
            request = urllib.request.Request(source["url"], headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=20) as response:
                return passages(response.read().decode("utf-8", "replace"))
        except OSError as e:
            error = e
            time.sleep(1 + attempt)
    print(f"FAILED {source['url']}: {error}")
    return []


if __name__ == "__main__":
    sources = json.loads((HERE / "sources.json").read_text())
    with ThreadPoolExecutor(4) as pool:
        pages = list(pool.map(fetch, sources))
    n = 0
    with (HERE / "passages.jsonl").open("w") as f:
        for source, found in zip(sources, pages):
            if not found:
                print(f"EMPTY {source['service']} {source['url']}")
            if any("no longer open to new customers" in text for _, text in found):
                print(f"CLOSED to new customers, remove it: {source['service']}")
            for heading, text in found:
                n += 1
                f.write(json.dumps({"id": f"D{n}", **source, "heading": heading, "text": text}, ensure_ascii=False) + "\n")
    print(f"{n} passages from {sum(bool(p) for p in pages)}/{len(sources)} pages")

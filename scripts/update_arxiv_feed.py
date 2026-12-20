#!/usr/bin/env python3
"""Build a small, source-linked arXiv reading list for the static portfolio."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

FEED_URL = "https://rss.arxiv.org/atom/cs.AI+cs.LG+cs.CL+cs.CV+cs.RO+stat.ML"
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV = "{http://arxiv.org/schemas/atom}"
OUTPUT = Path("site/data/papers.json")
LIMIT = 24

TOPIC_RULES = [
    ("Agents", re.compile(r"agent|tool.use|planning|multi.agent|workflow|computer.use", re.I)),
    ("Reasoning", re.compile(r"reasoning|verifiable reward|reinforcement learning|planning", re.I)),
    ("Multimodal", re.compile(r"multimodal|vision.language|video|audio|visual", re.I)),
    ("Retrieval & RAG", re.compile(r"retrieval|rag|knowledge graph|long.context|memory", re.I)),
    ("Efficiency", re.compile(r"efficient|compression|quantiz|inference|distillation|small language", re.I)),
    ("Robotics", re.compile(r"robot|embodied|navigation|slam|manipulation", re.I)),
]

def clean(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()

def topic_for(title: str, summary: str, categories: list[str]) -> str:
    text = f"{title} {summary}"
    for label, pattern in TOPIC_RULES:
        if pattern.search(text):
            return label
    if any(c in categories for c in ("cs.CV",)):
        return "Multimodal"
    if any(c in categories for c in ("cs.RO",)):
        return "Robotics"
    if any(c in categories for c in ("cs.LG", "stat.ML")):
        return "Machine Learning"
    return "AI Systems"

def main() -> None:
    request = urllib.request.Request(
        FEED_URL,
        headers={"User-Agent": "no1xo-research-portfolio/1.0 (public arXiv Atom feed reader)"},
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        root = ET.fromstring(response.read())

    entries = []
    seen = set()
    for entry in root.findall(f"{ATOM}entry"):
        title = clean(entry.findtext(f"{ATOM}title"))
        summary = clean(entry.findtext(f"{ATOM}summary"))
        link = next((node.attrib.get("href", "") for node in entry.findall(f"{ATOM}link")
                     if node.attrib.get("rel") == "alternate"), "")
        identifier = clean(entry.findtext(f"{ATOM}id"))
        match = re.search(r"abs/([^/?]+)", link or identifier)
        arxiv_id = match.group(1) if match else identifier.rsplit("/", 1)[-1]
        if not title or not link or arxiv_id in seen:
            continue
        seen.add(arxiv_id)
        authors = [clean(node.findtext(f"{ATOM}name")) for node in entry.findall(f"{ATOM}author")]
        categories = sorted({node.attrib.get("term", "") for node in entry.findall(f"{ATOM}category")
                             if node.attrib.get("term")})
        published = clean(entry.findtext(f"{ATOM}published"))
        entries.append({
            "id": arxiv_id,
            "title": title,
            "authors": authors[:5],
            "summary": summary,
            "published": published,
            "url": link,
            "pdf": f"https://arxiv.org/pdf/{arxiv_id}",
            "categories": categories,
            "topic": topic_for(title, summary, categories),
        })

    if not entries:
        if OUTPUT.exists():
            previous = json.loads(OUTPUT.read_text(encoding="utf-8"))
            if previous.get("papers"):
                print(f"arXiv returned no entries; retaining {len(previous['papers'])} previously indexed papers.")
                return
        raise RuntimeError("arXiv returned no entries and no previous paper index is available.")

    entries.sort(key=lambda item: item["published"], reverse=True)
    feed_updated = clean(root.findtext(f"{ATOM}updated"))
    payload = {
        "source": "arXiv Atom API",
        "source_url": FEED_URL,
        "updated": feed_updated or datetime.now(timezone.utc).isoformat(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": min(len(entries), LIMIT),
        "papers": entries[:LIMIT],
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {payload['count']} arXiv papers to {OUTPUT}")

if __name__ == "__main__":
    main()

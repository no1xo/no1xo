#!/usr/bin/env python3
"""Build a link-only index of official AI and academic publication feeds.

Only titles, source names, dates, and canonical links are stored. Feed descriptions,
abstracts, article bodies, media, and full text are deliberately not republished.
"""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit
import json
import re
import urllib.request
import xml.etree.ElementTree as ET

OUTPUT = Path("site/data/news.json")
PER_SOURCE_LIMIT = 4
TOTAL_LIMIT = 70

FEEDS = [
    {"name": "Journal of Machine Learning Research", "group": "Academic publications", "url": "https://jmlr.org/jmlr.xml"},
    {"name": "Proceedings of Machine Learning Research", "group": "Academic publications", "url": "https://proceedings.mlr.press/feed"},
    {"name": "ACL Anthology", "group": "Academic publications", "url": "https://aclanthology.org/papers/index.xml"},
    {"name": "Berkeley AI Research", "group": "Academic research", "url": "https://bair.berkeley.edu/blog/feed.xml"},
    {"name": "MIT News · AI", "group": "Academic research", "url": "https://news.mit.edu/rss/topic/artificial-intelligence2"},
    {"name": "OpenAI", "group": "AI labs", "url": "https://openai.com/news/rss.xml"},
    {"name": "Google AI", "group": "AI labs", "url": "https://blog.google/innovation-and-ai/technology/ai/rss/"},
    {"name": "Mistral AI", "group": "AI labs", "url": "https://mistral.ai/news/rss"},
    {"name": "Google Research", "group": "AI labs", "url": "https://research.google/blog/rss/"},
    {"name": "Microsoft Research", "group": "AI labs", "url": "https://www.microsoft.com/en-us/research/feed/"},
    {"name": "Hugging Face", "group": "Open-source & developer", "url": "https://huggingface.co/blog/feed.xml"},
    {"name": "NVIDIA Developer", "group": "Open-source & developer", "url": "https://developer.nvidia.com/blog/category/generative-ai/feed/"},
    {"name": "AWS Machine Learning", "group": "Open-source & developer", "url": "https://aws.amazon.com/blogs/machine-learning/feed/"},
    {"name": "Qwen", "group": "Open-source & developer", "url": "https://qwenlm.github.io/blog/index.xml"},
]


TOPIC_RULES = [
    ("Agents & Tool Use", [
        r"\bagents?\b", r"\bagentic\b", r"agent[- ]mediated", r"agentcore",
        r"tool[- ]use", r"multi[- ]agent", r"autonomous agent", r"agentic coding",
        r"orchestrat", r"agent harness",
    ]),
    ("AI Safety & Evaluation", [
        r"\bsafety\b", r"\bsafe\b", r"alignment", r"evaluation", r"benchmark",
        r"human oversight", r"refusal", r"guardrail", r"red[- ]team", r"watermark",
        r"robustness", r"unlearn", r"content authenticity", r"privacy at risk",
    ]),
    ("Robotics & Embodied AI", [
        r"robot", r"embodied", r"manipulation", r"navigation", r"\bslam\b",
        r"autonomous driv", r"physical environment", r"world model",
    ]),
    ("Speech & Audio", [
        r"speech", r"\basr\b", r"audio", r"transcri", r"text[- ]to[- ]speech",
        r"\bvoice\b", r"spoken language",
    ]),
    ("Multimodal & Vision", [
        r"multimodal", r"\bvision\b", r"\bimage(s)?\b", r"video",
        r"visual", r"segmentation", r"image generator",
    ]),
    ("NLP & Language", [
        r"\bnlp\b", r"linguistic", r"language technolog", r"machine translation",
        r"multilingual", r"lexical", r"treebank", r"dependency parsing",
        r"semantic centrality", r"token stream",
    ]),
    ("ML Systems & Efficiency", [
        r"inference", r"efficien", r"quantiz", r"distill", r"scaling law",
        r"low[- ]rank", r"distributed", r"gpu", r"kernel", r"latency",
        r"model specializer", r"small model", r"\b(cost|costs)\b",
        r"\btraining\b", r"fine[- ]tun", r"\blora\b",
    ]),
    ("LLMs & Foundation Models", [
        r"\bllm(s)?\b", r"large language model", r"foundation model",
        r"\bgpt\b", r"\bgemini\b", r"\bqwen\b", r"\bmistral\b",
        r"\bglm\b", r"nemotron", r"\bgemma\b", r"chatgpt",
        r"reasoning", r"reinforcement learning", r"language model",
        r"embedding", r"\btransformer(s)?\b",
    ]),
]

def classify_topic(title: str) -> str:
    """Assign one deterministic topic from the headline only; not a semantic verdict."""
    text = (title or "").casefold()
    scores = []
    for priority, (topic, patterns) in enumerate(TOPIC_RULES):
        score = sum(1 for pattern in patterns if re.search(pattern, text))
        if score:
            scores.append((score, -priority, topic))
    return max(scores)[2] if scores else "General AI Research"

def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()

def child_text(node: ET.Element, names: set[str]) -> str:
    for child in list(node):
        if local_name(child.tag) in names:
            return " ".join("".join(child.itertext()).split())
    return ""

def canonical_https(url: str) -> str:
    url = unescape((url or "").strip())
    if url.startswith("//"):
        url = "https:" + url
    parsed = urlsplit(url)
    if parsed.scheme == "http" and parsed.hostname in {"jmlr.org", "www.jmlr.org"}:
        url = "https://" + parsed.netloc + parsed.path
        if parsed.query:
            url += "?" + parsed.query
        if parsed.fragment:
            url += "#" + parsed.fragment
        parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.netloc:
        return ""
    return url

def parse_date(value: str) -> str:
    if not value:
        return ""
    try:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError):
        return ""

def parse_feed(feed: dict) -> list[dict]:
    request = urllib.request.Request(
        feed["url"],
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; no1xo-research-desk/1.0; +https://github.com/no1xo/no1xo)",
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
        },
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        root = ET.fromstring(response.read())

    entries = []
    for node in root.iter():
        if local_name(node.tag) not in {"item", "entry"}:
            continue
        title = child_text(node, {"title"})
        raw_link = ""
        for child in list(node):
            if local_name(child.tag) == "link":
                raw_link = child.attrib.get("href", "") or (child.text or "")
                if raw_link:
                    break
        link = canonical_https(raw_link)
        if not title or not link:
            continue
        title = re.sub(r"<[^>]*>", "", unescape(title)).strip()
        if not title:
            continue
        date = child_text(node, {"published", "updated", "pubdate", "date", "issued"})
        entries.append({
            "id": sha256(link.encode("utf-8")).hexdigest()[:16],
            "title": title,
            "source": feed["name"],
            "group": feed["group"],
            "topic": classify_topic(title),
            "published": parse_date(date),
            "url": link,
            "source_url": feed["url"],
        })
        if len(entries) >= PER_SOURCE_LIMIT:
            break
    return entries

def main() -> None:
    collected = []
    successful = 0
    for feed in FEEDS:
        try:
            items = parse_feed(feed)
            if items:
                collected.extend(items)
                successful += 1
                print(f"OK {feed['name']}: {len(items)} items")
            else:
                print(f"WARN {feed['name']}: feed parsed but contained no usable HTTPS entries")
        except Exception as error:
            print(f"WARN {feed['name']}: {type(error).__name__}: {error}")

    if successful == 0 or not collected:
        raise RuntimeError("No configured academic or AI feeds could be read; keeping the previous dataset.")

    unique = {}
    for item in collected:
        unique[item["url"]] = item
    items = sorted(
        unique.values(),
        key=lambda item: item["published"] or "",
        reverse=True,
    )[:TOTAL_LIMIT]

    now = datetime.now(timezone.utc).isoformat()
    payload = {
        "generated_at": now,
        "updated": now,
        "source_count": successful,
        "item_count": len(items),
        "policy": "Link-only index: title, publisher, date and canonical URL. No abstracts, descriptions, article bodies, images or full text are republished.",
        "topic_method": "Deterministic keyword classification using headlines only; one primary topic per item.",
        "items": items,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(items)} link-only items from {successful}/{len(FEEDS)} feeds to {OUTPUT}")

if __name__ == "__main__":
    main()

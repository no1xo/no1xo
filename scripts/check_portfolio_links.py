#!/usr/bin/env python3
"""Validate local portfolio references and emit external URLs for live checking."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
import argparse
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
HTML_FILE = SITE / "index.html"
CSS_FILE = SITE / "styles.css"
NEWS_FILE = SITE / "data" / "news.json"
PAPERS_FILE = SITE / "data" / "papers.json"


class PortfolioParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.references = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.append(attrs["id"])
        for attr in ("href", "src"):
            # A preconnect is a browser hint, not a navigable destination.
            if attr == "href" and tag == "link" and "preconnect" in attrs.get("rel", "").lower().split():
                continue
            value = attrs.get(attr)
            if value:
                self.references.append((f"<{tag} {attr}>", value))


def is_external(value):
    return value.startswith("//") or bool(urlsplit(value).scheme)


def validate_local_reference(value, origin, ids, errors):
    if value.startswith("#"):
        anchor = value[1:]
        if anchor and anchor not in ids:
            errors.append(f"{origin}: missing anchor #{anchor}")
        return

    parsed = urlsplit(value)
    if parsed.scheme or value.startswith("//"):
        if parsed.scheme and parsed.scheme.lower() not in {"https", "http", "mailto", "tel"}:
            errors.append(f"{origin}: unsupported URL scheme in {value}")
        return

    path = unquote(parsed.path)
    if not path:
        if parsed.fragment and parsed.fragment not in ids:
            errors.append(f"{origin}: missing anchor #{parsed.fragment}")
        return

    base = origin.parent
    target = (base / path).resolve()
    site_root = SITE.resolve()
    if not target.is_relative_to(site_root):
        errors.append(f"{origin}: local reference escapes site directory: {value}")
        return
    if target.is_dir():
        target = target / "index.html"
    if not target.is_file():
        errors.append(f"{origin}: missing local file: {value}")
    if parsed.fragment and target == HTML_FILE.resolve() and parsed.fragment not in ids:
        errors.append(f"{origin}: missing anchor #{parsed.fragment}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--external-url-file", required=True)
    args = parser.parse_args()

    errors = []
    html = HTML_FILE.read_text(encoding="utf-8")
    markup = PortfolioParser()
    markup.feed(html)
    duplicate_ids = sorted({value for value in markup.ids if markup.ids.count(value) > 1})
    for value in duplicate_ids:
        errors.append(f"{HTML_FILE}: duplicate id '{value}'")

    external_urls = set()
    for origin, value in markup.references:
        parsed = urlsplit(value)
        if parsed.scheme in {"http", "https"} or value.startswith("//"):
            normalized = value if not value.startswith("//") else "https:" + value
            external_urls.add(normalized)
        else:
            validate_local_reference(value, HTML_FILE, set(markup.ids), errors)

    css = CSS_FILE.read_text(encoding="utf-8")
    for value in re.findall(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", css, flags=re.I):
        value = value.strip()
        if not value or value.startswith("data:"):
            continue
        if urlsplit(value).scheme in {"http", "https"} or value.startswith("//"):
            external_urls.add(value if not value.startswith("//") else "https:" + value)
        else:
            validate_local_reference(value, CSS_FILE, set(markup.ids), errors)

    for data_file, list_key, url_keys in (
        (NEWS_FILE, "items", ("url",)),
        (PAPERS_FILE, "papers", ("url", "pdf")),
    ):
        payload = json.loads(data_file.read_text(encoding="utf-8"))
        for index, item in enumerate(payload.get(list_key, [])):
            for key in url_keys:
                value = item.get(key)
                if not value:
                    continue
                parsed = urlsplit(value)
                if parsed.scheme != "https" or not parsed.netloc:
                    errors.append(f"{data_file}: item {index} has non-HTTPS or invalid {key}: {value}")
                else:
                    external_urls.add(value)

    output = Path(args.external_url_file)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(sorted(external_urls)) + "\n", encoding="utf-8")

    print(f"Checked {len(markup.references)} HTML references, CSS URLs, and JSON feed links.")
    print(f"Found {len(external_urls)} unique external URLs for live HTTP checking.")
    if errors:
        print("\n".join(f"ERROR: {error}" for error in errors), file=sys.stderr)
        raise SystemExit(1)
    print("Local files, in-page anchors, duplicate IDs, and HTTPS data links: OK")


if __name__ == "__main__":
    main()

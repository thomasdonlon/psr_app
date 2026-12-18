"""Find candidate timing artifacts linked from publication landing pages."""

import argparse
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from time import sleep
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import urlopen

from catalog.literature_discovery import positive_int
from database.timing_inventory import write_inventory

PAGE_LIMIT = 4 * 1024 * 1024
SUPPLEMENT_LABEL = re.compile(r"\b(?:supplement(?:al|ary)?|supporting)\s+(?:data|files?|information|materials?)\b", re.I)


class ArtifactLinks(HTMLParser):
    def __init__(self, base):
        super().__init__()
        self.base = base
        self.links = {}
        self.supplements = set()
        self.anchor = None
        self.label = []

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href")
        if tag != "a" or not href:
            return
        self.anchor = None
        url = urldefrag(urljoin(self.base, href)).url
        path = urlsplit(url).path.lower()
        if urlsplit(url).scheme != "https":
            return
        if path.endswith((".par", ".par.gz")):
            self.links[url] = "timing_file_candidate"
        elif path.endswith((".zip", ".tar.gz", ".tgz", ".tar")):
            self.links[url] = "archive_candidate"
        elif not href.startswith("#"):
            self.anchor = url
            self.label = [dict(attrs).get("aria-label") or ""]

    def handle_data(self, data):
        if self.anchor:
            self.label.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor:
            if SUPPLEMENT_LABEL.search(" ".join(self.label)):
                self.supplements.add(self.anchor)
            self.anchor = None


def inspect_page(url):
    try:
        with urlopen(url, timeout=12) as response:
            page = response.url
            if response.headers.get_content_type() not in {"text/html", "application/xhtml+xml"}:
                filename = response.headers.get_filename()
                parser = ArtifactLinks(page)
                if filename:
                    parser.handle_starttag("a", [("href", filename)])
                kind = next(iter(parser.links.values()), None)
                return {"url": url, "page": page, "status": "artifact_candidate" if kind else "unsupported_content",
                        "links": {page: kind} if kind else {}, "filename": filename}
            raw = response.read(PAGE_LIMIT + 1)
            if len(raw) > PAGE_LIMIT:
                raise ValueError("landing page exceeds size limit")
            parser = ArtifactLinks(page)
            parser.feed(raw.decode(response.headers.get_content_charset() or "utf-8", errors="replace"))
        return {"url": url, "page": page, "status": "inspected", "links": parser.links,
                "supplement_pages": sorted(parser.supplements)}
    except (OSError, ValueError, LookupError) as error:
        return {"url": url, "status": "inspection_failed", "error": str(error), "links": {}}


def resolve(queue_path, output, limit):
    raw = queue_path.read_bytes()
    queue = json.loads(raw)
    fingerprint = sha256(raw).hexdigest()
    state = {"queue_sha256": fingerprint, "publications": {}}
    if output.exists():
        state = json.loads(output.read_bytes())
        if state["queue_sha256"] != fingerprint:
            raise ValueError("saved resolution report is for a different queue")
    for publication in queue["publications"][:limit]:
        key = publication["identifier"]
        previous = state["publications"].get(key, {})
        urls = list(publication["urls"])
        if key.startswith("10."):
            urls.insert(0, f"https://doi.org/{key}")
        pending = dict.fromkeys(urls)
        while pending:
            url = next(iter(pending))
            parent = pending.pop(url)
            if urlsplit(url).scheme != "https":
                continue
            result = previous.get(url)
            if result is None or result["status"] == "inspection_failed":
                result = inspect_page(url)
                sleep(1)
            state["publications"].setdefault(key, {})[url] = result
            if parent is None:
                for child in result.get("supplement_pages", [])[:5]:
                    if child not in urls:
                        pending.setdefault(child, url)
            else:
                state["publications"][key][url] = {**result, "linked_from": parent}
            write_inventory(output, state)
    write_inventory(output, state)
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("queue", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=positive_int, default=10, help="number of leading publications to inspect")
    args = parser.parse_args()
    try:
        resolve(args.queue, args.output, args.limit)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()

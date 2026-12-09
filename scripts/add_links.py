#!/usr/bin/env python3
"""
add_links.py - append job URLs to apply.txt safely.

Used for links found by web search rather than by the APIs in jobfind.py.
Reads URLs from stdin or from --url, then:
  * keeps only http(s) URLs
  * strips tracking parameters
  * drops anything already in apply.txt
  * drops obvious course / learning pages by URL
  * drops job-board search pages that are not a single posting

    printf '%s\n' https://... https://... | python3 add_links.py -o apply.txt
"""

from __future__ import annotations

import argparse
import re
import sys
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from filters import COURSE_COMPANY  # noqa: E402

# A single posting has an identifier in its path. These are listing/search pages.
NOT_A_POSTING = [
    r"/jobs/?$", r"/careers/?$", r"/search\b", r"[?&]q=", r"[?&]keywords=",
    r"/jobs/search", r"/browse\b", r"/category/", r"/sitemap", r"\.xml$",
    r"linkedin\.com/jobs/search", r"indeed\.[a-z.]+/jobs\?",
    r"glassdoor\.[a-z.]+/Job/", r"/job-search", r"/vacancies/?$",
    r"google\.com/search", r"bing\.com/search", r"duckduckgo\.com",
]

COURSE_URL = [
    r"/course", r"/courses/", r"/bootcamp", r"/training/", r"/academy/",
    r"/certification", r"/weiterbildung", r"/umschulung", r"/ausbildung",
    r"/studium", r"/opleiding", r"/formation", r"/learn/", r"/curriculum",
    r"/tuition", r"/enrol", r"/masterclass", r"/webinar",
]

DROP_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_content",
               "utm_term", "ref", "refsrc", "source", "src", "gh_src",
               "lever-source", "trk", "trackingid", "originalsubdomain"}


def canonical(url):
    parts = urllib.parse.urlsplit(url.strip())
    kept = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query)
            if k.lower() not in DROP_PARAMS]
    return urllib.parse.urlunsplit((
        parts.scheme, parts.netloc.lower(), parts.path.rstrip("/"),
        urllib.parse.urlencode(kept), ""))


def check(url):
    """Return a rejection reason, or None if the URL is acceptable."""
    if not url.startswith(("http://", "https://")):
        return "not an http(s) URL"
    low = url.lower()
    for pat in COURSE_URL:
        if re.search(pat, low):
            return f"looks like a course page ({pat})"
    for seller in COURSE_COMPANY:
        if seller.replace(" ", "") in low.replace("-", "").replace(".", ""):
            return f"course provider ({seller.strip()})"
    for pat in NOT_A_POSTING:
        if re.search(pat, low):
            return "a search or listing page, not a single posting"
    return None


def _append_detail(out, label, urls, titles):
    """Mirror the added links into the review table, if there is one."""
    detail = out.with_name(out.stem + "_detail.tsv")
    if not detail.exists():
        return
    rows = []
    for url, title in zip(urls, titles):
        rows.append("\t".join(["", title or "(added by hand)", "", "", "",
                                label or "web-search", "", url]))
    with detail.open("a") as f:
        f.write("\n".join(rows) + "\n")
    print(f"  mirrored {len(rows)} row(s) into {detail.name}")


def main(argv=None):
    p = argparse.ArgumentParser(description="Append job URLs to apply.txt safely.")
    p.add_argument("-o", "--output", default="apply.txt")
    p.add_argument("--url", action="append", default=[],
                   help="a URL to add (repeatable); otherwise read stdin")
    p.add_argument("--label",
                   help="write a '# ...' header line above the block of links "
                        "being added, to mark where they came from and how "
                        "much they can be trusted")
    p.add_argument("--title", action="append", default=[],
                   help="a one-line description for the URL in the same "
                        "position (repeatable); written to the review table")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args(argv)

    urls = list(args.url)
    if not urls:
        urls = [line.strip() for line in sys.stdin if line.strip()]

    out = Path(args.output).expanduser()
    existing = []
    seen = set()
    if out.exists():
        for line in out.read_text().splitlines():
            line = line.strip()
            if not line:
                continue
            existing.append(line)
            if not line.startswith("#"):   # '#' lines are labels, not links
                seen.add(canonical(line))

    titles = list(args.title)
    added, skipped, added_titles = [], [], []
    for i, raw in enumerate(urls):
        url = raw.strip().strip("<>\"'),.")
        reason = check(url)
        if reason:
            skipped.append((url, reason))
            continue
        key = canonical(url)
        if key in seen:
            skipped.append((url, "already in apply.txt"))
            continue
        seen.add(key)
        added.append(key)
        added_titles.append(titles[i] if i < len(titles) else "")

    block = ([f"# {args.label}"] if args.label and added else []) + added
    if not args.dry_run and added:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(existing + block) + "\n")
        _append_detail(out, args.label, added, added_titles)

    print(f"added {len(added)}, skipped {len(skipped)} "
          f"({len(existing) + len(added)} rows total in {out})")
    for url, reason in skipped:
        print(f"  skipped: {reason}: {url[:90]}")
    for url in added:
        print(f"  added: {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

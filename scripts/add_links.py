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
import json
import re
import sys
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from filters import COURSE_COMPANY  # noqa: E402
from scoring import score_job  # noqa: E402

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


def _load_profile(path):
    if path:
        return json.loads(Path(path).expanduser().read_text())
    default = HERE.parent / "config" / "profile.json"
    if default.exists():
        return json.loads(default.read_text())
    return None


def _score_title(title, profile):
    """Score a hand-added link from its title alone.

    There is no body to read: these links come from boards that refuse
    automated requests. So the skill and language parts of the score cannot be
    computed, and the number is systematically lower than one the engine
    produces for the same job. It is comparable with other title-only scores,
    not with the engine's. The source column says so.
    """
    if not profile or not title:
        return "", ""
    score, detail = score_job({"title": title, "description": "",
                               "company": "", "location": ""},
                              profile, require_title_match=False)
    if score is None:
        return "", f"not scored: {detail.get('reject', 'rejected')}"
    matched = ",".join(detail["title_roles"][:6])
    return f"{score:.1f}", matched


def _append_detail(out, label, urls, meta, profile):
    """Mirror the added links into the review table, if there is one."""
    detail = out.with_name(out.stem + "_detail.tsv")
    if not detail.exists():
        return
    tag = "web-unverified(title-score)" if label else "web-search(title-score)"
    rows, unscored = [], 0
    for url, m in zip(urls, meta):
        score, matched = _score_title(m["title"], profile)
        if not score:
            unscored += 1
        rows.append("\t".join([
            score, m["title"] or "(added by hand)", m["company"],
            m["country"], m["location"], tag, matched, url, "",
            # no posting body was fetched for a hand-added link, so its
            # work authorisation was never checked - which is not the same
            # as a posting that was read and said nothing
            "not-checked", ""]))
    with detail.open("a") as f:
        f.write("\n".join(rows) + "\n")
    print(f"  mirrored {len(rows)} row(s) into {detail.name}"
          + (f" ({unscored} could not be scored)" if unscored else ""))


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
                   help="the job title for the URL in the same position "
                        "(repeatable); written to the review table and scored")
    p.add_argument("--company", action="append", default=[],
                   help="the employer, per URL (repeatable)")
    p.add_argument("--country", action="append", default=[],
                   help="the country, per URL (repeatable)")
    p.add_argument("--location", action="append", default=[],
                   help="city, and anything worth knowing such as a closing "
                        "date or a right-to-work condition (repeatable)")
    p.add_argument("--profile",
                   help="profile.json to score the titles against "
                        "(default: the plugin's config/profile.json)")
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

    def at(lst, i):
        return lst[i] if i < len(lst) else ""

    added, skipped, added_meta = [], [], []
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
        added_meta.append({"title": at(args.title, i),
                           "company": at(args.company, i),
                           "country": at(args.country, i),
                           "location": at(args.location, i)})

    block = ([f"# {args.label}"] if args.label and added else []) + added
    if not args.dry_run and added:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(existing + block) + "\n")
        _append_detail(out, args.label, added, added_meta,
                       _load_profile(args.profile))

    print(f"added {len(added)}, skipped {len(skipped)} "
          f"({len(existing) + len(added)} rows total in {out})")
    for url, reason in skipped:
        print(f"  skipped: {reason}: {url[:90]}")
    for url in added:
        print(f"  added: {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

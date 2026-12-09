#!/usr/bin/env python3
"""
jobfind.py - find EU/EEA job openings matching a CV profile and write them to apply.txt.

Runs with no credentials. Optional extra coverage if these env vars are set:
    ADZUNA_APP_ID / ADZUNA_APP_KEY   free key: https://developer.adzuna.com
    JOOBLE_API_KEY                   free key: https://jooble.org/api/about

PRIVACY: only generic role keywords ("data analyst", "data engineer") are sent to
the job boards. Your name, email, phone number and CV text are never transmitted.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent import futures
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Keep sibling imports working under `python3 -I`, which does not add the
# script's own directory to sys.path.
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import filters  # noqa: E402
import geo  # noqa: E402
import language  # noqa: E402
from scoring import score_job, strip_html  # noqa: E402
from work_auth import work_auth_findings, work_auth_label  # noqa: E402

PLUGIN_ROOT = HERE.parent
UA = "eu-job-finder/1.0 (+personal job search; contact via the site you are reading)"
TIMEOUT = 45

CREDENTIALS_FILE = (Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
                    / "eu-job-finder" / "credentials.env")


def load_credentials(path=CREDENTIALS_FILE):
    """Read KEY=value lines into the environment without overriding real env vars.

    Kept outside the repository so credentials are never committed. Parsed
    directly rather than sourced, so nothing in the file is ever executed.
    """
    try:
        text = Path(path).read_text()
    except (OSError, ValueError):
        return []
    loaded = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'\"")
        if key and value and not os.environ.get(key):
            os.environ[key] = value
            loaded.append(key)
    return loaded


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #
def _certifi_path():
    try:
        import certifi
        return certifi.where()
    except Exception:  # noqa: BLE001
        return None


def _ssl_contexts():
    """Verifying SSL contexts to try, best candidate first.

    Trust stores differ by interpreter: framework builds of Python ship with an
    empty one until "Install Certificates.command" is run, while a virtualenv
    carrying certifi uses a bundle that excludes any root an administrator
    added to the system keychain. The system bundle therefore comes first - it
    is what curl uses and it includes locally added roots - with certifi next
    for interpreters that have no system bundle. Verification stays on in every
    case; only the list of trusted roots varies.
    """
    contexts = []
    seen = set()
    for cafile in (
        os.environ.get("SSL_CERT_FILE"),
        "/etc/ssl/cert.pem",
        "/private/etc/ssl/cert.pem",
        _certifi_path(),
        "/usr/local/etc/openssl/cert.pem",
        "/opt/homebrew/etc/ca-certificates/cert.pem",
    ):
        if not cafile or cafile in seen or not Path(cafile).exists():
            continue
        seen.add(cafile)
        try:
            contexts.append((cafile, ssl.create_default_context(cafile=cafile)))
        except Exception:  # noqa: BLE001
            continue
    contexts.append(("python default", ssl.create_default_context()))
    return contexts


SSL_CONTEXTS = _ssl_contexts()
SSL_CTX = SSL_CONTEXTS[0][1]


def http_json(url, data=None, headers=None, retries=2):
    req_headers = {"User-Agent": UA, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        req_headers["Content-Type"] = "application/json"

    global SSL_CTX
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=body, headers=req_headers)
            with urllib.request.urlopen(req, timeout=TIMEOUT, context=SSL_CTX) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.URLError as exc:
            last = exc
            if isinstance(getattr(exc, "reason", None), ssl.SSLError) or \
                    isinstance(exc, ssl.SSLError):
                # The active trust store does not verify this host. Try the
                # others once, and keep the one that works for later calls.
                for name, ctx in SSL_CONTEXTS:
                    if ctx is SSL_CTX:
                        continue
                    try:
                        req = urllib.request.Request(url, data=body, headers=req_headers)
                        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx) as resp:
                            data = json.loads(resp.read().decode("utf-8", "replace"))
                        SSL_CTX = ctx
                        return data
                    except Exception:  # noqa: BLE001
                        continue
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
        except Exception as exc:  # noqa: BLE001 - any failure means "skip this source"
            last = exc
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{type(last).__name__}: {last}")


# Arbeitnow runs one national domain per market; the domain is a reliable
# country hint when the location string itself names only a small town.
ARBEITNOW_DOMAIN_COUNTRY = {
    ".co.uk": "united kingdom", ".uk": "united kingdom",
    ".de": "germany", ".nl": "netherlands", ".fr": "france",
    ".ch": "switzerland", ".at": "austria", ".be": "belgium",
    ".es": "spain", ".it": "italy", ".pl": "poland", ".se": "sweden",
    ".dk": "denmark", ".no": "norway", ".fi": "finland", ".ie": "ireland",
    ".pt": "portugal", ".cz": "czechia", ".sk": "slovakia", ".si": "slovenia",
    ".gr": "greece", ".ro": "romania", ".hu": "hungary", ".bg": "bulgaria",
    ".hr": "croatia", ".lt": "lithuania", ".lv": "latvia", ".ee": "estonia",
    ".lu": "luxembourg", ".rs": "serbia", ".tr": "turkey",
    # .com is the original German board, so it is checked last.
    ".com": "germany",
}


def arbeitnow_country(url):
    try:
        host = urllib.parse.urlsplit(url).netloc.lower()
    except ValueError:
        return None
    for suffix in sorted(ARBEITNOW_DOMAIN_COUNTRY, key=len, reverse=True):
        if host.endswith(suffix):
            return ARBEITNOW_DOMAIN_COUNTRY[suffix]
    return None


def norm(source, company, title, location, url, description="", remote=False,
         posted=None, salary=None, country_hint=None):
    return {
        "source": source,
        "company": (company or "").strip(),
        "title": (title or "").strip(),
        "location": (location or "").strip(),
        "url": (url or "").strip(),
        "description": description or "",
        "remote": bool(remote),
        "posted": posted,
        "salary": salary,
        "country_hint": country_hint,
    }


# --------------------------------------------------------------------------- #
# Aggregator sources
# --------------------------------------------------------------------------- #
def fetch_arbeitnow(cfg, log):
    out = []
    base = cfg["url"]
    pages = int(cfg.get("max_pages", 8))
    for page in range(1, pages + 1):
        try:
            data = http_json(f"{base}?page={page}")
        except RuntimeError as exc:
            log(f"  arbeitnow page {page} failed: {exc}")
            break
        rows = data.get("data") or []
        if not rows:
            break
        for j in rows:
            url = j.get("url")
            out.append(norm(
                "arbeitnow", j.get("company_name"), j.get("title"),
                j.get("location"), url, j.get("description", ""),
                str(j.get("remote")).lower() == "true", j.get("created_at"),
                country_hint=arbeitnow_country(url),
            ))
        if not (data.get("links") or {}).get("next"):
            break
        time.sleep(0.6)  # the operator asks that this free API not be hammered
    return out


def fetch_remotive(cfg, log):
    data = http_json(cfg["url"])
    return [
        norm("remotive", j.get("company_name"), j.get("title"),
             j.get("candidate_required_location"), j.get("url"),
             j.get("description", ""), True, j.get("publication_date"),
             j.get("salary"))
        for j in data.get("jobs", [])
    ]


def fetch_jobicy(cfg, log):
    data = http_json(cfg["url"])
    return [
        norm("jobicy", j.get("companyName"), j.get("jobTitle"), j.get("jobGeo"),
             j.get("url"), j.get("jobDescription") or j.get("jobExcerpt", ""),
             True, j.get("pubDate"), j.get("annualSalaryMin"))
        for j in data.get("jobs", [])
    ]


def fetch_himalayas(cfg, log):
    data = http_json(cfg["url"])
    out = []
    for j in data.get("jobs", []):
        restrictions = j.get("locationRestrictions") or []
        loc = ", ".join(restrictions) if restrictions else "Worldwide"
        out.append(norm(
            "himalayas", j.get("companyName"), j.get("title"), loc,
            j.get("applicationLink") or j.get("guid"), j.get("description", ""),
            True, j.get("pubDate"), j.get("minSalary"),
        ))
    return out


ADZUNA_COUNTRY = {
    "gb": "united kingdom", "de": "germany", "fr": "france",
    "nl": "netherlands", "it": "italy", "es": "spain", "pl": "poland",
    "at": "austria", "be": "belgium", "ch": "switzerland",
}


def fetch_jobtech(cfg, log, queries):
    """Platsbanken, Sweden's official national job bank. Free, no credentials.

    One request per role keyword, since the API is a keyword search rather than
    a feed. Paged through `offset` until the result set is exhausted.
    """
    out = []
    seen_ids = set()
    per_page = 100
    max_pages = int(cfg.get("max_pages_per_query", 3))
    for q in queries:
        for page in range(max_pages):
            params = urllib.parse.urlencode({
                "q": q, "limit": per_page, "offset": page * per_page,
            })
            try:
                data = http_json(f"{cfg['url']}?{params}")
            except RuntimeError as exc:
                log(f"  jobtech {q!r} page {page + 1} failed: {exc}")
                break
            hits = data.get("hits") or []
            if not hits:
                break
            for j in hits:
                jid = j.get("id")
                if jid in seen_ids:
                    continue
                seen_ids.add(jid)
                addr = j.get("workplace_address") or {}
                loc = ", ".join(x for x in (
                    addr.get("municipality"), addr.get("region"),
                    addr.get("country") or "Sweden") if x)
                apply_url = ((j.get("application_details") or {}).get("url")
                             or j.get("webpage_url"))
                out.append(norm(
                    "jobtech-se", (j.get("employer") or {}).get("name"),
                    j.get("headline"), loc, apply_url,
                    (j.get("description") or {}).get("text", ""),
                    bool(j.get("remote_work")), j.get("publication_date"),
                    country_hint="sweden",
                ))
            if len(hits) < per_page:
                break
            time.sleep(0.3)
    return out


def fetch_adzuna(cfg, log, queries):
    app_id = os.environ.get("ADZUNA_APP_ID")
    app_key = os.environ.get("ADZUNA_APP_KEY")
    if not (app_id and app_key):
        log("  adzuna skipped (set ADZUNA_APP_ID and ADZUNA_APP_KEY to enable)")
        return []
    out = []
    for country in cfg.get("countries", []):
        for q in queries:
            params = urllib.parse.urlencode({
                "app_id": app_id, "app_key": app_key, "results_per_page": 50,
                "what": q, "max_days_old": 30, "content-type": "application/json",
            })
            url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1?{params}"
            try:
                data = http_json(url)
            except RuntimeError as exc:
                log(f"  adzuna {country}/{q!r} failed: {exc}")
                continue
            for j in data.get("results", []):
                out.append(norm(
                    "adzuna", (j.get("company") or {}).get("display_name"),
                    j.get("title"), (j.get("location") or {}).get("display_name"),
                    j.get("redirect_url"), j.get("description", ""), False,
                    j.get("created"), j.get("salary_min"),
                    country_hint=ADZUNA_COUNTRY.get(country),
                ))
            time.sleep(0.4)
    return out


def fetch_jooble(cfg, log, queries):
    key = os.environ.get("JOOBLE_API_KEY")
    if not key:
        log("  jooble skipped (set JOOBLE_API_KEY to enable)")
        return []
    out = []
    country_names = {
        "uk": "United Kingdom", "de": "Germany", "fr": "France",
        "nl": "Netherlands", "es": "Spain", "it": "Italy", "pl": "Poland",
        "se": "Sweden", "no": "Norway", "dk": "Denmark", "fi": "Finland",
        "ie": "Ireland", "ch": "Switzerland", "at": "Austria",
        "cz": "Czechia", "sk": "Slovakia", "si": "Slovenia", "pt": "Portugal",
        "ro": "Romania", "hu": "Hungary", "gr": "Greece",
    }
    for code in cfg.get("countries", []):
        for q in queries:
            try:
                data = http_json(
                    f"https://jooble.org/api/{key}",
                    data={"keywords": q, "location": country_names.get(code, code)},
                )
            except RuntimeError as exc:
                log(f"  jooble {code}/{q!r} failed: {exc}")
                continue
            for j in data.get("jobs", []):
                loc = j.get("location") or country_names.get(code, "")
                if country_names.get(code, "").lower() not in loc.lower():
                    loc = f"{loc}, {country_names.get(code, '')}"
                out.append(norm(
                    "jooble", j.get("company"), j.get("title"), loc,
                    j.get("link"), j.get("snippet", ""), False, j.get("updated"),
                    j.get("salary"),
                    country_hint=country_names.get(code, "").lower() or None,
                ))
            time.sleep(0.4)
    return out


# --------------------------------------------------------------------------- #
# Company ATS boards (public, no credentials)
# --------------------------------------------------------------------------- #
def fetch_greenhouse(slug, log):
    data = http_json(
        f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
    out = []
    for j in data.get("jobs", []):
        offices = [o.get("name", "") for o in (j.get("offices") or [])]
        loc = (j.get("location") or {}).get("name") or ", ".join(offices)
        out.append(norm(
            f"greenhouse:{slug}", slug, j.get("title"), loc,
            j.get("absolute_url"), j.get("content", ""), False,
            j.get("updated_at"),
        ))
    return out


def fetch_lever(slug, log):
    data = http_json(f"https://api.lever.co/v0/postings/{slug}?mode=json")
    out = []
    for j in data if isinstance(data, list) else []:
        cat = j.get("categories") or {}
        out.append(norm(
            f"lever:{slug}", slug, j.get("text"), cat.get("location"),
            j.get("hostedUrl"), j.get("descriptionPlain")
            or j.get("additionalPlain", ""), cat.get("commitment") == "Remote",
            j.get("createdAt"),
        ))
    return out


def fetch_ashby(slug, log):
    data = http_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
    out = []
    for j in data.get("jobs", []):
        out.append(norm(
            f"ashby:{slug}", j.get("organizationName") or slug, j.get("title"),
            j.get("location") or ", ".join(
                a.get("location", "") for a in (j.get("secondaryLocations") or [])),
            j.get("jobUrl") or j.get("applyUrl"),
            j.get("descriptionPlain") or j.get("descriptionHtml", ""),
            bool(j.get("isRemote")), j.get("publishedAt"),
        ))
    return out


ATS_FETCHERS = {
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "ashby": fetch_ashby,
}


# --------------------------------------------------------------------------- #
# Pipeline
# --------------------------------------------------------------------------- #
def canonical_url(url):
    """Strip tracking noise so the same posting is not written twice."""
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return url
    drop = {"utm_source", "utm_medium", "utm_campaign", "utm_content",
            "utm_term", "ref", "source", "src", "gh_src", "lever-source"}
    kept = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query)
            if k.lower() not in drop]
    path = parts.path.rstrip("/")
    return urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc.lower(), path,
         urllib.parse.urlencode(kept), ""))


def collect(sources, log, queries, only=None, max_pages=None):
    jobs = []
    stats = {}
    agg = sources.get("aggregators", {})
    handlers = {
        "arbeitnow": lambda c: fetch_arbeitnow(c, log),
        "remotive": lambda c: fetch_remotive(c, log),
        "jobicy": lambda c: fetch_jobicy(c, log),
        "himalayas": lambda c: fetch_himalayas(c, log),
        "jobtech": lambda c: fetch_jobtech(c, log, queries),
        "adzuna": lambda c: fetch_adzuna(c, log, queries),
        "jooble": lambda c: fetch_jooble(c, log, queries),
    }
    for name, cfg in agg.items():
        if name.startswith("_") or not cfg.get("enabled", True):
            continue
        if only and name not in only:
            continue
        if name == "arbeitnow" and max_pages:
            cfg = dict(cfg, max_pages=max_pages)
        log(f"  fetching {name} ...")
        try:
            got = handlers[name](cfg)
        except Exception as exc:  # noqa: BLE001
            log(f"  {name} FAILED: {type(exc).__name__}: {exc}")
            stats[name] = 0
            continue
        stats[name] = len(got)
        jobs.extend(got)
        log(f"    {len(got)} postings")

    ats = sources.get("ats_boards", {})
    targets = []
    for provider, slugs in ats.items():
        if provider.startswith("_"):
            continue
        if only and provider not in only and "ats" not in (only or []):
            continue
        fetcher = ATS_FETCHERS.get(provider)
        if not fetcher:
            continue
        targets.extend((provider, slug, fetcher) for slug in slugs)

    if targets:
        log(f"  fetching {len(targets)} ATS boards ...")

        def one(task):
            provider, slug, fetcher = task
            try:
                return provider, slug, fetcher(slug, log), None
            except Exception as exc:  # noqa: BLE001
                return provider, slug, [], f"{type(exc).__name__}"

        # Each board is a different host, so a modest pool is polite and still
        # turns ~45s of serial requests into a few seconds.
        with futures.ThreadPoolExecutor(max_workers=8) as pool:
            for provider, slug, got, err in pool.map(one, targets):
                if err:
                    log(f"    {provider}:{slug} failed: {err}")
                    continue
                stats[f"{provider}:{slug}"] = len(got)
                jobs.extend(got)

        for provider in {p for p, _, _ in targets}:
            n = sum(v for k, v in stats.items() if k.startswith(provider + ":"))
            log(f"    {provider}: {n} postings")
    return jobs, stats


def search(args, log):
    """Run the whole pipeline and return the results without writing anything.

    Returns a dict with: ok, error, profile, counts, kept, rejected_samples.
    """
    loaded = load_credentials()
    if loaded:
        log(f"credentials: loaded {', '.join(loaded)} from {CREDENTIALS_FILE}")

    sources = json.loads((HERE / "sources.json").read_text())
    profile_path = Path(args.profile) if args.profile else PLUGIN_ROOT / "config" / "profile.json"

    # The CV is the origin point: given one, (re)build the profile from it first
    # so the search always reflects the current CV.
    if args.cv:
        cmd = [sys.executable, "-I", str(HERE / "extract_profile.py"),
               str(Path(args.cv).expanduser())]
        if args.cover_letter:
            cmd.append(str(Path(args.cover_letter).expanduser()))
        cmd += ["-o", str(profile_path)]
        for lang in (args.penalise_language or []):
            cmd += ["--penalise-language", lang]
        log(f"building profile from CV: {Path(args.cv).name}")
        import subprocess
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            return {"ok": False, "error": (res.stdout + res.stderr).strip()}
        log("  " + (res.stdout.strip().replace("\n", "\n  ")))

    if not profile_path.exists():
        return {"ok": False, "error": (
            f"no profile at {profile_path}. The CV is the starting point. Either:\n"
            f"  python3 -I {HERE / 'jobfind.py'} --cv <cv-file> [--cover-letter <file>]\n"
            f"or build the profile once, then re-run:\n"
            f"  python3 -I {HERE / 'extract_profile.py'} <cv-file> [cover-letter]")}
    profile = json.loads(profile_path.read_text())
    queries = profile.get("search_queries") or ["data analyst", "data scientist"]
    min_score = args.min_score if args.min_score is not None else profile.get("min_score", 14)
    languages_known = ({} if args.ignore_language_barrier
                       else profile.get("languages_known") or {})
    level = args.level or profile.get("experience_level", "entry")
    max_years = (args.max_years if args.max_years is not None
                 else profile.get("max_years_experience", 1))
    authorized = _authorized_countries(profile)
    needs_later = bool(profile.get("needs_sponsorship_later"))
    if args.work_auth is None:
        args.work_auth = profile.get("work_auth_action", "flag")

    log(f"profile: {profile.get('label', profile_path.name)}")
    if authorized is None:
        log("work authorisation: not set in the profile - postings will be "
            "labelled, none dropped")
    else:
        log(f"work authorisation: may already work in "
            f"{', '.join(sorted(authorized)) or '(nowhere recorded)'}"
            + ("; will need sponsoring later, so employers who say they "
               "never sponsor are marked time-limited" if needs_later else "")
            + f"; postings that rule you out will be "
              f"{'dropped' if args.work_auth == 'drop' else 'labelled'}")
    if profile.get("cv_source"):
        log(f"built from: {profile['cv_source']}")
    log(f"zone: {args.zone}   min score: {min_score}")
    log(f"level: {level} (max {max_years} years of experience demanded)")
    if languages_known:
        log("languages: " + ", ".join(
            f"{k} {str(v).upper()}" for k, v in languages_known.items()))
    else:
        log("languages: no language filter (none configured)")
    log("collecting postings")

    jobs, stats = collect(sources, log, queries, only=args.source or None,
                          max_pages=args.max_pages)
    log(f"\n{len(jobs)} postings collected; filtering")

    counts = {"total": len(jobs), "dup": 0, "geo": 0, "junk": 0,
              "too_senior": 0, "language": 0, "off_target": 0,
              "low_score": 0, "work_auth_flagged": 0,
              "work_auth_dropped": 0, "kept": 0}
    seen = set()
    kept = []
    rejected_samples = {}

    for job in jobs:
        if not job["url"]:
            counts["junk"] += 1
            continue
        key = canonical_url(job["url"])
        dkey = (job["company"].lower(), job["title"].lower())
        if key in seen or dkey in seen:
            counts["dup"] += 1
            continue
        seen.add(key)
        seen.add(dkey)

        loc_text = f"{job['location']} {'remote' if job['remote'] else ''}"
        ok, country, why = geo.classify(
            loc_text, zone=args.zone,
            allow_global_remote=args.include_global_remote,
            keep_unknown=args.keep_unknown_location,
            country_hint=job.get("country_hint"))
        if not ok:
            counts["geo"] += 1
            rejected_samples.setdefault("geo", []).append(f"{job['title']} @ {job['location']} ({why})")
            continue
        job["country"] = country

        reason = filters.reject_reason(job, allow_student_jobs=args.allow_student_jobs)
        if reason:
            counts["junk"] += 1
            rejected_samples.setdefault("junk", []).append(f"{job['title']} ({reason})")
            continue

        reason = filters.seniority_reject_reason(job, level=level,
                                                 max_years=max_years)
        if reason:
            counts["too_senior"] += 1
            rejected_samples.setdefault("too_senior", []).append(
                f"{job['title']} ({reason})")
            continue

        if languages_known:
            reason = language.reject_reason(job, languages_known)
            if reason:
                counts["language"] += 1
                rejected_samples.setdefault("language", []).append(
                    f"{job['title']} ({reason})")
                continue

        score, detail = score_job(job, profile,
                                  require_title_match=not args.no_require_title)
        if score is None:
            counts["off_target"] += 1
            continue
        if score < min_score:
            counts["low_score"] += 1
            continue

        job["score"] = score
        job["detail"] = detail
        job["canonical"] = key

        # What the posting says about work authorisation. This is recorded
        # for every job; it only removes one when the profile says where
        # the candidate may work and the posting rules that out.
        job["work_auth"] = work_auth_label(job.get("description", ""))
        job["work_auth_evidence"] = work_auth_findings(job.get("description", ""))
        job["work_auth_fit"] = _work_auth_fit(job, authorized, needs_later)
        if job["work_auth_fit"] == "blocked":
            counts["work_auth_flagged"] += 1
            rejected_samples.setdefault("work_auth", []).append(
                f"{job['title']} ({job['work_auth']}: "
                f"{job['work_auth_evidence'][0][1][:110]})")
            if args.work_auth == "drop":
                counts["work_auth_dropped"] += 1
                continue

        kept.append(job)

    kept.sort(key=lambda j: (-j["score"], j["company"]))
    if args.limit:
        kept = kept[: args.limit]
    counts["kept"] = len(kept)

    log("\nfilter results")
    for k in ("total", "dup", "geo", "junk", "too_senior", "language",
              "off_target", "low_score", "work_auth_flagged",
              "work_auth_dropped", "kept"):
        log(f"  {k:12} {counts[k]}")

    if args.explain:
        for bucket, items in rejected_samples.items():
            log(f"\nsample rejects - {bucket}")
            for s in items[:12]:
                log(f"  - {s}")

    return {"ok": True, "error": None, "profile": profile, "counts": counts,
            "kept": kept, "rejected_samples": rejected_samples,
            "profile_path": str(profile_path)}


def _auth_quote(job):
    """The posting's own words about work authorisation, for the table.

    The label alone asks the reader to take the engine's word for it; the
    quote lets them judge it, which matters because 91 of these postings
    say nothing at all and "silent" is not the same as "no permit needed".
    """
    findings = job.get("work_auth_evidence") or []
    if job.get("work_auth") == "sponsorship-unclear":
        # both halves, so the reader can see what the posting actually says
        parts = [e for k, e in findings if k == "sponsorship"]
        parts += [e for k, e in findings if k in ("no_sponsorship", "local_auth")]
        quote = "  ||  ".join(parts[:2])
    else:
        ordered = ([e for k, e in findings
                    if k in ("no_sponsorship", "local_auth")]
                   + [e for _, e in findings])
        quote = ordered[0] if ordered else ""
    return re.sub(r"\s+", " ", quote)[:400]


def _work_auth_fit(job, authorized, needs_later):
    """How a posting's work-authorisation wording lands for this person.

    Separate from work_auth on purpose: that column says what the posting
    says, this one says what it means for the reader, and conflating the
    two is how a plain "right to work required" gets read as a refusal.

      blocked          needs authorisation the profile does not claim - or
                       demands somebody who will never need sponsoring,
                       which a time-limited permit cannot satisfy at all
      time-limited     can be taken now, but this employer says it will not
                       sponsor, so the job cannot outlast the permit
      check            the posting says both things, or demands a
                       nationality - only the reader can settle it
      permit-unstated  in a country the profile does not cover, and the
                       posting says nothing either way - the common case,
                       and the reason silence must not be reported as
                       "ok": somebody with the right to work in one
                       country still needs a permit for the next one
      ok               no obstacle for this reader
      ""               no body was fetched, or nothing is known of the
                       reader's right to work
    """
    label = job.get("work_auth") or ""
    if authorized is None:
        if not label:
            return ""
        return "ok" if label == "sponsors-visa" else "check"
    here = (job.get("country") or "").strip().lower() in authorized
    if label == "no-future-sponsorship":
        return "blocked" if (needs_later or not here) else "ok"
    if label in ("no-sponsorship", "needs-own-permit") and not here:
        return "blocked"
    if label == "no-sponsorship" and needs_later:
        return "time-limited"
    if label == "sponsorship-unclear":
        return "check"
    if label == "needs-nationality":
        # no employer can sponsor a passport and only the reader knows
        # whether they hold one, so this is never dropped on a guess
        return "check"
    if label == "sponsors-visa":
        return "ok"
    return "ok" if here else "permit-unstated"


def _authorized_countries(profile):
    """Countries the candidate may already work in, from the profile.

    profile["work_authorization"] holds zone names from geo.ZONES ("eu",
    "eea", "eu+uk") and/or country names. Absent or empty means the engine
    knows of no right to work and only labels postings, never drops them -
    which is also what it does when the field is missing, because guessing
    somebody's immigration status the wrong way either buries good jobs or
    hides a hard requirement.
    """
    if "work_authorization" not in profile:
        return None
    entries = profile.get("work_authorization") or []
    if isinstance(entries, str):
        entries = [entries]
    countries = set()
    for entry in entries:
        key = str(entry).strip().lower()
        if key in geo.ZONES:
            countries |= geo.ZONES[key]
        elif key:
            countries.add(key)
    return countries


DETAIL_HEADER = ("score\ttitle\tcompany\tcountry\tlocation\tsource\tmatched"
                 "\turl\tfit\twork_auth\twork_auth_said\n")


def write_output(args, kept, log):
    """Write apply.txt and the review table. Returns a summary dict."""
    out_path = Path(args.output).expanduser()
    detail_path = out_path.with_name(out_path.stem + "_detail.tsv")

    # apply.txt is two sections: the engine's own links, then - below a
    # '# ...' label written by add_links.py - links added by hand. The
    # engine did not find those and will not find them again, so they are
    # carried across every run, and they must stay BELOW the label: an
    # engine link written under it would read as unverified when it is not.
    existing = []
    existing_set = set()
    labelled = []
    if out_path.exists():
        lines_in = [ln.strip() for ln in out_path.read_text().splitlines()]
        cut = next((i for i, ln in enumerate(lines_in)
                    if ln.startswith("#")), None)
        head = lines_in if cut is None else lines_in[:cut]
        labelled = [] if cut is None else [ln for ln in lines_in[cut:] if ln]
        if args.mode == "append":
            for line in head:
                if line:
                    existing.append(line)
                    existing_set.add(canonical_url(line))

    new_rows = [j for j in kept if j["canonical"] not in existing_set]

    if args.dry_run:
        log(f"\n[dry run] would write {len(new_rows)} new links to {out_path}")
        for j in new_rows[:25]:
            log(f"  {j['score']:6.1f}  {j['title'][:52]:54} {j['company'][:18]:20} "
                f"{j['country'][:16]:18} {j['url']}")
        return {"dry_run": True, "new": len(new_rows), "total": len(existing),
                "apply_path": str(out_path), "detail_path": None}

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if args.mode == "append":
        lines = existing + [j["canonical"] for j in new_rows]
    else:
        lines = [j["canonical"] for j in kept]
    if labelled:
        found = set(lines)
        kept_labelled = [ln for ln in labelled
                         if ln.startswith("#") or ln not in found]
        links = sum(1 for ln in kept_labelled if not ln.startswith("#"))
        lines = lines + kept_labelled
        log(f"kept {links} hand-added link(s) below their label")
    out_path.write_text("\n".join(lines) + ("\n" if lines else ""))

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    header = DETAIL_HEADER
    rows = [
        "\t".join([
            f"{j['score']:.1f}", j["title"].replace("\t", " "),
            j["company"].replace("\t", " "), j.get("country", ""),
            j["location"].replace("\t", " ")[:60], j["source"],
            ",".join(j["detail"]["title_roles"] + j["detail"]["skills"][:6]),
            j["canonical"], j.get("work_auth_fit") or "",
            j.get("work_auth") or "silent", _auth_quote(j),
        ]) for j in kept
    ]
    # Every link in apply.txt should have a row here, so the two files can
    # be read side by side. This run only scored the links it found, so for
    # the rest - links added by hand, and links from an earlier run that the
    # feeds no longer carry - carry the previous row across.
    carried = []
    if detail_path.exists():
        scored = {j["canonical"] for j in kept}
        want = {ln for ln in lines if not ln.startswith("#")} - scored
        for line in detail_path.read_text().splitlines():
            parts = line.rstrip("\n").split("\t")
            if len(parts) > 7 and parts[7] in want:
                want.discard(parts[7])
                # rows written before the work_auth column existed, and
                # hand-added rows, had no posting body fetched for them
                while len(parts) < 9:
                    parts.append("")
                if len(parts) == 9:          # pre-fit rows: shift along
                    parts = parts[:8] + [""] + parts[8:]
                while len(parts) < 11:
                    parts.append("")
                carried.append("\t".join(parts))
        if want:
            log(f"note: {len(want)} link(s) in {out_path.name} have no row in "
                f"the review table (added outside the engine)")
    detail_path.write_text(f"# generated {stamp}\n" + header
                           + "\n".join(rows + carried) + "\n")

    log(f"\nwrote {len(new_rows)} new links ({len(lines)} rows total) -> {out_path}")
    log(f"review table -> {detail_path}")
    return {"dry_run": False, "new": len(new_rows), "total": len(lines),
            "apply_path": str(out_path), "detail_path": str(detail_path)}


def run(args):
    """CLI entry point: search, write, report."""
    def log(msg):
        if not args.quiet:
            print(msg, file=sys.stderr)

    result = search(args, log)
    if not result["ok"]:
        print(f"ERROR: {result['error']}", file=sys.stderr)
        return 2
    write_output(args, result["kept"], log)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Find EU/EEA jobs matching your CV profile and write links to apply.txt.")
    p.add_argument("-o", "--output", default="apply.txt",
                   help="output file, one job URL per row (default: apply.txt)")
    p.add_argument("--cv", help="path to your CV; rebuilds the matching profile from it "
                                "before searching (the CV is the origin point)")
    p.add_argument("--cover-letter", help="optional cover letter, used with --cv")
    p.add_argument("--penalise-language", action="append",
                   choices=["german", "french", "dutch"],
                   help="with --cv: down-rank ads demanding fluency you lack (repeatable)")
    p.add_argument("--profile", help="path to profile.json (default: plugin config/profile.json)")
    p.add_argument("--level", choices=["entry", "entry-strict", "any"],
                   help="experience level to keep. entry (default): drop senior/lead/"
                        "principal titles and anything demanding more than --max-years. "
                        "entry-strict: also require an explicit entry-level signal. "
                        "any: no seniority filtering")
    p.add_argument("--max-years", type=int,
                   help="most years of experience a posting may demand "
                        "(default: the profile's value, or 1)")
    p.add_argument("--zone", choices=sorted(geo.ZONES), default=geo.DEFAULT_ZONE,
                   help="europe (default): the whole continent including the UK, "
                        "Nordics, Balkans and Turkey. Narrower: eu+uk (EU/EEA/CH "
                        "plus the UK), eea+ch, eea, eu27. Wider: all-europe "
                        "(adds Russia and Belarus)")
    p.add_argument("--min-score", type=float, help="relevance cutoff (default: profile min_score)")
    p.add_argument("--limit", type=int, help="keep at most N best matches")
    p.add_argument("--mode", choices=["append", "replace"], default="append",
                   help="append new links to apply.txt, or rewrite it ranked by score")
    p.add_argument("--source", action="append",
                   help="restrict to one source (repeatable): arbeitnow, remotive, jobicy, "
                        "himalayas, adzuna, jooble, greenhouse, lever, ashby")
    p.add_argument("--max-pages", type=int, help="override arbeitnow page count")
    p.add_argument("--include-global-remote", action="store_true",
                   help="also keep worldwide-remote roles (EU-eligible but not EU-located)")
    p.add_argument("--keep-unknown-location", action="store_true",
                   help="keep postings whose location cannot be resolved")
    p.add_argument("--ignore-language-barrier", action="store_true",
                   help="do not filter on language requirements, even when the "
                        "profile lists the languages you speak")
    p.add_argument("--work-auth", choices=("flag", "drop"), default=None,
                   help="what to do with a posting that needs work "
                        "authorisation you do not have, per the profile's "
                        "work_authorization field: flag (default) keeps it "
                        "and records why in the review table, drop removes "
                        "it. Defaults to the profile's work_auth_action, or "
                        "flag. With no work_authorization in the profile "
                        "every posting is kept and merely labelled")
    p.add_argument("--allow-student-jobs", action="store_true",
                   help="also keep roles needing current university enrollment "
                        "(Werkstudent, Pflichtpraktikum, thesis). Internships are "
                        "kept regardless")
    p.add_argument("--no-require-title", action="store_true",
                   help="do not require a target role in the job title (noisier)")
    p.add_argument("--explain", action="store_true", help="print sample rejected postings")
    p.add_argument("--dry-run", action="store_true", help="show results without writing files")
    p.add_argument("-q", "--quiet", action="store_true")
    args = p.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())

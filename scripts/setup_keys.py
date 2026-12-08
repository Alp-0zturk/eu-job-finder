#!/usr/bin/env python3
"""
setup_keys.py - store and verify the optional Adzuna and Jooble API keys.

The plugin works without these. They add national job boards that the free
keyless sources do not reach: Norway, Denmark, Finland, Czechia, Slovakia,
Austria, Ireland and the UK.

Get the keys (both free, no payment details, about two minutes each):
    Adzuna   https://developer.adzuna.com        -> app_id + app_key
    Jooble   https://jooble.org/api/about        -> a single API key

Then:
    python3 -I setup_keys.py --adzuna-id ID --adzuna-key KEY
    python3 -I setup_keys.py --jooble-key KEY
    python3 -I setup_keys.py --show      # what is stored, and whether it works

Keys are written to ~/.config/eu-job-finder/credentials.env with 0600
permissions, outside the repository, so they are never committed. Each key is
verified against the live API before being saved.
"""

from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from jobfind import CREDENTIALS_FILE, SSL_CTX, UA, load_credentials  # noqa: E402

TIMEOUT = 30


def _get(url, data=None):
    headers = {"User-Agent": UA, "Accept": "application/json"}
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=SSL_CTX) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def mask(value):
    if not value:
        return "(not set)"
    if len(value) <= 8:
        return value[0] + "*" * (len(value) - 1)
    return f"{value[:4]}{'*' * 8}{value[-4:]}"


def verify_adzuna(app_id, app_key):
    """Returns (ok, message). Uses a 1-result query so the test is cheap."""
    params = urllib.parse.urlencode({
        "app_id": app_id, "app_key": app_key, "results_per_page": 1,
        "what": "data analyst", "content-type": "application/json",
    })
    url = f"https://api.adzuna.com/v1/api/jobs/gb/search/1?{params}"
    try:
        data = _get(url)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return False, "rejected: check the app_id and app_key are the right way round"
        return False, f"HTTP {exc.code}"
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {exc}"
    count = data.get("count")
    if count is None:
        return False, "unexpected response shape"
    return True, f"works - {count:,} UK matches for a test query"


def verify_jooble(api_key):
    try:
        data = _get(f"https://jooble.org/api/{api_key}",
                    data={"keywords": "data analyst", "location": "Germany"})
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 404):
            return False, "rejected: the key was not recognised"
        return False, f"HTTP {exc.code}"
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {exc}"
    if "jobs" not in data:
        return False, "unexpected response shape"
    return True, f"works - {data.get('totalCount', len(data['jobs'])):,} German matches"


def write_credentials(updates, path=CREDENTIALS_FILE):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    existing = {}
    order = []
    if path.exists():
        for line in path.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, _, v = line.partition("=")
                existing[k.strip()] = v.strip()
                order.append(k.strip())

    for k, v in updates.items():
        if k not in order:
            order.append(k)
        existing[k] = v

    header = ("# eu-job-finder credentials. Loaded automatically by jobfind.py.\n"
              "# Not part of the repository - keep it out of version control.\n")
    path.write_text(header + "".join(f"{k}={existing[k]}\n" for k in order))
    os.chmod(path, 0o600)
    return path


def show():
    load_credentials()
    print(f"credentials file: {CREDENTIALS_FILE}"
          f"{'' if Path(CREDENTIALS_FILE).exists() else '  (does not exist yet)'}")
    print()
    aid = os.environ.get("ADZUNA_APP_ID")
    akey = os.environ.get("ADZUNA_APP_KEY")
    jkey = os.environ.get("JOOBLE_API_KEY")

    print(f"ADZUNA_APP_ID    {mask(aid)}")
    print(f"ADZUNA_APP_KEY   {mask(akey)}")
    if aid and akey:
        ok, msg = verify_adzuna(aid, akey)
        print(f"  -> {'OK' if ok else 'FAILED'}: {msg}")
    else:
        print("  -> not configured. Get a free key: https://developer.adzuna.com")

    print()
    print(f"JOOBLE_API_KEY   {mask(jkey)}")
    if jkey:
        ok, msg = verify_jooble(jkey)
        print(f"  -> {'OK' if ok else 'FAILED'}: {msg}")
    else:
        print("  -> not configured. Get a free key: https://jooble.org/api/about")

    print()
    print("Sources that need no key and are always on: arbeitnow, remotive, jobicy,")
    print("himalayas, jobtech-se (Sweden's national job bank), and 44 company ATS boards.")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Store and verify the optional Adzuna and Jooble API keys.",
        epilog="Both are free. The plugin works without them; they widen country coverage.")
    p.add_argument("--adzuna-id", help="Adzuna app_id from https://developer.adzuna.com")
    p.add_argument("--adzuna-key", help="Adzuna app_key")
    p.add_argument("--jooble-key", help="Jooble API key from https://jooble.org/api/about")
    p.add_argument("--show", action="store_true",
                   help="show what is stored and test it against the live APIs")
    p.add_argument("--force", action="store_true",
                   help="save even if verification fails")
    args = p.parse_args(argv)

    if args.show or not (args.adzuna_id or args.adzuna_key or args.jooble_key):
        return show()

    updates = {}
    failed = False

    if args.adzuna_id or args.adzuna_key:
        if not (args.adzuna_id and args.adzuna_key):
            print("ERROR: Adzuna needs both --adzuna-id and --adzuna-key", file=sys.stderr)
            return 2
        print("verifying Adzuna ...")
        ok, msg = verify_adzuna(args.adzuna_id, args.adzuna_key)
        print(f"  {'OK' if ok else 'FAILED'}: {msg}")
        if ok or args.force:
            updates["ADZUNA_APP_ID"] = args.adzuna_id
            updates["ADZUNA_APP_KEY"] = args.adzuna_key
        failed = failed or not ok

    if args.jooble_key:
        print("verifying Jooble ...")
        ok, msg = verify_jooble(args.jooble_key)
        print(f"  {'OK' if ok else 'FAILED'}: {msg}")
        if ok or args.force:
            updates["JOOBLE_API_KEY"] = args.jooble_key
        failed = failed or not ok

    if not updates:
        print("\nnothing saved. Re-run with --force to save anyway.", file=sys.stderr)
        return 1

    path = write_credentials(updates)
    print(f"\nsaved {', '.join(sorted(updates))} to {path} (permissions 0600)")
    print("jobfind.py will pick these up automatically on the next run.")
    if failed:
        print("WARNING: at least one key failed verification.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

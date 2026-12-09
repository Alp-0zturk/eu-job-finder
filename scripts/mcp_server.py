#!/usr/bin/env python3
"""
mcp_server.py - expose the job finder to Claude Desktop as an MCP server.

Claude Code plugins (slash commands, skills) do not run in the Claude Desktop
chat app; MCP servers do. This wraps the same search engine as tools Claude can
call from an ordinary conversation, so you can attach your CV and ask for jobs.

Speaks MCP over stdio with no third-party dependencies. stdout carries only
JSON-RPC; everything human-readable goes to stderr.

Register it with:
    python3 -I install_claude_desktop.py
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import extract_profile as ep  # noqa: E402
import jobfind  # noqa: E402

SERVER_NAME = "eu-job-finder"
SERVER_VERSION = "1.4.0"
PROTOCOL_FALLBACK = "2024-11-05"

PROFILE_PATH = jobfind.PLUGIN_ROOT / "config" / "profile.json"
LEVELS = ["a1", "a2", "b1", "b2", "c1", "c2", "native"]


def log(msg):
    print(f"[{SERVER_NAME}] {msg}", file=sys.stderr, flush=True)


def default_output():
    env = os.environ.get("EU_JOB_FINDER_OUTPUT")
    if env:
        return Path(env).expanduser()
    return Path.home() / "Desktop" / "apply.txt"


# --------------------------------------------------------------------------- #
# Tool implementations
# --------------------------------------------------------------------------- #
def _args_namespace(**over):
    """A Namespace with every field jobfind.search/write_output reads."""
    base = dict(
        output=str(default_output()), profile=str(PROFILE_PATH), cv=None,
        cover_letter=None, penalise_language=None, zone=jobfind.geo.DEFAULT_ZONE,
        min_score=None, level=None, max_years=None, limit=None, mode="replace",
        source=None, max_pages=None, include_global_remote=False,
        keep_unknown_location=False, allow_student_jobs=False,
        no_require_title=False, ignore_language_barrier=False, explain=False,
        dry_run=False, quiet=False,
    )
    base.update(over)
    return argparse.Namespace(**base)


def tool_analyze_cv(params):
    cv_text = (params.get("cv_text") or "").strip()
    if len(cv_text) < 80:
        return ("I need the text of your CV. Attach the file to this chat and paste its "
                "text into `cv_text` - at least a few lines, including your skills and "
                "job titles.")

    letter = params.get("cover_letter_text") or ""
    cv_text = ep.strip_contacts(cv_text)
    letter = ep.strip_contacts(letter)

    detected = ep.detect_languages(f"{cv_text}\n{letter}")
    known = dict(detected)
    for lang, level in (params.get("languages") or {}).items():
        lvl = str(level).strip().lower()
        if lvl not in LEVELS:
            return f"'{level}' is not a CEFR level. Use one of: {', '.join(LEVELS)}."
        known[str(lang).strip().lower()] = lvl

    profile = ep.build_profile(
        cv_text, letter, params.get("add_roles") or [],
        params.get("add_skills") or [], [],
        float(params.get("min_score", 14)),
        params.get("label") or "profile from uploaded CV",
        cv_name=params.get("cv_name") or (
            "CV text pasted in chat on "
            + __import__("datetime").date.today().isoformat()),
        languages_known=known,
    )
    profile["min_title_role_weight"] = 8
    profile["experience_level"] = params.get("level") or "entry"
    profile["max_years_experience"] = int(params.get("max_years", 1))

    PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    PROFILE_PATH.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n")

    roles = list(profile["role_titles"])
    skills = list(profile["skills"])
    lines = [
        "## Your CV is now the search profile",
        "",
        f"**Target roles ({len(roles)})** - strongest first:",
        "  " + ", ".join(roles[:12]) + ("..." if len(roles) > 12 else ""),
        "",
        f"**Skills found in your CV ({len(skills)})**:",
        "  " + ", ".join(skills[:20]) + ("..." if len(skills) > 20 else ""),
        "",
        "**Languages** (a posting demanding more than this is rejected):",
        "  " + (", ".join(f"{k} {v.upper()}" for k, v in known.items()) or "none detected"),
    ]
    if detected:
        lines.append("  detected in the CV: " + ", ".join(
            f"{k} {v.upper()}" for k, v in detected.items()))
    lines += [
        "",
        f"**Experience level**: {profile['experience_level']} "
        f"(rejects postings asking for more than {profile['max_years_experience']} years)",
        "",
        "Nothing personal was stored: contact details are stripped before parsing.",
        "",
        "Now call `find_jobs` to search. Correct anything above first if it looks wrong - "
        "an understated language level or a missing role quietly throws away good jobs.",
    ]
    return "\n".join(lines)


def tool_analyze_cv_file(params):
    path = params.get("path")
    if not path:
        return "Give me `path`, the location of your CV on this machine."
    p = Path(path).expanduser()
    if not p.exists():
        return f"No file at {p}."
    try:
        text = ep.read_document(p)
    except SystemExit as exc:
        return f"Could not read {p.name}: {exc}"
    except Exception as exc:  # noqa: BLE001
        return f"Could not read {p.name}: {type(exc).__name__}: {exc}"

    letter = ""
    if params.get("cover_letter_path"):
        lp = Path(params["cover_letter_path"]).expanduser()
        if lp.exists():
            with contextlib.suppress(Exception):
                letter = ep.read_document(lp)

    merged = dict(params)
    merged.update({"cv_text": text, "cover_letter_text": letter,
                   "cv_name": p.name, "label": f"profile from {p.name}"})
    return tool_analyze_cv(merged)


def tool_show_profile(params):
    if not PROFILE_PATH.exists():
        return ("No profile yet. Attach your CV and call `analyze_cv` with its text, "
                "or `analyze_cv_file` with a path.")
    p = json.loads(PROFILE_PATH.read_text())
    langs = ", ".join(f"{k} {str(v).upper()}"
                      for k, v in (p.get("languages_known") or {}).items())
    return "\n".join([
        f"**Profile**: {p.get('label', '')}",
        f"**Built from**: {p.get('cv_source', 'unknown')}",
        f"**Target roles**: {', '.join(list(p.get('role_titles', {}))[:14])}",
        f"**Skills**: {', '.join(list(p.get('skills', {}))[:20])}",
        f"**Languages**: {langs or 'none - no language filtering'}",
        f"**Level**: {p.get('experience_level', 'entry')} "
        f"(max {p.get('max_years_experience', 3)} years)",
        f"**Score cutoff**: {p.get('min_score', 14)}",
        f"**Search queries**: {', '.join(p.get('search_queries', []))}",
    ])


def tool_find_jobs(params):
    if not PROFILE_PATH.exists():
        return ("No profile yet, so there is nothing to match against. Attach your CV and "
                "call `analyze_cv` with its text first - the CV is the starting point.")

    out = params.get("output_path") or str(default_output())
    over = {
        "output": str(Path(out).expanduser()),
        "zone": params.get("zone") or jobfind.geo.DEFAULT_ZONE,
        "mode": params.get("mode") or "replace",
        "limit": params.get("limit"),
        "min_score": params.get("min_score"),
        "level": params.get("level"),
        "max_pages": params.get("max_pages"),
        "source": params.get("sources"),
        "include_global_remote": bool(params.get("include_global_remote")),
        "ignore_language_barrier": bool(params.get("ignore_language_barrier")),
        "allow_student_jobs": bool(params.get("allow_student_jobs")),
        "dry_run": not params.get("write", True),
    }
    if over["zone"] not in jobfind.geo.ZONES:
        return (f"'{over['zone']}' is not a zone. Choose from: "
                f"{', '.join(sorted(jobfind.geo.ZONES))}.")
    args = _args_namespace(**over)

    # Keep stdout clean: it belongs to the JSON-RPC stream.
    with contextlib.redirect_stdout(sys.stderr):
        result = jobfind.search(args, log)
        if not result["ok"]:
            return f"Search could not run: {result['error']}"
        written = jobfind.write_output(args, result["kept"], log)

    kept = result["kept"]
    counts = result["counts"]
    profile = result["profile"]

    if not kept:
        return "\n".join([
            "No matches this run.",
            "",
            f"Looked at {counts['total']:,} postings. They were filtered out as: "
            f"{counts['geo']:,} outside the zone, {counts['too_senior']:,} above entry "
            f"level, {counts['language']:,} language barrier, {counts['junk']:,} courses "
            f"or non-vacancies, {counts['off_target']:,} wrong field.",
            "",
            "Try a lower `min_score`, `level: \"any\"`, or `include_global_remote: true`.",
        ])

    by_country = {}
    for j in kept:
        by_country[j.get("country", "?")] = by_country.get(j.get("country", "?"), 0) + 1
    spread = ", ".join(f"{c} {n}" for c, n in
                       sorted(by_country.items(), key=lambda x: -x[1]))

    lines = [
        f"## {len(kept)} matching jobs",
        "",
        f"From {counts['total']:,} postings. Filtered out: {counts['geo']:,} outside the "
        f"zone, {counts['too_senior']:,} above entry level, {counts['language']:,} needing "
        f"a language you do not speak, {counts['junk']:,} courses or non-vacancies, "
        f"{counts['off_target']:,} wrong field, {counts['dup']:,} duplicates.",
        "",
        f"**Countries**: {spread}",
        "",
    ]

    show = int(params.get("show", 30) or 30)
    lines.append(f"### Top {min(show, len(kept))} by match score")
    lines.append("")
    for j in kept[:show]:
        why = ", ".join(j["detail"]["title_roles"][:2] + j["detail"]["skills"][:4])
        lines.append(f"**{j['score']:.0f}** · [{j['title']}]({j['canonical']})")
        lines.append(f"  {j['company']} — {j.get('country', '')}"
                     + (f" · {j['location'][:40]}" if j.get("location") else ""))
        if why:
            lines.append(f"  matched: {why}")
        lines.append("")

    if written.get("dry_run"):
        lines.append(f"_Nothing written (write: false). {written['new']} would be new._")
    else:
        lines.append(f"_Written to `{written['apply_path']}`: {written['new']} new, "
                     f"{written['total']} rows total, one URL per row. "
                     f"Review table: `{written['detail_path']}`._")

    langs = ", ".join(f"{k} {str(v).upper()}"
                      for k, v in (profile.get("languages_known") or {}).items())
    if langs:
        lines.append(f"_Language filter: {langs}._")
    return "\n".join(lines)


def tool_check_api_keys(params):
    loaded = jobfind.load_credentials()
    aid = os.environ.get("ADZUNA_APP_ID")
    akey = os.environ.get("ADZUNA_APP_KEY")
    jkey = os.environ.get("JOOBLE_API_KEY")
    lines = ["**Optional API keys** - they widen country coverage; the search works without them.", ""]
    lines.append(f"- Adzuna: {'configured' if (aid and akey) else 'not set'}"
                 + ("" if (aid and akey) else " - free key at https://developer.adzuna.com"
                    " (10 countries incl. the UK)"))
    lines.append(f"- Jooble: {'configured' if jkey else 'not set'}"
                 + ("" if jkey else " - free key at https://jooble.org/api/about"
                    " (15 countries incl. the Nordics)"))
    lines += ["", "Always-on sources needing no key: Arbeitnow, Remotive, Jobicy, Himalayas,",
              "Platsbanken (Sweden's national job bank), and 44 company ATS boards.", ""]
    if loaded:
        lines.append(f"_Loaded {', '.join(loaded)} from {jobfind.CREDENTIALS_FILE}._")
    lines.append("To add a key, run this in a terminal (keys are verified before saving):")
    lines.append("```")
    lines.append(f"python3 -I {HERE / 'setup_keys.py'} --adzuna-id ID --adzuna-key KEY")
    lines.append("```")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Tool registry
# --------------------------------------------------------------------------- #
ZONE_ENUM = sorted(jobfind.geo.ZONES)

TOOLS = [
    {
        "name": "analyze_cv",
        "description": (
            "Read the user's CV and build the profile every job search is scored against. "
            "Call this FIRST, with the text of the CV they attached to the conversation. "
            "Returns the target roles, skills and language levels it found, so the user can "
            "correct them. Contact details are stripped before parsing and never stored."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "cv_text": {"type": "string",
                            "description": "The full text of the user's CV."},
                "cover_letter_text": {"type": "string",
                                      "description": "Optional cover letter text."},
                "languages": {
                    "type": "object",
                    "description": ("Languages the user speaks, mapped to CEFR level, e.g. "
                                    "{\"english\":\"c2\",\"german\":\"a2\"}. Overrides what "
                                    "the CV implies. Levels: a1 a2 b1 b2 c1 c2 native."),
                    "additionalProperties": {"type": "string", "enum": LEVELS},
                },
                "level": {"type": "string", "enum": ["entry", "entry-strict", "any"],
                          "description": "Experience level to target. Default entry."},
                "max_years": {"type": "integer",
                              "description": ("Most years of experience a posting may "
                                              "demand. Default 1; set it to roughly the "
                                              "experience the user has.")},
                "min_score": {"type": "number",
                              "description": "Relevance cutoff. Default 14."},
                "add_roles": {"type": "array", "items": {"type": "string"},
                              "description": "Extra job titles to target."},
                "add_skills": {"type": "array", "items": {"type": "string"},
                               "description": "Extra skills the CV words differently."},
                "label": {"type": "string", "description": "Short name for this profile."},
            },
            "required": ["cv_text"],
        },
    },
    {
        "name": "analyze_cv_file",
        "description": ("Same as analyze_cv but reads the CV from a file on this machine "
                        "(.pdf, .docx, .txt, .md, .html). Use when the user gives a path "
                        "rather than attaching the file."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the CV file."},
                "cover_letter_path": {"type": "string", "description": "Optional path to a cover letter."},
                "languages": {"type": "object",
                              "additionalProperties": {"type": "string", "enum": LEVELS}},
                "level": {"type": "string", "enum": ["entry", "entry-strict", "any"]},
                "max_years": {"type": "integer"},
                "min_score": {"type": "number"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "find_jobs",
        "description": (
            "Search Europe for jobs matching the CV profile and return them ranked by match "
            "score, with a link each. Also writes one URL per row to apply.txt. Needs "
            "analyze_cv to have run first. Takes one to two minutes: it queries public job "
            "APIs, Sweden's national job bank and 44 company career sites, then filters by "
            "country, experience level, language requirements and relevance, and drops "
            "courses and training adverts."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "zone": {"type": "string", "enum": ZONE_ENUM,
                         "description": ("Countries to search. europe (default) is the whole "
                                         "continent including the UK; eu+uk is EU/EEA/CH plus "
                                         "the UK; eu27 is EU members only.")},
                "min_score": {"type": "number",
                              "description": "Relevance cutoff. Raise for a shorter, sharper list."},
                "limit": {"type": "integer", "description": "Keep at most this many matches."},
                "show": {"type": "integer",
                         "description": "How many to list in the reply. Default 30."},
                "level": {"type": "string", "enum": ["entry", "entry-strict", "any"],
                          "description": "Override the profile's experience level."},
                "include_global_remote": {"type": "boolean",
                                          "description": "Also keep worldwide-remote roles."},
                "ignore_language_barrier": {"type": "boolean",
                                            "description": "Do not filter on language requirements."},
                "allow_student_jobs": {"type": "boolean",
                                       "description": "Keep roles needing current university enrollment."},
                "mode": {"type": "string", "enum": ["append", "replace"],
                         "description": ("append keeps existing apply.txt rows and adds new "
                                         "finds; replace rewrites it ranked by score. Default replace.")},
                "write": {"type": "boolean",
                          "description": "Set false to preview without touching apply.txt."},
                "output_path": {"type": "string",
                                "description": "Where to write apply.txt."},
                "max_pages": {"type": "integer",
                              "description": "Pages to pull from the largest source. Lower is faster."},
                "sources": {"type": "array", "items": {"type": "string"},
                            "description": ("Restrict to named sources: arbeitnow, jobtech, "
                                            "remotive, jobicy, himalayas, greenhouse, lever, ashby.")},
            },
        },
    },
    {
        "name": "show_profile",
        "description": ("Show the current search profile: target roles, skills, languages, "
                        "experience level and which CV it came from."),
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "check_api_keys",
        "description": ("Report whether the optional Adzuna and Jooble keys are configured, "
                        "and which sources are active without them."),
        "inputSchema": {"type": "object", "properties": {}},
    },
]

HANDLERS = {
    "analyze_cv": tool_analyze_cv,
    "analyze_cv_file": tool_analyze_cv_file,
    "find_jobs": tool_find_jobs,
    "show_profile": tool_show_profile,
    "check_api_keys": tool_check_api_keys,
}


# --------------------------------------------------------------------------- #
# JSON-RPC over stdio
# --------------------------------------------------------------------------- #
def respond(msg_id, result=None, error=None):
    payload = {"jsonrpc": "2.0", "id": msg_id}
    if error is not None:
        payload["error"] = error
    else:
        payload["result"] = result
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def handle(msg):
    method = msg.get("method")
    msg_id = msg.get("id")
    params = msg.get("params") or {}

    # Notifications carry no id and must not be answered.
    if msg_id is None:
        if method == "notifications/initialized":
            log("client initialized")
        return

    if method == "initialize":
        version = params.get("protocolVersion") or PROTOCOL_FALLBACK
        log(f"initialize (protocol {version})")
        respond(msg_id, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "instructions": (
                "Finds entry-level, graduate and internship jobs across Europe that match "
                "the user's own CV. Always call analyze_cv first with the text of their CV: "
                "it is the origin point, and nothing can be matched without it. Then "
                "find_jobs. Courses, training adverts, senior roles and postings demanding "
                "a language the user does not speak are all excluded automatically."),
        })
        return

    if method in ("tools/list", "tools/list_changed"):
        respond(msg_id, {"tools": TOOLS})
        return

    if method == "tools/call":
        name = params.get("name")
        handler = HANDLERS.get(name)
        if not handler:
            respond(msg_id, error={"code": -32601, "message": f"unknown tool: {name}"})
            return
        try:
            log(f"tools/call {name}")
            text = handler(params.get("arguments") or {})
        except Exception:  # noqa: BLE001
            tb = traceback.format_exc()
            log(f"tool {name} failed:\n{tb}")
            respond(msg_id, {"content": [{"type": "text",
                                          "text": f"The tool failed:\n```\n{tb[-1200:]}\n```"}],
                             "isError": True})
            return
        respond(msg_id, {"content": [{"type": "text", "text": text}]})
        return

    if method in ("ping",):
        respond(msg_id, {})
        return

    if method in ("resources/list", "prompts/list"):
        respond(msg_id, {"resources": [], "prompts": []})
        return

    respond(msg_id, error={"code": -32601, "message": f"unsupported method: {method}"})


def main():
    log(f"{SERVER_NAME} {SERVER_VERSION} ready (profile: {PROFILE_PATH}, "
        f"output: {default_output()})")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            log(f"bad JSON on stdin: {exc}")
            continue
        try:
            handle(msg)
        except Exception:  # noqa: BLE001
            log(f"handler crashed:\n{traceback.format_exc()}")
    log("stdin closed, exiting")
    return 0


if __name__ == "__main__":
    sys.exit(main())

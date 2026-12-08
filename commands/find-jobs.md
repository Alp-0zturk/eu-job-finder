---
description: Find EU/EEA jobs matching the CV profile and write their links into apply.txt
argument-hint: "[extra jobfind.py flags, e.g. --zone eu27 --min-score 18 --mode replace]"
allowed-tools: Bash, Read, WebSearch, WebFetch
---

# Find European jobs and fill apply.txt

Run the Europe-wide job search and add every matching posting's link to `apply.txt`, one URL
per row. The default zone covers the UK, EU, EEA, Switzerland, the Nordics, the Balkans and
Turkey.

The user's **CV is the origin point**: the search is scored against the profile derived from it,
and only **entry-level, graduate and internship** roles are kept.

Plugin scripts live in `${CLAUDE_PLUGIN_ROOT}/scripts`. The profile lives in
`${CLAUDE_PLUGIN_ROOT}/config/profile.json`.

## 1. Check the profile exists

```bash
ls "${CLAUDE_PLUGIN_ROOT}/config/profile.json"
```

If it is missing, the CV has not been read yet. Ask the user where their CV is — look in
`~/Desktop` and `~/Downloads` and offer what you find — then build the profile from it with
`/eu-job-finder:job-profile <path-to-cv> [cover-letter]`, or pass `--cv <path>` to the search
below, which rebuilds the profile first. Never invent a profile: without the CV there is
nothing to match against.

If the user says their CV has changed, re-run with `--cv <path>` so the profile is rebuilt
before searching.

## 2. Run the API search

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/jobfind.py" -o apply.txt --explain $ARGUMENTS
```

Write `apply.txt` into the directory the user is working in, not into the plugin folder.

The script prints a filter breakdown
(`total / dup / geo / junk / too_senior / off_target / low_score / kept`) and writes a companion
`apply_detail.tsv` with score, title, company and country for review. Read that breakdown and
report it.

`language` is the language-barrier gate: postings demanding a language above the level in
`profile.json`'s `languages_known`. `--ignore-language-barrier` turns it off.

`too_senior` is the entry-level gate: senior/lead/principal titles and postings demanding more
than three years of experience. If the user wants a tighter list, `--level entry-strict`
additionally requires an explicit entry-level signal. `--level any` turns the gate off.

## 3. Cover the boards that have no API

The APIs in `sources.json` do not include LinkedIn, Indeed, StepStone, Reed, Totaljobs,
Welcome to the Jungle, EURES or most national boards: they publish no open API and their terms
disallow scraping. Cover them with web search instead.

Coverage from the free APIs is thin for the Nordics beyond Sweden, Central and Eastern Europe,
and the Balkans. If the user wants roles there, lean harder on web search for those countries.

Use the `search_queries` from `profile.json` and run searches combining each query with EU
locations and with site-restricted queries, for example:

- `site:eures.europa.eu data analyst Germany`
- `graduate data analyst jobs London`
- `site:welcometothejungle.com data scientist Paris`
- `site:join.com data engineer Berlin`
- `"data analyst" jobs Amsterdam visa sponsorship`
- `site:boards.greenhouse.io data analyst Berlin`
- `site:jobs.lever.co data scientist Netherlands`

Collect only URLs of **individual postings**. Then hand them to the merge helper, which
re-checks them and drops duplicates and course pages:

```bash
printf '%s\n' <url1> <url2> ... | python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/add_links.py" -o apply.txt
```

## 4. Rules for anything you add by hand

A link goes in `apply.txt` only if all of these hold:

- it is a single job posting, not a search page, a company careers index or a board category
- the role is in Europe — the UK, EU, EEA, Switzerland, Nordics, Balkans or Turkey — unless
  the user narrowed it with `--zone`
- it is **entry level, graduate or internship** — reject anything titled senior, lead, staff,
  principal, head, director, manager or architect, and anything asking for more than about
  three years of experience
- it does not demand a language above the user's level in `languages_known` — a stated
  fluency requirement in a language they lack is a reason to leave it out
- the work is plausibly a match for the profile's target roles
- it is **not** a course, bootcamp, degree, apprenticeship, `Weiterbildung`, `Umschulung`,
  `Ausbildung`, `duales Studium`, traineeship-as-training, certification or any other
  learning advert. The user does not want these in the file, in any language.
- it is not a talent pool or speculative-application form

If a search result is a course advert, skip it silently; do not mention each one.

## 5. Report back

Give the user:

- how many new links were added and the new total in `apply.txt`
- the top handful of matches by score, with company and country
- anything notable: a source that failed, a strong match worth applying to first
- one line on what to tune if the results were thin (`--min-score`, `--zone`, `--level`,
  `--include-global-remote`, or adding companies to `sources.json`)

Keep `apply.txt` exactly one URL per row, with no extra text, headers or comments.

---
name: eu-job-search
description: Find entry-level, graduate and internship job openings anywhere in Europe - the UK, EU, EEA, Switzerland, Nordics, Balkans and Turkey - that match the user's own CV and cover letter, filtered to the languages the user actually speaks, and write the application links into apply.txt one per row. Use when the user asks to find or search for jobs, vacancies, openings, graduate roles or internships in Europe, the EU, the UK or any European country, to match jobs to their CV or resume, to analyse their CV for suitable roles, to fill or refresh apply.txt, to look for data, analytics, engineering or any other roles across European job boards and company career sites, or to filter courses, training adverts or senior roles out of a job list. Also use when they ask which companies are hiring in a specific EU country for their profile.
license: MIT
---

# Europe job search

Finds real **entry-level, graduate and internship** openings across **Europe** — the UK, EU,
EEA, Switzerland, the Nordics, the Balkans and Turkey — matched against the user's CV, and
maintains `apply.txt` as a plain list of application links — one URL per row, nothing else.

Everything runs locally. No credentials are required.

## The CV is the origin point

Nothing is searched for before the CV has been read. `extract_profile.py` turns it into
`config/profile.json` — target role titles, skills, weights and the experience ceiling — and
every posting is scored against that file. If `config/profile.json` does not exist, ask the
user for their CV rather than guessing at target roles; check `~/Desktop` and `~/Downloads` and
offer the candidates you find.

When the user's CV changes, re-run with `--cv <path>`: the profile is rebuilt before the search,
so results always reflect the current CV.

## How the search works

Two layers, and both matter:

1. **`jobfind.py`** queries public job APIs and company ATS boards directly, then filters and
   scores every posting. This is the reliable layer — it returns structured postings with real
   application URLs.
   Sweden is fully covered keylessly by Platsbanken, its official national job bank. No other
   European country publishes an open national API, so the rest depends on the optional Adzuna
   and Jooble keys — see `/eu-job-finder:setup-keys`.
2. **Web search** covers the boards that publish no API (LinkedIn, Indeed, StepStone, EURES,
   national boards). Links found this way go through `add_links.py`, never straight into the file.

## Claude Desktop

This skill and the slash commands are Claude Code features. In the Claude Desktop chat app the
same engine is reached through the bundled MCP server (`scripts/mcp_server.py`), registered
with `scripts/install_claude_desktop.py --apply`. There the flow is: attach the CV, Claude
calls `analyze_cv` with its text, then `find_jobs`. If the user asks about using this in
Desktop, point them at that script rather than at `/plugin install`.

## Running it

Scripts are in `scripts/` next to this skill's plugin root. Prefer the slash commands:

- `/eu-job-finder:job-profile <cv> [cover-letter]` — build the matching profile. Must happen first.
- `/eu-job-finder:find-jobs [flags]` — run the search and fill `apply.txt`.
- `/eu-job-finder:setup-keys [--show]` — add or check the optional Adzuna and Jooble keys.

Directly:

```bash
# CV in, jobs out - rebuilds the profile from the CV, then searches
python3 -I scripts/jobfind.py --cv ~/Desktop/cv.pdf \
    --cover-letter ~/Downloads/cover_letter.pdf -o apply.txt --explain

# subsequent runs, reusing the profile already built
python3 -I scripts/jobfind.py -o apply.txt --explain
```

Useful flags on `jobfind.py`:

| Flag | Effect |
|---|---|
| `--cv PATH` | rebuild the profile from this CV before searching |
| `--level entry` | default: entry, graduate and internship roles only |
| `--level entry-strict` | also require an explicit entry-level signal; a much shorter list |
| `--level any` | no seniority filtering |
| `--max-years N` | most years of experience a posting may demand (default 1) |
| `--ignore-language-barrier` | keep postings demanding a language the user does not speak |
| `--work-auth drop` | remove postings needing work authorisation the user lacks, instead of only labelling them (needs `work_authorization` in the profile) |
| `--zone europe` | **default** — the whole continent: UK, EU, EEA, Switzerland, Nordics, Balkans, Turkey |
| `--zone eu+uk` | EU 27 + Norway, Iceland, Liechtenstein + Switzerland + UK |
| `--zone eea+ch` | EU 27 + Norway, Iceland, Liechtenstein + Switzerland |
| `--zone eea` | EU 27 + Norway, Iceland, Liechtenstein |
| `--zone eu27` | EU member states only |
| `--zone all-europe` | `europe` plus Russia and Belarus |
| `--min-score N` | relevance cutoff; raise it for a shorter, sharper list |
| `--mode replace` | rewrite `apply.txt` ranked by score instead of appending new finds |
| `--include-global-remote` | also keep worldwide-remote roles an EU resident could take |
| `--allow-student-jobs` | also keep roles needing current enrollment (Werkstudent, thesis) |
| `--source NAME` | restrict to one source while debugging |
| `--dry-run --explain` | show what would be written, and why things were rejected |

## What never goes in apply.txt

**Only entry-level, graduate and internship roles.** Titles carrying senior, sr, staff,
principal, lead, head of, director, manager, architect, expert, `II`/`III`, `Leiter` or
`erfahrene` are rejected, as is any posting demanding more than three years of experience
(read in English, German, French, Dutch, Italian and Spanish). Internships are wanted and
kept; roles needing current university enrollment — `Werkstudent`, `Pflichtpraktikum`, thesis
projects, PhD positions — are not, because they are closed to graduates.

Apply the same bar to anything web search turns up: if a posting is pitched at someone with
five years behind them, leave it out.

**Only roles the user can actually do in a language they speak.** `profile.json` holds
`languages_known` on the CEFR scale, and a posting demanding a level above theirs is rejected.
Optional wording ("German is a plus", "meriterande", "von Vorteil") does not reject, and a
language they hold at C1+ never blocks them. Apply the same test to web-search finds: if an ad
states a fluency requirement in a language they lack, leave it out.

The user has also been explicit: **no courses or learning adverts.** `filters.py` rejects these by
title, company and body text, in English, German, French and Dutch — bootcamps, courses,
masterclasses, certifications, degrees, `Weiterbildung`, `Umschulung`, `Ausbildung`,
`duales Studium`, `opleiding`, `formation`, `alternance`, and known course sellers such as
Udemy, Ironhack, StackFuel and Le Wagon.

Also rejected: talent pools, speculative-application forms (`Initiativbewerbung`,
`candidature spontanée`), search and listing pages, and postings with no usable apply URL.

Apply the same rules by hand to anything web search turns up. When in doubt about whether a
posting is a course, leave it out.

## Keeping the file usable

`apply.txt` is a worklist the user works through, so:

- one URL per row, no headers, no commentary, no blank rows
- default `--mode append` preserves rows already there and appends only new finds, so a
  re-run never shuffles a list the user is halfway through
- duplicates are removed by canonical URL, with tracking parameters stripped
**Work authorisation is a harder barrier than any skill gap.** Every posting body is read
for it and the review table's `work_auth` column says what it found: `needs-own-permit`,
`no-sponsorship`, `no-future-sponsorship`, `sponsors-visa`, `sponsorship-unclear`, `silent`
or `not-checked`, with the posting's own words quoted in `work_auth_said`. The `fit` column
turns that into what it means for this user — `blocked`, `time-limited`, `permit-unstated`,
`check`, `ok` — using `work_authorization` and `needs_sponsorship_later` from the profile.
Report `fit`, not raw scores alone: the highest-scoring row is worth nothing if it is
`blocked`. Never read `permit-unstated` as "fine" — it means the posting is silent about a
country the user is not authorised for. Nothing is dropped for it unless the profile
has a `work_authorization` field, because guessing someone's immigration status wrong either
buries good jobs or hides a hard requirement. When reporting results, say which of the
user's top matches carry a restriction and quote the line — do not present a `silent` posting
as one that needs no permit, and do not resolve `sponsorship-unclear` in either direction.
If the user's right to work is not recorded, ask; do not infer it from their languages or
nationality.

- `apply_detail.tsv` carries the score, title, company and country for review — put the
  human-readable context there, not in `apply.txt`

## Widening coverage

Most of the gain comes from adding employers to `scripts/sources.json` under `ats_boards`.
Verify a slug before adding it:

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://boards-api.greenhouse.io/v1/boards/<slug>/jobs
curl -s -o /dev/null -w '%{http_code}\n' "https://api.lever.co/v0/postings/<slug>?mode=json"
curl -s -o /dev/null -w '%{http_code}\n' https://api.ashbyhq.com/posting-api/job-board/<slug>
```

The optional API keys are the single biggest coverage win. Use `/eu-job-finder:setup-keys` —
it verifies each key against the live API before saving it to
`~/.config/eu-job-finder/credentials.env` (0600, outside the repository). Adzuna covers ten
countries including the UK; Jooble adds fifteen more including the Nordics and Central Europe,
where the keyless sources are thinnest.

Never echo a key back to the user, into a project file or into a commit.

## Privacy

Only generic role keywords are sent to job boards. The user's name, email, phone number and CV
text are never transmitted, and `profile.json` is written without contact details. Do not put
personal information into a search query or into any file this plugin publishes.

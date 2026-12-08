# Europe Job Finder

A Claude Code plugin that starts from **your CV**, works out what you are a match for, finds
**entry-level, graduate and internship** openings across **Europe**, and writes their
application links into `apply.txt` — one URL per row, nothing else.

Senior, lead and principal roles are dropped. So are courses, bootcamps, degree programmes and
other learning adverts.

## Install

```bash
/plugin marketplace add /Users/w/Desktop/DATA_JOB_SEARCH/eu-job-finder
/plugin install eu-job-finder
```

Optional, only needed to read PDF CVs:

```bash
pip install pypdf
```

## Use

**The CV is the origin point.** Every search is scored against a profile derived from it, so
point the plugin at your CV first:

```
/eu-job-finder:job-profile ~/Desktop/my_cv.pdf ~/Downloads/cover_letter.pdf
/eu-job-finder:find-jobs
```

The first command reads your CV and writes `config/profile.json` — the target roles, skills and
weights everything else is matched against. The second runs the search and fills `apply.txt` in
your current directory. After that, `/eu-job-finder:find-jobs` on its own is the whole routine:
it appends only postings it has not seen before.

You can also just ask: *"find me data jobs in the EU"* — the `eu-job-search` skill handles it.

Without the plugin installed, the scripts run standalone. `--cv` does both steps at once, so
the search always reflects the current CV:

```bash
python3 -I scripts/jobfind.py --cv ~/Desktop/my_cv.pdf \
    --cover-letter ~/Downloads/cover_letter.pdf -o apply.txt --explain
```

Update your CV, re-run with `--cv`, and the profile is rebuilt before the search.

## Output

| File | Contents |
|---|---|
| `apply.txt` | the deliverable: one job URL per row, deduplicated, tracking parameters stripped |
| `apply_detail.tsv` | same postings with score, title, company, country and matched keywords, for review |

`apply.txt` is append-only by default, so a re-run never reshuffles a list you are working
through. Use `--mode replace` to rewrite it ranked by relevance.

## Countries covered

The default `europe` zone covers the whole continent — 50 countries:

- **UK & Ireland** — United Kingdom, Ireland
- **Western Europe** — France, Germany, Austria, Switzerland, Netherlands, Belgium,
  Luxembourg, Liechtenstein, Monaco, Andorra
- **Nordics** — Sweden, Norway, Denmark, Finland, Iceland, Faroe Islands
- **Southern Europe** — Spain, Portugal, Italy, Greece, Malta, Cyprus, San Marino,
  Vatican City, Gibraltar
- **Central & Eastern Europe** — Poland, Czechia, Slovakia, Slovenia, Hungary, Romania,
  Bulgaria, Croatia, Estonia, Latvia, Lithuania
- **Western Balkans & Eastern Europe** — Serbia, Bosnia and Herzegovina, North Macedonia,
  Montenegro, Albania, Kosovo, Moldova, Ukraine, Turkey
- **Crown dependencies** — Jersey, Guernsey, Isle of Man

| Zone | Covers |
|---|---|
| `--zone europe` | **default** — everything above |
| `--zone eu+uk` | EU 27 + Norway, Iceland, Liechtenstein + Switzerland + UK |
| `--zone eea+ch` | EU 27 + Norway, Iceland, Liechtenstein + Switzerland |
| `--zone eea` | EU 27 + Norway, Iceland, Liechtenstein |
| `--zone eu27` | EU member states only |
| `--zone all-europe` | `europe` plus Russia and Belarus |

Russia and Belarus are recognised as European but sit outside the default zone, because
applying there is impractical for most people. `--zone all-europe` includes them.

Remote postings count when they name Europe, the EU, EMEA, the Nordics, Benelux, DACH or the
Baltics. `--include-global-remote` also keeps worldwide-remote roles.

## Experience level

Only **entry-level, graduate and internship** roles are kept. Two things enforce this:

- titles carrying `senior`, `sr`, `staff`, `principal`, `lead`, `head of`, `director`,
  `manager`, `architect`, `expert`, `II`/`III`, `Leiter`, `erfahrene` are rejected outright
- postings whose body demands more than 3 years of experience are rejected, read from English,
  German, French, Dutch, Italian and Spanish phrasing

Internships count as entry level and are kept — `Praktikum`, `stage`, `stagiaire`, `intern`.
Roles needing **current university enrollment** are still dropped, because they are closed to
graduates: `Werkstudent`, `Pflichtpraktikum`, thesis projects, PhD positions. Add
`--allow-student-jobs` to keep them.

| Flag | Behaviour |
|---|---|
| `--level entry` | default. Drops senior titles and >3-year demands; keeps postings that state no level |
| `--level entry-strict` | additionally requires an explicit entry-level signal — a much shorter, cleaner list |
| `--level any` | no seniority filtering |
| `--max-years N` | change the experience ceiling (default 3) |

`entry` is the default because most EU postings state no level at all; `entry-strict` typically
returns a third as many rows, all of them explicitly junior. Try both and keep what suits you.

## How it finds jobs

**Layer 1 — public APIs (`scripts/jobfind.py`).** Queried directly, no credentials:

| Source | Coverage |
|---|---|
| Arbeitnow | pan-European, strongest in DE/AT/CH/NL/FR/UK; ~3,300 postings per run |
| Remotive, Jobicy, Himalayas | remote roles, filtered to Europe-eligible |
| Platsbanken (JobTech) | **Sweden's official national job bank** — every advertised Swedish vacancy, no key |
| Greenhouse, Lever, Ashby | 44 company career sites across the UK, DACH, Benelux, France, Nordics and Southern Europe |
| Adzuna *(optional key)* | national job boards across 10 countries including the **UK** |
| Jooble *(optional key)* | 15 more countries including the Nordics and CEE |

**Layer 2 — web search.** LinkedIn, Indeed, StepStone, EURES and most national boards publish
no open API and their terms disallow scraping, so `/eu-job-finder:find-jobs` has Claude search
them and pass any individual postings through `scripts/add_links.py`, which re-checks and
deduplicates them before they reach `apply.txt`.

### Widening coverage

**1. Add the two free API keys.** They reach national boards the keyless sources do not —
Norway, Denmark, Finland, Czechia, Slovakia, Austria, Ireland, and much more of the UK:

```
/eu-job-finder:setup-keys --show      # check what is configured
```

- **Adzuna** — <https://developer.adzuna.com> → an `app_id` and an `app_key`. Ten countries
  including the UK. The bigger win of the two.
- **Jooble** — <https://jooble.org/api/about> → one key. Fifteen countries including the
  Nordics and Central Europe.

```bash
python3 -I scripts/setup_keys.py --adzuna-id ID --adzuna-key KEY
python3 -I scripts/setup_keys.py --jooble-key KEY
python3 -I scripts/setup_keys.py --show       # verifies against the live APIs
```

Each key is tested before being saved, and a key that fails is not saved. Keys go to
`~/.config/eu-job-finder/credentials.env` with `0600` permissions — outside the repository, so
they are never committed, and loaded automatically on the next run. Plain `ADZUNA_APP_ID`,
`ADZUNA_APP_KEY` and `JOOBLE_API_KEY` environment variables work too and take precedence.

**2. Add target employers** to `scripts/sources.json` under `ats_boards`. Check a slug first:
   ```bash
   curl -s -o /dev/null -w '%{http_code}\n' https://boards-api.greenhouse.io/v1/boards/<slug>/jobs
   curl -s -o /dev/null -w '%{http_code}\n' "https://api.lever.co/v0/postings/<slug>?mode=json"
   curl -s -o /dev/null -w '%{http_code}\n' https://api.ashbyhq.com/posting-api/job-board/<slug>
   ```
   `200` means it works. This is how you aim the search at companies you actually want.

## Filtering

Every posting passes four gates. `--explain` shows what each one rejected and why.

**Geography** (`scripts/geo.py`) resolves a free-text location to a country using country
names and aliases (`UK`, `Great Britain`, `Deutschland`, `Türkiye`), ~400 European cities, and
sub-national regions (`Bavaria`, `Île-de-France`, `Berkshire`, `Noord-Brabant`). It rejects
namesake traps — `Paris, Texas` and `London, Ontario` do not pass as European. Where a
location is just a small town, the source's own country is used as a hint. See
*Countries covered* above for the zones.

**Courses and learning adverts** (`scripts/filters.py`) — rejected by title, company and body
text in English, German, French and Dutch: bootcamps, courses, masterclasses, certifications,
degree programmes, `Weiterbildung`, `Umschulung`, `Ausbildung`, `duales Studium`, `opleiding`,
`formation`, `alternance`, plus known course sellers (Udemy, Ironhack, StackFuel, Le Wagon,
CareerFoundry and others). Also rejected: talent pools and speculative-application forms
(`Initiativbewerbung`, `candidature spontanée`), and student-only roles such as `Werkstudent`
and `Pflichtpraktikum` (keep them with `--allow-student-jobs`).

**Experience level** (`scripts/filters.py`) drops anything above entry level, as described
above.

**Relevance** (`scripts/scoring.py`) scores each posting against `config/profile.json`:
role titles dominate, skills add up to a cap, graduate/junior/internship titles gain, a long
experience demand in the body costs points, and visa-sponsorship or relocation language earns a
bonus. `min_title_role_weight` stops a generic
title like *software engineer* qualifying on skill overlap alone. Raise `--min-score` for a
shorter, sharper list.

**Duplicates** are removed by canonical URL and by company+title, since the same posting often
appears on several boards.

## Tuning

`config/profile.json` is meant to be edited. `extract_profile.py` only gives you a starting
point — it detects which of ~200 skills and ~60 role titles appear in your CV, then adds the
sibling roles of whichever family your CV belongs to.

| Problem | Fix |
|---|---|
| Too few results | lower `--min-score`, add `--include-global-remote`, add employers to `sources.json`, add an Adzuna key |
| Too many irrelevant results | raise `--min-score`, raise `min_title_role_weight`, delete unwanted keys from `role_titles` |
| A role you would take is missing | `extract_profile.py --add-role "<title>"` |
| Mid-level roles still appearing | use `--level entry-strict`, or lower `--max-years` |
| You want senior roles too | `--level any`, and invert `seniority_boost` / `seniority_penalty` in the JSON |
| Your CV changed | re-run with `--cv <path>`; the profile is rebuilt before the search |
| Ads demanding German fluency | already down-ranked; drop `--penalise-language german` if you are fluent |

## Privacy

Only generic role keywords (`data analyst`, `data engineer`) are ever sent to a job board.
Your name, email, phone number and CV text are never transmitted — `extract_profile.py` strips
contact details before parsing, and `config/profile.json` contains none. Everything else stays
on your machine.

## Layout

```
eu-job-finder/
├── .claude-plugin/plugin.json, marketplace.json
├── commands/find-jobs.md, job-profile.md     # slash commands
├── skills/eu-job-search/SKILL.md             # natural-language entry point
├── config/profile.example.json               # template; your real profile is gitignored
└── scripts/
    ├── jobfind.py           # fetch, filter, score, write apply.txt
    ├── extract_profile.py   # CV + cover letter -> profile.json
    ├── add_links.py         # safely merge web-search finds into apply.txt
    ├── setup_keys.py        # store and verify the optional Adzuna / Jooble keys
    ├── geo.py               # EU/EEA location resolution
    ├── filters.py           # course / non-vacancy rejection
    ├── scoring.py           # relevance scoring
    └── sources.json         # endpoints and target employers
```

## Limits worth knowing

- Coverage is uneven across the continent. The UK, France, Germany, the Netherlands and
  Sweden return plenty. Norway, Denmark, Finland, Central and Eastern Europe and the Balkans
  return little from the keyless sources — the zone filter accepts them, there is just less to
  find. The Adzuna and Jooble keys above are the fix; Sweden is already covered keylessly by
  Platsbanken, and only Sweden publishes an open national API.
- LinkedIn and Indeed are reachable only through the web-search layer, which finds fewer
  postings than their own search pages would. There is no API that would change this.
- Postings are deduplicated by URL and company+title, but the same job advertised with a
  different title at a different source can still appear twice.
- Courses are filtered by keyword. A course advert worded entirely like a job ad can slip
  through; the pattern lists in `filters.py` are easy to extend when you spot one.

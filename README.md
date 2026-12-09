# Europe Job Finder

A Claude Code plugin that starts from **your CV**, works out what you are a match for, finds
**entry-level, graduate and internship** openings across **Europe**, and writes their
application links into `apply.txt` — one URL per row, nothing else.

Senior, lead and principal roles are dropped. So are postings demanding a language you do not
speak, and courses, bootcamps, degree programmes and other learning adverts.

## Two ways to run it

**Claude Desktop** (attach your CV in a chat) — the plugin's commands and skills are Claude
Code features and do not run in the Desktop chat app, so Desktop talks to the same engine
through an MCP server:

```bash
python3 -I scripts/install_claude_desktop.py                 # preview
python3 -I scripts/install_claude_desktop.py --apply \
    --output ~/Desktop/apply.txt                             # register it
```

Quit Claude Desktop completely, reopen it, then attach your CV and say *"find me entry-level
data jobs in Europe"*. Claude reads the attachment, calls `analyze_cv` with its text, then
`find_jobs`, and lists the matches with links. Only the `mcpServers` section of Claude
Desktop's config is touched, a timestamped backup is written first, and
`--remove` undoes it.

The tools it exposes:

| Tool | Does |
|---|---|
| `analyze_cv` | builds the match profile from your CV's text — **call first** |
| `analyze_cv_file` | same, from a file path on the machine |
| `find_jobs` | searches and returns ranked matches, and writes `apply.txt` |
| `show_profile` | what the current profile targets |
| `check_api_keys` | whether the optional Adzuna/Jooble keys are set |

`find_jobs` takes one to two minutes. Reading a PDF needs `pypdf` installed for whichever
interpreter you register (`pip install pypdf`); passing CV *text* needs nothing.

**Claude Code** (terminal, IDE, or the desktop app's Code pane) — the full plugin with slash
commands and the skill:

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
| `apply_detail.tsv` | same postings with score, title, company, country, matched keywords, and what each posting says about work authorisation, for review |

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

## Language barrier

A posting that demands a language above the level you actually have is a real barrier, so it
is **rejected**, not merely down-ranked. The levels you speak live in `config/profile.json`:

```json
"languages_known": { "english": "c2", "turkish": "native", "german": "a2" }
```

`extract_profile.py` reads these from the CV's own language section — "Turkish (Native),
English (Advanced, IELTS 7.5), German (Pre-intermediate)" resolves to the three values above —
and `--language german:b1` overrides any of them. Levels: `a1 a2 b1 b2 c1 c2 native`.

What it understands, in English, German, French, Dutch, Swedish, Norwegian, Danish, Finnish,
Polish, Czech, Spanish, Italian and more:

| Posting says | Read as | With German at A2 |
|---|---|---|
| `fluent German required`, `verhandlungssichere Deutschkenntnisse`, `Deutsch C1` | C1 | rejected |
| `gute Deutschkenntnisse sind Voraussetzung`, `German (B2)` | B2 | rejected |
| `conversational German required` | B1 | rejected |
| `Grundkenntnisse Deutsch`, `basic German` | A2 | kept |
| `German is a plus`, `von Vorteil`, `meriterande`, `mile widziane` | not required | kept |
| `you will support our German customers` | a mention, no level | kept |
| `our working language is English`, `no German needed` | English is enough | kept |

Three rules keep it honest:

- a language named with **no level and no requirement wording** is a mention, not a demand
- **optional wording wins** over a level: "fluent German is a plus" does not reject
- a language you have at **C1 or above never blocks you** — at that point a "native speaker"
  line is far more likely loose wording than a real barrier

`--ignore-language-barrier` turns the filter off; `languages_known: {}` has the same effect.

## Work authorisation

A posting that says you must already hold the right to work, or that the employer will not
sponsor a visa, is a harder barrier than any skill gap — and it is often one line buried
4,000 characters into the description. Every posting's body is read for it, and the finding
goes in the review table's last two columns:

| `work_auth` | means |
|---|---|
| `needs-own-permit` | you must already hold the right to work there ("a valid work and residence permit is required for non-EU applicants") |
| `no-sponsorship` | the employer says it will not sponsor ("We do not sponsor visas") |
| `no-future-sponsorship` | the employer wants someone who will **never** need sponsoring ("the legal right to work in the UK without sponsorship now or in the future", "including to those on Graduate Visas") |
| `needs-nationality` | a particular citizenship is demanded ("Svenskt medborgarskap samt godkänd säkerhetsprövning", "French nationality is a hard requirement") — no employer can sponsor a passport, so this is flagged for you to judge and never dropped |
| `sponsors-visa` | the employer says it will ("Visa sponsorship: we sponsor visas for the right candidates") |
| `sponsorship-unclear` | the posting says **both** — read it yourself; see below |
| `silent` | the body was read and says nothing about it |
| `not-checked` | no body was ever fetched (links added by hand) |

`work_auth_said` quotes the posting's own words, so you can judge the call without opening
the page. `work_auth` says what the **posting** says; the `fit` column says what that means
for **you**, and the two are kept apart on purpose — conflating them is how a routine "right
to work required" line gets read as a refusal.

| `fit` | means |
|---|---|
| `blocked` | you cannot take this: it needs authorisation you do not have, or demands someone who will never need sponsoring |
| `time-limited` | you can take it now, but this employer says it will not sponsor, so the job cannot outlast your permit |
| `permit-unstated` | it is in a country your `work_authorization` does not cover and the posting says nothing either way — you would need a permit or sponsorship, and will have to ask |
| `check` | the posting says both things, or demands a nationality — only you can settle it |
| `ok` | nothing in the posting stands in your way |

`permit-unstated` exists because silence is the normal case and must not be reported as `ok`.
Holding the right to work in one country says nothing about the next one: with
`work_authorization: ["germany"]`, a Swedish posting that never mentions permits is
not clear — it is simply unexamined, and for most readers it means sponsorship.

Two limits worth knowing:

- **`silent` is not "no permit needed".** About 92% of postings say nothing, and most
  European employers simply assume you can work there. Silence means the posting is silent.
- **`sponsorship-unclear` is not a hedge for its own sake.** One employer writes "We do
  sponsor visas! However, we aren't able to successfully sponsor visas for every role";
  another writes "we are not able to offer visa sponsorship for this role … keep an eye on
  our careers site for opportunities where we are". The first is an offer with a caveat, the
  second a refusal with a consolation, and no wording reliably separates them. Rather than
  guess and send you away from an employer that would have sponsored you, the engine says it
  cannot tell and quotes both halves.

By default **nothing is dropped** for work authorisation — postings are only labelled,
because guessing someone's immigration status wrong either buries good jobs or hides a hard
requirement. To have the engine act on it, say where you may already work:

```json
"work_authorization": ["eu"]
```

Accepted values are zone names (`eu`, `eea`, `eea+ch`, `eu+uk`, `europe`) and country names,
in any mix: `["germany", "uk"]`. An empty list, `[]`, means you hold no right to work in
Europe yet.

If your right to work is **time-limited** — a post-study or graduate visa, a working-holiday
permit — add `"needs_sponsorship_later": true`. Such a permit allows work today with no
sponsor, so "you must have the right to work here" is satisfied while "without sponsorship
now or in the future" is not. With it set, an employer who says it never sponsors is marked
`time-limited` rather than `ok`, because the job ends when the permit does.

With the field set, `--work-auth drop` removes postings that rule you out; `--work-auth flag`
(the default) keeps them and records why. `time-limited` is never dropped — it is a job you
can actually take. With `work_authorization` absent, the engine only labels, whatever the
flag says.

The same requirement is read in the language the posting is written in — Swedish
*arbetstillstånd*, French *autorisation de travail*, German *Arbeitserlaubnis*, Dutch
*werkvergunning* and the equivalents in Italian, Spanish, Polish, Czech, Portuguese, Danish,
Norwegian and Finnish. This matters more than it sounds: a third of the European results come
from Sweden's national job bank, and English-only patterns read every one of those postings
as silent.

Detection is tested against 163 sentences taken verbatim from live postings
(`tests/test_work_auth.py`): 146 from one aggregator and 17 from a scan of 8,997 postings
across every source. 84 of them mention "sponsor", "visa" or "permit" in a sense that has
nothing to do with immigration — an executive sponsor, a sponsored gym membership, Amazon
Sponsored Products, construction permitting, "where legally permitted", a travel
coordinator who must "handle visa support", HelloFresh inviting applicants to *include*
permit documents rather than requiring them, and the French *visant*, which contains "visa".

## Experience level

Only **entry-level, graduate and internship** roles are kept. Two things enforce this:

- titles carrying `senior`, `sr`, `staff`, `principal`, `lead`, `head of`, `director`,
  `manager`, `architect`, `expert`, `II`/`III`, `Leiter`, `erfahrene` are rejected outright
- postings whose body demands more than 1 year of experience are rejected, read from English,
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
| `--max-years N` | change the experience ceiling (default 1) |

`entry` is the default because most EU postings state no level at all; `entry-strict` typically
returns a third as many rows, all of them explicitly junior. Try both and keep what suits you.

## How it finds jobs

**Layer 1 — public APIs (`scripts/jobfind.py`).** Queried directly, no credentials:

| Source | Coverage |
|---|---|
| Arbeitnow | pan-European, strongest in DE/AT/CH/NL/FR/UK; ~3,300 postings per run |
| Remotive, Jobicy, Himalayas | remote roles, filtered to Europe-eligible |
| Platsbanken (JobTech) | **Sweden's official national job bank** — every advertised Swedish vacancy, no key |
| Greenhouse, Lever, Ashby | 61 company career sites across the UK, DACH, Benelux, France, Nordics and Southern Europe |
| Adzuna *(optional key)* | national job boards across 10 countries including the **UK** |
| Jooble *(optional key)* | 15 more countries including the Nordics and CEE |

**Layer 2 — web search.** LinkedIn, Indeed, StepStone, EURES and most national boards publish
no open API and their terms disallow scraping, so `/eu-job-finder:find-jobs` has Claude search
them and pass any individual postings through `scripts/add_links.py`, which re-checks and
deduplicates them before they reach `apply.txt`.

Links added this way can carry a label, and the label survives a rewrite:

```
python3 scripts/add_links.py -o apply.txt \
  --label "UNVERIFIED - found by web search, not opened to confirm" \
  --url https://... --title "Graduate Data Analyst 2027" \
  --company "Employer" --country "United Kingdom" \
  --location "London - closes 3 Jan 2027, needs UK right to work"
```

Each link is scored against the profile and written into the review table like
any other row, so the whole list sorts together. The score comes from the
**title alone**: these links exist because the board refuses automated
requests, so there is no body to read, and the skill and language parts of the
score cannot be computed. Two consequences worth knowing:

- a title-only score is not comparable with an engine score for the same job,
  and the `source` column reads `web-unverified(title-score)` to say so;
- titles that match the profile equally well score identically, so the number
  separates a hand-added link from an off-target one but does not rank several
  good ones against each other.

The label is written as a `# ...` line above the block. Everything from the
first `#` line to the end of `apply.txt` is treated as hand-added: `jobfind.py`
carries it across even under `--mode replace`, and keeps the matching rows in
the review table, because the engine did not find those links and will not find
them again.

> **Where named graduate schemes live.** The UK and EU graduate boards — Gradcracker, Bright
> Network, TargetJobs, Prosple, Milkround, JobTeaser — carry most postings actually *titled*
> "Graduate Data Analyst", and all of them refuse automated requests (HTTP 403). Layer 1 cannot
> see them at all. Two things reach them: the **Adzuna key**, which indexes a good share of the
> UK graduate market, and Layer 2's web search. Without the key, expect Layer 1 to return
> internships and junior-titled roles rather than named graduate programmes.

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

**Language** (`scripts/language.py`) drops postings demanding a language above your level, as
described above.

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
| Your language level improved | `--language german:b2`, or edit `languages_known` |
| Language filter too aggressive | `--ignore-language-barrier`, and check `--explain` for what it caught |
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
    ├── mcp_server.py        # MCP server for Claude Desktop
    ├── install_claude_desktop.py  # registers that server with Claude Desktop
    ├── geo.py               # EU/EEA location resolution
    ├── filters.py           # course, non-vacancy and seniority rejection
    ├── language.py          # CEFR language-requirement detection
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
- In Claude Desktop the CV is passed as text, so whatever Claude extracts from the attachment
  is what gets parsed. A heavily designed CV (columns, graphics) can extract badly; check what
  `analyze_cv` reports back, and use `analyze_cv_file` on the original if it looks wrong.
- The language filter reads stated requirements, not the language the ad is written in. A
  German-language ad that never states a German requirement is kept, which is usually right
  for tech roles but not always. `--explain` shows every posting it rejected and why.

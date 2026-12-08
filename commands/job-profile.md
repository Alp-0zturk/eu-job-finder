---
description: Build or retune the CV matching profile used by the EU job search
argument-hint: "<path-to-cv> [path-to-cover-letter]"
allowed-tools: Bash, Read
---

# Build the job-matching profile

Turn the user's CV (and cover letter, if given) into
`${CLAUDE_PLUGIN_ROOT}/config/profile.json`, which drives all scoring. **The CV is the origin
point of the whole plugin** — nothing is searched for until it has been read, and the profile
is the only thing postings are matched against.

The profile targets **entry-level, graduate and internship** roles by default.

## Run the extractor

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/extract_profile.py" $ARGUMENTS \
  --penalise-language german --penalise-language french --penalise-language dutch
```

Arguments are the CV path and optionally the cover letter path. If `$ARGUMENTS` is empty, ask
the user where their CV is; look in `~/Desktop` and `~/Downloads` for likely candidates first
and offer what you find rather than guessing.

Reading a PDF needs `pypdf`. If the import fails, either `pip install pypdf` or ask the user
for a `.txt`/`.docx` copy.

Languages are read from the CV's own language section. Check what was detected and correct it
with `--language`, which is authoritative:

```bash
--language english:c2 --language turkish:native --language german:a2
```

Levels are `a1 a2 b1 b2 c1 c2 native`. Getting these right matters: a posting demanding a
language above the stated level is rejected outright, so an understated level silently throws
away reachable jobs, and an overstated one fills `apply.txt` with roles the user cannot do.
Ask the user rather than guessing if the CV is vague.

## Review the result with the user

Read the generated `profile.json` and show them:

- the target job titles and their weights
- the skills detected from the CV
- the `search_queries` that will be sent to keyword-based sources
- `min_score`, the relevance cutoff
- `experience_level` and `max_years_experience`, the entry-level gate
- `languages_known`, the languages they speak and at what CEFR level

Then check the obvious failure modes:

- **Roles missing** that they would take — add with `--add-role "<title>"`.
- **Roles present** that they do not want — remove the key from `role_titles` in the JSON.
- **Skills missed** because the CV words them differently — add with `--add-skill "<skill>"`.
- **Seniority** — senior, lead, principal, manager and architect titles are rejected outright,
  as is anything demanding more than `max_years_experience` (default 3). If the user wants
  those roles too, rebuild with `--level any`. For a stricter list that requires an explicit
  junior/graduate/intern signal, use `--level entry-strict`.

Editing `config/profile.json` by hand is expected and supported; the extractor is only a
starting point. After any change, confirm the file still parses:

```bash
python3 -c "import json,sys; json.load(open(sys.argv[1])); print('profile.json OK')" \
  "${CLAUDE_PLUGIN_ROOT}/config/profile.json"
```

## Privacy

`profile.json` deliberately holds no name, email or phone number — `extract_profile.py` strips
contact details before parsing. The CV text never leaves the machine, and only generic role
keywords are ever sent to a job board. Keep it that way: do not add personal details to the
profile or to any search query.

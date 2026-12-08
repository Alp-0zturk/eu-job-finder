---
description: Add or check the optional Adzuna and Jooble API keys that widen country coverage
argument-hint: "[--show] [--adzuna-id ID --adzuna-key KEY] [--jooble-key KEY]"
allowed-tools: Bash, Read
---

# Set up the optional job-board API keys

The plugin works without these. They add national job boards that the free keyless sources do
not reach — **Norway, Denmark, Finland, Czechia, Slovakia, Austria, Ireland** and much more of
the **UK**.

## 1. Show what is configured

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/setup_keys.py" --show
```

This tests whatever is stored against the live APIs and prints masked values. Run it first.

## 2. If a key is missing, point the user at the right page

Do not try to register for them — both require creating an account, which only they can do.
Give them the link and what to copy back:

- **Adzuna** — <https://developer.adzuna.com> → sign up → they get an **app_id** *and* an
  **app_key** (two values). Free tier, no payment details. This is the bigger win of the two:
  ten countries including the UK.
- **Jooble** — <https://jooble.org/api/about> → request API access → they get a **single key**.
  Fifteen countries including the Nordics and Central Europe.

## 3. Save what they give you

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/setup_keys.py" --adzuna-id <ID> --adzuna-key <KEY>
python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/setup_keys.py" --jooble-key <KEY>
```

Each key is verified against the live API before being saved. A key that fails is **not**
saved — report the failure and the reason rather than retrying with `--force`. The most common
mistake is swapping the Adzuna app_id and app_key.

Keys land in `~/.config/eu-job-finder/credentials.env` with `0600` permissions, outside the
repository, and `jobfind.py` loads them automatically on the next run.

## 4. Confirm the gain

Re-run the search and compare the country spread:

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/jobfind.py" -o apply.txt --dry-run
```

Report which countries appear that did not before.

## Handling the keys

Treat the key values as secrets:

- never echo a full key back to the user, into a file in the project, or into a commit
- never pass one as a URL the user can see in full; the script masks them in all its output
- if the user pastes a key into the chat, save it with the script and do not repeat it

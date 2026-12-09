"""Scores a posting against the CV-derived profile in config/profile.json."""

import re

from filters import required_years

_WORD_CACHE = {}


def _has(text, phrase):
    """Whole-phrase containment, cached. 'r' must not match inside 'your'."""
    pat = _WORD_CACHE.get(phrase)
    if pat is None:
        pat = re.compile(r"(?<![a-z0-9+#.])" + re.escape(phrase) + r"(?![a-z0-9+#])", re.I)
        _WORD_CACHE[phrase] = pat
    return bool(pat.search(text))


def strip_html(text):
    text = re.sub(r"<[^>]+>", " ", str(text or ""))
    text = re.sub(r"&[a-z]+;|&#\d+;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def score_job(job, profile, require_title_match=True):
    """Return (score, detail dict). Score of None means hard-rejected."""
    title = str(job.get("title") or "")
    body = strip_html(job.get("description"))[:8000]
    both = title + " \n " + body

    detail = {"title_roles": [], "skills": [], "seniority": [], "bonus": [],
              "penalty": [], "reject": None}

    for bad in profile.get("exclude_titles", []):
        if _has(title, bad):
            detail["reject"] = f"excluded field in title ('{bad}')"
            return None, detail

    total = 0.0

    # --- role titles: the dominant signal -----------------------------------
    title_hits = []
    body_hits = []
    for role, weight in profile.get("role_titles", {}).items():
        if _has(title, role):
            title_hits.append((role, weight))
        elif _has(body, role):
            body_hits.append((role, weight))

    if require_title_match and not title_hits:
        detail["reject"] = "no target role in the job title"
        return None, detail

    # A weak, generic title ("software engineer") must not qualify on its own:
    # with a rich CV its skill matches alone can clear the score cutoff. Require
    # the best title hit to be a role the profile actually targets strongly.
    floor = profile.get("min_title_role_weight", 0)
    if require_title_match and floor and title_hits:
        best = max(w for _, w in title_hits)
        if best < floor:
            detail["reject"] = (f"title role too generic (best weight {best} "
                                f"< floor {floor})")
            return None, detail

    for role, weight in sorted(title_hits, key=lambda x: -x[1])[:2]:
        total += weight
        detail["title_roles"].append(role)
    for role, weight in sorted(body_hits, key=lambda x: -x[1])[:3]:
        total += min(weight, 2)

    # --- skills -------------------------------------------------------------
    skill_total = 0.0
    for skill, weight in profile.get("skills", {}).items():
        if _has(title, skill):
            skill_total += weight * 1.5
            detail["skills"].append(skill)
        elif _has(body, skill):
            skill_total += weight
            detail["skills"].append(skill)
    total += min(skill_total, profile.get("skill_cap", 20))

    # --- seniority fit ------------------------------------------------------
    for term, weight in profile.get("seniority_boost", {}).items():
        if _has(title, term):
            total += weight
            detail["seniority"].append(f"+{term}")
    for term, weight in profile.get("seniority_penalty", {}).items():
        if _has(title, term):
            total += weight
            detail["seniority"].append(f"{term}")

    # Experience demands stated in the body. Read through filters so that a
    # company's own boast ("our team has 10 years of experience", "founded 8
    # years ago") is not charged to the candidate: penalising those sank the
    # graduate adverts that talk up their team.
    yrs = required_years(body)
    if yrs is not None:
        if yrs >= 8:
            total -= 10
            detail["penalty"].append(f"{yrs}+ years required")
        elif yrs >= 5:
            total -= 6
            detail["penalty"].append(f"{yrs}+ years required")
        elif yrs >= 3:
            total -= 2
            detail["penalty"].append(f"{yrs}+ years required")

    # --- language requirements ---------------------------------------------
    for phrase, weight in profile.get("language_penalty", {}).items():
        if re.search(phrase, both, re.I):
            total += weight
            detail["penalty"].append(phrase)
            break

    # --- bonuses ------------------------------------------------------------
    for phrase, weight in profile.get("bonus", {}).items():
        if re.search(phrase, body, re.I):
            total += weight
            detail["bonus"].append(phrase)

    detail["skills"] = sorted(set(detail["skills"]))[:12]
    return round(total, 1), detail

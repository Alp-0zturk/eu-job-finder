#!/usr/bin/env python3
"""
extract_profile.py - turn a CV (and optionally a cover letter) into config/profile.json.

    python3 extract_profile.py ~/Desktop/cv.pdf ~/Downloads/cover_letter.pdf

Reads .pdf (needs pypdf), .txt, .md, .markdown and .html. Detects which role
titles and skills from a built-in taxonomy actually appear in your documents and
writes a weighted profile that jobfind.py scores against.

PRIVACY: contact details are deliberately NOT written to profile.json, and the
document text never leaves this machine. profile.json holds only role keywords,
skill keywords and weights.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN_ROOT = HERE.parent

# --------------------------------------------------------------------------- #
# Taxonomy. Role weight = how strongly that title in a job ad signals a match.
# --------------------------------------------------------------------------- #
ROLE_TAXONOMY = {
    # data / analytics
    "data scientist": 14, "data science": 11, "data analyst": 14,
    "data analytics": 10, "business intelligence": 11, "bi developer": 11,
    "bi analyst": 11, "analytics engineer": 13, "data engineer": 13,
    "data engineering": 10, "big data engineer": 12, "etl developer": 10,
    "data quality": 12, "data governance": 10, "data steward": 10,
    "data management": 9, "data warehouse": 9, "database developer": 9,
    "reporting analyst": 9, "insight analyst": 10, "quantitative analyst": 10,
    "business analyst": 8, "research analyst": 8, "statistician": 9,
    "data operations": 9, "data platform": 9,
    # ML / AI
    "machine learning engineer": 14, "machine learning": 10,
    "ml engineer": 14, "mlops": 11, "ai engineer": 13, "ai researcher": 10,
    "research engineer": 10, "deep learning": 9, "nlp engineer": 10,
    "computer vision": 9, "llm engineer": 12, "applied scientist": 11,
    "research scientist": 10, "ai developer": 11,
    # graduate schemes and entry programmes, which are worded as the role
    "graduate data analyst": 14, "graduate data scientist": 14,
    "graduate data engineer": 13, "graduate analyst": 12,
    "graduate data": 13, "data graduate": 13, "analytics graduate": 12,
    "graduate scheme": 10, "graduate programme": 10, "graduate program": 10,
    "graduate analytics": 12, "junior data": 13, "data intern": 12,
    "analytics intern": 12, "data science intern": 13,
    "machine learning intern": 13, "data internship": 12,
    "absolventenprogramm": 10, "trainee data": 12,
    # adjacent engineering
    "python developer": 10, "software engineer": 7, "backend engineer": 6,
    "software developer": 7, "platform engineer": 6, "cloud engineer": 7,
    "devops engineer": 5, "data architect": 8,
    # German / French / Dutch equivalents seen on EU boards
    "datenanalyst": 13, "dateningenieur": 12, "data analist": 13,
    "datenwissenschaftler": 13, "ingenieur data": 11,
    "analyste de donnees": 12, "data scientiste": 13,
}

SENIORITY_PREFIX = {
    "junior": 7, "graduate": 8, "entry level": 7, "entry-level": 7,
    "trainee": 5, "associate": 4, "early career": 7, "intern": 5,
    "internship": 5, "new grad": 8, "campus": 4, "praktikum": 4,
    "einsteiger": 6, "absolvent": 7, "berufseinsteiger": 7, "debutant": 6,
    "nachwuchs": 5, "stagiaire": 4,
}
SENIORITY_PENALTY = {
    "senior": -7, "sr.": -7, "staff": -9, "principal": -11, "lead": -7,
    "team lead": -9, "head of": -13, "director": -14, "chief": -14,
    "vp": -13, "vice president": -13, "manager": -6, "architect": -5,
    "expert": -4, "specialist ii": -4, "iii": -5, "senior/": -7,
}

SKILL_TAXONOMY = {
    # languages
    "python": 3, "sql": 3, "r": 2, "scala": 1, "java": 1, "c++": 1, "c#": 1,
    "javascript": 1, "typescript": 1, "bash": 1, "html": 1, "css": 1, "c": 1,
    # data libs
    "pandas": 2, "numpy": 2, "scikit-learn": 2, "sklearn": 2, "pytorch": 3,
    "tensorflow": 2, "keras": 1, "xgboost": 2, "scipy": 1, "matplotlib": 1,
    "statsmodels": 1, "polars": 1, "jupyter": 1,
    # platforms
    "spark": 2, "pyspark": 2, "hadoop": 1, "airflow": 2, "dbt": 2,
    "snowflake": 2, "databricks": 2, "bigquery": 2, "redshift": 1,
    "kafka": 1, "postgresql": 2, "postgres": 2, "mysql": 2, "sqlite": 1,
    "mongodb": 1, "sql server": 1, "oracle": 1, "duckdb": 1, "knime": 2,
    # BI
    "power bi": 3, "powerbi": 3, "tableau": 2, "looker": 2, "qlik": 1,
    "excel": 1, "dax": 1, "ssrs": 1, "grafana": 1,
    # cloud / ops
    "azure": 2, "aws": 2, "gcp": 2, "google cloud": 2, "docker": 2,
    "kubernetes": 1, "terraform": 1, "git": 1, "github": 1, "linux": 1,
    "ci/cd": 1, "firebase": 1,
    # concepts
    "etl": 2, "elt": 2, "data pipeline": 2, "data modelling": 2,
    "data modeling": 2, "machine learning": 3, "deep learning": 2,
    "statistics": 2, "time series": 2, "forecasting": 2, "nlp": 2,
    "computer vision": 2, "cnn": 1, "lstm": 1, "neural network": 2,
    "a/b testing": 1, "regression": 1, "classification": 1, "clustering": 1,
    "data visualisation": 2, "data visualization": 2, "dashboard": 1,
    "llm": 3, "large language model": 3, "generative ai": 2, "rag": 2,
    "prompt engineering": 1, "ai agent": 2, "mlops": 2, "feature engineering": 1,
    "data quality": 3, "data governance": 2, "documentation": 1,
}

# Fields that are a different career; a hit in the title is a hard reject.
EXCLUDE_TITLES = [
    "sales", "account executive", "account manager", "business development",
    "recruiter", "recruitment", "talent acquisition", "hr ", "human resources",
    "nurse", "physician", "driver", "warehouse", "cleaner", "chef", "cook",
    "waiter", "barista", "security guard", "teacher", "lecturer", "professor",
    "social worker", "accountant", "bookkeeper", "payroll", "paralegal",
    "lawyer", "attorney", "real estate", "insurance agent", "call cent",
    "customer service", "customer support", "telesales", "field service",
    "mechanic", "electrician", "plumber", "welder", "machine operator",
    "pflegefachkraft", "erzieher", "verkaufer", "lagerhelfer", "koch",
    "kraftfahrer", "friseur", "monteur", "pflegehelfer", "servicetechniker",
]

# How a CV words its own language levels, mapped onto CEFR.
CV_LEVEL_WORDS = {
    "native": "native", "mother tongue": "native", "mothertongue": "native",
    "first language": "native", "bilingual": "native",
    "fluent": "c1", "proficient": "c1", "advanced": "c1", "full professional": "c1",
    "business fluent": "c1", "excellent": "c1", "very good": "c1",
    "upper intermediate": "b2", "upper-intermediate": "b2", "good": "b2",
    "working knowledge": "b2", "professional": "b2", "intermediate": "b1",
    "conversational": "b1", "communicative": "b1",
    "pre-intermediate": "a2", "pre intermediate": "a2", "elementary": "a2",
    "basic": "a2", "basics": "a2", "beginner": "a2", "limited": "a2",
    "a1": "a1", "a2": "a2", "b1": "b1", "b2": "b2", "c1": "c1", "c2": "c2",
}

CV_LANGUAGE_NAMES = [
    "english", "turkish", "german", "french", "dutch", "spanish", "italian",
    "portuguese", "swedish", "norwegian", "danish", "finnish", "polish",
    "czech", "slovak", "hungarian", "romanian", "greek", "russian",
    "ukrainian", "serbian", "croatian", "arabic", "chinese", "mandarin",
    "japanese", "hebrew", "hindi", "urdu", "persian", "farsi",
]


def detect_languages(text):
    """Read "Turkish (Native), English (Advanced), German (Pre-intermediate)".

    Looks just after each language name for a level word or CEFR code. English
    is floored at C1: the CV is written in English, so a lower reading is an
    artefact of wording and would wrongly reject almost every posting.
    """
    hay = re.sub(r"\s+", " ", text.lower())
    out = {}
    for lang in CV_LANGUAGE_NAMES:
        for m in re.finditer(r"(?<![a-z])" + lang + r"(?![a-z])", hay):
            window = hay[m.end():m.end() + 60]
            best = None
            for word, level in CV_LEVEL_WORDS.items():
                pos = window.find(word)
                if pos != -1 and (best is None or pos < best[0]):
                    best = (pos, level)
            if best:
                out[lang] = best[1]
                break
    # IELTS 7.0+ is C1/C2 territory.
    m = re.search(r"ielts\D{0,12}(\d(?:\.\d)?)", hay)
    if m:
        try:
            if float(m.group(1)) >= 7:
                out["english"] = "c2"
        except ValueError:
            pass
    if out.get("english") in (None, "a1", "a2", "b1", "b2"):
        out["english"] = "c1"
    if "mandarin" in out:
        out["chinese"] = out.pop("mandarin")
    return out


LANGUAGE_PENALTY_TEMPLATES = {
    "german": {
        r"\b(fluent|native|business[- ]level|c1|c2)\s+german\b": -6,
        r"\bverhandlungssicher(e|es)?\s+deutsch\b": -7,
        r"\bdeutsch\s*\(?\s*(c1|c2|muttersprach)": -7,
        r"\bsehr gute deutschkenntnisse\b": -6,
        r"\bfli(e|ss)end(e|es)? deutsch\b": -6,
    },
    "french": {
        r"\b(fluent|native|c1|c2)\s+french\b": -6,
        r"\bfran.ais courant\b": -6,
    },
    "dutch": {r"\b(fluent|native|c1|c2)\s+dutch\b": -6},
}

BONUS = {
    r"\bvisa sponsorship\b": 5,
    r"\bsponsor(ship)?\s+(a\s+)?(work\s+)?visa\b": 5,
    r"\brelocation (support|package|assistance|bonus)\b": 4,
    r"\bwork permit\b": 2,
    r"\benglish[- ]speaking (team|environment|company)\b": 3,
    r"\bour working language is english\b": 3,
    r"\bno german (required|needed|necessary)\b": 4,
    r"\bgraduate (program|scheme|role)\b": 4,
    r"\b(0|1|2)\s*-?\s*(1|2|3)?\s*years? of experience\b": 3,
}


# --------------------------------------------------------------------------- #
# Document reading
# --------------------------------------------------------------------------- #
def read_document(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            sys.exit("ERROR: reading a PDF needs pypdf.  pip install pypdf\n"
                     "       (or convert the CV to .txt and pass that instead)")
        reader = PdfReader(str(path))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    if suffix in {".txt", ".md", ".markdown", ".rst"}:
        return path.read_text(errors="replace")
    if suffix in {".html", ".htm"}:
        raw = path.read_text(errors="replace")
        return re.sub(r"<[^>]+>", " ", raw)
    if suffix == ".docx":
        import xml.etree.ElementTree as ET
        import zipfile
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("word/document.xml")
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        return " ".join(
            node.text or "" for node in ET.fromstring(xml).iter(f"{ns}t"))
    sys.exit(f"ERROR: unsupported file type {suffix!r} ({path.name}). "
             "Use .pdf, .txt, .md, .html or .docx")


def strip_contacts(text: str) -> str:
    """Remove personal contact details before any further processing."""
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", " ", text)
    text = re.sub(r"\+?\d[\d\s().-]{7,}\d", " ", text)
    return text


def found_terms(text: str, taxonomy: dict) -> dict:
    hay = text.lower()
    out = {}
    for term, weight in taxonomy.items():
        pattern = r"(?<![a-z0-9+#.])" + re.escape(term) + r"(?![a-z0-9+#])"
        if re.search(pattern, hay):
            out[term] = weight
    return out


def build_profile(cv_text, letter_text, extra_roles, extra_skills,
                  languages, min_score, label, cv_name="", languages_known=None):
    combined = f"{cv_text}\n{letter_text}".lower()

    skills = found_terms(combined, SKILL_TAXONOMY)
    roles = found_terms(combined, ROLE_TAXONOMY)

    # A CV rarely spells out every title worth applying to. Pull in the siblings
    # of whatever family the CV clearly belongs to.
    families = {
        "data scientist": ["data scientist", "data science", "machine learning engineer",
                           "ml engineer", "applied scientist", "research engineer",
                           "ai engineer", "data analyst"],
        "data analyst": ["data analyst", "data analytics", "business intelligence",
                         "bi analyst", "bi developer", "analytics engineer",
                         "reporting analyst", "insight analyst", "data quality"],
        "data engineer": ["data engineer", "analytics engineer", "etl developer",
                          "big data engineer", "data platform", "data warehouse",
                          "data quality", "data management"],
    }
    for anchor, siblings in families.items():
        if anchor in roles or anchor in combined:
            for sib in siblings:
                roles.setdefault(sib, ROLE_TAXONOMY.get(sib, 8))

    for role in extra_roles:
        roles[role.lower()] = ROLE_TAXONOMY.get(role.lower(), 12)
    for skill in extra_skills:
        skills[skill.lower()] = SKILL_TAXONOMY.get(skill.lower(), 2)

    language_penalty = {}
    for lang in languages:
        language_penalty.update(LANGUAGE_PENALTY_TEMPLATES.get(lang.lower(), {}))

    # Search queries for the keyword-based sources (Platsbanken, Adzuna, Jooble).
    core = sorted((r for r, w in roles.items() if w >= 11 and " " in r
                   and not r.startswith(("graduate", "junior", "trainee"))),
                  key=lambda r: -roles[r])[:8]
    # Those sources are keyword searches, so graduate roles are only found if
    # they are asked for by name - a plain "data analyst" query misses
    # "Graduate Data Analyst" on some boards and ranks it low on others.
    grad = [f"graduate {r}" for r in core[:3]] + [f"junior {r}" for r in core[:2]]
    queries = core + grad

    return {
        "label": label,
        "generated_from": "CV + cover letter (contact details excluded)",
        "cv_source": cv_name,
        # Languages you can work in, on the CEFR scale. A posting demanding a
        # level above yours is rejected as a language barrier.
        "languages_known": languages_known or {},
        "min_score": min_score,
        "skill_cap": 20,
        # Only entry-level work is wanted: senior/lead/principal titles and
        # postings demanding more than max_years_experience are dropped outright.
        "experience_level": "entry",
        "max_years_experience": 1,
        # The best-matching role in a job title must carry at least this weight,
        # so a generic "software engineer" cannot qualify on skill overlap alone.
        "min_title_role_weight": 8,
        "search_queries": queries or ["data analyst", "data scientist"],
        "role_titles": dict(sorted(roles.items(), key=lambda kv: -kv[1])),
        "skills": dict(sorted(skills.items(), key=lambda kv: -kv[1])),
        "seniority_boost": SENIORITY_PREFIX,
        "seniority_penalty": SENIORITY_PENALTY,
        "language_penalty": language_penalty,
        "bonus": BONUS,
        "exclude_titles": EXCLUDE_TITLES,
    }


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Build config/profile.json from a CV and cover letter.")
    p.add_argument("cv", help="path to your CV (.pdf, .txt, .md, .docx, .html)")
    p.add_argument("cover_letter", nargs="?", help="optional cover letter")
    p.add_argument("-o", "--output",
                   default=str(PLUGIN_ROOT / "config" / "profile.json"))
    p.add_argument("--label", default="", help="short description of the profile")
    p.add_argument("--add-role", action="append", default=[],
                   help="extra job title to target (repeatable)")
    p.add_argument("--add-skill", action="append", default=[],
                   help="extra skill keyword (repeatable)")
    p.add_argument("--penalise-language", action="append", default=[],
                   dest="languages", choices=["german", "french", "dutch"],
                   help="down-rank ads demanding fluency you do not have (repeatable)")
    p.add_argument("--language", action="append", default=[], dest="known_languages",
                   metavar="LANG:LEVEL",
                   help="a language you speak and its CEFR level, e.g. "
                        "--language english:c2 --language german:a2. Repeatable. "
                        "Overrides what is detected in the CV. Levels: "
                        "a1 a2 b1 b2 c1 c2 native")
    p.add_argument("--min-score", type=float, default=14.0,
                   help="relevance cutoff written into the profile (default 14)")
    p.add_argument("--level", choices=["entry", "entry-strict", "any"],
                   default="entry",
                   help="experience level to target (default entry: entry, "
                        "graduate and internship roles only)")
    p.add_argument("--max-years", type=int, default=1,
                   help="most years of experience a posting may demand (default 1). "
                        "Set it to roughly the experience you have.")
    p.add_argument("--min-title-role-weight", type=float, default=8.0,
                   help="how on-target a job title must be to count at all "
                        "(default 8; lower widens to adjacent roles)")
    p.add_argument("--print-text", action="store_true",
                   help="also dump the extracted document text for checking")
    args = p.parse_args(argv)

    cv_path = Path(args.cv).expanduser()
    if not cv_path.exists():
        sys.exit(f"ERROR: CV not found: {cv_path}")
    cv_text = strip_contacts(read_document(cv_path))

    letter_text = ""
    if args.cover_letter:
        lp = Path(args.cover_letter).expanduser()
        if not lp.exists():
            sys.exit(f"ERROR: cover letter not found: {lp}")
        letter_text = strip_contacts(read_document(lp))

    if args.print_text:
        print(cv_text)
        print("\n--- cover letter ---\n")
        print(letter_text)

    detected = detect_languages(f"{cv_text}\n{letter_text}")
    known = dict(detected)
    for spec in args.known_languages:
        lang, _, level = spec.partition(":")
        lang = lang.strip().lower()
        level = (level or "b2").strip().lower()
        if level not in {"a1", "a2", "b1", "b2", "c1", "c2", "native"}:
            sys.exit(f"ERROR: bad level {level!r} in --language {spec!r}. "
                     "Use a1, a2, b1, b2, c1, c2 or native.")
        known[lang] = level

    label = args.label or f"profile from {cv_path.name}"
    profile = build_profile(cv_text, letter_text, args.add_role, args.add_skill,
                            args.languages, args.min_score, label,
                            cv_name=cv_path.name, languages_known=known)
    profile["min_title_role_weight"] = args.min_title_role_weight
    profile["experience_level"] = args.level
    profile["max_years_experience"] = args.max_years

    out = Path(args.output).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n")

    print(f"wrote {out}")
    print(f"  target roles : {len(profile['role_titles'])}")
    print(f"  skills found : {len(profile['skills'])}")
    print(f"  top roles    : {', '.join(list(profile['role_titles'])[:8])}")
    print(f"  top skills   : {', '.join(list(profile['skills'])[:12])}")
    print(f"  queries      : {', '.join(profile['search_queries'])}")
    print(f"  level        : {profile['experience_level']} "
          f"(max {profile['max_years_experience']} years demanded)")
    print(f"  languages    : " + (", ".join(
        f"{k} {v.upper()}" for k, v in profile["languages_known"].items())
        or "(none detected - no language filtering)"))
    if detected:
        print(f"    detected in CV: " + ", ".join(
            f"{k} {v.upper()}" for k, v in detected.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())

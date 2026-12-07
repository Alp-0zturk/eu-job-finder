"""Rejects anything that is not an actual job opening.

Two jobs here:
  1. drop courses, bootcamps, degrees and other learning adverts
  2. drop postings that are not a specific vacancy (talent pools, open applications)
"""

import re

# --- Learning / training adverts -------------------------------------------
# Matched against the job title. These are things you enrol in, not apply to.
COURSE_TITLE = [
    r"\bbootcamp\b", r"\bboot camp\b", r"\bcourse\b", r"\bcourses\b",
    r"\bmasterclass\b", r"\bmaster class\b", r"\bwebinar\b", r"\bseminar\b",
    r"\bworkshop\b", r"\btutorial\b", r"\bcurriculum\b", r"\bsyllabus\b",
    r"\bcertification program\b", r"\bcertificate program\b", r"\bcertificaat\b",
    r"\bdiploma\b", r"\bmooc\b", r"\bonline degree\b", r"\bdegree program\b",
    r"\bsummer school\b", r"\bwinter school\b", r"\bscholarship\b",
    r"\btraining program(me)?\b", r"\btraining course\b", r"\bupskilling\b",
    r"\breskilling\b", r"\blearn (python|sql|data|to code)\b",
    r"\benrol(l)?\b", r"\btuition\b", r"\bstudy program(me)?\b",
    r"\bacademy program(me)?\b", r"\btraineeship application\b",
    # German / Dutch / French learning adverts, very common on EU boards
    r"\bweiterbildung\b", r"\bumschulung\b", r"\bausbildung\b", r"\bazubi\b",
    r"\bduales studium\b", r"\bstudiengang\b", r"\bfernstudium\b",
    r"\bfortbildung\b", r"\blehrgang\b", r"\bschulung\b", r"\bqualifizierung\b",
    r"\bbildungsgutschein\b", r"\bopleiding\b", r"\bstudieren\b",
    r"\bformation\b", r"\balternance\b", r"\bapprentissage\b", r"\bstudium\b",
]

# Matched against the company / board name: known course sellers.
COURSE_COMPANY = [
    "udemy", "coursera", "edx", "datacamp", "simplilearn", "upgrad",
    "great learning", "greatlearning", "springboard", "codecademy",
    "pluralsight", "ironhack", "le wagon", "wbs coding school", "wbs training",
    "spiced academy", "neue fische", "digital career institute", "techstarter",
    "careerfoundry", "data science dojo", "365 data science", "jedha",
    "datascientest", "openclassrooms", "nucamp", "turing college",
    "masterschool", "constructor academy", "propulsion academy",
    "code institute", "codeworks", "app academy", "general assembly",
    "lewagon", "startsteps", "stackfuel", "alfatraining", "cimdata",
    "gfn ", "ibb institut", "comcave", "karriere tutor", "karrieretutor",
    "indeed learn", "coding bootcamp", "tech educators", "northcoders",
    "boolean uk", "makers academy", "school of code", "udacity",
    "educative", "edureka", "intellipaat", "mindmajix", "knowledgehut",
]

# Phrases in the body that give away a course advert sold as a job ad.
COURSE_BODY = [
    r"\b100% (funded|financed) by the (job cent(er|re)|employment agency)\b",
    r"\bbildungsgutschein\b", r"\bagentur f.r arbeit\b.{0,40}\bgutschein\b",
    r"\byou will pay\b.{0,30}\btuition\b",
    r"\bno prior experience needed\b.{0,80}\bwe train you\b.{0,80}\bfee\b",
    r"\bcourse fee\b", r"\bstudy fee\b", r"\benrol(l)?ment fee\b",
    r"\bapply for (this|the) (course|program(me)?)\b",
    r"\bupon completion you (will )?receive a certificate\b",
]

# --- Not a real vacancy -----------------------------------------------------
NOT_A_VACANCY = [
    r"\btalent pool\b", r"\btalentpool\b", r"\btalent community\b",
    r"\bspeculative application\b", r"\bunsolicited application\b",
    r"\bspontaneous application\b", r"\bopen application\b",
    r"\bgeneral application\b", r"\binitiativbewerbung\b",
    r"\bunaufgeforderte bewerbung\b", r"\bcandidature spontan.e\b",
    r"\bopen sollicitatie\b", r"\bfuture opportunities\b",
    r"\bjoin our talent\b", r"\bregister your interest\b",
    r"\bexpression of interest\b", r"\bkeep me in mind\b",
    r"\bno longer accepting applications\b",
]

# --- Roles that need current university enrollment -------------------------
# Real jobs, but closed to graduates. Internships are NOT in this list: they are
# wanted. Only placements that require you to be an enrolled student are.
STUDENT_ONLY = [
    r"\bwerkstudent", r"\bworking student\b", r"\bstudentische hilfskraft\b",
    r"\bstudent assistant\b", r"\bstudent worker\b", r"\bpflichtpraktikum\b",
    r"\bthesis\b", r"\bbachelorand", r"\bmasterand", r"\babschlussarbeit\b",
    r"\bmaster'?s? thesis\b", r"\bsemesterferien\b", r"\bminijob\b",
    r"\bstudent research\b", r"\bphd (student|candidate|position)\b",
    r"\bdoctoral (student|researcher|position)\b", r"\bpromotion sstelle\b",
]

# --- Experience level ------------------------------------------------------
# Titles that signal more experience than an entry-level candidate has.
SENIOR_TITLE = [
    r"\bsenior\b", r"\bsnr\b", r"\bsr\.?\b", r"\bstaff\b", r"\bprincipal\b",
    r"\blead\b", r"\bleiter", r"\bleitung\b", r"\bhead of\b", r"\bhead,",
    r"\bdirector\b", r"\bchief\b", r"\bvp\b", r"\bvice president\b",
    r"\bmanager\b", r"\bmanagement\b", r"\barchitect\b", r"\bexpert\b",
    r"\bfellow\b", r"\bdistinguished\b", r"\bteam ?lead", r"\bgroup lead",
    r"\btech(nical)? lead", r"\bsupervisor\b", r"\bexperienced\b",
    r"\b(ii|iii|iv|v)\b", r"\blevel [3-9]\b", r"\bl[4-9]\b",
    r"\berfahrene?r?\b", r"\bconfirm[eé]\b", r"\bavanc[eé]\b",
]

# Titles that explicitly signal entry level.
ENTRY_TITLE = [
    r"\bjunior\b", r"\bjr\.?\b", r"\bgraduate\b", r"\bnew grad\b",
    r"\bentry[- ]level\b", r"\btrainee\b", r"\bintern\b", r"\binternship\b",
    r"\bapprentice\b", r"\bcampus\b", r"\bearly career\b", r"\bstarter\b",
    r"\bassociate\b", r"\beinsteiger", r"\bberufseinsteiger", r"\babsolvent",
    r"\bnachwuchs", r"\bd[eé]butant", r"\bstagiaire\b", r"\bstage\b",
    r"\bpraktikum\b", r"\bpraktikant", r"\bjunior\b", r"\bgrad scheme\b",
    r"\bworking level 1\b", r"\blevel 1\b", r"\bl1\b", r"\bjunior-?\b",
]

# Years-of-experience demands, in several languages. Only counted when the
# sentence is actually about experience, so "founded 5 years ago" is ignored.
_YEARS = re.compile(
    r"(\d{1,2})\s*(?:\+|plus)?\s*(?:[-–—]|to|bis|until|a|au?)?\s*(\d{1,2})?\s*"
    r"(?:\+\s*)?(?:years?|yrs?|jahre?n?|ans|jaar|anni|a.os)",
    re.I)
_EXP_WORD = re.compile(
    r"experien|erfahrung|exp[eé]rience|ervaring|esperienza|experiencia|"
    r"background|track record|anciennet", re.I)
_SENIOR_RE = [re.compile(p, re.I) for p in SENIOR_TITLE]
_ENTRY_RE = [re.compile(p, re.I) for p in ENTRY_TITLE]

_C_TITLE = [re.compile(p, re.I) for p in COURSE_TITLE]
_C_BODY = [re.compile(p, re.I) for p in COURSE_BODY]
_NOT_VAC = [re.compile(p, re.I) for p in NOT_A_VACANCY]
_STUDENT = [re.compile(p, re.I) for p in STUDENT_ONLY]


def strip_tags(text):
    text = re.sub(r"<[^>]+>", " ", str(text or ""))
    text = re.sub(r"&[a-z]+;|&#\d+;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _first_match(patterns, text):
    for pat in patterns:
        m = pat.search(text)
        if m:
            return m.group(0)
    return None


def required_years(text):
    """Lowest number of years of experience the posting actually demands.

    Takes the minimum lower bound across experience sentences, so a posting
    asking "2 years of Python and 5 years of SQL" counts as 2. Being lenient
    here avoids throwing away reachable roles.
    """
    text = str(text or "")
    found = []
    for sentence in re.split(r"[.;\n•·|]", text):
        if not _EXP_WORD.search(sentence):
            continue
        for m in _YEARS.finditer(sentence):
            try:
                low = int(m.group(1))
            except (TypeError, ValueError):
                continue
            if 0 <= low <= 25:
                found.append(low)
    return min(found) if found else None


def seniority_reject_reason(job, level="entry", max_years=3):
    """Reject anything above entry level.

    level="any"          no seniority filtering
    level="entry"        reject senior titles and postings demanding more than
                         max_years; keep postings that state no level
    level="entry-strict" additionally require an explicit entry-level signal
    """
    if level == "any":
        return None

    title = str(job.get("title") or "")
    body = strip_tags(job.get("description"))[:8000]

    entry_hit = _first_match(_ENTRY_RE, title)
    senior_hit = _first_match(_SENIOR_RE, title)

    # "Senior" beats "Associate" when a title somehow carries both.
    if senior_hit and not re.search(r"\b(intern|internship|graduate|junior|trainee)\b",
                                   title, re.I):
        return f"above entry level ('{senior_hit}' in title)"

    years = required_years(body)
    if years is not None and years > max_years:
        return f"requires {years}+ years of experience"

    if level == "entry-strict":
        entry_body = re.search(
            r"\b(graduate|entry[- ]level|no (prior )?experience (is )?(required|needed)|"
            r"0\s*[-–]?\s*[123]\s*years?|recent graduate|first (job|role))\b",
            body, re.I)
        if not (entry_hit or entry_body or (years is not None and years <= max_years)):
            return "no explicit entry-level signal (strict mode)"

    return None


def reject_reason(job, allow_student_jobs=False):
    """Return a short reason string if the posting should be dropped, else None."""
    title = str(job.get("title") or "")
    company = str(job.get("company") or "").lower()
    url = str(job.get("url") or "").lower()
    body = str(job.get("description") or "")[:6000]

    hit = _first_match(_C_TITLE, title)
    if hit:
        return f"course/training advert (title: '{hit}')"

    for seller in COURSE_COMPANY:
        if seller in company or seller.replace(" ", "") in url:
            return f"course provider ({seller.strip()})"

    hit = _first_match(_C_BODY, body)
    if hit:
        return f"course/training advert (body: '{hit[:40]}')"

    hit = _first_match(_NOT_VAC, title) or _first_match(_NOT_VAC, body[:600])
    if hit:
        return f"not a specific vacancy ('{hit}')"

    if not allow_student_jobs:
        hit = _first_match(_STUDENT, title)
        if hit:
            return f"student-only role ('{hit}')"

    if not str(job.get("url") or "").startswith(("http://", "https://")):
        return "no usable application URL"

    return None

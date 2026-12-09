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
    r"\btraining course\b", r"\bupskilling\b",
    r"\breskilling\b", r"\blearn (python|sql|data|to code)\b",
    r"\benrol(l)?\b", r"\btuition\b", r"\bstudy program(me)?\b",

    # German / Dutch / French learning adverts, very common on EU boards
    r"\bweiterbildung\b", r"\bumschulung\b", r"\bausbildung\b", r"\bazubi\b",
    r"\bduales studium\b", r"\bstudiengang\b", r"\bfernstudium\b",
    r"\bfortbildung\b", r"\blehrgang\b", r"\bschulung\b", r"\bqualifizierung\b",
    r"\bbildungsgutschein\b", r"\bopleiding\b", r"\bstudieren\b",
    r"\bformation\b", r"\balternance\b", r"\bapprentissage\b", r"\bstudium\b",
]

# Only a course advert when the title carries no employment wording. An
# employer's "Graduate Training Programme" is a job you apply to; a
# "Data Analytics Training Program" with no graduate framing is something you
# enrol in and usually pay for.
COURSE_TITLE_SOFT = [
    r"\btraining program(me)?\b", r"\bacademy program(me)?\b",
    r"\btraineeship application\b", r"\bprogram(me)? for beginners\b",
    r"\bcareer program(me)?\b", r"\bentry program(me)?\b",
]

# Wording that marks a posting as an employer's own hire, not a course.
EMPLOYMENT_WORDING = [
    r"\bgraduate\b", r"\btrainee\b", r"\bapprentice\b", r"\bjunior\b",
    r"\bintern\b", r"\binternship\b", r"\bnew grad\b", r"\bentry[- ]level\b",
    r"\banalyst\b", r"\bengineer\b", r"\bscientist\b", r"\bdeveloper\b",
    r"\bconsultant\b", r"\bassociate\b", r"\bspecialist\b",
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

# Years that belong to the employer, not to the applicant. Graduate adverts
# routinely boast "our team has 10 years of experience" or "you will join
# colleagues with 5-15 years of experience"; reading those as a demand rejects
# precisely the postings a graduate should see. Matched against the words
# immediately before the figure, so the attribution has to be attached to it.
_OWNER_BEFORE = re.compile(
    r"(?:"
    # "our data team has over", "the firm combines", "their engineers bring"
    r"(?:our|their|its|the|my|his|her)\s+(?:\w+\s+){0,2}"
    r"(?:teams?|compan(?:y|ies)|firms?|groups?|founders?|colleagues?|experts?|"
    r"engineers?|scientists?|analysts?|staff|people|mentors?|supervisors?|"
    r"partners?|clients?|customers?|leadership|management|practice|"
    r"organi[sz]ations?|departments?|programmes?|programs?|schemes?|platforms?)"
    r"\s+(?:has|have|had|bring|brings|brought|combine[sd]?|boast(?:s|ed)?|"
    r"count[s]?|average[sd]?|share[sd]?|with|of|run|ran)"
    r"(?:\s+(?:run|been|for|over|more\s+than|nearly|almost|around|about|"
    r"up\s+to|some|a\s+combined))*"
    # "you will join colleagues with", "learn from experts who have"
    r"|(?:from|alongside|among(?:st)?|beside|with|under|by|join(?:ing|s)?|"
    r"surrounded\s+by|mentored\s+by|supported\s+by|coached\s+by|"
    r"work(?:ing)?\s+with|learn(?:ing)?\s+from|report(?:ing)?\s+to)"
    r"\s+(?:\w+\s+){0,2}"
    r"(?:experts?|colleagues?|mentors?|engineers?|scientists?|analysts?|"
    r"researchers?|professionals?|specialists?|practitioners?|leaders?)"
    r"\s+(?:who\s+(?:have|bring)|with|having)"
    r"(?:\s+(?:over|more\s+than|nearly|almost|around|about|up\s+to))*"
    # "we have", "we bring", "we combine"
    r"|\bwe\s+(?:have|bring|combine|boast|count|share|offer)"
    r"(?:\s+(?:over|more\s+than|nearly|almost|around|about|up\s+to))*"
    # "founded 8 years ago", "operating for over"
    r"|\b(?:founded|established|operating|trading|in\s+business|incorporated)"
    r"(?:\s+(?:for|over|more\s+than|almost|nearly|around|about))*"
    # "for the past", "over the last"
    r"|\b(?:for|over|in)\s+the\s+(?:past|last)"
    # German, French, Dutch, Italian, Spanish: "ein Team mit", "unsere
    # Kollegen haben", "notre equipe avec". The corpus is mostly German, so
    # an English-only guard misses most of these.
    r"|(?:unser|unsere[mnrs]?|ein|eine[mnrs]?|das|der|die|dem|den|ihr|ihre|"
    r"sein|seine|notre|nos|votre|ons|onze|nostro|nostra|nuestro|nuestra)"
    r"\s+(?:\w+\s+){0,2}"
    r"(?:teams?|unternehmen|firma|gruppe|kolleg(?:en|innen|inn:innen)|"
    r"gr[uü]nder(?:innen)?|mitarbeiter(?:innen)?|mannschaft|abteilung|"
    r"belegschaft|[eé]quipe|entreprise|soci[eé]t[eé]|coll[eè]gues|bedrijf|"
    r"collega.s|azienda|squadra|empresa|equipo)"
    r"\s+(?:mit|hat|haben|von|aus|seit|bringt|bringen|avec|ont|a|met|heeft|"
    r"hebben|con|tiene|tienen)"
    r"(?:\s+(?:[uü]ber|ueber|mehr\s+als|fast|rund|etwa|gut|knapp|"
    r"plus\s+de|pr[eè]s\s+de|m[aá]s\s+de|oltre))*"
    # "seit uber 20 Jahren", "gegruendet vor 8 Jahren"
    r"|\bseit\s+(?:[uü]ber|ueber|mehr\s+als|fast|rund|etwa|gut|knapp)?"
    r"|\b(?:gegr[uü]ndet|besteht|bestehen|existiert)"
    r"\s+(?:seit|vor|bereits)?(?:\s+(?:[uü]ber|mehr\s+als|fast|rund))*"
    r")[\s,]*$",
    re.I)

# "20 years of combined experience" attributes itself after the figure.
_OWNER_AFTER = re.compile(
    r"^\s*(?:years?|yrs?|jahre?n?|ans|jaar|anni|a.os)?\s*(?:of\s+)?"
    r"(?:combined|collective|cumulative|aggregate|shared|joint)\b",
    re.I)
_SENIOR_RE = [re.compile(p, re.I) for p in SENIOR_TITLE]
_ENTRY_RE = [re.compile(p, re.I) for p in ENTRY_TITLE]

_C_TITLE = [re.compile(p, re.I) for p in COURSE_TITLE]
_C_TITLE_SOFT = [re.compile(p, re.I) for p in COURSE_TITLE_SOFT]
_EMPLOYMENT = [re.compile(p, re.I) for p in EMPLOYMENT_WORDING]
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


def years_demanded(text):
    """Every years-of-experience figure the posting states, as lower bounds.

    Only sentences actually about experience are read, so "founded 5 years ago"
    is ignored, and a range like "2-4 years" contributes its lower bound of 2.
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
            if not 0 <= low <= 25:
                continue
            before = sentence[max(0, m.start() - 80):m.start()]
            after = sentence[m.start():m.start() + 60]
            if _OWNER_BEFORE.search(before) or _OWNER_AFTER.search(
                    after[m.end() - m.start():]):
                continue
            found.append(low)
    return sorted(found)


def required_years(text):
    """The most lenient figure the posting states, or None.

    A posting asking "2 years of Python and 5 years of SQL" counts as 2: the
    lowest stated bar is the one worth testing against, because the others are
    usually skill-specific wishes rather than the entry requirement.
    """
    found = years_demanded(text)
    return found[0] if found else None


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

    stated = years_demanded(body)
    if stated:
        lowest, highest = stated[0], stated[-1]
        if lowest > max_years:
            return f"requires {lowest}+ years of experience"
        # Being lenient about the lowest figure is right when the bar is high,
        # but at a low max_years it would let a clearly senior ad through on the
        # strength of one modest skill-specific line ("5+ years required ...
        # 1 year of SQL"). So a figure far above the limit rejects on its own.
        if highest >= max_years + 4:
            return (f"requires up to {highest}+ years of experience "
                    f"(limit {max_years})")
    years = stated[0] if stated else None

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

    hit = _first_match(_C_TITLE_SOFT, title)
    if hit and not _first_match(_EMPLOYMENT, title):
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

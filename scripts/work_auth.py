"""Find what a posting says about work authorisation.

This module reports evidence, not a verdict. Whether "EU work permit
required" rules a job out depends on the candidate's own right to work,
which lives in the profile - so the caller decides, and the posting's own
words travel with the finding so a human can check them.

Three kinds of finding:

  no_future_sponsorship
                   the employer wants someone who will never need
                   sponsoring - which rules out a time-limited permit such
                   as a UK Graduate visa even though it allows work today
  no_sponsorship   the employer says it will not sponsor a visa
  local_auth       the posting requires authorisation you must already hold
  sponsorship      the employer says it does sponsor visas / work permits

Every pattern here was written against, and is tested on, sentences taken
from live postings (tests/test_work_auth.py). "Sponsor" in a job ad usually
means an executive sponsor, a sponsored gym membership or Amazon Sponsored
Products, and "visa" is a substring of the French "visant"; so no pattern
fires on those words alone - each requires immigration context.
"""
import html
import re

__all__ = ["work_auth_findings", "work_auth_label", "WORK_AUTH_KINDS"]

WORK_AUTH_KINDS = ("no_future_sponsorship", "no_sponsorship", "local_auth",
                   "sponsorship")

_TOPIC = re.compile(
    r"\bvisas?\b|\bpermits?\b|sponsor|right\s+to\s+work|to\s+work\s+(in|from|for)"
    r"|work\s+authoris|work\s+authoriz|erlaubnis"
    r"|export\s+control|permanent\s+residency", re.I)

# A negation near a sponsorship phrase flips it from an offer into a
# refusal. Near, not anywhere in the sentence: postings run several
# clauses together, and "We sponsor B permits ... this role isn't for you"
# is an offer with an unrelated negation forty words later.
_NEG = re.compile(
    r"\b(not|cannot|can\s?not|unable|without|never)\b"
    r"|\w+n['\u2019]t\b"
    r"|\bno\s+(visa|work|employer|form\s+of|sponsorship)"
    r"|\bne\s+\w+\s+pas\b|\bnicht\b|\bkeine?\b", re.I)

# Sponsorship, specifically of the immigration kind.
_SPONSOR_IMMIG = re.compile(r"""
      (?:visa|work[\s-]permit|employment|immigration)\s+sponsorship
    | sponsorship\s+(?:to\s+overseas|for\s+this|to\s+live|to\s+work)
    | sponsor\w*\s+(?:\w+\s+){0,2}?(?:visas?\b|work\s+permits?|b\s+permits?)
    | visa\s+sponsored\s+by
    | visa\s+candidates?
    | sponsoring\s+de\s+visa
    | visa\s+process
    | get\s+you\s+a\s+visa
    | eligible\s+for\s+visa\s+sponsorship
""", re.I | re.X)

# A demand that you never need sponsoring, not merely that you can work
# today. This matters to anyone on a time-limited permit: a UK Graduate
# visa allows work for two years with no sponsor, so "right to work now"
# is satisfied and "now or in the future" is not. All three wordings below
# were taken from live UK postings.
_NO_FUTURE_SPONSOR = re.compile(r"""
      without\s+(?:visa\s+|employer\s+|any\s+)?sponsorship\s+
        (?:now\s+(?:or|and)\s+)?in\s+the\s+future
    | (?:right|eligibility)\s+to\s+work[^.]{0,60}?
        now\s+(?:or|and)\s+in\s+the\s+future
    | (?:indefinite|unrestricted|permanent)\s+
        (?:leave\s+to\s+remain|right\s+to\s+work)
""", re.I | re.X)

# An explicit exclusion of the Graduate route, which some employers name.
_GRADUATE_VISA = re.compile(r"graduate\s+(?:route\s+)?visas?", re.I)

# "without sponsorship" needs no other negation cue.
_WITHOUT_SPONSOR = re.compile(
    r"without\s+(?:employer\s+|visa\s+|any\s+)?sponsorship", re.I)

# "You must already hold it" outranks any sponsorship wording in the
# same sentence.
_ALREADY_HELD = re.compile(
    r"\bhave\s+sponsorship\s+to\s+(?:live|work)\b"
    r"|\balready\s+(?:hold|have|has)\b[^.]{0,50}?"
    r"(?:permit|visa|authoris|authoriz|sponsorship)"
    r"|\brequires\s+existing\s+right\s+to\s+work\b", re.I)

# Authorisation the candidate is expected to hold already.
_LOCAL_AUTH = [
    # "the right to work in X", "authorised to work in X", "eligible to
    # work from X" - the trailing preposition keeps out "earns the right
    # to work alone".
    re.compile(r"\b(?:right|eligible|eligibility|entitled|authoriz\w+|authoris\w+"
               r"|legally\s+(?:permitted|eligible|entitled|authoriz\w+|authoris\w+))"
               r"[^.]{0,40}?\bto\s+work\b[^.]{0,40}?\b(?:in|from|for)\b", re.I),
    # a work/residence permit the posting calls valid, required or held
    re.compile(r"\b(?:valid|required?|requires|requiring|must|need\w*|hold\w*"
               r"|already|permanent)\b[^.]{0,60}?"
               r"\b(?:work|residence|residency)\s*(?:and|&|/|or)?\s*"
               r"(?:work|residence|residency)?\s*permits?\b", re.I),
    re.compile(r"\b(?:work|residence|residency)\s*(?:and|&|/|or)?\s*"
               r"(?:work|residence|residency)?\s*permits?\b[^.]{0,40}?"
               r"\b(?:is|are)?\s*(?:required|requis|erforderlich|mandatory|needed)\b",
               re.I),
    re.compile(r"\bwork\s+(?:authoris|authoriz)\w*\b", re.I),
    re.compile(r"\bwork\s+eligibility\b", re.I),
    re.compile(r"\balready\s+(?:hold|have|has)\b[^.]{0,50}?"
               r"(?:permit|visa|authoris|authoriz)", re.I),
    re.compile(r"\bhave\s+sponsorship\s+to\s+(?:live|work)\b", re.I),
    # German, with a requirement word - not the HR duty "Du prüfst
    # Arbeits- und Aufenthaltserlaubnisse"
    re.compile(r"\b(?:gültige|gueltige|erforderlich|benötigt|benoetigt|nachweis)\b"
               r"[^.]{0,60}?(?:arbeits|aufenthalts)erlaubnis"
               r"|(?:arbeits|aufenthalts)erlaubnis[^.]{0,60}?"
               r"\b(?:erforderlich|benötigt|benoetigt|gültige|gueltige)\b", re.I),
    re.compile(r"\barbeitserlaubnis\s*:", re.I),
    # export-control wording, which turns on citizenship rather than on a
    # permit: "eligibility to work at X depends on their most recent
    # citizenship or permanent residency status"
    re.compile(r"\bexport\s+control\b[^.]{0,80}?\b(?:citizenship|residency|eligib)"
               r"|\bcitizenship\s+or\s+permanent\s+residency\b", re.I),
]

# "eligibility to work in a firearms environment" is a legal restriction,
# but not one about immigration.
_NOT_A_JURISDICTION = re.compile(
    r"\bto\s+work\s+(?:in|from|for)\s+(?:a|an|the)?\s*"
    r"(?:firearms?|defence|defense|regulated|clinical|hazardous|high[\s-]?risk)"
    r"\b|\benvironment\b", re.I)

# Said of the job's own subject matter, not of the applicant.
_DUTY = re.compile(
    r"\b(?:prüfst|pruefst|renewals?|coordinate|coordinating|administration"
    r"|navigating|own\s+work\s+permit|verification\s+of|tax\s+matters"
    r"|employment\s+law|payroll"
    r"|coached|retention|revenue)\b", re.I)


def _chunks(text):
    """Split a posting body into chunks, with no upper length limit.

    A job body is often one unpunctuated run of bullet text: the posting
    that prompted this module put its permit requirement 4,000 characters
    into a single chunk. So nothing here may discard a chunk for being
    long - instead every pattern matches within a short bounded gap, and
    the evidence recorded is a window around the match rather than the
    whole chunk.
    """
    # Bodies arrive as HTML, and some boards send it double-escaped, so
    # "&amp;nbsp;" is common. Entities have to go before anything else:
    # every pattern below allows only a short gap between its parts, and a
    # run of "&nbsp;" would use that budget up and hide the requirement.
    text = str(text or "")
    for _ in range(2):
        unescaped = html.unescape(text)
        if unescaped == text:
            break
        text = unescaped
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("/li", ". ").replace("/p", ". ")
    text = re.sub(r"[\u00a0\u200b\u2022]", " ", text)
    text = re.sub(r"\s+", " ", text)
    for chunk in re.split(r"(?<=[.!?])\s+|\s*\|\s*|\n|\s•\s", text):
        chunk = chunk.strip()
        if len(chunk) > 10:
            yield chunk


def _window(chunk, match, before=150, after=150):
    """The evidence: the words around a match, not the whole chunk."""
    lo = max(0, match.start() - before)
    hi = min(len(chunk), match.end() + after)
    out = chunk[lo:hi].strip()
    return ("..." if lo > 0 else "") + out + ("..." if hi < len(chunk) else "")


def work_auth_findings(text):
    """Return [(kind, evidence)] for every work-authorisation statement.

    Each check runs against the chunk, but every judgement about a match -
    whether it is negated, whether it describes the job's own duties - is
    made in a window around that match, so an unrelated phrase elsewhere
    in a long run of bullet text cannot change the reading.
    """
    out = []
    for chunk in _chunks(text):
        if not _TOPIC.search(chunk):
            continue

        m = _NO_FUTURE_SPONSOR.search(chunk)
        if m and not _DUTY.search(_window(chunk, m, 80, 40)):
            out.append(("no_future_sponsorship", _window(chunk, m)))
            continue
        m = _GRADUATE_VISA.search(chunk)
        if m and _NEG.search(_window(chunk, m, 140, 40)):
            out.append(("no_future_sponsorship", _window(chunk, m)))
            continue

        for kind, pat in (("local_auth", _ALREADY_HELD),
                          ("no_sponsorship", _WITHOUT_SPONSOR)):
            m = pat.search(chunk)
            if m and not _DUTY.search(_window(chunk, m, 80, 40)):
                out.append((kind, _window(chunk, m)))
                break
        else:
            m = _SPONSOR_IMMIG.search(chunk)
            if m and not _DUTY.search(_window(chunk, m, 80, 40)):
                clause = chunk[max(0, m.start() - 60):m.end() + 40]
                kind = "no_sponsorship" if _NEG.search(clause) else "sponsorship"
                out.append((kind, _window(chunk, m)))
            elif not m:
                for pat in _LOCAL_AUTH:
                    m = pat.search(chunk)
                    if not m:
                        continue
                    near = _window(chunk, m, 80, 40)
                    if _DUTY.search(near) or _NOT_A_JURISDICTION.search(near):
                        continue
                    out.append(("local_auth", _window(chunk, m)))
                    break
    # keep one example per kind, first occurrence
    seen, uniq = set(), []
    for kind, evidence in out:
        if kind not in seen:
            seen.add(kind)
            uniq.append((kind, evidence))
    return uniq


def work_auth_label(text):
    """One short tag for the review table, or "" when the posting is silent.

    A posting that says both things gets its own label rather than being
    forced into one of them. Anthropic's ads read "We do sponsor visas!
    However, we aren't able to successfully sponsor visas for every role",
    while another employer's read "we are not able to offer visa
    sponsorship for this role ... keep an eye on our careers site for
    opportunities where we are". Nothing in the wording reliably separates
    a caveat from a refusal, so the honest answer is to say it is unclear
    and quote both halves, not to guess and send the reader the wrong way.
    """
    kinds = {k for k, _ in work_auth_findings(text)}
    restricted = kinds & {"no_future_sponsorship", "no_sponsorship",
                          "local_auth"}
    # "never needs sponsoring" is a stronger statement than "we will not
    # sponsor", and it outranks an offer of sponsorship elsewhere in the
    # text, because it is a condition on the applicant rather than a
    # description of what the employer is willing to do.
    if "no_future_sponsorship" in kinds:
        return "no-future-sponsorship"
    if "sponsorship" in kinds and restricted:
        return "sponsorship-unclear"
    if "no_sponsorship" in kinds:
        return "no-sponsorship"
    if "local_auth" in kinds:
        return "needs-own-permit"
    if "sponsorship" in kinds:
        return "sponsors-visa"
    return ""

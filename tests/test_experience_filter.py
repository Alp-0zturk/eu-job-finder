"""Experience-filter cases, run with: python3 tests/test_experience_filter.py

Every case marked REAL was taken from a live posting in the Arbeitnow feed.
They are here because a guard written against invented examples passed 30 of
its own tests and then exempted genuine seniority demands on real data.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import filters  # noqa: E402

MAX_YEARS = 1

# (body text, should the posting survive the entry-level gate, note)
CASES = [
    # --- genuine demands on the candidate: must be rejected ---
    ("2+ years of experience required.", False, "plain demand"),
    ("5+ years of experience.", False, "senior demand"),
    ("5+ years of experience in ML and 1 year of SQL.", False,
     "high figure must not be excused by a low skill-specific one"),
    ("Minimum 6 years of relevant work experience.", False, "minimum"),
    ("You should have at least 3 years of experience.", False, "at least"),
    ("We are looking for someone with 4 years of experience.", False,
     "'we' alone must not exempt a demand"),
    ("Candidates bring 7 years of experience in BI.", False, "candidates bring"),
    ("Ideally 2-4 years of experience with Python.", False, "range"),
    ("Erfahrung von mindestens 4 Jahren erforderlich.", False, "German"),
    ("Au moins 5 ans d'experience exigee.", False, "French"),
    ("Candidate with 5 years of experience in NLP.", False, "candidate with"),
    # --- REAL postings a loose ownership guard wrongly exempted ---
    ("Who you are Around 6 years of experience in creative, brand or content "
     "design, with a strong portfolio for our clients.", False,
     "REAL: 'our clients' later in the sentence must not void the demand"),
    ("We're looking for Product Builders with around 5+ years of experience "
     "who want to build our state-of-the-art AI products.", False,
     "REAL: 'our products' must not void the demand"),
    ("WHAT WE'RE LOOKING FOR Around 3 years of writing experience, ideally at "
     "a company known for strong content.", False,
     "REAL: 'a company' must not void the demand"),
    ("Extensive experience in software or ML engineering, around 5 years or "
     "more.", False, "REAL: trailing figure"),
    ("As a guide, people in this role typically have around 8+ years' "
     "experience with our key technologies.", False,
     "REAL: 'our key technologies' must not void the demand"),
    ("Work as a standing part of our product process with 5 years of audit "
     "experience.", False, "REAL: 'our product process' must not void it"),
    # --- the employer's own years: must survive ---
    ("No prior experience required. Full training given.", True, "clean"),
    ("0-1 years of experience.", True, "within ceiling"),
    ("1 year of experience with SQL.", True, "exactly the ceiling"),
    ("1-2 years of experience preferred.", True, "lower bound within ceiling"),
    ("Internship of 6 months. No experience needed.", True, "months"),
    ("Our data team has over 5 years of experience building models.", True,
     "the team's experience"),
    ("We have 10 years of experience serving customers across Europe.", True,
     "the company's experience"),
    ("You will join colleagues with 5 to 15 years of experience.", True,
     "colleagues' experience"),
    ("Our founders bring 12 years of experience in fintech.", True,
     "founders' experience"),
    ("The firm combines 25 years of collective experience.", True,
     "collective experience"),
    ("Founded 8 years ago, we now have real experience at scale.", True,
     "company age"),
    ("You will learn from experts with 9 years of experience.", True,
     "mentors' experience"),
    ("Our scheme has run for 20 years of successful experience.", True,
     "programme age"),
]

# Penalties the scorer must not charge: REAL sentences that state a number of
# years for something other than a requirement on the candidate.
NOT_A_DEMAND = [
    ("Betriebliche Altersvorsorge nach 3 Jahren bei der Allianz.",
     "REAL: pension vesting period"),
    ("Ein eingespieltes Team mit 5-10 Jahren gemeinsamer Erfahrung.",
     "REAL: the team's shared history"),
    ("From 20+ locations today, we're scaling to 100+ across Europe in the "
     "next 5 years.", "REAL: growth plan"),
    ("Seit uber 20 Jahren sind wir erfolgreich und wurden ausgezeichnet.",
     "REAL: company age, German"),
    ("Wir entwickeln seit uber 60 Jahren Baby- und Kinderprodukte.",
     "REAL: company age, German"),
]


def main():
    failed = []

    for body, want_keep, note in CASES:
        job = {"title": "Data Analyst", "description": body, "company": "X"}
        reason = filters.seniority_reject_reason(job, level="entry",
                                                 max_years=MAX_YEARS)
        got_keep = reason is None
        if got_keep != want_keep:
            failed.append(
                f"gate: wanted {'KEEP' if want_keep else 'DROP'}, "
                f"got {'KEEP' if got_keep else 'DROP'} [{note}]\n"
                f"      years_demanded={filters.years_demanded(body)} "
                f"reason={reason!r}\n      {body[:100]}")

    for body, note in NOT_A_DEMAND:
        yrs = filters.required_years(body)
        if yrs is not None:
            failed.append(f"penalty: read {yrs} years as a demand [{note}]\n"
                          f"      {body[:100]}")

    total = len(CASES) + len(NOT_A_DEMAND)
    print(f"{total - len(failed)}/{total} experience-filter cases pass")
    for f in failed:
        print(f"  FAIL  {f}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

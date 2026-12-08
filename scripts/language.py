"""Language-requirement detection, graded on the CEFR scale.

A posting that demands a language above the level you actually have is a real
barrier, not a minor negative, so this rejects rather than down-ranks. The point
is to tell a genuine requirement ("fluent German required") from a mention
("you will support German customers") and from a nice-to-have ("German is a
plus"), and to compare what is demanded against what you have.
"""

import re

# CEFR ladder. Higher number means more proficient.
LEVELS = {"a1": 1, "a2": 2, "b1": 3, "b2": 4, "c1": 5, "c2": 6, "native": 7}
LEVEL_NAMES = {v: k for k, v in LEVELS.items()}

# How a job ad words a level, mapped onto the ladder.
QUALIFIERS = {
    # native
    "native": 7, "mother tongue": 7, "mothertongue": 7, "first language": 7,
    "muttersprache": 7, "muttersprachlich": 7, "langue maternelle": 7,
    "moedertaal": 7, "nativo": 7,
    # c1/c2 - working fluency
    "fluent": 5, "fluency": 5, "fluently": 5, "flawless": 6, "perfect": 6,
    "proficient": 5, "proficiency": 5, "full professional": 5,
    "business fluent": 5, "business-fluent": 5, "business level": 5,
    "negotiation level": 5, "excellent": 5, "outstanding": 5,
    "fliessend": 5, "fliessende": 5, "fliessenden": 5,
    "verhandlungssicher": 5, "verhandlungssichere": 5, "verhandlungssicheres": 5,
    "verhandlungsfaehig": 5, "sehr gute": 5, "sehr gut": 5, "sehr guten": 5,
    "ausgezeichnete": 5, "hervorragende": 5, "exzellente": 5,
    "courant": 5, "courante": 5, "parfaite": 6, "excellente": 5,
    "uitstekend": 5, "vloeiend": 5, "eccellente": 5,
    # Nordic
    "flytande": 5, "flytende": 5, "flydende": 5, "obehindrat": 5,
    "mycket goda": 5, "mycket god": 5, "utmarkt": 5, "utmarkta": 5,
    "modersmal": 7, "morsmal": 7, "modersmalsniva": 7,
    "sujuva": 5, "erinomainen": 5, "erittain hyva": 5, "aidinkieli": 7,
    # Slavic / Romance / other
    "biegly": 5, "biegla": 5, "biegle": 5, "plynne": 5, "plynna": 5,
    "fluido": 5, "fluida": 5, "nativo": 7, "madrelingua": 7,
    "fluente": 5, "nivel nativo": 7, "anyanyelvi": 7,
    "limba materna": 7, "foraydhsuic": 5,
    # b2 - solid working knowledge
    "very good": 4, "strong": 4, "solid": 4, "advanced": 4,
    "professional": 4, "working knowledge": 4, "working proficiency": 4,
    "good command": 4, "good knowledge": 4, "upper intermediate": 4,
    "upper-intermediate": 4, "gute": 4, "guten": 4, "gutes": 4,
    "fortgeschrittene": 4, "solide": 4, "bonne maitrise": 4, "bon niveau": 4,
    "goede": 4, "buona": 4,
    # Nordic / Slavic / Romance "good"
    "goda kunskaper": 4, "god kunskap": 4, "goda": 4, "gode": 4,
    "hyva": 4, "hyvat": 4, "dobra znajomosc": 4, "dobra": 4,
    "buen nivel": 4, "bom nivel": 4, "buon livello": 4, "jo szinten": 4,
    # b1 - conversational
    "conversational": 3, "intermediate": 3, "communicative": 3,
    "grundlegende kenntnisse": 3, "mittlere": 3, "moyen": 3,
    # a1/a2 - basics
    "basic": 2, "basics": 2, "beginner": 2, "elementary": 2,
    "rudimentary": 2, "some knowledge": 2, "a little": 2,
    "grundkenntnisse": 2, "grundlagen": 2, "basiskenntnisse": 2,
    "pre-intermediate": 2, "notions": 2, "bases": 2,
}

# Explicit CEFR codes in the text, e.g. "German (C1)" or "Deutsch B2".
_CEFR_CODE = re.compile(r"\b([abc][12])\b", re.I)

# Words that turn a requirement into a preference.
OPTIONAL_MARKERS = [
    r"\ba plus\b", r"\bis a plus\b", r"\bplus point\b", r"\bnice to have\b",
    r"\bnice-to-have\b", r"\badvantage(ous)?\b", r"\bbeneficial\b",
    r"\bdesirable\b", r"\bpreferred\b", r"\bpreferably\b", r"\bideally\b",
    r"\bbonus\b", r"\boptional\b", r"\bwelcome\b", r"\bappreciated\b",
    r"\bwould be great\b", r"\bnot (strictly )?required\b", r"\bno need\b",
    r"\bvon vorteil\b", r"\bwuenschenswert\b", r"\bgerne\b", r"\bidealerweise\b",
    r"\bein plus\b", r"\bnicht erforderlich\b", r"\bkein(e)? voraussetzung\b",
    r"\bun plus\b", r"\bsouhait", r"\batout\b", r"\bpluspunt\b",
    # Nordic: "meriterande" (an advantage) is extremely common in Swedish ads
    r"\bmeriterande\b", r"\bmerit\b", r"\bfordel\b", r"\ben fordel\b",
    r"\bplus i kanten\b", r"\bkatsotaan eduksi\b", r"\betuna\b",
    r"\bbra om\b", r"\bgarna\b", r"\bhelst\b",
    # Slavic / Romance
    r"\bdodatkowym atutem\b", r"\bmile widziane\b", r"\bvyhodou\b",
    r"\bse valora\b", r"\bvalorable\b", r"\bgradito\b", r"\bpreferencial\b",
    r"\bwillingness to learn\b", r"\bopen to learning\b", r"\bbereitschaft",
    r"\bwe (will )?(help|support) you learn\b", r"\blanguage (classes|courses|lessons)\b",
]

# Words that make it a hard requirement.
REQUIRED_MARKERS = [
    r"\brequired\b", r"\brequirement\b", r"\bmust\b", r"\bmandatory\b",
    r"\bessential\b", r"\bnecessary\b", r"\bexpected\b", r"\bneed(ed)?\b",
    r"\bonly candidates\b", r"\berforderlich\b", r"\bvoraussetzung\b",
    r"\bzwingend\b", r"\bnotwendig\b", r"\bsetzen wir voraus\b",
    r"\bobligatoire\b", r"\bexig[eé]\b", r"\bverplicht\b", r"\bnoodzakelijk\b",
    r"\bindispensable\b", r"\bimprescindible\b", r"\bobbligatorio\b",
    # Nordic
    r"\bkrav\b", r"\bett krav\b", r"\berforderlig", r"\bnodvendig",
    r"\bkrves\b", r"\bkravs\b", r"\bvaaditaan\b", r"\bvaatimus\b",
    r"\bedellytetaan\b", r"\bforutsatter\b",
    # Slavic / other
    r"\bwymagane\b", r"\bwymagana\b", r"\bnutne\b", r"\bpodminkou\b",
    r"\bkotelezo\b", r"\bnecesar\b",
]

# Statements that the working language is English - a strong positive signal.
ENGLISH_ONLY = [
    r"\b(our|the) (working|company|official|business) language is english\b",
    r"\benglish is (our|the) (only |sole )?(working|company|official) language\b",
    r"\benglish[- ]speaking (team|environment|company|workplace|office)\b",
    r"\bwe (work|operate|communicate) (entirely |fully |only )?in english\b",
    r"\ball (our )?(internal )?communication is in english\b",
    r"\bno german (is )?(required|needed|necessary)\b",
    r"\bgerman (is )?not (required|needed|necessary)\b",
    r"\byou (do not|don't) need to speak german\b",
    r"\benglish only\b", r"\benglish is sufficient\b",
    r"\bkeine deutschkenntnisse erforderlich\b",
]

# Language names as they appear in ads, in several languages.
LANGUAGE_NAMES = {
    "english": ["english", "englisch", "anglais", "engels", "inglese",
                "ingles", "englische", "englischen"],
    "german": ["german", "deutsch", "deutsche", "deutschen", "deutsches",
               "deutschkenntnisse", "allemand", "duits", "tedesco", "aleman"],
    "french": ["french", "franzoesisch", "franzosisch", "francais",
               "frans", "francese", "franzoesische"],
    "dutch": ["dutch", "niederlaendisch", "niederlandisch", "nederlands",
              "neerlandais", "olandese", "flemish", "vlaams"],
    "spanish": ["spanish", "spanisch", "espanol", "espagnol", "spaans",
                "spagnolo", "castellano"],
    "italian": ["italian", "italienisch", "italiano", "italien", "italiaans"],
    "portuguese": ["portuguese", "portugiesisch", "portugues", "portugais"],
    "swedish": ["swedish", "schwedisch", "svenska", "svensk", "svenskt",
                "suedois", "zweeds"],
    "norwegian": ["norwegian", "norwegisch", "norsk", "norske", "norvegien"],
    "danish": ["danish", "daenisch", "danisch", "dansk", "danske", "danois"],
    "finnish": ["finnish", "finnisch", "suomi", "suomen", "suomea",
                "suomeksi", "finnois", "fins"],
    "polish": ["polish", "polnisch", "polski", "polskiego", "polskim",
               "polskie", "polskiej", "polskim", "polonais", "pools"],
    "czech": ["czech", "tschechisch", "cesky", "ceskeho", "ceskem",
              "cestina", "cestiny", "tcheque"],
    "slovak": ["slovak", "slowakisch", "slovensky", "slovenskeho",
               "slovencina", "slovenciny"],
    "hungarian": ["hungarian", "ungarisch", "magyar", "magyarul", "magyart",
                  "hongrois"],
    "romanian": ["romanian", "rumaenisch", "romana", "romaneste", "roumain"],
    "greek": ["greek", "griechisch", "ellinika", "grec"],
    "turkish": ["turkish", "tuerkisch", "turkisch", "turkce", "turc"],
    "russian": ["russian", "russisch", "russkiy", "russe"],
    "ukrainian": ["ukrainian", "ukrainisch", "ukrainska"],
    "serbian": ["serbian", "serbisch", "srpski"],
    "croatian": ["croatian", "kroatisch", "hrvatski"],
    "slovenian": ["slovenian", "slowenisch", "slovenski"],
    "bulgarian": ["bulgarian", "bulgarisch", "balgarski"],
    "arabic": ["arabic", "arabisch", "arabe"],
    "chinese": ["chinese", "chinesisch", "mandarin"],
    "japanese": ["japanese", "japanisch"],
    "hebrew": ["hebrew", "hebraeisch", "ivrit"],
}

NAME_TO_LANG = {n: lang for lang, names in LANGUAGE_NAMES.items() for n in names}

_PAT_CACHE = {}


# Letters NFKD leaves alone because they have no canonical decomposition.
_CHAR_MAP = str.maketrans({
    "ß": "ss", "ł": "l", "Ł": "l", "ø": "o", "Ø": "o", "æ": "ae", "Æ": "ae",
    "œ": "oe", "Œ": "oe", "đ": "d", "Đ": "d", "ð": "d", "Ð": "d",
    "þ": "th", "Þ": "th", "ħ": "h", "ı": "i", "İ": "i", "ŋ": "n",
    "ƒ": "f", "ʼ": "", "’": "", "'": "",
})


def _deaccent(text):
    import unicodedata
    text = str(text or "").translate(_CHAR_MAP)
    return "".join(c for c in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(c))


def _norm(text):
    return re.sub(r"\s+", " ", _deaccent(str(text or "")).lower())


def _word(phrase):
    pat = _PAT_CACHE.get(phrase)
    if pat is None:
        pat = re.compile(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])")
        _PAT_CACHE[phrase] = pat
    return pat


def _any(patterns, text):
    for p in patterns:
        if re.search(p, text):
            return True
    return False


def strip_tags(text):
    text = re.sub(r"<[^>]+>", " ", str(text or ""))
    text = re.sub(r"&[a-z]+;|&#\d+;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_known(spec):
    """Turn {"english": "c2", "german": "a2"} into numeric levels."""
    known = {}
    for lang, level in (spec or {}).items():
        lvl = str(level).strip().lower()
        known[lang.strip().lower()] = LEVELS.get(lvl, LEVELS.get("b2", 4))
    return known


def requirements(text):
    """Find language requirements in a posting.

    Returns a list of (language, demanded_level:int, sentence) and a flag for
    whether the ad states that English alone is enough.
    """
    body = _norm(strip_tags(text))
    english_only = _any(ENGLISH_ONLY, body)

    found = []
    for sentence in re.split(r"[.;\n•·|!?]|\s{3,}", body):
        if len(sentence) < 4:
            continue
        langs = {NAME_TO_LANG[n] for n in NAME_TO_LANG if _word(n).search(sentence)}
        if not langs:
            continue

        optional = _any(OPTIONAL_MARKERS, sentence)
        required = _any(REQUIRED_MARKERS, sentence)

        # Highest level named in this sentence wins.
        level = 0
        for qual, val in QUALIFIERS.items():
            if _word(qual).search(sentence):
                level = max(level, val)
        for code in _CEFR_CODE.findall(sentence):
            level = max(level, LEVELS.get(code.lower(), 0))

        if level == 0:
            # A language named with no level at all. Only a stated requirement
            # counts, and then only as working knowledge.
            if not required or optional:
                continue
            level = 4

        if optional and not required:
            continue

        for lang in langs:
            found.append((lang, level, sentence.strip()[:160]))
    return found, english_only


def reject_reason(job, known, strict_unstated=False):
    """Return a reason string if a language requirement is out of reach.

    `known` maps a language to a CEFR level, e.g. {"english": "c2",
    "german": "a2"}. A demand above your level is a barrier; a demand at or
    below it is fine, as is any language you are not asked for.
    """
    if not known:
        return None
    levels = parse_known(known)
    title = str(job.get("title") or "")
    reqs, english_only = requirements(f"{title}. {job.get('description') or ''}")
    if not reqs:
        return None

    worst = None
    for lang, demanded, sentence in reqs:
        have = levels.get(lang)
        if have is None:
            # A language not in your list at all. Conversational or better is a
            # barrier; anything lower is not worth rejecting over.
            if demanded >= LEVELS["b1"]:
                cand = (demanded, lang, demanded, sentence)
            else:
                continue
        elif have >= LEVELS["c1"]:
            # At C1 or above you can work in the language. A "native speaker"
            # demand at that point is far more likely to be loose wording than a
            # real barrier, so do not reject on it.
            continue
        elif demanded > have:
            cand = (demanded, lang, demanded, sentence)
        else:
            continue
        if worst is None or cand[0] > worst[0]:
            worst = cand

    if worst is None:
        return None

    _, lang, demanded, sentence = worst

    # An explicit "English is enough" overrides a softer demand elsewhere in a
    # long ad, but not a demand for genuine fluency.
    if english_only and demanded < LEVELS["c1"]:
        return None

    have = levels.get(lang)
    have_txt = LEVEL_NAMES.get(have, "none").upper() if have else "none"
    want_txt = LEVEL_NAMES.get(demanded, str(demanded)).upper()
    return (f"language barrier: needs {lang.title()} {want_txt}, "
            f"you have {have_txt}")

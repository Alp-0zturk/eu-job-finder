"""European geography resolution for job locations.

Turns a free-text location string ("Zurich", "Berlin, Berlin, Germany",
"Remote - EMEA", "Paris, Texas") into a decision about whether the posting
sits inside the requested zone.
"""

import re
import unicodedata

EU27 = {
    "austria", "belgium", "bulgaria", "croatia", "cyprus", "czechia", "denmark",
    "estonia", "finland", "france", "germany", "greece", "hungary", "ireland",
    "italy", "latvia", "lithuania", "luxembourg", "malta", "netherlands",
    "poland", "portugal", "romania", "slovakia", "slovenia", "spain", "sweden",
}
EFTA_EEA = {"norway", "iceland", "liechtenstein"}
SWITZERLAND = {"switzerland"}
UNITED_KINGDOM = {"united kingdom"}

# The rest of the European continent: Western Balkans, Eastern Europe,
# micro-states and European dependencies.
OTHER_EUROPE = {
    "albania", "andorra", "bosnia and herzegovina", "kosovo", "moldova",
    "monaco", "montenegro", "north macedonia", "san marino", "serbia",
    "ukraine", "turkey", "gibraltar", "faroe islands", "guernsey", "jersey",
    "isle of man", "vatican city",
}

# European, but applying there is impractical for most people (sanctions,
# payment and relocation barriers). Included only in the "all-europe" zone.
RESTRICTED_EUROPE = {"russia", "belarus"}

ALL_EUROPEAN = (EU27 | EFTA_EEA | SWITZERLAND | UNITED_KINGDOM
                | OTHER_EUROPE | RESTRICTED_EUROPE)

ZONES = {
    # EU political groupings
    "eu27": EU27,
    "eea": EU27 | EFTA_EEA,
    "eea+ch": EU27 | EFTA_EEA | SWITZERLAND,
    # EU/EEA plus the UK
    "eu+uk": EU27 | EFTA_EEA | SWITZERLAND | UNITED_KINGDOM,
    # the whole continent (default)
    "europe": EU27 | EFTA_EEA | SWITZERLAND | UNITED_KINGDOM | OTHER_EUROPE,
    "all-europe": ALL_EUROPEAN,
}
DEFAULT_ZONE = "europe"

COUNTRY_ALIASES = {
    # United Kingdom
    "uk": "united kingdom", "u k": "united kingdom", "gb": "united kingdom",
    "great britain": "united kingdom", "britain": "united kingdom",
    "england": "united kingdom", "scotland": "united kingdom",
    "wales": "united kingdom", "northern ireland": "united kingdom",
    "british": "united kingdom", "englisch": "united kingdom",
    # EU / EEA
    "deutschland": "germany", "german": "germany",
    "osterreich": "austria", "austrian": "austria",
    "nederland": "netherlands", "holland": "netherlands",
    "the netherlands": "netherlands", "dutch": "netherlands",
    "belgie": "belgium", "belgique": "belgium",
    "espana": "spain", "spanish": "spain",
    "italia": "italy", "italian": "italy",
    "polska": "poland", "polish": "poland",
    "czech republic": "czechia", "cesko": "czechia", "czech": "czechia",
    "eire": "ireland", "republic of ireland": "ireland", "irish": "ireland",
    "sverige": "sweden", "swedish": "sweden",
    "suomi": "finland", "finnish": "finland",
    "danmark": "denmark", "danish": "denmark",
    "norge": "norway", "norwegian": "norway",
    "portugese": "portugal", "portuguese": "portugal",
    "hellas": "greece", "greek": "greece",
    "magyarorszag": "hungary", "hungarian": "hungary",
    "roumanie": "romania", "romanian": "romania",
    "slovak republic": "slovakia", "slovenija": "slovenia",
    "hrvatska": "croatia", "lietuva": "lithuania", "latvija": "latvia",
    "eesti": "estonia", "luxemburg": "luxembourg",
    "francais": "france", "frankreich": "france", "french": "france",
    # Switzerland
    "schweiz": "switzerland", "suisse": "switzerland",
    "svizzera": "switzerland", "swiss": "switzerland",
    "island": "iceland",
    # Rest of Europe
    "turkiye": "turkey", "turkish": "turkey", "turkei": "turkey",
    "bosnia": "bosnia and herzegovina", "herzegovina": "bosnia and herzegovina",
    "bih": "bosnia and herzegovina",
    "macedonia": "north macedonia", "makedonija": "north macedonia",
    "srbija": "serbia", "serbian": "serbia",
    "ukrayina": "ukraine", "ukrainian": "ukraine",
    "moldau": "moldova", "republic of moldova": "moldova",
    "shqiperia": "albania", "crna gora": "montenegro",
    "kosova": "kosovo", "kosovo and metohija": "kosovo",
    "channel islands": "jersey", "vatican": "vatican city",
    "rossiya": "russia", "russian federation": "russia",
}

CITY_COUNTRY = {
    "united kingdom": [
        "london", "city of london", "canary wharf", "manchester", "birmingham",
        "leeds", "glasgow", "edinburgh", "bristol", "cardiff", "belfast",
        "liverpool", "sheffield", "nottingham", "newcastle", "reading",
        "brighton", "aberdeen", "dundee", "southampton", "portsmouth",
        "coventry", "leicester", "milton keynes", "slough", "basingstoke",
        "swindon", "exeter", "norwich", "derby", "hull", "middlesbrough",
        "sunderland", "plymouth", "luton", "watford", "croydon", "salford",
        "warrington", "guildford", "maidenhead", "bracknell", "wokingham",
        "farnborough", "cheltenham", "gloucester", "ipswich", "peterborough",
        "chester", "preston", "blackburn", "bolton", "huddersfield",
        "wakefield", "doncaster", "winchester", "st albans", "chelmsford",
        "colchester", "southend", "maidstone", "uxbridge", "woking",
        "stevenage", "swansea", "newport", "bournemouth", "poole",
    ],
    "germany": [
        "berlin", "munich", "munchen", "hamburg", "frankfurt", "cologne", "koln",
        "dusseldorf", "stuttgart", "leipzig", "dresden", "hannover", "hanover",
        "nuremberg", "nurnberg", "dortmund", "essen", "bremen", "bonn", "mannheim",
        "karlsruhe", "munster", "ratingen", "wolfsburg", "ingolstadt", "heidelberg",
        "freiburg", "augsburg", "bielefeld", "braunschweig", "darmstadt", "kiel",
        "aachen", "krefeld", "wiesbaden", "mainz", "potsdam", "erlangen", "walldorf",
    ],
    "france": [
        "paris", "lyon", "marseille", "toulouse", "lille", "bordeaux", "nantes",
        "nice", "strasbourg", "montpellier", "rennes", "grenoble", "sophia antipolis",
        "aix-en-provence", "toulon", "reims", "saint-etienne", "ile-de-france",
        "boulogne-billancourt", "issy-les-moulineaux", "la defense",
    ],
    "netherlands": [
        "amsterdam", "rotterdam", "utrecht", "eindhoven", "the hague", "den haag",
        "groningen", "delft", "hilversum", "haarlem", "leiden", "nijmegen",
        "tilburg", "almere", "amstelveen", "zwolle", "enschede", "maastricht",
        "wageningen", "schiphol",
    ],
    "ireland": ["dublin", "cork", "galway", "limerick", "waterford"],
    "spain": [
        "madrid", "barcelona", "valencia", "seville", "sevilla", "bilbao",
        "malaga", "zaragoza", "alicante", "palma", "granada", "murcia",
        "san sebastian", "valladolid", "a coruna",
    ],
    "portugal": ["lisbon", "lisboa", "porto", "braga", "coimbra", "aveiro", "funchal"],
    "italy": [
        "milan", "milano", "rome", "roma", "turin", "torino", "bologna",
        "florence", "firenze", "naples", "napoli", "padua", "padova", "genoa",
        "genova", "verona", "bari", "catania", "trieste", "pisa", "modena",
    ],
    "poland": [
        "warsaw", "warszawa", "krakow", "cracow", "wroclaw", "gdansk", "poznan",
        "lodz", "katowice", "szczecin", "lublin", "bydgoszcz", "gdynia", "rzeszow",
    ],
    "austria": ["vienna", "wien", "graz", "linz", "salzburg", "innsbruck", "klagenfurt"],
    "belgium": [
        "brussels", "bruxelles", "brussel", "antwerp", "antwerpen", "ghent",
        "gent", "leuven", "liege", "bruges", "brugge", "charleroi", "namur", "mechelen",
    ],
    "denmark": ["copenhagen", "kobenhavn", "aarhus", "odense", "aalborg", "esbjerg"],
    "sweden": [
        "stockholm", "gothenburg", "goteborg", "malmo", "uppsala", "lund",
        "linkoping", "vasteras", "orebro", "umea", "helsingborg", "solna",
    ],
    "finland": ["helsinki", "espoo", "tampere", "oulu", "turku", "vantaa", "jyvaskyla"],
    "czechia": ["prague", "praha", "brno", "ostrava", "plzen", "olomouc"],
    "hungary": ["budapest", "debrecen", "szeged", "miskolc", "gyor", "pecs"],
    "romania": [
        "bucharest", "bucuresti", "cluj", "cluj-napoca", "timisoara", "iasi",
        "brasov", "constanta", "sibiu", "craiova",
    ],
    "bulgaria": ["sofia", "plovdiv", "varna", "burgas", "ruse"],
    "greece": ["athens", "athina", "thessaloniki", "patras", "heraklion"],
    "croatia": ["zagreb", "split", "rijeka", "osijek", "zadar"],
    "slovenia": ["ljubljana", "maribor", "celje", "kranj"],
    "slovakia": ["bratislava", "kosice", "zilina", "nitra", "presov"],
    "lithuania": ["vilnius", "kaunas", "klaipeda"],
    "latvia": ["riga", "daugavpils"],
    "estonia": ["tallinn", "tartu"],
    "luxembourg": ["luxembourg city", "esch-sur-alzette", "kirchberg"],
    "malta": ["valletta", "sliema", "birkirkara", "st julian"],
    "cyprus": ["nicosia", "limassol", "larnaca", "paphos"],
    "switzerland": [
        "zurich", "geneva", "geneve", "genf", "basel", "bern", "lausanne",
        "lugano", "zug", "winterthur", "lucerne", "luzern", "baden",
        "sankt gallen", "st gallen", "neuchatel", "fribourg",
    ],
    "norway": ["oslo", "bergen", "trondheim", "stavanger", "tromso"],
    "iceland": ["reykjavik"],
    "liechtenstein": ["vaduz", "schaan"],
    # Rest of Europe
    "serbia": ["belgrade", "beograd", "novi sad", "nis", "subotica"],
    "ukraine": ["kyiv", "kiev", "lviv", "kharkiv", "odesa", "odessa", "dnipro"],
    "turkey": [
        "istanbul", "ankara", "izmir", "bursa", "antalya", "adana", "konya",
        "kocaeli", "gebze", "eskisehir", "gaziantep", "kayseri",
    ],
    "bosnia and herzegovina": ["sarajevo", "banja luka", "mostar", "tuzla"],
    "north macedonia": ["skopje", "bitola", "kumanovo"],
    "montenegro": ["podgorica", "budva", "niksic"],
    "albania": ["tirana", "tirane", "durres", "vlore"],
    "moldova": ["chisinau", "kishinev", "balti"],
    "kosovo": ["pristina", "prishtina", "prizren"],
    "monaco": ["monte carlo"],
    "andorra": ["andorra la vella"],
    "gibraltar": ["gibraltar"],
    "faroe islands": ["torshavn"],
    "jersey": ["saint helier", "st helier"],
    "guernsey": ["st peter port"],
    "russia": ["moscow", "saint petersburg", "st petersburg", "novosibirsk",
               "kazan", "yekaterinburg", "nizhny novgorod"],
    "belarus": ["minsk", "gomel", "brest belarus"],
}

CITY_TO_COUNTRY = {
    city: country for country, cities in CITY_COUNTRY.items() for city in cities
}

REGION_COUNTRY = {
    "united kingdom": [
        "greater london", "west midlands", "greater manchester", "west yorkshire",
        "south yorkshire", "merseyside", "tyne and wear", "berkshire",
        "hampshire", "surrey", "kent", "essex", "hertfordshire", "oxfordshire",
        "cambridgeshire", "buckinghamshire", "lancashire", "cheshire",
        "staffordshire", "warwickshire", "leicestershire", "nottinghamshire",
        "derbyshire", "lincolnshire", "norfolk", "suffolk", "devon", "cornwall",
        "somerset", "dorset", "wiltshire", "gloucestershire", "worcestershire",
        "shropshire", "north yorkshire", "durham", "northumberland", "cumbria",
        "home counties", "midlands", "scotland central belt", "south east england",
        "north west england", "south west england", "east anglia", "yorkshire",
    ],
    "germany": [
        "bayern", "bavaria", "nordrhein westfalen", "nordrhein-westfalen",
        "north rhine westphalia", "baden wurttemberg", "baden-wurttemberg",
        "hessen", "hesse", "sachsen", "saxony", "niedersachsen", "lower saxony",
        "rheinland pfalz", "rhineland palatinate", "thuringen", "thuringia",
        "brandenburg", "schleswig holstein", "mecklenburg vorpommern",
        "saarland", "sachsen anhalt", "saxony anhalt", "ruhr", "deutschlandweit",
    ],
    "france": [
        "ile de france", "ile-de-france", "auvergne", "rhone alpes",
        "nouvelle aquitaine", "occitanie", "hauts de france", "grand est",
        "bretagne", "brittany", "normandie", "normandy", "pays de la loire",
        "provence alpes cote d azur", "centre val de loire", "bourgogne",
        "franche comte", "corse",
    ],
    "netherlands": [
        "noord holland", "zuid holland", "north holland", "south holland",
        "noord brabant", "north brabant", "gelderland", "overijssel",
        "friesland", "flevoland", "drenthe", "zeeland", "randstad",
    ],
    "spain": [
        "catalonia", "cataluna", "catalunya", "andalusia", "andalucia",
        "basque country", "pais vasco", "euskadi", "galicia", "aragon",
        "castilla", "comunidad de madrid", "comunidad valenciana", "navarra",
        "asturias", "cantabria", "extremadura", "canarias", "baleares",
    ],
    "italy": [
        "lombardia", "lombardy", "lazio", "piemonte", "piedmont", "veneto",
        "toscana", "tuscany", "emilia romagna", "campania", "sicilia",
        "sicily", "puglia", "apulia", "liguria", "marche", "umbria",
        "trentino", "friuli", "sardegna", "calabria", "abruzzo",
    ],
    "poland": [
        "mazowieckie", "masovia", "malopolskie", "slaskie", "silesia",
        "dolnoslaskie", "lower silesia", "wielkopolskie", "pomorskie",
        "lodzkie", "lubelskie", "podkarpackie", "zachodniopomorskie",
    ],
    "austria": [
        "oberosterreich", "upper austria", "niederosterreich", "lower austria",
        "steiermark", "styria", "tirol", "tyrol", "vorarlberg", "karnten",
        "carinthia", "burgenland",
    ],
    "belgium": ["flanders", "vlaanderen", "wallonia", "wallonie",
                "west vlaanderen", "oost vlaanderen", "vlaams brabant",
                "brabant wallon", "hainaut"],
    "switzerland": ["kanton zurich", "aargau", "vaud", "ticino", "valais",
                    "graubunden", "thurgau", "solothurn", "schwyz",
                    "basel stadt", "basel land"],
    "sweden": ["skane", "vastra gotaland", "stockholms lan", "uppsala lan"],
    "portugal": ["lisboa e vale do tejo", "algarve", "alentejo"],
    "ireland": ["leinster", "munster", "connacht", "county dublin", "county cork"],
    "czechia": ["bohemia", "moravia", "jihomoravsky", "stredocesky"],
    "romania": ["transylvania", "transilvania", "muntenia"],
    "finland": ["uusimaa", "pirkanmaa"],
    "denmark": ["jutland", "jylland", "zealand", "sjaelland", "hovedstaden"],
    "norway": ["viken", "vestland", "rogaland", "trondelag"],
    "greece": ["attica", "attiki", "crete", "kriti"],
    "hungary": ["pest county"],
    "turkey": ["marmara", "anatolia", "aegean region"],
}

REGION_TO_COUNTRY = {
    region: country for country, regions in REGION_COUNTRY.items() for region in regions
}

# Countries outside Europe. Anything here is rejected by every zone.
NON_EUROPEAN_COUNTRIES = [
    "united states", "usa", "u.s.a", "u.s.", "america", "canada", "india",
    "pakistan", "bangladesh", "sri lanka", "nepal", "china", "japan",
    "south korea", "north korea", "singapore", "malaysia", "indonesia",
    "philippines", "vietnam", "thailand", "cambodia", "myanmar", "australia",
    "new zealand", "brazil", "argentina", "chile", "colombia", "mexico",
    "peru", "uruguay", "ecuador", "bolivia", "venezuela", "paraguay",
    "south africa", "nigeria", "kenya", "ghana", "ethiopia", "tanzania",
    "uganda", "egypt", "morocco", "tunisia", "algeria", "israel", "jordan",
    "lebanon", "iraq", "iran", "syria", "afghanistan", "georgia", "armenia",
    "azerbaijan", "kazakhstan", "uzbekistan", "mongolia", "uae",
    "united arab emirates", "dubai", "abu dhabi", "saudi arabia", "qatar",
    "kuwait", "bahrain", "oman", "hong kong", "taiwan", "macau",
    "costa rica", "panama", "guatemala", "honduras", "jamaica", "cuba",
    "dominican republic", "puerto rico", "fiji", "papua new guinea",
]

NON_EUROPEAN_CITIES = [
    "new york", "san francisco", "seattle", "austin", "boston", "chicago",
    "los angeles", "denver", "atlanta", "miami", "dallas", "houston",
    "phoenix", "philadelphia", "san diego", "san jose", "palo alto",
    "mountain view", "sunnyvale", "cupertino", "redmond", "bellevue",
    "toronto", "vancouver", "montreal", "ottawa", "calgary", "waterloo",
    "bangalore", "bengaluru", "mumbai", "delhi", "new delhi", "hyderabad",
    "pune", "chennai", "noida", "gurgaon", "gurugram", "kolkata",
    "ahmedabad", "karachi", "lahore", "dhaka", "colombo",
    "tokyo", "osaka", "kyoto", "seoul", "busan", "shanghai", "beijing",
    "shenzhen", "guangzhou", "hangzhou", "taipei", "bangkok", "jakarta",
    "manila", "ho chi minh", "hanoi", "kuala lumpur",
    "sydney", "melbourne", "brisbane", "perth", "auckland", "wellington",
    "sao paulo", "rio de janeiro", "buenos aires", "santiago", "bogota",
    "lima", "mexico city", "guadalajara", "monterrey", "montevideo",
    "tel aviv", "jerusalem", "cairo", "casablanca", "lagos", "nairobi",
    "accra", "johannesburg", "cape town", "durban", "addis ababa",
    "riyadh", "jeddah", "doha", "muscat", "manama", "tbilisi", "yerevan",
    "baku", "almaty", "tashkent",
    # Sub-national markers that collide with European city names:
    # "Paris, Texas", "London, Ontario", "Naples, Florida", "Athens, Georgia".
    "texas", "california", "florida", "ontario", "quebec", "alberta",
    "british columbia", "manitoba", "saskatchewan", "nova scotia",
    "new jersey", "pennsylvania", "virginia", "ohio", "michigan", "illinois",
    "arizona", "colorado", "oregon", "nevada", "maryland", "minnesota",
    "wisconsin", "missouri", "tennessee", "indiana", "kentucky", "alabama",
    "louisiana", "oklahoma", "kansas", "iowa", "utah", "arkansas",
    "mississippi", "nebraska", "idaho", "maine", "montana", "wyoming",
    "north carolina", "south carolina", "west virginia", "new hampshire",
    "rhode island", "new mexico", "massachusetts", "connecticut", "delaware",
    "north dakota", "south dakota", "alaska", "hawaii",
    "nsw", "new south wales", "queensland", "ontario canada",
]

EUROPE_WIDE = [
    "europe", "european union", "emea", "eu only", "eu-based", "eu based",
    "eea", "european economic area", "continental europe", "western europe",
    "eastern europe", "central europe", "southern europe", "northern europe",
    "nordics", "nordic", "benelux", "dach", "schengen", "baltics",
    "anywhere in europe", "europe only", "eu remote", "uk and europe",
    "europe and uk", "ukie", "uki", "emea region",
]

GLOBAL_REMOTE = [
    "worldwide", "anywhere", "global", "globally", "any location",
    "fully remote", "remote - global", "international",
]


def deaccent(text):
    """Fold accents so 'Zürich' and 'Zurich' compare equal."""
    return "".join(
        c for c in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(c)
    )


def normalize(text):
    text = deaccent(str(text or "")).lower()
    return re.sub(r"[^a-z0-9+]+", " ", text).strip()


_PAT_CACHE = {}


def _pattern(needle):
    """Whole-phrase matcher for a needle, normalized the same way as the text.

    Normalizing the needle too is what lets 'u.s.a' and 'cluj-napoca' match a
    haystack where punctuation has already become whitespace.
    """
    pat = _PAT_CACHE.get(needle)
    if pat is None:
        norm = normalize(needle)
        pat = re.compile(r"(?<![a-z0-9])" + re.escape(norm) + r"(?![a-z0-9])")
        _PAT_CACHE[needle] = pat
    return pat


def _tokens_present(haystack, needles):
    return {n for n in needles if _pattern(n).search(haystack)}


def countries_in(location_text):
    """Return (european_countries_found, non_european_found, flags)."""
    hay = " " + normalize(location_text) + " "

    found = _tokens_present(hay, ALL_EUROPEAN)
    for alias in _tokens_present(hay, COUNTRY_ALIASES):
        found.add(COUNTRY_ALIASES[alias])
    explicit = {c for c in found if c in ALL_EUROPEAN}

    cities = _tokens_present(hay, CITY_TO_COUNTRY)
    inferred = {CITY_TO_COUNTRY[c] for c in cities}

    regions = _tokens_present(hay, REGION_TO_COUNTRY)
    inferred |= {REGION_TO_COUNTRY[r] for r in regions}

    non_eu = (_tokens_present(hay, NON_EUROPEAN_COUNTRIES)
              | _tokens_present(hay, NON_EUROPEAN_CITIES))

    flags = {
        "europe_wide": bool(_tokens_present(hay, EUROPE_WIDE)),
        "global_remote": bool(_tokens_present(hay, GLOBAL_REMOTE)),
        "remote": "remote" in hay or "hybrid" in hay,
        "explicit_country": explicit,
    }
    return explicit | inferred, non_eu, flags


def classify(location_text, zone=DEFAULT_ZONE, allow_global_remote=False,
             keep_unknown=False, country_hint=None):
    """Decide whether a posting belongs in the zone.

    `country_hint` is the country a source is known to serve (for example the
    national Arbeitnow domain a posting came from). It is consulted only when
    the location text itself resolves to nothing, which is what rescues the long
    tail of small towns and bare "Remote job" entries on national boards.

    Returns (keep: bool, country_label: str, reason: str).
    """
    wanted = ZONES[zone]
    found, non_eu, flags = countries_in(location_text)

    in_zone = found & wanted
    if in_zone:
        explicit_in_zone = flags["explicit_country"] & wanted
        if non_eu and not explicit_in_zone:
            # A city name matched but the string also names a non-European
            # place, so it is almost certainly the foreign namesake:
            # "Paris, Texas" or "London, Ontario".
            return False, sorted(non_eu)[0].title(), "city matched a non-European namesake"
        return True, sorted(in_zone)[0].title(), "in-zone location"

    if found:
        # European, but outside the selected zone.
        return False, sorted(found)[0].title(), "european but outside selected zone"

    if non_eu:
        return False, sorted(non_eu)[0].title(), "outside Europe"

    if flags["europe_wide"]:
        return True, "Europe (region-wide)", "europe-wide remote"

    if flags["global_remote"]:
        if allow_global_remote:
            return True, "Global remote", "global remote, Europe-eligible"
        return False, "Global remote", "global remote excluded (use --include-global-remote)"

    if country_hint:
        hint = str(country_hint).strip().lower()
        if hint in wanted:
            return True, hint.title(), "country inferred from source"
        if hint in ALL_EUROPEAN:
            return False, hint.title(), "source country outside selected zone"

    if keep_unknown:
        return True, "Unknown", "location unknown, kept by request"
    return False, "Unknown", "location could not be resolved"

"""EU/EEA geography resolution for job locations.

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
EEA_EXTRA = {"norway", "iceland", "liechtenstein"}
SWITZERLAND = {"switzerland"}

ZONES = {
    "eu27": EU27,
    "eea": EU27 | EEA_EXTRA,
    "eea+ch": EU27 | EEA_EXTRA | SWITZERLAND,
}

COUNTRY_ALIASES = {
    "deutschland": "germany", "german": "germany", "de": "germany",
    "osterreich": "austria", "austrian": "austria",
    "nederland": "netherlands", "holland": "netherlands", "the netherlands": "netherlands",
    "dutch": "netherlands", "nl": "netherlands",
    "belgie": "belgium", "belgique": "belgium",
    "espana": "spain", "spanish": "spain",
    "italia": "italy", "italian": "italy",
    "polska": "poland", "polish": "poland",
    "czech republic": "czechia", "cesko": "czechia",
    "eire": "ireland", "republic of ireland": "ireland", "irish": "ireland",
    "sverige": "sweden", "swedish": "sweden",
    "suomi": "finland", "finnish": "finland",
    "danmark": "denmark", "danish": "denmark",
    "norge": "norway", "norwegian": "norway",
    "portugese": "portugal", "portuguese": "portugal",
    "hellas": "greece", "greek": "greece",
    "magyarorszag": "hungary",
    "romania": "romania", "roumanie": "romania",
    "schweiz": "switzerland", "suisse": "switzerland", "svizzera": "switzerland",
    "island": "iceland",
    "luxemburg": "luxembourg",
    "francais": "france", "frankreich": "france",
}

CITY_COUNTRY = {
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
    "slovenia": ["ljubljana", "maribor", "celje"],
    "slovakia": ["bratislava", "kosice", "zilina", "nitra"],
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
}

REGION_COUNTRY = {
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
        "friesland", "flevoland", "drenthe", "limburg", "zeeland", "randstad",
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
                "brabant wallon", "hainaut", "namur"],
    "switzerland": ["zurich canton", "kanton zurich", "aargau", "vaud",
                    "ticino", "valais", "graubunden", "thurgau", "solothurn",
                    "schwyz", "lucerne canton", "basel stadt", "basel land"],
    "sweden": ["skane", "vastra gotaland", "stockholms lan", "uppsala lan"],
    "portugal": ["lisboa e vale do tejo", "norte", "algarve", "alentejo"],
    "ireland": ["leinster", "munster", "connacht", "county dublin", "county cork"],
    "czechia": ["bohemia", "moravia", "jihomoravsky", "stredocesky"],
    "romania": ["transylvania", "transilvania", "muntenia", "moldova region"],
    "finland": ["uusimaa", "pirkanmaa"],
    "denmark": ["jutland", "jylland", "zealand", "sjaelland", "hovedstaden"],
    "norway": ["viken", "vestland", "rogaland", "trondelag"],
    "greece": ["attica", "attiki", "macedonia region", "crete", "kriti"],
    "hungary": ["pest county", "budapest region"],
}

REGION_TO_COUNTRY = {
    region: country for country, regions in REGION_COUNTRY.items() for region in regions
}

CITY_TO_COUNTRY = {
    city: country for country, cities in CITY_COUNTRY.items() for city in cities
}

NON_EU_COUNTRIES = [
    "united states", "usa", "u.s.a", "u.s.", "america", "canada",
    "united kingdom", "england", "scotland", "wales", "northern ireland",
    "great britain", "britain", "india", "pakistan", "bangladesh", "china",
    "japan", "south korea", "singapore", "malaysia", "indonesia", "philippines",
    "vietnam", "thailand", "australia", "new zealand", "brazil", "argentina",
    "chile", "colombia", "mexico", "peru", "uruguay", "south africa", "nigeria",
    "kenya", "egypt", "morocco", "israel", "turkey", "turkiye", "ukraine",
    "russia", "serbia", "bosnia", "albania", "north macedonia", "montenegro",
    "moldova", "belarus", "georgia", "armenia", "kazakhstan", "uae",
    "united arab emirates", "dubai", "abu dhabi", "saudi arabia", "qatar",
    "kuwait", "bahrain", "oman", "hong kong", "taiwan", "costa rica", "panama",
]

NON_EU_CITIES = [
    "london", "manchester", "birmingham", "leeds", "glasgow", "edinburgh",
    "bristol", "cardiff", "belfast", "liverpool", "sheffield", "nottingham",
    "newcastle", "cambridge", "oxford", "reading", "brighton", "york",
    "new york", "san francisco", "seattle", "austin", "boston", "chicago",
    "los angeles", "denver", "atlanta", "miami", "toronto", "vancouver",
    "montreal", "bangalore", "bengaluru", "mumbai", "delhi", "hyderabad",
    "pune", "chennai", "noida", "gurgaon", "tokyo", "osaka", "seoul",
    "shanghai", "beijing", "shenzhen", "sydney", "melbourne", "auckland",
    "sao paulo", "rio de janeiro", "buenos aires", "mexico city", "istanbul",
    "ankara", "izmir", "tel aviv", "cairo", "lagos", "nairobi", "johannesburg",
    "cape town", "kyiv", "moscow", "belgrade", "tbilisi",
    # Sub-national markers that collide with EU city names:
    # "Paris, Texas", "London, Ontario", "Naples, Florida", "Athens, Georgia".
    "texas", "california", "florida", "ontario", "quebec", "alberta",
    "british columbia", "new jersey", "pennsylvania", "virginia", "ohio",
    "michigan", "illinois", "arizona", "colorado", "oregon", "nevada",
    "maryland", "minnesota", "wisconsin", "missouri", "tennessee", "indiana",
    "kentucky", "alabama", "louisiana", "oklahoma", "kansas", "iowa", "utah",
    "arkansas", "mississippi", "nebraska", "idaho", "maine", "montana",
    "north carolina", "south carolina", "west virginia", "new hampshire",
    "rhode island", "new mexico", "massachusetts", "connecticut", "georgia",
    "washington", "nsw", "victoria", "queensland",
]

EUROPE_WIDE = [
    "europe", "european union", "emea", "eu only", "eu-based", "eu based",
    "eea", "european economic area", "continental europe", "western europe",
    "eastern europe", "central europe", "nordics", "benelux", "dach",
    "schengen", "anywhere in europe", "europe only", "eu remote",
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


def _tokens_present(haystack, needles):
    """Whole-phrase match so 'bern' does not fire inside 'bernau'."""
    found = set()
    for needle in needles:
        if re.search(r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])", haystack):
            found.add(needle)
    return found


def countries_in(location_text):
    """Return (eu_zone_countries_found, non_eu_found, region_flags)."""
    hay = " " + normalize(location_text) + " "
    all_eu = EU27 | EEA_EXTRA | SWITZERLAND

    eu_found = _tokens_present(hay, all_eu)
    for alias in _tokens_present(hay, COUNTRY_ALIASES):
        eu_found.add(COUNTRY_ALIASES[alias])
    eu_found = {c for c in eu_found if c in all_eu}
    explicit = set(eu_found)

    cities = _tokens_present(hay, CITY_TO_COUNTRY)
    city_countries = {CITY_TO_COUNTRY[c] for c in cities}

    regions = _tokens_present(hay, REGION_TO_COUNTRY)
    city_countries |= {REGION_TO_COUNTRY[r] for r in regions}

    non_eu = _tokens_present(hay, NON_EU_COUNTRIES) | _tokens_present(hay, NON_EU_CITIES)

    flags = {
        "europe_wide": bool(_tokens_present(hay, EUROPE_WIDE)),
        "global_remote": bool(_tokens_present(hay, GLOBAL_REMOTE)),
        "remote": "remote" in hay or "hybrid" in hay,
    }
    flags["explicit_country"] = explicit
    return eu_found | city_countries, non_eu, flags


def classify(location_text, zone="eea+ch", allow_global_remote=False,
             keep_unknown=False, country_hint=None):
    """Decide whether a posting belongs in the zone.

    `country_hint` is the country a source is known to serve (for example the
    national Arbeitnow domain a posting came from). It is consulted only when
    the location text itself resolves to nothing, which is what rescues the long
    tail of small towns and bare "Remote job" entries on national boards.

    Returns (keep: bool, country_label: str, reason: str).
    """
    wanted = ZONES[zone]
    eu_found, non_eu, flags = countries_in(location_text)

    in_zone = eu_found & wanted
    if in_zone:
        explicit_in_zone = flags["explicit_country"] & wanted
        if non_eu and not explicit_in_zone:
            # City name matched but the string also names a non-EU place, so the
            # city is almost certainly the foreign namesake: "Paris, Texas".
            return False, sorted(non_eu)[0].title(), "city matched a non-EU namesake"
        # An explicitly named in-zone country wins even if a non-EU office is also listed.
        return True, sorted(in_zone)[0].title(), "in-zone location"

    if eu_found:
        # European, but outside the selected zone (e.g. Switzerland under eu27).
        return False, sorted(eu_found)[0].title(), "european but outside selected zone"

    if non_eu:
        return False, sorted(non_eu)[0].title(), "non-EU location"

    if flags["europe_wide"]:
        return True, "Europe (region-wide)", "europe-wide remote"

    if flags["global_remote"]:
        if allow_global_remote:
            return True, "Global remote", "global remote, EU-eligible"
        return False, "Global remote", "global remote excluded (use --include-global-remote)"

    if country_hint:
        hint = str(country_hint).strip().lower()
        if hint in wanted:
            return True, hint.title(), "country inferred from source"
        if hint in (EU27 | EEA_EXTRA | SWITZERLAND):
            return False, hint.title(), "source country outside selected zone"

    if keep_unknown:
        return True, "Unknown", "location unknown, kept by request"
    return False, "Unknown", "location could not be resolved"

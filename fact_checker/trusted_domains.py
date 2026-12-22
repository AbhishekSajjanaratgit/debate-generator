import re

# Government, military and university addresses, such as nasa.gov, gov.uk and iitb.ac.in.
OFFICIAL = re.compile(r"(^|\.)((gov|edu|mil)(\.[a-z]{2})?|ac\.[a-z]{2})$")

# Tier 1: intergovernmental bodies and peer-reviewed publishers.
TIER_1 = [
    "bmj.com",
    "europa.eu",
    "ieee.org",
    "imf.org",
    "nature.com",
    "nejm.org",
    "nic.in",
    "oecd.org",
    "pnas.org",
    "science.org",
    "sciencedirect.com",
    "springer.com",
    "thelancet.com",
    "un.org",
    "unesco.org",
    "unicef.org",
    "who.int",
    "worldbank.org",
]

# Tier 2: recognised research institutions and established news organisations.
TIER_2 = [
    "apnews.com",
    "bbc.co.uk",
    "bbc.com",
    "brookings.edu",
    "economist.com",
    "ft.com",
    "gallup.com",
    "indianexpress.com",
    "npr.org",
    "nytimes.com",
    "ourworldindata.org",
    "pewresearch.org",
    "rand.org",
    "reuters.com",
    "theguardian.com",
    "thehindu.com",
    "washingtonpost.com",
    "wsj.com",
]

LOWEST_CREDIBLE_TIER = 2


def quality_tier(host):
    """1 and 2 are credible. 3 is shown to users but never decides a classification."""

    def listed(domains):
        return any(host == domain or host.endswith(f".{domain}") for domain in domains)

    if listed(TIER_2):
        return 2
    if listed(TIER_1) or OFFICIAL.search(host):
        return 1
    return 3

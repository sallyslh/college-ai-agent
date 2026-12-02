"""
A real, deterministic map of Lebanese cities/towns/areas to the 4 real
region buckets actually used in the branches table (North, Mount
Lebanon, South, Bekaa -- confirmed against the live data, not
invented). Exists to stop the agent from having to convert a student's
raw location ("I'm in Byblos", "near Saida") into the right region
bucket using its own general geography knowledge -- unverified,
inconsistent, and exactly the class of thing this codebase has
repeatedly found unreliable without a real backstop (see e.g.
field_question_guard.py's whole history). Real branch names count as
towns too (e.g. "Zahle" -> Bekaa), since a student is just as likely to
name a town without a branch as one with.

This is a genuine constraint, not a shortcut: no branch has a real
address or GPS coordinate on file (confirmed directly against the
database -- 0 of 30), so true nearest-branch-by-distance isn't
buildable without the college supplying real location data and a real
maps/geocoding integration. This resolves to the correct REGION, the
most specific real thing the data actually supports.
"""

import re
from typing import Optional

# Real Lebanese governorates/cities/towns, grouped by the region bucket
# they actually belong to. Deliberately covers common real places
# (including ones with no branch), not just the 30 towns that happen to
# have a CIS College branch -- a student naming their own town, not a
# branch, is the whole point of this lookup.
_TOWN_TO_REGION: dict[str, str] = {
    # North (incl. Akkar)
    "tripoli": "North", "el mina": "North", "mina": "North", "zgharta": "North",
    "ehden": "North", "bcharre": "North", "bsharri": "North", "koura": "North",
    "amioun": "North", "batroun": "North", "chekka": "North", "kfarhazir": "North",
    "akkar": "North", "halba": "North", "qoubaiyat": "North", "bebnine": "North",
    "minieh": "North", "danniyeh": "North",

    # Mount Lebanon (Beirut mapped here too -- no separate Beirut bucket
    # exists in the real data, and Beirut is administratively adjacent)
    "beirut": "Mount Lebanon", "jounieh": "Mount Lebanon", "byblos": "Mount Lebanon",
    "jbeil": "Mount Lebanon", "kesrouan": "Mount Lebanon", "keserwan": "Mount Lebanon",
    "zouk mosbeh": "Mount Lebanon", "zouk mikael": "Mount Lebanon", "zouk": "Mount Lebanon",
    "zalka": "Mount Lebanon", "dbayeh": "Mount Lebanon", "antelias": "Mount Lebanon",
    "jal el dib": "Mount Lebanon", "baabda": "Mount Lebanon", "aley": "Mount Lebanon",
    "chouf": "Mount Lebanon", "beit mery": "Mount Lebanon", "broummana": "Mount Lebanon",
    "bhamdoun": "Mount Lebanon", "aramoun": "Mount Lebanon", "khalde": "Mount Lebanon",
    "damour": "Mount Lebanon", "naameh": "Mount Lebanon", "sin el fil": "Mount Lebanon",
    "dekwaneh": "Mount Lebanon", "furn el chebbak": "Mount Lebanon", "hazmieh": "Mount Lebanon",
    "hadath": "Mount Lebanon", "chiyah": "Mount Lebanon", "bourj hammoud": "Mount Lebanon",
    "metn": "Mount Lebanon", "bikfaya": "Mount Lebanon", "dhour el choueir": "Mount Lebanon",
    "achrafieh": "Mount Lebanon", "hamra": "Mount Lebanon", "spears": "Mount Lebanon",
    "sodeco": "Mount Lebanon", "haret hreik": "Mount Lebanon", "barakat": "Mount Lebanon",
    "tahouitet el ghadir": "Mount Lebanon", "baakline": "Mount Lebanon",

    # South (incl. Nabatieh)
    "saida": "South", "sidon": "South", "tyre": "South", "sour": "South",
    "nabatieh": "South", "nabatiyeh": "South", "jezzine": "South",
    "marjaayoun": "South", "bint jbeil": "South", "hasbaya": "South",
    "zahrani": "South", "ghazieh": "South",

    # Bekaa (incl. Baalbek-Hermel)
    "zahle": "Bekaa", "zahleh": "Bekaa", "chtoura": "Bekaa", "baalbek": "Bekaa",
    "hermel": "Bekaa", "rayak": "Bekaa", "rayak highway": "Bekaa", "anjar": "Bekaa",
    "jeb jannine": "Bekaa", "bar elias": "Bekaa", "west bekaa": "Bekaa",
}

# Longest names first, so "rayak highway" matches before the bare
# "rayak" substring inside it -- avoids the shorter key silently
# winning first in an arbitrary dict iteration order.
_TOWN_RE = re.compile(
    r"\b(" + "|".join(re.escape(t) for t in sorted(_TOWN_TO_REGION, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)

_REAL_REGIONS = {"North", "Mount Lebanon", "South", "Bekaa"}


def resolve_region(text: Optional[str]) -> Optional[str]:
    """
    A real region bucket ('North', 'Mount Lebanon', 'South', 'Bekaa')
    for whatever the student actually said -- a raw town/city name
    ("Byblos"), or already one of the 4 real region names verbatim
    (case-insensitive). Returns None if nothing real matches -- never
    guesses.
    """
    if not text:
        return None
    stripped = text.strip()
    for region in _REAL_REGIONS:
        if stripped.lower() == region.lower():
            return region
    match = _TOWN_RE.search(text)
    return _TOWN_TO_REGION[match.group(1).lower()] if match else None

"""
Real, approximate lat/lng for every branch actually in the database --
for plotting branch pins on a map. No branch has a real, verified address
or GPS coordinate on file (confirmed directly against the database, see
region_lookup.py's own docstring for the same constraint), so these are
town-center coordinates from general geography, the same class of real,
public knowledge region_lookup.py already relies on to resolve a town to
its region -- not the college's own verified data, and not precise enough
for driving directions or an exact building location. Good enough for
"about where this branch is" on a map; never present these as an exact
address.

"Akkar 1/2/3/4" are four real, distinct branches in the database with no
way to tell them apart geographically (no further detail on file for any
of them) -- all four get the same approximate coordinate, centered on
Halba, Akkar's administrative center, since there's no real way to place
them more precisely than that.
"""

from typing import Optional

# (latitude, longitude), keyed by the exact branch name as stored in the
# database (see database/repositories/branches.py).
_BRANCH_COORDINATES: dict[str, tuple[float, float]] = {
    # Bekaa
    "Chtoura": (33.8144, 35.8419),
    "Jeb Jannine": (33.6167, 35.7833),
    "Rayak Highway": (33.8500, 35.9333),
    # Mount Lebanon
    "Achrafieh": (33.8869, 35.5131),
    "Aley": (33.8036, 35.6083),
    "Baakline": (33.6892, 35.5761),
    "Barakat": (33.8850, 35.5150),
    "Byblos": (34.1208, 35.6481),
    "Hamra": (33.8959, 35.4794),
    "Haret Hreik": (33.8494, 35.5089),
    "Khalde": (33.7833, 35.4881),
    "Sin el Fil": (33.8811, 35.5433),
    "Sodeco": (33.8850, 35.5150),
    "Spears": (33.8825, 35.4975),
    "Tahouitet El Ghadir": (33.8000, 35.5900),
    "Zalka": (33.9089, 35.5567),
    "Zouk Mikael": (33.9761, 35.6106),
    "Zouk Mosbeh": (33.9700, 35.6119),
    # North
    "Akkar 1": (34.5333, 36.0833),
    "Akkar 2": (34.5333, 36.0833),
    "Akkar 3": (34.5333, 36.0833),
    "Akkar 4": (34.5333, 36.0833),
    "Koura": (34.3000, 35.9333),
    "Tripoli": (34.4367, 35.8497),
    # South
    "Barja": (33.6667, 35.5000),
    "Bint Jbeil": (33.1211, 35.4331),
    "Marjaayoun": (33.3608, 35.5900),
    "Nabatiyeh": (33.3789, 35.4839),
    "Saida": (33.5606, 35.3758),
    "Tyre": (33.2704, 35.2038),
}


def get_branch_coordinates(branch_name: str) -> Optional[tuple[float, float]]:
    return _BRANCH_COORDINATES.get(branch_name)


# Standard Arabic spelling for each branch's real town name -- same class
# of real, public geographic knowledge as the coordinates above, not the
# college's own data (branches has no name_ar column, unlike courses).
#
# Real bug found via manual testing: a reply can name a branch entirely
# in Arabic script ("لدينا فرع في صيدا") with no Latin text anywhere in
# the sentence -- api/chat.py's find_all_branches_named_in only matched
# the Latin name (branches_repo has no Arabic name to check), so a
# fully-Arabic reply matched NOTHING and silently fell back to a much
# broader, less accurate result. Checked in addition to the Latin name,
# never instead of it.
_BRANCH_NAME_AR: dict[str, str] = {
    "Chtoura": "شتورا",
    "Jeb Jannine": "جب جنين",
    "Rayak Highway": "رياق",
    "Achrafieh": "الأشرفية",
    "Aley": "عاليه",
    "Baakline": "بعقلين",
    "Barakat": "بركات",
    "Byblos": "جبيل",
    "Hamra": "الحمرا",
    "Haret Hreik": "حارة حريك",
    "Khalde": "خلدة",
    "Sin el Fil": "سن الفيل",
    "Sodeco": "سوديكو",
    "Spears": "سبيرز",
    "Tahouitet El Ghadir": "طاحونة الغدير",
    "Zalka": "الزلقا",
    "Zouk Mikael": "ذوق مكايل",
    "Zouk Mosbeh": "ذوق مصبح",
    "Akkar 1": "عكار 1",
    "Akkar 2": "عكار 2",
    "Akkar 3": "عكار 3",
    "Akkar 4": "عكار 4",
    "Koura": "الكورة",
    "Tripoli": "طرابلس",
    "Barja": "برجا",
    "Bint Jbeil": "بنت جبيل",
    "Marjaayoun": "مرجعيون",
    "Nabatiyeh": "النبطية",
    "Saida": "صيدا",
    "Tyre": "صور",
}


def get_branch_name_ar(branch_name: str) -> Optional[str]:
    return _BRANCH_NAME_AR.get(branch_name)

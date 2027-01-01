"""The seats where "Others" comes second but the real runner-up had fewer votes.

Shared by the tests of the rule that finds them and of the committed results files.
"""

from __future__ import annotations

# Year -> seat -> its majority and its runner-up's party.
RUNNERS_UP: dict[int, dict[str, tuple[int, str]]] = {
    1992: {
        "Coventry South East": (1311, "conservative"),
        "Greenwich": (1357, "others"),
        "Woolwich": (2225, "others"),
    },
    1997: {
        "West Bromwich West": (15423, "others"),
    },
    2001: {
        "Birmingham, Sparkbrook and Small Heath": (16246, "libdems"),
        "Brentwood and Ongar": (2821, "others"),
        "Ealing, Southall": (13683, "conservative"),
    },
    2005: {
        "Barking": (8883, "conservative"),
        "Burnley": (5778, "libdems"),
        "Glasgow North East": (10134, "snp"),
        "Liverpool, West Derby": (15225, "libdems"),
        "Mansfield": (11365, "conservative"),
    },
    2010: {
        "Buckingham": (12529, "others"),
        "Mid Ulster": (15363, "dup"),
    },
    2019: {
        "East Devon": (6708, "others"),
        "Belfast West": (14672, "others"),
        "Beaconsfield": (15712, "others"),
    },
    2024: {
        "Belfast West": (15961, "others"),
        "Bethnal Green and Stepney": (1689, "others"),
        "Birmingham Hall Green and Moseley": (5656, "others"),
        "Bradford East": (6189, "others"),
        "Bradford West": (707, "others"),
        "Ilford South": (6894, "others"),
        "East Ham": (12863, "others"),
        "West Ham and Beckton": (9254, "others"),
        "Preston": (5291, "others"),
        "Holborn and St Pancras": (11572, "others"),
        "Luton North": (7510, "conservative"),
        "Luton South and South Bedfordshire": (6858, "conservative"),
        "Oldham West, Chadderton and Royton": (4976, "others"),
        "Oxford East": (14465, "green"),
        "Sheffield Brightside and Hillsborough": (11600, "green"),
        "Poplar and Limehouse": (12560, "green"),
        "Slough": (3647, "others"),
    },
}

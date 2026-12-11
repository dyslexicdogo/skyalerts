"""Human-readable section and label for each setting key, for the admin page.

Pure and defensive: a key that matches no known shape lands in "Other" with its raw name,
so a renamed factor can never make a setting disappear from the page.
"""

from dataclasses import dataclass

ALERT_LABELS = {
    "minimum_score": "Minimum score to alert",
    "first_hour": "First hour to consider",
    "last_hour": "Last hour to consider",
}
FACTOR_FIELDS = ("weight", "hard_min", "hard_max")
FACTOR_LABELS = {
    "weight": "weight",
    "hard_min": "hard minimum",
    "hard_max": "hard maximum",
}
PARAMS_INDEX = len(FACTOR_FIELDS)
SECTION_RANK = {"sun_bathing": 1, "stargazing": 2, "aurora": 3}
OTHER_ALERT_RANK = 4
GENERAL_RANK = 0
OTHER_RANK = 9


@dataclass(frozen=True)
class Described:
    section: str
    label: str
    order: tuple  # sorts General, then alerts, then Other; alert fields before factors


def _humanise(name: str) -> str:
    return name.replace("_", " ").capitalize()


def _other(key: str) -> Described:
    return Described("Other", key, (OTHER_RANK, 0, key, 0, ""))


def describe_key(key: str) -> Described:
    parts = key.split(".")
    if key == "location":
        return Described("General", "Location (lat, lon, timezone)", (GENERAL_RANK, 0, "", 0, ""))

    if parts[0] == "alert" and len(parts) == 3 and parts[2] in ALERT_LABELS:
        _, alert, field = parts
        index = list(ALERT_LABELS).index(field)
        rank = SECTION_RANK.get(alert, OTHER_ALERT_RANK)
        return Described(_humanise(alert), ALERT_LABELS[field], (rank, 0, "", index, ""))

    if parts[0] == "factor" and len(parts) == 4 and parts[3] in FACTOR_FIELDS:
        _, alert, factor, field = parts
        rank = SECTION_RANK.get(alert, OTHER_ALERT_RANK)
        label = f"{_humanise(factor)}: {FACTOR_LABELS[field]}"
        index = FACTOR_FIELDS.index(field)
        return Described(_humanise(alert), label, (rank, 1, factor, index, ""))

    if parts[0] == "factor" and len(parts) == 5 and parts[3] == "params":
        _, alert, factor, _, param = parts
        rank = SECTION_RANK.get(alert, OTHER_ALERT_RANK)
        label = f"{_humanise(factor)}: {param.replace('_', ' ')}"
        return Described(_humanise(alert), label, (rank, 1, factor, PARAMS_INDEX, param))

    return _other(key)

"""Niveaux du joueur selon le cahier des charges : ils dépendent du circuit de validation.

Règles retenues (interprétation du cahier, à confirmer avec l'équipe) :
- niveau 2 « Apprenti » : 50 contributions envoyées ;
- niveau 3 « Confirmé » : 150 envoyées, dont au moins 80 % des relues validées ;
- niveau 4 « Maître » : 400 envoyées, dont au moins 85 % des relues validées ;
- niveau 5 « Gardien de la langue » : niveau 4 atteint, puis sélection et nomination
  par l'équipe (aucun seuil automatique).

Points : points d'effort à la réception (5 par contribution), puis points
complets après validation d'un expert (10 de plus par contribution validée).
"""

LEVELS = [
    {"n": 1, "name": "Découverte", "min_sent": 0, "min_ratio": 0.0},
    {"n": 2, "name": "Apprenti", "min_sent": 50, "min_ratio": 0.0},
    {"n": 3, "name": "Confirmé", "min_sent": 150, "min_ratio": 0.80},
    {"n": 4, "name": "Maître", "min_sent": 400, "min_ratio": 0.85},
    {"n": 5, "name": "Gardien de la langue", "min_sent": 400, "min_ratio": 0.85, "nomination": True},
]
MIN_REVIEWED_FOR_RATIO = 10   # moins de relectures : le taux n'est pas encore établi
POINTS_EFFORT = 5
POINTS_VALIDATED = 10


def _meets(level: dict, sent: int, ratio: float | None, reviewed: int, nominated: bool) -> bool:
    if sent < level["min_sent"]:
        return False
    if level["min_ratio"] > 0 and (
        ratio is None or reviewed < MIN_REVIEWED_FOR_RATIO or ratio < level["min_ratio"]
    ):
        return False
    return not level.get("nomination") or nominated


def compute(sent: int, validated: int, rejected: int, nominated: bool = False) -> dict:
    """Niveau, points et progression vers le niveau suivant."""
    reviewed = validated + rejected
    ratio = validated / reviewed if reviewed else None
    current = LEVELS[0]
    for level in LEVELS:
        if _meets(level, sent, ratio, reviewed, nominated):
            current = level
    following = next((lv for lv in LEVELS if lv["n"] == current["n"] + 1), None)

    goal = None
    percent = 100
    if following:
        start = current["min_sent"]
        percent = min(100, round(100 * (sent - start) / max(1, following["min_sent"] - start)))
        goal = {
            "n": following["n"],
            "name": following["name"],
            "sent_needed": max(0, following["min_sent"] - sent),
            "min_ratio": following["min_ratio"],
            "ratio_ok": following["min_ratio"] <= 0
            or (ratio is not None and reviewed >= MIN_REVIEWED_FOR_RATIO and ratio >= following["min_ratio"]),
            "nomination": bool(following.get("nomination")),
        }
        if following.get("nomination"):
            percent = 100 if sent >= following["min_sent"] else percent
    return {
        "level": {"n": current["n"], "name": current["name"]},
        "sent": sent,
        "validated": validated,
        "rejected": rejected,
        "validation_rate": None if ratio is None else round(ratio * 100),
        "effort_points": sent * POINTS_EFFORT,
        "validated_points": validated * POINTS_VALIDATED,
        "points": sent * POINTS_EFFORT + validated * POINTS_VALIDATED,
        "next": goal,
        "percent": percent,
    }

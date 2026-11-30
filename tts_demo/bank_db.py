"""Tables d'extension du jeu : banque d'images, test de placement, missions bonus.

Les tables sont créées au démarrage (comme player_db). Aucun contenu en fon n'est
inventé ici : les images, les phrases du test et leurs audios sont à fournir et à
faire valider (statut « a_valider » tant qu'un expert ne les a pas relus).
"""

import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import (
    Boolean, Column, DateTime, ForeignKey, Index, Integer, String, Table, Text,
    func, insert, select, update,
)

import game_db

metadata = game_db.metadata

images_t = Table(
    "images", metadata,
    Column("id", String(36), primary_key=True),
    Column("domain_id", String(40), ForeignKey("domains.id")),
    Column("file_name", String(200), nullable=False),     # fichier dans le dossier des images
    Column("alt_text", String(300), nullable=False),      # description en français (accessibilité)
    Column("author", String(160)),                        # photographe ou artiste
    Column("license", String(80), nullable=False),        # ex. CC BY 4.0, accord écrit de l'artiste
    Column("license_proof", String(300)),                 # lien ou référence de l'accord
    Column("license_verified", Boolean, nullable=False, default=False),
    Column("recognizable_face", Boolean, nullable=False, default=False),
    Column("status", String(12), nullable=False, default="a_verifier"),  # a_verifier | valide | retire
    Column("created_at", DateTime(timezone=True), nullable=False),
    Index("ix_images_domain", "domain_id"),
)

placement_steps_t = Table(
    "placement_steps", metadata,
    Column("id", String(20), primary_key=True),           # ecoute | voix | lecture | ecrit | tons
    Column("position", Integer, nullable=False),
    Column("label", String(60), nullable=False),
    Column("instruction", Text, nullable=False),
    Column("needs_writing", Boolean, nullable=False, default=False),
)

placement_prompts_t = Table(
    "placement_prompts", metadata,
    Column("id", String(36), primary_key=True),
    Column("step_id", String(20), ForeignKey("placement_steps.id"), nullable=False),
    Column("french_text", Text),
    Column("audio_file", String(200)),                    # son de référence (voix humaine)
    Column("expected_fon", Text),                         # réponse attendue, fournie par un locuteur
    Column("status", String(12), nullable=False, default="a_valider"),
    Column("active", Boolean, nullable=False, default=False),
    Index("ix_prompts_step", "step_id"),
)

placement_results_t = Table(
    "placement_results", metadata,
    Column("id", String(36), primary_key=True),
    Column("speaker_id", String(80), nullable=False),
    Column("taken_at", DateTime(timezone=True), nullable=False),
    Column("steps", Text, nullable=False),                # JSON {étape: réussie}
    Column("passed_steps", Integer, nullable=False),
    Column("recommended_mode", String(12), nullable=False),  # voix_ecrit | voix_seule
    Column("retake_after", DateTime(timezone=True), nullable=False),
    Index("ix_placement_speaker", "speaker_id"),
)

bonus_missions_t = Table(
    "bonus_missions", metadata,
    Column("id", String(36), primary_key=True),
    Column("domain_id", String(40), ForeignKey("domains.id"), nullable=False),
    Column("bonus_points", Integer, nullable=False, default=5),
    Column("reason", String(200)),
    Column("starts_at", DateTime(timezone=True), nullable=False),
    Column("ends_at", DateTime(timezone=True), nullable=False),
    Column("active", Boolean, nullable=False, default=True),
    Index("ix_bonus_domain", "domain_id"),
)

PLACEMENT_STEPS = [
    ("ecoute", 1, "Écoute", "Écoute une courte phrase en fon et choisis ce qu'elle veut dire.", False),
    ("voix", 2, "Voix", "Répète à voix haute la phrase entendue.", False),
    ("lecture", 3, "Lecture", "Lis une phrase écrite en fon à voix haute.", True),
    ("ecrit", 4, "Écrit", "Écris ce que tu entends, avec le clavier fon.", True),
    ("tons", 5, "Tons", "Distingue deux mots qui ne diffèrent que par le ton.", True),
]
RETAKE_DAYS = 7
MODE_VOICE_WRITING = "voix_ecrit"
MODE_VOICE_ONLY = "voix_seule"


def init_schema() -> None:
    metadata.create_all(game_db.engine())
    game_db._ensure_columns()
    with game_db.engine().begin() as conn:
        known = {r[0] for r in conn.execute(select(placement_steps_t.c.id))}
        rows = [
            dict(id=i, position=pos, label=label, instruction=instr, needs_writing=nw)
            for i, pos, label, instr, nw in PLACEMENT_STEPS if i not in known
        ]
        if rows:
            conn.execute(insert(placement_steps_t), rows)


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ------------------------------------------------------------------ images ---

def add_image(file_name, alt_text, license, domain_id=None, author=None, license_proof=None,
              recognizable_face=False) -> str:
    image_id = str(uuid.uuid4())
    with game_db.engine().begin() as conn:
        conn.execute(insert(images_t).values(
            id=image_id, domain_id=domain_id, file_name=file_name, alt_text=alt_text,
            author=author, license=license, license_proof=license_proof,
            license_verified=False, recognizable_face=recognizable_face,
            status="a_verifier", created_at=_now(),
        ))
    return image_id


def review_image(image_id: str, license_verified: bool, recognizable_face: bool) -> str:
    """Une image n'entre dans le jeu que si sa licence est vérifiée et sans visage reconnaissable."""
    status = "valide" if license_verified and not recognizable_face else "a_verifier"
    with game_db.engine().begin() as conn:
        conn.execute(update(images_t).where(images_t.c.id == image_id).values(
            license_verified=license_verified, recognizable_face=recognizable_face, status=status))
    return status


def playable_images(domain_id: str | None = None, limit: int = 20) -> list[dict]:
    q = select(images_t).where(
        images_t.c.status == "valide", images_t.c.license_verified.is_(True),
        images_t.c.recognizable_face.is_(False),
    ).limit(limit)
    if domain_id:
        q = q.where(images_t.c.domain_id == domain_id)
    with game_db.engine().connect() as conn:
        return [dict(r) for r in conn.execute(q).mappings()]


# --------------------------------------------------------------- placement ---

def placement_steps() -> list[dict]:
    with game_db.engine().connect() as conn:
        steps = [dict(r) for r in conn.execute(
            select(placement_steps_t).order_by(placement_steps_t.c.position)).mappings()]
        counts = dict(conn.execute(
            select(placement_prompts_t.c.step_id, func.count())
            .where(placement_prompts_t.c.active.is_(True)).group_by(placement_prompts_t.c.step_id)
        ).all())
    for step in steps:
        step["prompts_ready"] = counts.get(step["id"], 0)
    return steps


def recommend_mode(results: dict[str, bool]) -> tuple[int, str]:
    """Règle du cahier : étapes 3 à 5 réussies -> « Voix + écrit », sinon « Voix seule »."""
    passed = sum(1 for ok in results.values() if ok)
    writing_ok = all(results.get(step_id) is True for step_id in ("lecture", "ecrit", "tons"))
    return passed, MODE_VOICE_WRITING if writing_ok else MODE_VOICE_ONLY


def record_placement(speaker_id: str, results: dict[str, bool]) -> dict:
    known = {s[0] for s in PLACEMENT_STEPS}
    if not results or set(results) - known:
        raise ValueError("Étapes inconnues ou manquantes.")
    passed, mode = recommend_mode(results)
    now = _now()
    retake = now + timedelta(days=RETAKE_DAYS)
    result_id = str(uuid.uuid4())
    with game_db.engine().begin() as conn:
        conn.execute(insert(placement_results_t).values(
            id=result_id, speaker_id=speaker_id, taken_at=now, steps=json.dumps(results),
            passed_steps=passed, recommended_mode=mode, retake_after=retake,
        ))
    return {"id": result_id, "passed_steps": passed, "recommended_mode": mode,
            "retake_after": retake.isoformat()}


def latest_placement(speaker_id: str) -> dict | None:
    with game_db.engine().connect() as conn:
        row = conn.execute(
            select(placement_results_t).where(placement_results_t.c.speaker_id == speaker_id)
            .order_by(placement_results_t.c.taken_at.desc()).limit(1)
        ).mappings().first()
    if not row:
        return None
    retake = row["retake_after"]
    if retake.tzinfo is None:
        retake = retake.replace(tzinfo=timezone.utc)
    return {"recommended_mode": row["recommended_mode"], "passed_steps": row["passed_steps"],
            "steps": json.loads(row["steps"]), "can_retake": retake <= _now()}


def delete_player_placements(speaker_id: str) -> None:
    with game_db.engine().begin() as conn:
        conn.execute(placement_results_t.delete().where(placement_results_t.c.speaker_id == speaker_id))


# ----------------------------------------------------------- missions bonus ---

def refresh_bonus_missions(days: int = 7, points: int = 5) -> list[dict]:
    """Ouvre une mission bonus pour chaque domaine en retard (voir game_db.domain_report)."""
    now = _now()
    behind = [e["domain_id"] for e in game_db.domain_report() if e["behind"]]
    with game_db.engine().begin() as conn:
        conn.execute(update(bonus_missions_t).where(bonus_missions_t.c.ends_at < now).values(active=False))
        open_domains = {r[0] for r in conn.execute(
            select(bonus_missions_t.c.domain_id).where(bonus_missions_t.c.active.is_(True)))}
        for domain_id in behind:
            if domain_id not in open_domains:
                conn.execute(insert(bonus_missions_t).values(
                    id=str(uuid.uuid4()), domain_id=domain_id, bonus_points=points,
                    reason="domaine en retard", starts_at=now, ends_at=now + timedelta(days=days), active=True))
    return active_bonus_missions()


def active_bonus_missions() -> list[dict]:
    now = _now()
    with game_db.engine().connect() as conn:
        rows = conn.execute(
            select(bonus_missions_t).where(bonus_missions_t.c.active.is_(True))
        ).mappings().all()
    out = []
    for r in rows:
        ends = r["ends_at"] if r["ends_at"].tzinfo else r["ends_at"].replace(tzinfo=timezone.utc)
        if ends >= now:
            out.append({"domain_id": r["domain_id"], "bonus_points": r["bonus_points"],
                        "reason": r["reason"], "ends_at": ends.isoformat()})
    return out

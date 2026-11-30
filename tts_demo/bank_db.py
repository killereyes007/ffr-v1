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
import progression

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

nominations_t = Table(
    "nominations", metadata,
    Column("speaker_id", String(80), primary_key=True),
    Column("nominated_at", DateTime(timezone=True), nullable=False),
    Column("nominated_by", String(80)),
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
    seed_scene_images()


# Illustrations originales du projet (dessins vectoriels sans visage, dossier
# frontend/public/images/scenes). Une description française par image ; la
# description en fon est apportée par les joueurs.
SCENE_IMAGES = [
    ("sante", "scene-sante.svg", "Un centre de santé avec une croix verte, un banc et un arbre."),
    ("education", "scene-education.svg", "Une salle de classe avec un tableau noir, un cahier et des crayons."),
    ("religion_traditions", "scene-arbre.svg", "Un grand arbre à palabres avec des bancs en dessous, au coucher du soleil."),
    ("agriculture", "scene-champ.svg", "Un champ de maïs avec une houe et un panier de récolte."),
    ("commerce_marche", "scene-marche.svg", "Un étal de marché avec des mangues, des tomates et une balance."),
    ("administration", "scene-mairie.svg", "Une mairie avec un drapeau et un grand escalier."),
    ("metiers_travail", "scene-atelier.svg", "Un atelier avec un marteau, une enclume et des outils."),
    ("salutations", "scene-mains.svg", "Deux mains qui se serrent devant le soleil levant."),
    ("famille", "scene-maison.svg", "Une maison familiale avec une cour, un puits et un manguier."),
    ("nombres_argent", "scene-argent.svg", "Des pièces, des billets et une balance sur une table."),
    ("ceremonies_culture", "scene-tambours.svg", "Des tambours et un pagne coloré préparés pour une fête."),
    ("proverbes_contes", "scene-feu.svg", "Un feu de camp sous les étoiles, avec des nattes autour."),
    ("transport_ville", "scene-moto.svg", "Une moto-taxi sur une route de ville, avec un feu tricolore."),
]
SCENE_LICENSE = "CC0 — illustration originale du projet"
SCENE_AUTHOR = "Illustration du projet Xó Jeu"


def seed_scene_images() -> None:
    """Ajoute les illustrations du projet (sans doublon). Créées pour le projet : pas de tiers."""
    with game_db.engine().begin() as conn:
        known_domains = {r[0] for r in conn.execute(select(game_db.domains_t.c.id))}
        known = {r[0] for r in conn.execute(select(images_t.c.file_name))}
        for domain_id, file_name, alt in SCENE_IMAGES:
            if file_name in known:
                continue
            conn.execute(insert(images_t).values(
                id=str(uuid.uuid5(uuid.NAMESPACE_URL, "xo-scene/" + file_name)),
                domain_id=domain_id if domain_id in known_domains else None,
                file_name=file_name, alt_text=alt, author=SCENE_AUTHOR, license=SCENE_LICENSE,
                license_proof="Dessin vectoriel réalisé pour le projet, sans élément de tiers.",
                license_verified=True, recognizable_face=False, status="valide", created_at=_now(),
            ))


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


def is_playable_image(image_id: str) -> bool:
    with game_db.engine().connect() as conn:
        return conn.execute(select(images_t.c.id).where(
            images_t.c.id == image_id, images_t.c.status == "valide",
            images_t.c.license_verified.is_(True), images_t.c.recognizable_face.is_(False),
        )).first() is not None


IMAGE_URL_PREFIX = "/game-assets/images/scenes/"


def image_cards(domain_id: str | None, size: int, exclude: list[str]) -> list[dict]:
    """Cartes « Décris l'image » : seulement des images à licence vérifiée."""
    import random
    rows = playable_images(domain_id, limit=200)
    fresh = [r for r in rows if "img:" + r["id"] not in set(exclude)] or rows
    chosen = random.sample(fresh, min(max(1, size), len(fresh)))
    labels = {d["id"]: d["label"] for d in game_db.list_domains()}
    return [{
        "id": "img:" + r["id"], "domain_id": r["domain_id"] or "libre",
        "domain_label": labels.get(r["domain_id"], "Image"),
        "kind": "phrase", "difficulty": "moyen", "text": r["alt_text"],
        "image_id": r["id"], "image_url": IMAGE_URL_PREFIX + r["file_name"],
    } for r in chosen]


# ------------------------------------------------------------ progression ---

def player_progress(speaker_id: str) -> dict:
    ct = game_db.contributions_t
    with game_db.engine().connect() as conn:
        counts = dict(conn.execute(
            select(ct.c.review_status, func.count()).where(ct.c.speaker_id == speaker_id)
            .group_by(ct.c.review_status)).all())
        nominated = conn.execute(select(nominations_t.c.speaker_id).where(
            nominations_t.c.speaker_id == speaker_id)).first() is not None
    sent = sum(n for status, n in counts.items() if status != "retire")
    return progression.compute(sent, counts.get("valide", 0), counts.get("rejete_expert", 0), nominated)


def nominate(speaker_id: str, by: str | None = None) -> None:
    with game_db.engine().begin() as conn:
        if conn.execute(select(nominations_t.c.speaker_id).where(
                nominations_t.c.speaker_id == speaker_id)).first():
            return
        conn.execute(insert(nominations_t).values(
            speaker_id=speaker_id, nominated_at=_now(), nominated_by=by))


# --------------------------------------------------------------- placement ---

def add_prompt(step_id: str, french_text: str | None, expected_fon: str | None,
               audio_file: str | None = None) -> str:
    if step_id not in {s[0] for s in PLACEMENT_STEPS}:
        raise ValueError("Étape inconnue.")
    prompt_id = str(uuid.uuid4())
    with game_db.engine().begin() as conn:
        conn.execute(insert(placement_prompts_t).values(
            id=prompt_id, step_id=step_id, french_text=french_text, expected_fon=expected_fon,
            audio_file=audio_file, status="a_valider", active=False))
    return prompt_id


def review_prompt(prompt_id: str, approved: bool) -> None:
    """Seul un locuteur / un expert met une phrase du test en jeu."""
    with game_db.engine().begin() as conn:
        conn.execute(update(placement_prompts_t).where(placement_prompts_t.c.id == prompt_id).values(
            status="valide" if approved else "rejete", active=approved))


def active_prompts() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    with game_db.engine().connect() as conn:
        for r in conn.execute(select(placement_prompts_t).where(placement_prompts_t.c.active.is_(True))).mappings():
            out.setdefault(r["step_id"], []).append({
                "id": r["id"], "french_text": r["french_text"],
                "expected_fon": r["expected_fon"], "audio_file": r["audio_file"]})
    return out


# --------------------------------------------------------------- placement ---

def placement_steps() -> list[dict]:
    with game_db.engine().connect() as conn:
        steps = [dict(r) for r in conn.execute(
            select(placement_steps_t).order_by(placement_steps_t.c.position)).mappings()]
        counts = dict(conn.execute(
            select(placement_prompts_t.c.step_id, func.count())
            .where(placement_prompts_t.c.active.is_(True)).group_by(placement_prompts_t.c.step_id)
        ).all())
    prompts = active_prompts()
    for step in steps:
        step["prompts_ready"] = counts.get(step["id"], 0)
        step["prompts"] = prompts.get(step["id"], [])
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


# ------------------------------------------------ suggestions de mots (joueurs) ---

import re
import unicodedata

word_suggestions_t = Table(
    "word_suggestions", metadata,
    Column("id", String(36), primary_key=True),
    Column("speaker_id", String(80), nullable=False),
    Column("domain_id", String(40), ForeignKey("domains.id"), nullable=False),
    Column("kind", String(12), nullable=False),            # mot | phrase
    Column("french_text", Text, nullable=False),
    Column("status", String(12), nullable=False, default="a_valider"),  # a_valider | accepte | refuse
    Column("reason", Text),                                 # raison du refus
    Column("reviewed_by", String(80)),
    Column("item_id", String(36)),                          # élément créé quand accepté
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("reviewed_at", DateTime(timezone=True)),
    Index("ix_suggest_status", "status"),
    Index("ix_suggest_speaker", "speaker_id"),
)

SUGGESTION_DAILY_LIMIT = 20
SUGGESTION_MAX_CHARS = {"mot": 60, "phrase": 160}
SUGGESTION_MAX_WORDS = {"mot": 6, "phrase": 20}


class SuggestionError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def clean_suggestion(kind: str, value: str) -> str:
    """Texte français normalisé, ou SuggestionError (message pour le joueur)."""
    if kind not in SUGGESTION_MAX_CHARS:
        raise SuggestionError(400, "Choisis « mot » ou « phrase ».")
    text = re.sub(r"\s+", " ", unicodedata.normalize("NFC", value or "")).strip()
    if len(text) < 2:
        raise SuggestionError(400, "Écris au moins deux lettres.")
    if len(text) > SUGGESTION_MAX_CHARS[kind]:
        raise SuggestionError(400, f"C'est trop long (maximum {SUGGESTION_MAX_CHARS[kind]} caractères).")
    if len(text.split()) > SUGGESTION_MAX_WORDS[kind]:
        raise SuggestionError(400, "Propose un mot ou une expression courte ; pour une phrase, choisis « phrase ».")
    for ch in text:
        category = unicodedata.category(ch)
        ok = (
            ch in " '’-.,!?;:«»()"
            or category == "Nd"
            or (category.startswith("L") and "LATIN" in unicodedata.name(ch, ""))
            or category == "Mn"
        )
        if not ok:
            raise SuggestionError(400, f"Caractère non autorisé : {ch}. Écris en français, sans lien ni symbole.")
    if not any(unicodedata.category(ch).startswith("L") for ch in text):
        raise SuggestionError(400, "Le texte doit contenir des lettres.")
    return text


def add_suggestion(speaker_id: str, domain_id: str, kind: str, value: str) -> dict:
    text = clean_suggestion(kind, value)
    s = word_suggestions_t
    now = _now()
    since = now - timedelta(days=1)
    with game_db.engine().begin() as conn:
        if conn.execute(select(game_db.domains_t.c.id).where(game_db.domains_t.c.id == domain_id)).first() is None:
            raise SuggestionError(404, "Domaine inconnu.")
        recent = conn.execute(
            select(func.count()).select_from(s).where(s.c.speaker_id == speaker_id, s.c.created_at >= since)
        ).scalar_one()
        if recent >= SUGGESTION_DAILY_LIMIT:
            raise SuggestionError(429, "Tu as déjà proposé beaucoup de mots aujourd'hui. Reviens demain !")
        item_id = game_db.item_id_for(domain_id, text)
        if conn.execute(select(game_db.items_t.c.id).where(game_db.items_t.c.id == item_id)).first() is not None:
            raise SuggestionError(409, "Ce mot existe déjà dans ce domaine.")
        pending = conn.execute(
            select(s.c.id).where(
                s.c.domain_id == domain_id, s.c.status == "a_valider", func.lower(s.c.french_text) == text.lower())
        ).first()
        if pending is not None:
            raise SuggestionError(409, "Quelqu'un a déjà proposé ce mot, il attend la relecture.")
        suggestion_id = str(uuid.uuid4())
        conn.execute(insert(s).values(
            id=suggestion_id, speaker_id=speaker_id, domain_id=domain_id, kind=kind,
            french_text=text, status="a_valider", created_at=now))
    return {"id": suggestion_id, "french_text": text, "status": "a_valider"}


def my_suggestions(speaker_id: str, limit: int = 50) -> list[dict]:
    s = word_suggestions_t
    with game_db.engine().connect() as conn:
        rows = conn.execute(
            select(s).where(s.c.speaker_id == speaker_id).order_by(s.c.created_at.desc()).limit(limit)
        ).mappings().all()
    return [{"id": r["id"], "domain_id": r["domain_id"], "kind": r["kind"],
             "french_text": r["french_text"], "status": r["status"], "reason": r["reason"]} for r in rows]


def list_suggestions(status: str | None = "a_valider", limit: int = 500) -> list[dict]:
    s = word_suggestions_t
    q = select(s, game_db.domains_t.c.label.label("domain_label")).join(
        game_db.domains_t, game_db.domains_t.c.id == s.c.domain_id, isouter=True
    ).order_by(s.c.created_at.desc()).limit(limit)
    if status:
        q = q.where(s.c.status == status)
    with game_db.engine().connect() as conn:
        rows = conn.execute(q).mappings().all()
    return [{
        "id": r["id"], "domain_id": r["domain_id"], "domain_label": r["domain_label"], "kind": r["kind"],
        "french_text": r["french_text"], "status": r["status"], "reason": r["reason"],
        "reviewed_by": r["reviewed_by"], "speaker_id": r["speaker_id"],
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    } for r in rows]


def pending_suggestion_count() -> int:
    s = word_suggestions_t
    with game_db.engine().connect() as conn:
        return conn.execute(select(func.count()).select_from(s).where(s.c.status == "a_valider")).scalar_one()


def decide_suggestion(suggestion_id: str, expert: str, accept: bool, reason: str | None, edited_text: str | None) -> dict:
    """Accepter ajoute le mot au domaine (jouable tout de suite) ; refuser garde la raison."""
    s = word_suggestions_t
    now = _now()
    with game_db.engine().begin() as conn:
        row = conn.execute(select(s).where(s.c.id == suggestion_id)).mappings().first()
        if row is None:
            raise SuggestionError(404, "Suggestion introuvable.")
        if row["status"] != "a_valider":
            raise SuggestionError(409, "Cette suggestion a déjà été traitée.")
        if not accept:
            if not (reason or "").strip():
                raise SuggestionError(400, "Indique la raison du refus.")
            conn.execute(update(s).where(s.c.id == suggestion_id).values(
                status="refuse", reason=reason.strip()[:300], reviewed_by=expert, reviewed_at=now))
            return {"id": suggestion_id, "status": "refuse", "item_id": None}
        text = clean_suggestion(row["kind"], edited_text) if (edited_text or "").strip() else row["french_text"]
        item_id = game_db.item_id_for(row["domain_id"], text)
        if conn.execute(select(game_db.items_t.c.id).where(game_db.items_t.c.id == item_id)).first() is not None:
            raise SuggestionError(409, "Ce mot existe déjà dans ce domaine.")
        position = conn.execute(
            select(func.coalesce(func.max(game_db.items_t.c.position), 0))
            .where(game_db.items_t.c.domain_id == row["domain_id"], game_db.items_t.c.kind == row["kind"])
        ).scalar_one() + 1
        conn.execute(insert(game_db.items_t).values(
            id=item_id, domain_id=row["domain_id"], kind=row["kind"],
            difficulty=game_db.KIND_TO_LEVEL[row["kind"]], french_text=text, position=position,
            active=True, created_at=now))
        conn.execute(update(s).where(s.c.id == suggestion_id).values(
            status="accepte", french_text=text, reviewed_by=expert, reviewed_at=now, item_id=item_id))
    return {"id": suggestion_id, "status": "accepte", "item_id": item_id}


def delete_player_suggestions(speaker_id: str) -> None:
    with game_db.engine().begin() as conn:
        conn.execute(word_suggestions_t.delete().where(word_suggestions_t.c.speaker_id == speaker_id))

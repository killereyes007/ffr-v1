"""Base de données du jeu (PostgreSQL en production, SQLite en secours local).

Variable d'environnement :
  DATABASE_URL  ex. postgresql://user:motdepasse@localhost:5432/xo_game
                (mysql+pymysql://… fonctionne aussi). Absente : fichier SQLite
                local `xo_game.db` dans le dossier des données.

Le schéma est créé au démarrage et le contenu (game_content.py) est inséré de
façon idempotente : relancer ne duplique rien.
"""

from __future__ import annotations
import json
import logging
import os
import random
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import (
    Boolean,
    Column,
    Float,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    func,
    insert,
    select,
    text,
    update,
)

from game_content import CONTENT, DOMAINS, iter_items

logger = logging.getLogger("xo.db")

KIND_TO_LEVEL = {"mot": "facile", "phrase": "moyen", "paragraphe": "difficile"}

metadata = MetaData()

domains_t = Table(
    "domains", metadata,
    Column("id", String(40), primary_key=True),
    Column("label", String(120), nullable=False),
    Column("mode", String(12), nullable=False),  # histoire | phrases
    Column("position", Integer, nullable=False, default=0),
    Column("story_kicker", String(160)),
    Column("story_title", String(160)),
    Column("story_body", Text),
    Column("active", Boolean, nullable=False, default=True),
)

items_t = Table(
    "items", metadata,
    Column("id", String(36), primary_key=True),
    Column("domain_id", String(40), ForeignKey("domains.id"), nullable=False),
    Column("kind", String(12), nullable=False),  # mot | phrase | paragraphe
    Column("difficulty", String(12), nullable=False),  # facile | moyen | difficile
    Column("french_text", Text, nullable=False),
    Column("position", Integer, nullable=False, default=0),
    Column("active", Boolean, nullable=False, default=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Index("ix_items_domain_kind", "domain_id", "kind"),
)

contributions_t = Table(
    "contributions", metadata,
    Column("id", String(36), primary_key=True),  # = sample_id du dossier disque
    Column("item_id", String(36), ForeignKey("items.id")),
    Column("domain_id", String(40)),
    Column("speaker_id", String(80)),
    Column("speaker_label", String(120)),
    Column("french_text", Text),
    Column("fon_text", Text),
    Column("contribution_mode", String(20)),
    Column("review_status", String(20), nullable=False, default="unreviewed"),
    Column("has_human_audio", Boolean, nullable=False, default=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    # Trace de chaque donnée (rôle B) : ajoutées après coup, voir _ensure_columns
    Column("mission_id", String(80)),
    Column("difficulty", String(12)),
    Column("consent_version", String(40)),
    Column("written_status", String(20)),   # sans_texte | ecrit_auteur | ecrit_autre_joueur | valide_expert
    Column("written_by", String(80)),       # joueur qui a écrit (si autre que l'auteur)
    Column("audio_seconds", Float),
    Column("quality", Text),                # mesures du contrôle automatique (JSON)
    Column("image_id", String(36)),         # mission « Décris l'image » (table images)
    Index("ix_contrib_speaker", "speaker_id"),
    Index("ix_contrib_item", "item_id"),
)

_engine = None


def _database_url(default_dir: Path) -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        default_dir.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{(default_dir / 'xo_game.db').as_posix()}"
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def init_db(default_dir: Path) -> None:
    """Crée le schéma et insère le contenu manquant."""
    global _engine
    url = _database_url(default_dir)
    connect_args: dict = {}
    pool_recycle = -1
    if url.startswith("mysql"):
        # Hébergement mutualisé distant (ex. Hostinger) : une connexion qui
        # traîne peut rester bloquée bien au-delà du délai du proxy Render,
        # ce qui tronque la réponse HTTP côté client ("Unexpected end of
        # JSON input"). Un délai de connexion explicite, plus un recyclage
        # avant le wait_timeout habituel (souvent 300s) de ce type
        # d'hébergement, évite les connexions mortes ou qui pendent.
        connect_args = {"connect_timeout": 10}
        pool_recycle = 280
    _engine = create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=pool_recycle,
        connect_args=connect_args,
        future=True,
    )
    metadata.create_all(_engine)
    _ensure_columns()
    inserted = seed_content()
    logger.info("Base de données prête (%s), %s éléments ajoutés", _engine.dialect.name, inserted)


def _ensure_columns() -> None:
    """Ajoute les colonnes récentes à une base créée avant elles (sans migration lourde)."""
    from sqlalchemy import inspect

    inspector = inspect(_engine)
    existing = {c["name"] for c in inspector.get_columns("contributions")}
    with _engine.begin() as conn:
        for col in contributions_t.columns:
            if col.name in existing:
                continue
            ddl = col.type.compile(dialect=_engine.dialect)
            quoted = _engine.dialect.identifier_preparer.quote(col.name)
            conn.execute(text(f"ALTER TABLE contributions ADD COLUMN {quoted} {ddl}"))


def engine():
    if _engine is None:
        raise RuntimeError("Base de données non initialisée")
    return _engine


def item_id_for(domain_id: str, text_value: str) -> str:
    """Identifiant stable : le même texte reçoit toujours le même id."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"xo:{domain_id}:{text_value}"))


def seed_content() -> int:
    now = datetime.now(timezone.utc)
    added = 0
    with engine().begin() as conn:
        known_domains = {row[0] for row in conn.execute(select(domains_t.c.id))}
        for d in DOMAINS:
            if d["id"] in known_domains:
                continue
            conn.execute(insert(domains_t).values(
                id=d["id"], label=d["label"], mode=d["mode"], position=d["position"],
                story_kicker=d.get("story_kicker"), story_title=d.get("story_title"),
                story_body=d.get("story_body"), active=True,
            ))
        known_items = {row[0] for row in conn.execute(select(items_t.c.id))}
        batch = []
        for domain_id, kind, text_value, position in iter_items():
            iid = item_id_for(domain_id, text_value)
            if iid in known_items:
                continue
            known_items.add(iid)
            batch.append(dict(
                id=iid, domain_id=domain_id, kind=kind, difficulty=KIND_TO_LEVEL[kind],
                french_text=text_value, position=position, active=True, created_at=now,
            ))
        if batch:
            conn.execute(insert(items_t), batch)
            added = len(batch)
    return added


def list_domains() -> list[dict]:
    with engine().connect() as conn:
        counts = {}
        for domain_id, kind, n in conn.execute(
            select(items_t.c.domain_id, items_t.c.kind, func.count())
            .where(items_t.c.active.is_(True))
            .group_by(items_t.c.domain_id, items_t.c.kind)
        ):
            counts.setdefault(domain_id, {})[kind] = n
        rows = conn.execute(
            select(domains_t).where(domains_t.c.active.is_(True)).order_by(domains_t.c.position)
        ).mappings().all()
    return [
        {
            "id": r["id"], "label": r["label"], "mode": r["mode"],
            "story": (
                {"kicker": r["story_kicker"], "title": r["story_title"], "body": r["story_body"]}
                if r["story_body"] else None
            ),
            "counts": counts.get(r["id"], {}),
            "total": sum(counts.get(r["id"], {}).values()),
        }
        for r in rows
    ]


# Composition d'une manche selon le niveau du joueur (1 = découverte).
# (mot, phrase, paragraphe) pour 5 cartes ; le serveur complète si un type manque.
ROUND_RECIPES = {
    1: (5, 0, 0),
    2: (3, 2, 0),
    3: (2, 3, 0),
    4: (1, 3, 1),
    5: (0, 4, 1),
}


def draw_round(domain_id: str | None, level: int, size: int, exclude: list[str],
               focus: str | None = None) -> list[dict]:
    """Tire au hasard les cartes d'une manche, sans répéter celles déjà vues.

    domain_id None = mélange de tous les domaines.
    """
    level = max(1, min(5, level))
    size = max(1, min(10, size))
    base = ROUND_RECIPES[level]
    wanted = {"mot": 0, "phrase": 0, "paragraphe": 0}
    # adapte la recette à la taille demandée (5 par défaut)
    for kind, share in zip(("mot", "phrase", "paragraphe"), base):
        wanted[kind] = round(share * size / 5)
    if focus in wanted:  # difficulté choisie par le joueur : une seule sorte de cartes
        wanted = {kind: (size if kind == focus else 0) for kind in wanted}
    while sum(wanted.values()) < size:
        wanted["phrase" if level > 1 else "mot"] += 1
    while sum(wanted.values()) > size:
        biggest = max(wanted, key=wanted.get)
        wanted[biggest] -= 1

    excluded = set(exclude)
    picked: list[dict] = []
    with engine().connect() as conn:
        def pool(kind: str, skip_seen: bool = True):
            q = select(
                items_t.c.id, items_t.c.domain_id, items_t.c.kind,
                items_t.c.difficulty, items_t.c.french_text,
            ).where(items_t.c.active.is_(True), items_t.c.kind == kind)
            if domain_id:
                q = q.where(items_t.c.domain_id == domain_id)
            rows = [dict(r) for r in conn.execute(q).mappings()]
            if skip_seen:
                rows = [r for r in rows if r["id"] not in excluded]
            return rows

        taken: set[str] = set()
        for kind, n in wanted.items():
            if n <= 0:
                continue
            candidates = [r for r in pool(kind) if r["id"] not in taken]
            if len(candidates) < n:  # tout vu : on repioche dans l'ensemble
                candidates = [r for r in pool(kind, skip_seen=False) if r["id"] not in taken]
            chosen = random.sample(candidates, min(n, len(candidates)))
            taken.update(r["id"] for r in chosen)
            picked.extend(chosen)
        # complète si un type manquait
        if len(picked) < size:
            for kind in ("phrase", "mot", "paragraphe"):
                extra = [r for r in pool(kind, skip_seen=False) if r["id"] not in taken]
                random.shuffle(extra)
                for r in extra[: size - len(picked)]:
                    taken.add(r["id"])
                    picked.append(r)
                if len(picked) >= size:
                    break
        labels = {
            row[0]: row[1]
            for row in conn.execute(select(domains_t.c.id, domains_t.c.label))
        }
    random.shuffle(picked)
    # les paragraphes en dernier : montée en difficulté dans la manche
    picked.sort(key=lambda r: {"mot": 0, "phrase": 1, "paragraphe": 2}[r["kind"]])
    return [
        {
            "id": r["id"], "domain_id": r["domain_id"], "domain_label": labels.get(r["domain_id"], ""),
            "kind": r["kind"], "difficulty": r["difficulty"], "text": r["french_text"],
        }
        for r in picked
    ]


def record_contribution(
    sample_id: str,
    domain_id,
    french_text,
    fon_text,
    contribution_mode,
    speaker_id,
    speaker_label,
    review_status,
    has_human_audio,
    mission_id=None,
    difficulty=None,
    consent_version=None,
    written_status=None,
    audio_seconds=None,
    quality=None,
    image_id=None,
) -> None:
    """Copie des métadonnées dans la base ; ne doit jamais bloquer l'envoi."""
    try:
        item_id = None
        if domain_id and french_text:
            candidate = item_id_for(domain_id, french_text.strip())
            with engine().connect() as conn:
                found = conn.execute(select(items_t.c.id).where(items_t.c.id == candidate)).first()
            item_id = candidate if found else None
        with engine().begin() as conn:
            conn.execute(insert(contributions_t).values(
                id=sample_id, item_id=item_id, domain_id=domain_id, speaker_id=speaker_id,
                speaker_label=speaker_label, french_text=french_text, fon_text=fon_text or None,
                contribution_mode=contribution_mode, review_status=review_status,
                has_human_audio=bool(has_human_audio), created_at=datetime.now(timezone.utc),
                mission_id=mission_id, difficulty=difficulty, consent_version=consent_version,
                written_status=written_status, audio_seconds=audio_seconds,
                quality=json.dumps(quality) if quality else None,
                image_id=image_id,
            ))
    except Exception:  # noqa: BLE001 - la copie en base est secondaire
        logger.exception("Copie de la contribution en base impossible")


def stats() -> dict:
    with engine().connect() as conn:
        n_items = conn.execute(select(func.count()).select_from(items_t)).scalar_one()
        n_contrib = conn.execute(select(func.count()).select_from(contributions_t)).scalar_one()
        per_domain = {
            d: n for d, n in conn.execute(
                select(items_t.c.domain_id, func.count()).group_by(items_t.c.domain_id)
            )
        }
        conn.execute(text("SELECT 1"))
    return {"items": n_items, "contributions": n_contrib, "items_per_domain": per_domain}


# ------------------------------------------------- écrit facultatif (rôle B) ---

WRITTEN_NONE = "sans_texte"
WRITTEN_AUTHOR = "ecrit_auteur"
WRITTEN_OTHER = "ecrit_autre_joueur"
WRITTEN_EXPERT = "valide_expert"

# Statuts qui ne doivent jamais être proposés à la transcription
_NOT_TRANSCRIBABLE = ("retire", "rejete_auto", "rejete_expert")


def transcription_queue(speaker_id: str, limit: int = 1, exclude: list[str] | None = None) -> list[dict]:
    """Enregistrements « À transcrire » : audio sans texte, d'un autre joueur."""
    c = contributions_t
    q = (
        select(c.c.id, c.c.french_text, c.c.domain_id, c.c.audio_seconds)
        .where(
            c.c.written_status == WRITTEN_NONE,
            c.c.has_human_audio.is_(True),
            c.c.review_status.not_in(_NOT_TRANSCRIBABLE),
            (c.c.speaker_id != speaker_id) | c.c.speaker_id.is_(None),
        )
        .order_by(c.c.created_at)
        .limit(max(1, min(20, limit)))
    )
    if exclude:
        q = q.where(c.c.id.not_in(exclude))
    with engine().connect() as conn:
        return [dict(r) for r in conn.execute(q).mappings()]


def transcription_target(contribution_id: str, speaker_id: str) -> dict | None:
    c = contributions_t
    with engine().connect() as conn:
        row = conn.execute(
            select(c).where(
                c.c.id == contribution_id,
                c.c.written_status == WRITTEN_NONE,
                c.c.review_status.not_in(_NOT_TRANSCRIBABLE),
            )
        ).mappings().first()
    if row is None or row["speaker_id"] == speaker_id:
        return None
    return dict(row)


def record_transcription(contribution_id: str, fon_text: str, writer_id: str) -> bool:
    """Ajoute l'écrit d'un autre joueur. Il repart en relecture : un expert doit le valider."""
    c = contributions_t
    with engine().begin() as conn:
        result = conn.execute(
            update(c)
            .where(c.c.id == contribution_id, c.c.written_status == WRITTEN_NONE)
            .values(
                fon_text=fon_text, written_status=WRITTEN_OTHER, written_by=writer_id,
                review_status="a_valider",
            )
        )
    return result.rowcount == 1


def set_written_status(contribution_id: str, status: str) -> None:
    with engine().begin() as conn:
        conn.execute(
            update(contributions_t).where(contributions_t.c.id == contribution_id)
            .values(written_status=status)
        )


# --------------------------------------------- tableau admin et export (B) ---

def domain_report() -> list[dict]:
    """Heures d'audio et phrases par domaine, pour repérer les domaines en retard."""
    c = contributions_t
    with engine().connect() as conn:
        items = {
            d: n for d, n in conn.execute(
                select(items_t.c.domain_id, func.count()).where(items_t.c.active.is_(True))
                .group_by(items_t.c.domain_id)
            )
        }
        done = {}
        for domain_id, status, n, seconds in conn.execute(
            select(c.c.domain_id, c.c.review_status, func.count(), func.coalesce(func.sum(c.c.audio_seconds), 0.0))
            .where(c.c.review_status != "retire")
            .group_by(c.c.domain_id, c.c.review_status)
        ):
            entry = done.setdefault(domain_id, {"contributions": 0, "validated": 0, "seconds": 0.0, "validated_seconds": 0.0})
            entry["contributions"] += n
            entry["seconds"] += float(seconds or 0)
            if status == "valide":
                entry["validated"] += n
                entry["validated_seconds"] += float(seconds or 0)
        domains = conn.execute(select(domains_t.c.id, domains_t.c.label).order_by(domains_t.c.position)).all()
    report = []
    for domain_id, label in domains:
        d = done.get(domain_id, {"contributions": 0, "validated": 0, "seconds": 0.0, "validated_seconds": 0.0})
        report.append({
            "domain_id": domain_id, "label": label, "phrases_available": items.get(domain_id, 0),
            "contributions": d["contributions"], "validated": d["validated"],
            "audio_hours": round(d["seconds"] / 3600, 3),
            "validated_audio_hours": round(d["validated_seconds"] / 3600, 3),
        })
    if report:
        average = sum(r["contributions"] for r in report) / len(report)
        for r in report:
            r["behind"] = r["contributions"] < average * 0.5  # missions bonus à proposer
    return report


def validated_rows() -> list[dict]:
    """Seules contributions exportables : validées, jamais retirées."""
    c = contributions_t
    with engine().connect() as conn:
        rows = conn.execute(
            select(c).where(c.c.review_status == "valide", c.c.has_human_audio.is_(True))
            .order_by(c.c.created_at)
        ).mappings().all()
    return [dict(r) for r in rows]

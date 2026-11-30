"""Données du rôle A : joueurs, consentements versionnés, décisions des experts.

Ces tables vivent dans la même base que le contenu du jeu (game_db), mais sont
définies ici pour que chaque développeur garde ses fichiers.

Règles appliquées (cahier des charges, sections 03 et 06) :
- le consentement est donné une fois, avec la version du texte accepté ; si le
  texte change (CONSENT_VERSION), il est redemandé une seule fois ;
- chaque joueur reçoit une clé secrète au premier consentement ; seule cette clé
  permet de retirer son accord, d'effacer ses données ou de lire ses statuts ;
- le retrait de l'accord l'emporte : ses contributions passent au statut
  « retire » et sortent de la file des experts et des exports, même validées ;
- chaque décision d'expert est tracée (qui, quand, quoi, pourquoi) et une
  correction garde la version d'origine.
"""

import hashlib
import hmac
import logging
import secrets
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    delete,
    func,
    insert,
    select,
    update,
)

import bank_db  # noqa: F401 - déclare les tables avant create_all
import game_db

logger = logging.getLogger("xo.players")

# Version du texte de consentement affiché dans le jeu (App.vue, écran
# « identify »). À changer ici ET dans frontend/src/consent.ts dès que le texte
# change : chaque joueur devra alors redonner son accord une fois.
CONSENT_VERSION = "2026-11-29"

# Statuts d'une contribution (colonne contributions.review_status de game_db).
STATUS_RECEIVED = ("unreviewed", "self-reviewed")
STATUS_IN_REVIEW = "en_relecture"
STATUS_EXPERT = "a_valider"
STATUS_VALIDATED = "valide"
STATUS_REJECTED_EXPERT = "rejete_expert"
STATUS_REJECTED_AUTO = "rejete_auto"
STATUS_WITHDRAWN = "retire"
EXPERT_QUEUE_STATUSES = (*STATUS_RECEIVED, STATUS_IN_REVIEW, STATUS_EXPERT)

# Les mêmes que la liste de l'écran « profil » d'App.vue.
AGE_RANGES = ("18-24", "25-34", "35-49", "50+")

metadata = MetaData()

players_t = Table(
    "players", metadata,
    Column("speaker_id", String(80), primary_key=True),
    Column("key_hash", String(64), nullable=False),
    Column("speaker_label", String(120)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    # Profil facultatif, gardé seulement si le consentement « profil » est donné.
    Column("age_range", String(12)),
    Column("region", String(60)),
    Column("variant", String(60)),
    Column("profile_updated_at", DateTime(timezone=True)),
)

consents_t = Table(
    "consents", metadata,
    Column("id", String(36), primary_key=True),
    Column("speaker_id", String(80), nullable=False),
    Column("consent_version", String(20), nullable=False),
    Column("age_confirmed", Boolean, nullable=False),
    Column("voice_and_text", Boolean, nullable=False),
    Column("profile", Boolean, nullable=False),
    Column("publication", Boolean, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("withdrawn_at", DateTime(timezone=True)),
    Index("ix_consents_speaker", "speaker_id"),
)

review_decisions_t = Table(
    "review_decisions", metadata,
    Column("id", String(36), primary_key=True),
    Column("contribution_id", String(36), nullable=False),
    Column("expert_name", String(80), nullable=False),
    Column("decision", String(12), nullable=False),  # valider | corriger | rejeter
    Column("reason", Text),
    Column("fon_text_original", Text),
    Column("fon_text_corrected", Text),
    Column("previous_status", String(20)),
    Column("new_status", String(20), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Index("ix_decisions_contribution", "contribution_id"),
)

data_deletions_t = Table(
    "data_deletions", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("speaker_id", String(80), nullable=False),
    Column("contributions_deleted", Integer, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)


class PlayerError(Exception):
    """Erreur métier, avec un code HTTP et un message pour le joueur."""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def init_schema() -> None:
    metadata.create_all(game_db.engine())


# ---------------------------------------------------------------- joueurs ---

def _player(conn, speaker_id: str):
    return conn.execute(select(players_t).where(players_t.c.speaker_id == speaker_id)).mappings().first()


def check_key(speaker_id: str, key: str | None) -> None:
    """Vérifie la clé secrète du joueur, sinon lève PlayerError 403."""
    if not speaker_id or not key:
        raise PlayerError(403, "Accès refusé.")
    with game_db.engine().connect() as conn:
        player = _player(conn, speaker_id)
    if not player or not hmac.compare_digest(player["key_hash"], _hash_key(key)):
        raise PlayerError(403, "Accès refusé.")


# ----------------------------------------------------------- consentement ---

def record_consent(
    speaker_id: str,
    speaker_label: str | None,
    key: str | None,
    version: str,
    age_confirmed: bool,
    voice_and_text: bool,
    profile: bool,
    publication: bool,
) -> dict:
    """Enregistre un consentement. Renvoie la clé du joueur à sa création.

    Un joueur déjà connu doit présenter sa clé : on ne peut pas donner (ou
    modifier) un accord au nom d'un autre.
    """
    if version != CONSENT_VERSION:
        raise PlayerError(409, "Le texte de l'accord a changé : recharge la page pour lire la nouvelle version.")
    if not age_confirmed:
        raise PlayerError(400, "Le jeu est réservé aux personnes de 18 ans ou plus.")
    if not voice_and_text:
        raise PlayerError(400, "L'accord pour ta voix et tes textes est nécessaire pour jouer.")

    new_key = None
    now = _now()
    with game_db.engine().begin() as conn:
        player = _player(conn, speaker_id)
        if player is None:
            new_key = secrets.token_urlsafe(32)
            conn.execute(insert(players_t).values(
                speaker_id=speaker_id, key_hash=_hash_key(new_key),
                speaker_label=speaker_label, created_at=now,
            ))
        else:
            if not key or not hmac.compare_digest(player["key_hash"], _hash_key(key)):
                raise PlayerError(403, "Accès refusé.")
            values = {"speaker_label": speaker_label} if speaker_label else {}
            if not profile:
                # Sans accord « profil », on ne garde pas les informations de profil.
                values.update(age_range=None, region=None, variant=None, profile_updated_at=now)
            if values:
                conn.execute(update(players_t).where(players_t.c.speaker_id == speaker_id).values(**values))
        consent_id = str(uuid.uuid4())
        conn.execute(insert(consents_t).values(
            id=consent_id, speaker_id=speaker_id, consent_version=version,
            age_confirmed=True, voice_and_text=True, profile=bool(profile),
            publication=bool(publication), created_at=now,
        ))
    return {"consent_id": consent_id, "consent_version": version, "speaker_key": new_key}


def active_consent(speaker_id: str | None) -> dict | None:
    """Dernier consentement non retiré, à la version actuelle du texte."""
    if not speaker_id:
        return None
    with game_db.engine().connect() as conn:
        row = conn.execute(
            select(consents_t)
            .where(consents_t.c.speaker_id == speaker_id)
            .order_by(consents_t.c.created_at.desc())
            .limit(1)
        ).mappings().first()
    if not row or row["withdrawn_at"] is not None or row["consent_version"] != CONSENT_VERSION:
        return None
    return dict(row)


def save_profile(speaker_id: str, key: str | None, age_range: str, region: str, variant: str) -> None:
    check_key(speaker_id, key)
    consent = active_consent(speaker_id)
    if not consent or not consent["profile"]:
        raise PlayerError(400, "Tu n'as pas accepté de partager ton profil.")
    if age_range and age_range not in AGE_RANGES:
        raise PlayerError(400, "Tranche d'âge invalide.")
    with game_db.engine().begin() as conn:
        conn.execute(update(players_t).where(players_t.c.speaker_id == speaker_id).values(
            age_range=age_range or None,
            region=(region or "").strip()[:60] or None,
            variant=(variant or "").strip()[:60] or None,
            profile_updated_at=_now(),
        ))


def withdraw(speaker_id: str, key: str | None) -> int:
    """Retire l'accord : ses contributions sortent du corpus. Renvoie leur nombre."""
    check_key(speaker_id, key)
    now = _now()
    contributions = game_db.contributions_t
    with game_db.engine().begin() as conn:
        conn.execute(
            update(consents_t)
            .where(consents_t.c.speaker_id == speaker_id, consents_t.c.withdrawn_at.is_(None))
            .values(withdrawn_at=now)
        )
        conn.execute(update(players_t).where(players_t.c.speaker_id == speaker_id).values(
            age_range=None, region=None, variant=None, profile_updated_at=now,
        ))
        ids = [r[0] for r in conn.execute(
            select(contributions.c.id).where(contributions.c.speaker_id == speaker_id)
        )]
        if ids:
            conn.execute(
                update(contributions)
                .where(contributions.c.id.in_(ids))
                .values(review_status=STATUS_WITHDRAWN)
            )
    return len(ids)


def delete_player_rows(speaker_id: str, deleted_ids: list[str]) -> None:
    """Efface les lignes du joueur ; garde une trace minimale de l'effacement."""
    contributions = game_db.contributions_t
    with game_db.engine().begin() as conn:
        db_ids = [r[0] for r in conn.execute(
            select(contributions.c.id).where(contributions.c.speaker_id == speaker_id)
        )]
        all_ids = sorted(set(db_ids) | set(deleted_ids))
        if all_ids:
            conn.execute(delete(review_decisions_t).where(review_decisions_t.c.contribution_id.in_(all_ids)))
            conn.execute(delete(contributions).where(contributions.c.id.in_(all_ids)))
        # Le consentement n'a plus d'objet : on note son retrait, sans effacer la preuve qu'il a existé.
        conn.execute(
            update(consents_t)
            .where(consents_t.c.speaker_id == speaker_id, consents_t.c.withdrawn_at.is_(None))
            .values(withdrawn_at=_now())
        )
        conn.execute(delete(bank_db.word_suggestions_t).where(bank_db.word_suggestions_t.c.speaker_id == speaker_id))
        conn.execute(delete(bank_db.placement_results_t).where(bank_db.placement_results_t.c.speaker_id == speaker_id))
        conn.execute(delete(players_t).where(players_t.c.speaker_id == speaker_id))
        conn.execute(insert(data_deletions_t).values(
            speaker_id=speaker_id, contributions_deleted=len(all_ids), created_at=_now(),
        ))


def player_contributions(speaker_id: str, key: str | None) -> list[dict]:
    check_key(speaker_id, key)
    c = game_db.contributions_t
    with game_db.engine().connect() as conn:
        rows = conn.execute(
            select(c.c.id, c.c.french_text, c.c.domain_id, c.c.review_status, c.c.created_at)
            .where(c.c.speaker_id == speaker_id, c.c.review_status != STATUS_WITHDRAWN)
            .order_by(c.c.created_at.desc())
            .limit(200)
        ).mappings().all()
    return [
        {
            "id": r["id"], "text": r["french_text"], "domain_id": r["domain_id"],
            "status": public_status(r["review_status"]),
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        }
        for r in rows
    ]


def public_status(review_status: str | None) -> str:
    """Statut montré au joueur (légende de « Mes contributions »)."""
    if review_status == STATUS_IN_REVIEW:
        return "relecture"
    if review_status == STATUS_EXPERT:
        return "expert"
    if review_status == STATUS_VALIDATED:
        return "valide"
    if review_status in (STATUS_REJECTED_EXPERT, STATUS_REJECTED_AUTO):
        return "rejete"
    return "recu"


# ---------------------------------------------------------------- experts ---

def expert_queue(limit: int = 50) -> list[dict]:
    """Contributions à relire, des plus anciennes aux plus récentes."""
    c = game_db.contributions_t
    with game_db.engine().connect() as conn:
        rows = conn.execute(
            select(c)
            .where(c.c.review_status.in_(EXPERT_QUEUE_STATUSES))
            .order_by(c.c.created_at)
            .limit(max(1, min(200, limit)))
        ).mappings().all()
        labels = {r[0]: r[1] for r in conn.execute(select(game_db.domains_t.c.id, game_db.domains_t.c.label))}
    return [
        {
            "id": r["id"],
            "speaker_label": r["speaker_label"],
            "domain_id": r["domain_id"],
            "domain_label": labels.get(r["domain_id"] or "", "Phrase libre"),
            "french_text": r["french_text"],
            "fon_text": r["fon_text"],
            "contribution_mode": r["contribution_mode"],
            "review_status": r["review_status"],
            "has_human_audio": bool(r["has_human_audio"]),
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        }
        for r in rows
    ]


def queue_count() -> int:
    c = game_db.contributions_t
    with game_db.engine().connect() as conn:
        return conn.execute(
            select(func.count()).select_from(c).where(c.c.review_status.in_(EXPERT_QUEUE_STATUSES))
        ).scalar_one()


DECISION_TO_STATUS = {
    "valider": STATUS_VALIDATED,
    "corriger": STATUS_VALIDATED,
    "rejeter": STATUS_REJECTED_EXPERT,
}


def record_decision(
    contribution_id: str,
    expert_name: str,
    decision: str,
    reason: str | None,
    corrected_fon_text: str | None,
) -> dict:
    """Trace la décision d'un expert et met à jour le statut de la contribution."""
    if decision not in DECISION_TO_STATUS:
        raise PlayerError(400, "Décision invalide.")
    reason = (reason or "").strip() or None
    corrected = (corrected_fon_text or "").strip()
    if decision == "corriger" and not corrected:
        raise PlayerError(400, "Écris la version corrigée en fon.")
    if decision == "rejeter" and not reason:
        raise PlayerError(400, "Indique la raison du rejet.")
    if corrected and len(corrected) > 500:
        raise PlayerError(400, "La correction dépasse 500 caractères.")
    if reason and len(reason) > 500:
        raise PlayerError(400, "La raison dépasse 500 caractères.")

    c = game_db.contributions_t
    new_status = DECISION_TO_STATUS[decision]
    now = _now()
    with game_db.engine().begin() as conn:
        row = conn.execute(select(c).where(c.c.id == contribution_id)).mappings().first()
        if not row:
            raise PlayerError(404, "Contribution introuvable.")
        if row["review_status"] not in EXPERT_QUEUE_STATUSES:
            raise PlayerError(409, "Cette contribution a déjà été traitée ou retirée par son auteur.")
        decision_id = str(uuid.uuid4())
        conn.execute(insert(review_decisions_t).values(
            id=decision_id, contribution_id=contribution_id, expert_name=expert_name,
            decision=decision, reason=reason,
            fon_text_original=row["fon_text"],
            fon_text_corrected=corrected if decision == "corriger" else None,
            previous_status=row["review_status"], new_status=new_status, created_at=now,
        ))
        values = {"review_status": new_status}
        if new_status == STATUS_VALIDATED and (corrected or row["fon_text"]):
            values["written_status"] = game_db.WRITTEN_EXPERT
        if decision == "corriger":
            values["fon_text"] = corrected  # l'original reste dans review_decisions
        conn.execute(update(c).where(c.c.id == contribution_id).values(**values))
    return {
        "decision_id": decision_id,
        "contribution_id": contribution_id,
        "review_status": new_status,
        "fon_text_corrected": corrected if decision == "corriger" else None,
        "decided_at": now.isoformat(),
    }


def decision_history(contribution_id: str) -> list[dict]:
    with game_db.engine().connect() as conn:
        rows = conn.execute(
            select(review_decisions_t)
            .where(review_decisions_t.c.contribution_id == contribution_id)
            .order_by(review_decisions_t.c.created_at)
        ).mappings().all()
    return [{**dict(r), "created_at": r["created_at"].isoformat()} for r in rows]

"""Routes du rôle A : consentement, profil, retrait, effacement et espace experts.

Le joueur s'identifie par les en-têtes X-Speaker-Id et X-Speaker-Key (clé
secrète remise au premier consentement). Les experts s'identifient par
X-Expert-Token ; chaque jeton est rattaché à un nom, pour tracer les décisions.

Variables d'environnement :
  EXPERT_TOKENS          « Nom1:jeton1,Nom2:jeton2 » (un jeton par expert)
  ADMIN_DASHBOARD_TOKEN  accepté aussi, sous le nom « Admin »
"""

import hmac
import json
import logging
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

import player_db
from player_db import PlayerError

LOGGER = logging.getLogger("xo.player_api")
router = APIRouter()
_dataset_dir: Path | None = None


def configure(dataset_dir: Path) -> None:
    """À appeler au démarrage, après game_db.init_db()."""
    global _dataset_dir
    _dataset_dir = dataset_dir
    player_db.init_schema()


def _dir() -> Path:
    if _dataset_dir is None:
        raise HTTPException(status_code=503, detail="Serveur non configuré.")
    return _dataset_dir


async def _json(request: Request, max_bytes: int = 20_000) -> dict:
    body = await request.body()
    if len(body) > max_bytes:
        raise HTTPException(status_code=413, detail="Requête trop volumineuse.")
    try:
        payload = json.loads(body or b"{}")
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail="Requête invalide.") from error
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Requête invalide.")
    return payload


def _text(value, max_length: int) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value[:max_length] if value else None


def _speaker(request: Request) -> tuple[str, str | None]:
    speaker_id = _text(request.headers.get("X-Speaker-Id"), 80)
    if not speaker_id:
        raise HTTPException(status_code=400, detail="Identifiant de joueur manquant.")
    return speaker_id, request.headers.get("X-Speaker-Key")


async def _call(fn, *args):
    try:
        return await run_in_threadpool(fn, *args)
    except PlayerError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error


def _contribution_dir(contribution_id: str) -> Path | None:
    try:
        uuid.UUID(contribution_id)
    except ValueError:
        return None
    path = _dir() / "phrase-pairs" / contribution_id
    return path if path.is_dir() else None


def _update_metadata(sample_dir: Path, **fields) -> None:
    """Reporte un changement de statut dans le metadata.json du dossier."""
    meta_file = sample_dir / "metadata.json"
    try:
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        meta.update(fields)
        meta_file.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError):
        LOGGER.warning("Mise à jour impossible de %s", meta_file)


def _speaker_sample_dirs(speaker_id: str) -> list[Path]:
    """Dossiers d'enregistrements du joueur (jeu et assistant)."""
    found = []
    base = _dir()
    for parent in (base / "phrase-pairs", base):
        if not parent.is_dir():
            continue
        for sample_dir in parent.iterdir():
            meta_file = sample_dir / "metadata.json"
            if not sample_dir.is_dir() or not meta_file.is_file():
                continue
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if meta.get("speaker_id") == speaker_id:
                found.append(sample_dir)
    return found


# ---------------------------------------------------------------- joueurs ---

@router.post("/player/consent")
async def player_consent(request: Request):
    payload = await _json(request)
    speaker_id, key = _speaker(request)
    result = await _call(
        player_db.record_consent,
        speaker_id,
        _text(payload.get("speaker_label"), 120),
        key,
        str(payload.get("version") or ""),
        payload.get("age_confirmed") is True,
        payload.get("voice_and_text") is True,
        payload.get("profile") is True,
        payload.get("publication") is True,
    )
    return result


@router.post("/player/profile")
async def player_profile(request: Request):
    payload = await _json(request)
    speaker_id, key = _speaker(request)
    await _call(
        player_db.save_profile,
        speaker_id,
        key,
        _text(payload.get("age_range"), 12) or "",
        _text(payload.get("region"), 60) or "",
        _text(payload.get("variant"), 60) or "",
    )
    return {"ok": True}


@router.get("/player/contributions")
async def player_contributions(request: Request):
    speaker_id, key = _speaker(request)
    return {"contributions": await _call(player_db.player_contributions, speaker_id, key)}


def _withdraw_files(speaker_id: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    for sample_dir in _speaker_sample_dirs(speaker_id):
        _update_metadata(sample_dir, review_status=player_db.STATUS_WITHDRAWN, consent_withdrawn_at=now)


@router.post("/player/withdraw")
async def player_withdraw(request: Request):
    speaker_id, key = _speaker(request)
    count = await _call(player_db.withdraw, speaker_id, key)
    await run_in_threadpool(_withdraw_files, speaker_id)
    return {"ok": True, "contributions_withdrawn": count}


def _delete_everything(speaker_id: str) -> int:
    dirs = _speaker_sample_dirs(speaker_id)
    ids = [d.name for d in dirs]
    for sample_dir in dirs:
        shutil.rmtree(sample_dir, ignore_errors=True)
    player_db.delete_player_rows(speaker_id, ids)
    return len(ids)


@router.post("/player/delete")
async def player_delete(request: Request):
    speaker_id, key = _speaker(request)
    await _call(player_db.check_key, speaker_id, key)
    count = await _call(_delete_everything, speaker_id)
    LOGGER.info("Données d'un joueur effacées (%s enregistrements)", count)
    return {"ok": True, "contributions_deleted": count}


# ---------------------------------------------------------------- experts ---

def _expert_tokens() -> dict[str, str]:
    tokens: dict[str, str] = {}
    for entry in os.environ.get("EXPERT_TOKENS", "").split(","):
        name, sep, token = entry.strip().partition(":")
        if sep and name.strip() and len(token.strip()) >= 12:
            tokens[token.strip()] = name.strip()[:80]
    admin = os.environ.get("ADMIN_DASHBOARD_TOKEN", "")
    if admin:
        tokens.setdefault(admin, "Admin")
    return tokens


def _expert(request: Request) -> str:
    provided = request.headers.get("X-Expert-Token", "")
    if provided:
        for token, name in _expert_tokens().items():
            if hmac.compare_digest(provided, token):
                return name
    raise HTTPException(status_code=403, detail="Jeton d'expert invalide.")


@router.get("/experts/api/me")
async def expert_me(request: Request):
    return {"name": _expert(request), "pending": await _call(player_db.queue_count)}


@router.get("/experts/api/queue")
async def expert_queue(request: Request, limit: int = 50):
    _expert(request)
    return {"items": await _call(player_db.expert_queue, limit)}


@router.get("/experts/api/audio/{contribution_id}")
async def expert_audio(contribution_id: str, request: Request):
    _expert(request)
    sample_dir = _contribution_dir(contribution_id)
    audio = sample_dir / "fon_human_reading.wav" if sample_dir else None
    if not audio or not audio.is_file():
        raise HTTPException(status_code=404, detail="Audio introuvable.")
    return FileResponse(audio, media_type="audio/wav")


@router.get("/experts/api/history/{contribution_id}")
async def expert_history(contribution_id: str, request: Request):
    _expert(request)
    return {"decisions": await _call(player_db.decision_history, contribution_id)}


@router.post("/experts/api/decision")
async def expert_decision(request: Request):
    expert_name = _expert(request)
    payload = await _json(request)
    contribution_id = _text(payload.get("contribution_id"), 36) or ""
    result = await _call(
        player_db.record_decision,
        contribution_id,
        expert_name,
        str(payload.get("decision") or ""),
        payload.get("reason") if isinstance(payload.get("reason"), str) else None,
        payload.get("fon_text_corrected") if isinstance(payload.get("fon_text_corrected"), str) else None,
    )
    sample_dir = _contribution_dir(contribution_id)
    if sample_dir:
        fields = {
            "review_status": result["review_status"],
            "reviewed_at": result["decided_at"],
            "reviewed_by": expert_name,
        }
        if result["fon_text_corrected"]:
            fields["fon_text_corrected"] = result["fon_text_corrected"]
        await run_in_threadpool(lambda: _update_metadata(sample_dir, **fields))
    LOGGER.info("Décision %s sur %s par %s", payload.get("decision"), contribution_id, expert_name)
    return result

"""Routes du rôle B : écrit facultatif (file « À transcrire »), tableau admin, export.

Réutilise l'authentification de player_api (clé du joueur, jeton d'expert).
"""

import hmac
import json
import logging
import os

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool

import bank_db
import game_db
import player_api
import player_db
import quality_check

LOGGER = logging.getLogger("xo.corpus_api")
router = APIRouter()


def _is_admin(request: Request) -> bool:
    token = os.environ.get("ADMIN_DASHBOARD_TOKEN", "")
    provided = request.headers.get("X-Admin-Token") or request.query_params.get("token", "")
    return bool(token) and hmac.compare_digest(provided, token)


async def _consenting_player(request: Request) -> str:
    speaker_id, key = player_api._speaker(request)
    await player_api._call(player_db.check_key, speaker_id, key)
    if await run_in_threadpool(player_db.active_consent, speaker_id) is None:
        raise HTTPException(status_code=403, detail="Ton accord n'est pas enregistré ou doit être renouvelé.")
    return speaker_id


# ------------------------------------------------------------ À transcrire ---

@router.get("/game/transcribe/next")
async def transcribe_next(request: Request, exclude: str = ""):
    """Un enregistrement d'un autre joueur, sans texte, à écrire (mission « Écris ce que tu entends »)."""
    speaker_id = await _consenting_player(request)
    skip = [e for e in exclude.split(",") if e][:100]
    rows = await run_in_threadpool(game_db.transcription_queue, speaker_id, 1, skip)
    if not rows:
        return {"item": None}
    row = rows[0]
    return {"item": {
        "id": row["id"], "domain_id": row["domain_id"], "audio_seconds": row["audio_seconds"],
        "french_text": row["french_text"],
    }}


@router.get("/game/transcribe/audio/{contribution_id}")
async def transcribe_audio(contribution_id: str, request: Request):
    speaker_id = await _consenting_player(request)
    target = await run_in_threadpool(game_db.transcription_target, contribution_id, speaker_id)
    sample_dir = player_api._contribution_dir(contribution_id)
    audio = sample_dir / "fon_human_reading.wav" if sample_dir else None
    if target is None or audio is None or not audio.is_file():
        raise HTTPException(status_code=404, detail="Enregistrement introuvable.")
    return FileResponse(audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@router.post("/game/transcribe")
async def transcribe_submit(request: Request):
    speaker_id = await _consenting_player(request)
    payload = await player_api._json(request)
    contribution_id = player_api._text(payload.get("contribution_id"), 40)
    try:
        text = quality_check.check_text(payload.get("fon_text") or "", "texte en fon")
    except quality_check.QualityError as error:
        return JSONResponse(status_code=422, content={"detail": error.message, "quality_code": error.code})
    target = await run_in_threadpool(game_db.transcription_target, contribution_id or "", speaker_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Cet enregistrement n'est plus à transcrire.")
    ok = await run_in_threadpool(game_db.record_transcription, contribution_id, text, speaker_id)
    if not ok:
        raise HTTPException(status_code=409, detail="Quelqu'un vient de l'écrire.")
    sample_dir = player_api._contribution_dir(contribution_id)
    if sample_dir:
        player_api._update_metadata(
            sample_dir, fon_text=text, written_status=game_db.WRITTEN_OTHER, written_by=speaker_id,
            fon_text_source="text_by_other_player", review_status="a_valider",
        )
    return {"ok": True, "points": 5}


# ---------------------------------------------------------- admin et export ---

@router.get("/admin/api/domains")
async def admin_domains(request: Request):
    if not _is_admin(request):
        try:
            player_api._expert(request)
        except HTTPException:
            raise HTTPException(status_code=403, detail="Accès refusé.")
    return {"domains": await run_in_threadpool(game_db.domain_report)}


@router.get("/experts/api/export")
async def export_validated(request: Request):
    """Corpus validé seulement, texte corrigé par l'expert s'il existe. Jamais les contributions retirées."""
    player_api._expert(request)
    rows = await run_in_threadpool(game_db.validated_rows)
    return {"count": len(rows), "items": [export_record(r) for r in rows]}


def export_record(row: dict) -> dict:
    return {
        "id": row["id"], "french_text": row["french_text"], "fon_text": row["fon_text"],
        "domain_id": row["domain_id"], "mission_id": row["mission_id"], "difficulty": row["difficulty"],
        "written_status": row["written_status"], "consent_version": row["consent_version"],
        "audio_seconds": row["audio_seconds"], "audio_file": f"{row['id']}/fon_human_reading.wav",
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
    }


# ------------------------------- test de placement, images, missions bonus ---

@router.get("/game/placement/steps")
async def placement_steps():
    return {"steps": await run_in_threadpool(bank_db.placement_steps)}


@router.get("/game/placement/result")
async def placement_latest(request: Request):
    speaker_id = await _consenting_player(request)
    return {"result": await run_in_threadpool(bank_db.latest_placement, speaker_id)}


@router.post("/game/placement/result")
async def placement_submit(request: Request):
    """Enregistre le résultat du test ; refusé avant la date de reprise."""
    speaker_id = await _consenting_player(request)
    payload = await player_api._json(request)
    steps = payload.get("steps")
    if not isinstance(steps, dict) or not all(isinstance(v, bool) for v in steps.values()):
        raise HTTPException(status_code=400, detail="Résultat du test invalide.")
    previous = await run_in_threadpool(bank_db.latest_placement, speaker_id)
    if previous and not previous["can_retake"]:
        raise HTTPException(status_code=409, detail="Tu pourras refaire le test dans quelques jours.")
    try:
        return await run_in_threadpool(bank_db.record_placement, speaker_id, steps)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/game/images")
async def images_list(domain: str = ""):
    """Seulement les images à licence vérifiée et sans visage reconnaissable."""
    rows = await run_in_threadpool(bank_db.playable_images, domain.strip() or None)
    return {"images": [
        {"id": r["id"], "domain_id": r["domain_id"], "alt_text": r["alt_text"],
         "author": r["author"], "license": r["license"], "file_name": r["file_name"]}
        for r in rows
    ]}


@router.post("/admin/api/images")
async def images_add(request: Request):
    if not _is_admin(request):
        raise HTTPException(status_code=403, detail="Accès refusé.")
    payload = await player_api._json(request)
    file_name = player_api._text(payload.get("file_name"), 200)
    alt_text = player_api._text(payload.get("alt_text"), 300)
    license_name = player_api._text(payload.get("license"), 80)
    if not (file_name and alt_text and license_name):
        raise HTTPException(status_code=400, detail="Fichier, description et licence sont obligatoires.")
    image_id = await run_in_threadpool(
        bank_db.add_image, file_name, alt_text, license_name,
        player_api._text(payload.get("domain_id"), 40), player_api._text(payload.get("author"), 160),
        player_api._text(payload.get("license_proof"), 300), bool(payload.get("recognizable_face")),
    )
    return {"id": image_id, "status": "a_verifier"}


@router.post("/admin/api/images/{image_id}/review")
async def images_review(image_id: str, request: Request):
    if not _is_admin(request):
        raise HTTPException(status_code=403, detail="Accès refusé.")
    payload = await player_api._json(request)
    status = await run_in_threadpool(
        bank_db.review_image, image_id, payload.get("license_verified") is True,
        payload.get("recognizable_face") is not False,
    )
    return {"id": image_id, "status": status}


@router.get("/game/bonus-missions")
async def bonus_missions():
    return {"missions": await run_in_threadpool(bank_db.active_bonus_missions)}


@router.post("/admin/api/bonus-missions/refresh")
async def bonus_refresh(request: Request):
    if not _is_admin(request):
        raise HTTPException(status_code=403, detail="Accès refusé.")
    return {"missions": await run_in_threadpool(bank_db.refresh_bonus_missions)}

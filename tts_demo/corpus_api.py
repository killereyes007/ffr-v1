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


def speaker_ref(speaker_id: str) -> str:
    """Référence pseudonyme d'une voix : sert à séparer les voix à l'entraînement, sans exposer l'identifiant."""
    import hashlib

    return hashlib.sha256(("fon-corpus:" + str(speaker_id)).encode("utf-8")).hexdigest()[:16]


def export_record(row: dict) -> dict:
    return {
        "id": row["id"], "speaker_ref": speaker_ref(row["speaker_id"]), "french_text": row["french_text"], "fon_text": row["fon_text"],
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


@router.get("/player/progress")
async def player_progress(request: Request):
    """Niveau, points et progression du joueur, calculés d'après les validations des experts."""
    speaker_id, key = player_api._speaker(request)
    await player_api._call(player_db.check_key, speaker_id, key)
    return await run_in_threadpool(bank_db.player_progress, speaker_id)


@router.post("/admin/api/nominate")
async def nominate_player(request: Request):
    """Nomination d'un joueur au niveau « Gardien de la langue » (après sélection)."""
    if not _is_admin(request):
        raise HTTPException(status_code=403, detail="Accès refusé.")
    payload = await player_api._json(request)
    speaker_id = player_api._text(payload.get("speaker_id"), 80)
    if not speaker_id:
        raise HTTPException(status_code=400, detail="Identifiant du joueur obligatoire.")
    await run_in_threadpool(bank_db.nominate, speaker_id, "admin")
    return {"nominated": speaker_id}


@router.post("/admin/api/placement/prompts")
async def placement_prompt_add(request: Request):
    """Ajoute une phrase du test (fournie par un locuteur) ; elle reste hors jeu jusqu'à validation."""
    if not _is_admin(request):
        raise HTTPException(status_code=403, detail="Accès refusé.")
    payload = await player_api._json(request)
    try:
        prompt_id = await run_in_threadpool(
            bank_db.add_prompt, player_api._text(payload.get("step_id"), 20),
            player_api._text(payload.get("french_text"), 300),
            player_api._text(payload.get("expected_fon"), 300),
            player_api._text(payload.get("audio_file"), 200) or None,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {"id": prompt_id, "status": "a_valider"}


@router.post("/admin/api/placement/prompts/{prompt_id}/review")
async def placement_prompt_review(prompt_id: str, request: Request):
    if not _is_admin(request):
        raise HTTPException(status_code=403, detail="Accès refusé.")
    payload = await player_api._json(request)
    await run_in_threadpool(bank_db.review_prompt, prompt_id, payload.get("approved") is True)
    return {"id": prompt_id, "active": payload.get("approved") is True}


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


# ------------------------------------------------- statistiques du dashboard ---

def _bucket_days(rows, days: int) -> list[dict]:
    from collections import defaultdict
    from datetime import datetime, timedelta, timezone

    today = datetime.now(timezone.utc).date()
    series = {(today - timedelta(days=i)).isoformat(): defaultdict(int) for i in range(days - 1, -1, -1)}
    for created_at, label in rows:
        if created_at is None:
            continue
        key = created_at.date().isoformat()
        if key in series:
            series[key][label] += 1
    return [{"date": day, **dict(counts)} for day, counts in series.items()]


def compute_dashboard_stats(dataset_dir) -> dict:
    from collections import Counter
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import case, func, select

    c = game_db.contributions_t
    d = player_db.review_decisions_t
    since = datetime.now(timezone.utc) - timedelta(days=14)
    with game_db.engine().connect() as conn:
        by_status = dict(conn.execute(select(c.c.review_status, func.count()).group_by(c.c.review_status)).all())
        by_written = dict(conn.execute(
            select(c.c.written_status, func.count()).where(c.c.review_status != "retire")
            .group_by(c.c.written_status)).all())
        contributors = conn.execute(
            select(func.count(func.distinct(c.c.speaker_id))).where(c.c.review_status != "retire")).scalar_one()
        seconds, validated_seconds = conn.execute(
            select(
                func.coalesce(func.sum(c.c.audio_seconds), 0.0),
                func.coalesce(func.sum(case((c.c.review_status == "valide", c.c.audio_seconds), else_=0.0)), 0.0),
            ).where(c.c.review_status != "retire")).one()
        ok = (c.c.review_status == "valide") & c.c.has_human_audio.is_(True)
        has_text = func.length(func.trim(func.coalesce(c.c.fon_text, ""))) > 0
        asr_pairs, asr_seconds, asr_speakers = conn.execute(
            select(func.count(), func.coalesce(func.sum(c.c.audio_seconds), 0.0),
                   func.count(func.distinct(c.c.speaker_id))).where(ok, has_text)).one()
        asr_audio_only = conn.execute(select(func.count()).where(ok, ~has_text)).scalar_one()
        received = conn.execute(select(c.c.created_at).where(c.c.created_at >= since)).all()
        decisions = conn.execute(
            select(d.c.created_at, d.c.decision).where(d.c.created_at >= since)).all()
        per_expert = dict(conn.execute(select(d.c.expert_name, func.count()).group_by(d.c.expert_name)).all())
        recent = conn.execute(
            select(d.c.expert_name, d.c.decision, d.c.reason, d.c.created_at, c.c.domain_id, c.c.french_text)
            .join(c, c.c.id == d.c.contribution_id, isouter=True)
            .order_by(d.c.created_at.desc()).limit(100)).mappings().all()
    reasons: Counter = Counter()
    events_file = dataset_dir / "analytics-events.jsonl"
    if events_file.is_file():
        import json as _json
        try:
            for line in events_file.read_text(encoding="utf-8").splitlines():
                try:
                    event = _json.loads(line)
                except ValueError:
                    continue
                if event.get("event_type") == "auto_rejected":
                    reasons[(event.get("payload") or {}).get("reason") or "autre"] += 1
        except OSError:
            pass
    total_active = sum(n for status, n in by_status.items() if status != "retire")
    decided = by_status.get("valide", 0) + by_status.get("rejete_expert", 0)
    return {
        "totals": {
            "contributions": total_active,
            "to_review": sum(by_status.get(s, 0) for s in player_db.EXPERT_QUEUE_STATUSES),
            "validated": by_status.get("valide", 0),
            "rejected": by_status.get("rejete_expert", 0),
            "withdrawn": by_status.get("retire", 0),
            "contributors": contributors,
            "audio_hours": round(float(seconds) / 3600, 2),
            "validated_audio_hours": round(float(validated_seconds) / 3600, 2),
            "validation_rate": round(by_status.get("valide", 0) / decided * 100) if decided else None,
            "auto_rejected": sum(reasons.values()),
            "suggestions_pending": bank_db.pending_suggestion_count(),
        },
        "asr": {
            "pairs": asr_pairs,
            "hours": round(float(asr_seconds) / 3600, 3),
            "speakers": asr_speakers,
            "audio_only_validated": asr_audio_only,
            # Ordres de grandeur indicatifs (non mesurés sur ce projet) : à ajuster avec les linguistes.
            "target_small_vocab_hours": 30,
            "target_open_hours": 300,
            "target_speakers": 100,
        },
        "by_status": by_status,
        "by_written": {(k or "inconnu"): v for k, v in by_written.items()},
        "received_daily": _bucket_days([(r[0], "recues") for r in received], 14),
        "decisions_daily": _bucket_days(decisions, 14),
        "per_expert": [{"name": k, "decisions": v} for k, v in sorted(per_expert.items(), key=lambda kv: -kv[1])],
        "auto_reject_reasons": [{"reason": k, "count": v} for k, v in reasons.most_common()],
        "recent_decisions": [
            {"expert": r["expert_name"], "decision": r["decision"], "reason": r["reason"],
             "domain_id": r["domain_id"], "french_text": r["french_text"],
             "created_at": r["created_at"].isoformat() if r["created_at"] else None}
            for r in recent
        ],
    }


@router.get("/experts/api/stats")
async def expert_stats(request: Request):
    player_api._expert(request)
    return await run_in_threadpool(compute_dashboard_stats, player_api._dir())


# ------------------------------------------------ suggestions de mots (routes) ---

async def _suggestion_call(fn, *args):
    try:
        return await run_in_threadpool(fn, *args)
    except bank_db.SuggestionError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error


@router.post("/game/suggestions")
async def suggestion_add(request: Request):
    """Un joueur propose un mot ou une expression en français pour un domaine."""
    speaker_id = await _consenting_player(request)
    payload = await player_api._json(request)
    return await _suggestion_call(
        bank_db.add_suggestion, speaker_id,
        str(payload.get("domain_id") or ""), str(payload.get("kind") or "mot"), str(payload.get("french_text") or ""),
    )


@router.get("/game/suggestions/mine")
async def suggestion_mine(request: Request):
    speaker_id = await _consenting_player(request)
    return {"suggestions": await run_in_threadpool(bank_db.my_suggestions, speaker_id)}


@router.get("/experts/api/suggestions")
async def suggestion_list(request: Request, status: str = "a_valider"):
    player_api._expert(request)
    wanted = None if status == "all" else status
    return {"suggestions": await run_in_threadpool(bank_db.list_suggestions, wanted)}


@router.post("/experts/api/suggestions/{suggestion_id}/decision")
async def suggestion_decision(suggestion_id: str, request: Request):
    expert = player_api._expert(request)
    payload = await player_api._json(request)
    decision = payload.get("decision")
    if decision not in ("accepter", "refuser"):
        raise HTTPException(status_code=400, detail="Décision invalide.")
    return await _suggestion_call(
        bank_db.decide_suggestion, suggestion_id, expert, decision == "accepter",
        payload.get("reason") if isinstance(payload.get("reason"), str) else None,
        payload.get("french_text") if isinstance(payload.get("french_text"), str) else None,
    )

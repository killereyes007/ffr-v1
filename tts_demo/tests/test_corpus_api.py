import json
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, text

import bank_db
import corpus_api
import game_db
import player_api
import player_db

EXPERT = {"X-Expert-Token": "jeton-expert-123456"}
ADMIN = {"X-Admin-Token": "admin-token-123456"}


class CorpusApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name)
        env = patch.dict(os.environ, {
            "EXPERT_TOKENS": "Akpovi:jeton-expert-123456",
            "ADMIN_DASHBOARD_TOKEN": "admin-token-123456",
        })
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("DATABASE_URL", None)
        game_db.init_db(self.data_dir)
        player_api.configure(self.data_dir)
        bank_db.init_schema()
        app = FastAPI()
        app.include_router(player_api.router)
        app.include_router(corpus_api.router)
        self.client = TestClient(app)
        self.keys = {}

    def tearDown(self):
        game_db.engine().dispose()
        self.tmp.cleanup()

    def player(self, speaker_id):
        response = self.client.post("/player/consent", headers={"X-Speaker-Id": speaker_id}, json={
            "version": player_db.CONSENT_VERSION, "age_confirmed": True, "voice_and_text": True,
            "profile": False, "publication": False,
        })
        self.keys[speaker_id] = response.json()["speaker_key"]
        return {"X-Speaker-Id": speaker_id, "X-Speaker-Key": self.keys[speaker_id]}

    def add(self, speaker_id, fon_text="", status="unreviewed", seconds=3.0, domain="sante"):
        sample_id = str(uuid.uuid4())
        d = self.data_dir / "phrase-pairs" / sample_id
        d.mkdir(parents=True)
        (d / "fon_human_reading.wav").write_bytes(b"RIFFxxxxWAVE")
        (d / "metadata.json").write_text(
            json.dumps({"sample_id": sample_id, "speaker_id": speaker_id}), encoding="utf-8")
        game_db.record_contribution(
            sample_id, domain, "le dos", fon_text, "audio_text" if fon_text else "audio_only",
            speaker_id, "V", status, True,
            written_status=game_db.WRITTEN_AUTHOR if fon_text else game_db.WRITTEN_NONE,
            audio_seconds=seconds,
        )
        return sample_id

    def row(self, sample_id):
        c = game_db.contributions_t
        with game_db.engine().connect() as conn:
            return dict(conn.execute(select(c).where(c.c.id == sample_id)).mappings().first())

    # ---------------------------------------------------- À transcrire ---

    def test_queue_offers_only_other_players_audio_without_text(self):
        me = self.player("moi")
        self.player("autre")
        mine = self.add("moi")
        theirs = self.add("autre")
        self.add("autre", fon_text="déjà écrit")
        item = self.client.get("/game/transcribe/next", headers=me).json()["item"]
        self.assertEqual(item["id"], theirs)
        self.assertNotEqual(item["id"], mine)

    def test_queue_requires_key_and_consent(self):
        response = self.client.get("/game/transcribe/next", headers={"X-Speaker-Id": "x"})
        self.assertEqual(response.status_code, 403)

    def test_transcription_sets_status_and_sends_to_expert(self):
        me = self.player("moi")
        self.player("autre")
        target = self.add("autre")
        ok = self.client.post("/game/transcribe", headers=me,
                              json={"contribution_id": target, "fon_text": "ɖè nǔ"})
        self.assertEqual(ok.status_code, 200, ok.text)
        row = self.row(target)
        self.assertEqual(row["written_status"], game_db.WRITTEN_OTHER)
        self.assertEqual(row["written_by"], "moi")
        self.assertEqual(row["review_status"], "a_valider")
        self.assertEqual(row["fon_text"], "ɖè nǔ")
        again = self.client.post("/game/transcribe", headers=me,
                                 json={"contribution_id": target, "fon_text": "autre"})
        self.assertEqual(again.status_code, 404)

    def test_cannot_transcribe_own_recording_or_bad_text(self):
        me = self.player("moi")
        mine = self.add("moi")
        own = self.client.post("/game/transcribe", headers=me,
                               json={"contribution_id": mine, "fon_text": "ok"})
        self.assertEqual(own.status_code, 404)
        self.player("autre")
        other = self.add("autre")
        bad = self.client.post("/game/transcribe", headers=me,
                               json={"contribution_id": other, "fon_text": "<script>"})
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(bad.json()["quality_code"], "caracteres")

    def test_withdrawn_recording_is_not_offered(self):
        me = self.player("moi")
        self.player("autre")
        self.add("autre", status="retire")
        self.assertIsNone(self.client.get("/game/transcribe/next", headers=me).json()["item"])

    def test_audio_is_served_only_for_transcribable(self):
        me = self.player("moi")
        self.player("autre")
        target = self.add("autre")
        self.assertEqual(self.client.get(f"/game/transcribe/audio/{target}", headers=me).status_code, 200)
        self.assertEqual(
            self.client.get(f"/game/transcribe/audio/{uuid.uuid4()}", headers=me).status_code, 404)

    # ----------------------------------------------------- export, admin ---

    def test_export_returns_corrected_text_and_excludes_unvalidated(self):
        self.player("a")
        ok = self.add("a", fon_text="vieux", status="self-reviewed")
        self.add("a", fon_text="attente", status="self-reviewed")
        self.client.post("/experts/api/decision", headers=EXPERT, json={
            "contribution_id": ok, "decision": "corriger", "fon_text_corrected": "nouveau"})
        data = self.client.get("/experts/api/export", headers=EXPERT).json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["items"][0]["fon_text"], "nouveau")
        self.assertEqual(data["items"][0]["written_status"], game_db.WRITTEN_EXPERT)
        self.assertEqual(self.client.get("/experts/api/export").status_code, 403)

    def test_withdrawal_removes_validated_contribution_from_export(self):
        a = self.player("a")
        sid = self.add("a", fon_text="x", status="self-reviewed")
        self.client.post("/experts/api/decision", headers=EXPERT,
                         json={"contribution_id": sid, "decision": "valider"})
        self.assertEqual(self.client.get("/experts/api/export", headers=EXPERT).json()["count"], 1)
        self.client.post("/player/withdraw", headers=a)
        self.assertEqual(self.client.get("/experts/api/export", headers=EXPERT).json()["count"], 0)

    def test_domain_report_counts_hours_and_flags_laggards(self):
        self.player("a")
        for _ in range(4):
            self.add("a", fon_text="x", seconds=900.0, domain="sante")
        domains = self.client.get("/admin/api/domains", headers=ADMIN).json()["domains"]
        report = {r["domain_id"]: r for r in domains}
        self.assertEqual(report["sante"]["contributions"], 4)
        self.assertAlmostEqual(report["sante"]["audio_hours"], 1.0)
        self.assertFalse(report["sante"]["behind"])
        self.assertTrue(any(r["behind"] for r in report.values()))
        self.assertEqual(self.client.get("/admin/api/domains").status_code, 403)

    def test_old_database_gets_new_columns(self):
        with game_db.engine().begin() as conn:
            conn.execute(text("ALTER TABLE contributions DROP COLUMN quality"))
        game_db._ensure_columns()
        sid = self.add("a", fon_text="x")
        self.assertIsNone(self.row(sid)["quality"])

    # ------------------------------------------- structure étendue (B) ---

    def test_progress_follows_expert_validation(self):
        me = self.player("niveau-1")
        self.assertEqual(self.client.get("/player/progress", headers=me).json()["level"]["n"], 1)
        ids = [self.add("niveau-1") for _ in range(50)]
        got = self.client.get("/player/progress", headers=me).json()
        self.assertEqual((got["sent"], got["level"]["n"], got["points"]), (50, 2, 250))
        c = game_db.contributions_t
        with game_db.engine().begin() as conn:
            conn.execute(c.update().where(c.c.id.in_(ids[:10])).values(review_status="valide"))
            conn.execute(c.update().where(c.c.id == ids[10]).values(review_status="retire"))
        got = self.client.get("/player/progress", headers=me).json()
        self.assertEqual((got["sent"], got["validated"], got["points"]), (49, 10, 345))
        self.assertEqual(self.client.get("/player/progress").status_code in (400, 403), True)

    def test_nomination_needs_admin(self):
        self.assertEqual(self.client.post("/admin/api/nominate", json={"speaker_id": "x"}).status_code, 403)
        ok = self.client.post("/admin/api/nominate", headers=ADMIN, json={"speaker_id": "x"})
        self.assertEqual(ok.status_code, 200, ok.text)

    def test_difficulty_choice_gives_only_that_kind(self):
        for kind in ("mot", "phrase"):
            cards = game_db.draw_round("sante", 1, 5, [], focus=kind)
            self.assertEqual({c["kind"] for c in cards}, {kind}, kind)
        cards = game_db.draw_round("sante", 1, 5, [], focus="paragraphe")
        self.assertEqual({c["kind"] for c in cards}, {"paragraphe"})
        self.assertEqual(len(cards), 5)

    def test_every_domain_has_at_least_30_distinct_paragraphs(self):
        from game_content import CONTENT
        for domain_id, kinds in CONTENT.items():
            lines = [x.strip() for x in kinds["paragraphe"].splitlines() if x.strip()]
            self.assertGreaterEqual(len(set(lines)), 30, domain_id)

    def test_scene_images_are_playable_and_become_image_cards(self):
        images = self.client.get("/game/images").json()["images"]
        self.assertGreaterEqual(len(images), 13)
        cards = bank_db.image_cards("sante", 5, [])
        self.assertTrue(cards and all(c["image_id"] and c["image_url"].endswith(".svg") for c in cards))
        self.assertTrue(bank_db.is_playable_image(cards[0]["image_id"]))
        self.assertFalse(bank_db.is_playable_image("inconnue"))

    def test_placement_prompts_stay_out_until_approved(self):
        added = self.client.post("/admin/api/placement/prompts", headers=ADMIN,
                                 json={"step_id": "ecrit", "french_text": "le dos", "expected_fon": "xxx"})
        self.assertEqual(added.status_code, 200, added.text)
        step = lambda: next(s for s in self.client.get("/game/placement/steps").json()["steps"] if s["id"] == "ecrit")
        self.assertEqual(step()["prompts"], [])
        self.client.post(f"/admin/api/placement/prompts/{added.json()['id']}/review", headers=ADMIN, json={"approved": True})
        self.assertEqual(len(step()["prompts"]), 1)
        bad = self.client.post("/admin/api/placement/prompts", headers=ADMIN, json={"step_id": "magie"})
        self.assertEqual(bad.status_code, 400)

    def test_placement_rule_and_retake_delay(self):
        me = self.player("moi")
        steps = self.client.get("/game/placement/steps").json()["steps"]
        self.assertEqual([x["id"] for x in steps], ["ecoute", "voix", "lecture", "ecrit", "tons"])
        good = {"ecoute": True, "voix": False, "lecture": True, "ecrit": True, "tons": True}
        ok = self.client.post("/game/placement/result", headers=me, json={"steps": good})
        self.assertEqual(ok.json()["recommended_mode"], "voix_ecrit")
        self.assertEqual(ok.json()["passed_steps"], 4)
        self.assertEqual(self.client.post("/game/placement/result", headers=me, json={"steps": good}).status_code, 409)
        self.assertFalse(self.client.get("/game/placement/result", headers=me).json()["result"]["can_retake"])

    def test_placement_voice_only_when_a_writing_step_fails(self):
        self.assertEqual(
            bank_db.recommend_mode({"ecoute": True, "voix": True, "lecture": True, "ecrit": True, "tons": False}),
            (4, "voix_seule"))

    def test_placement_rejects_unknown_steps(self):
        me = self.player("moi")
        bad = self.client.post("/game/placement/result", headers=me, json={"steps": {"magie": True}})
        self.assertEqual(bad.status_code, 400)

    def test_image_is_playable_only_with_verified_licence_and_no_face(self):
        listed = lambda: {i["file_name"] for i in self.client.get("/game/images").json()["images"]}
        base = len(listed())  # les illustrations du projet sont déjà là
        created = self.client.post("/admin/api/images", headers=ADMIN, json={
            "file_name": "marche.jpg", "alt_text": "Un étal de légumes", "license": "CC BY 4.0",
            "domain_id": "commerce_marche"}).json()
        self.assertNotIn("marche.jpg", listed())
        url = f"/admin/api/images/{created['id']}/review"
        self.client.post(url, headers=ADMIN, json={"license_verified": True, "recognizable_face": True})
        self.assertNotIn("marche.jpg", listed())
        self.client.post(url, headers=ADMIN, json={"license_verified": True, "recognizable_face": False})
        self.assertIn("marche.jpg", listed())
        self.assertEqual(len(listed()), base + 1)
        self.assertEqual(self.client.post("/admin/api/images", json={}).status_code, 403)

    def test_bonus_missions_open_for_lagging_domains_once(self):
        self.player("a")
        for _ in range(3):
            self.add("a", fon_text="x", domain="sante")
        first = self.client.post("/admin/api/bonus-missions/refresh", headers=ADMIN).json()["missions"]
        again = self.client.post("/admin/api/bonus-missions/refresh", headers=ADMIN).json()["missions"]
        self.assertTrue(first)
        self.assertNotIn("sante", [m["domain_id"] for m in first])
        self.assertEqual(len(first), len(again))
        self.assertEqual(len(self.client.get("/game/bonus-missions").json()["missions"]), len(first))

    def test_erasing_a_player_removes_their_placement(self):
        me = self.player("moi")
        self.client.post("/game/placement/result", headers=me, json={"steps": {"ecoute": True}})
        self.client.post("/player/delete", headers=me)
        self.assertIsNone(bank_db.latest_placement("moi"))

    def test_dashboard_stats_aggregate_status_decisions_and_hours(self):
        self.player("a")
        ok = self.add("a", fon_text="x", status="self-reviewed", seconds=1800.0)
        self.add("a", fon_text="y", status="self-reviewed", seconds=1800.0)
        bad = self.add("a", fon_text="z", status="self-reviewed", seconds=0.0)
        self.client.post("/experts/api/decision", headers=EXPERT, json={"contribution_id": ok, "decision": "valider"})
        self.client.post("/experts/api/decision", headers=EXPERT,
                         json={"contribution_id": bad, "decision": "rejeter", "reason": "bruit"})
        data = self.client.get("/experts/api/stats", headers=EXPERT).json()
        t = data["totals"]
        self.assertEqual((t["contributions"], t["to_review"], t["validated"], t["rejected"]), (3, 1, 1, 1))
        self.assertEqual(t["validation_rate"], 50)
        self.assertAlmostEqual(t["audio_hours"], 1.0)
        self.assertAlmostEqual(t["validated_audio_hours"], 0.5)
        self.assertEqual(data["asr"]["pairs"], 1)
        self.assertAlmostEqual(data["asr"]["hours"], 0.5)
        self.assertEqual(data["asr"]["speakers"], 1)
        self.assertEqual(len(data["decisions_daily"]), 14)
        self.assertEqual(sum(d.get("valider", 0) + d.get("rejeter", 0) for d in data["decisions_daily"]), 2)
        self.assertEqual(data["per_expert"][0], {"name": "Akpovi", "decisions": 2})
        self.assertEqual(len(data["recent_decisions"]), 2)
        self.assertEqual(self.client.get("/experts/api/stats").status_code, 403)

    # ------------------------------------------------- suggestions de mots ---

    def suggest(self, headers, text="le tam-tam", domain="famille", kind="mot"):
        return self.client.post("/game/suggestions", headers=headers,
                                json={"domain_id": domain, "kind": kind, "french_text": text})

    def test_every_domain_starts_with_at_least_200_words(self):
        for domain in game_db.list_domains():
            self.assertGreaterEqual(domain["counts"].get("mot", 0), 200, domain["id"])

    def test_every_domain_starts_with_at_least_200_phrases(self):
        for domain in game_db.list_domains():
            self.assertGreaterEqual(domain["counts"].get("phrase", 0), 200, domain["id"])

    def test_player_suggestion_is_pending_then_accepted_into_the_domain(self):
        me = self.player("moi")
        created = self.suggest(me, "la calebasse neuve", "famille")
        self.assertEqual(created.status_code, 200, created.text)
        listed = self.client.get("/experts/api/suggestions", headers=EXPERT).json()["suggestions"]
        self.assertEqual(listed[0]["french_text"], "la calebasse neuve")
        before = next(d for d in game_db.list_domains() if d["id"] == "famille")["counts"]["mot"]
        url = f"/experts/api/suggestions/{created.json()['id']}/decision"
        accepted = self.client.post(url, headers=EXPERT, json={"decision": "accepter"})
        self.assertEqual(accepted.json()["status"], "accepte")
        after = next(d for d in game_db.list_domains() if d["id"] == "famille")["counts"]["mot"]
        self.assertEqual(after, before + 1)
        mine = self.client.get("/game/suggestions/mine", headers=me).json()["suggestions"]
        self.assertEqual(mine[0]["status"], "accepte")
        self.assertEqual(self.client.post(url, headers=EXPERT, json={"decision": "accepter"}).status_code, 409)

    def test_refusal_needs_a_reason(self):
        me = self.player("moi")
        sid = self.suggest(me, "le truc").json()["id"]
        url = f"/experts/api/suggestions/{sid}/decision"
        self.assertEqual(self.client.post(url, headers=EXPERT, json={"decision": "refuser"}).status_code, 400)
        done = self.client.post(url, headers=EXPERT, json={"decision": "refuser", "reason": "trop vague"})
        self.assertEqual(done.json()["status"], "refuse")
        mine = self.client.get("/game/suggestions/mine", headers=me).json()["suggestions"]
        self.assertEqual(mine[0]["reason"], "trop vague")

    def test_suggestion_rules(self):
        me = self.player("moi")
        self.assertEqual(self.suggest(me, "la famille", "famille").status_code, 409)
        self.assertEqual(self.suggest(me, "http://x.com/a", "famille").status_code, 400)
        self.assertEqual(self.suggest(me, "你好", "famille").status_code, 400)
        self.assertEqual(self.suggest(me, "a", "famille").status_code, 400)
        self.assertEqual(self.suggest(me, "un deux trois quatre cinq six sept", "famille").status_code, 400)
        self.assertEqual(self.suggest(me, "le tam-tam", "inconnu").status_code, 404)
        self.assertEqual(self.suggest(me, "le grand tam-tam", "famille").status_code, 200)
        self.assertEqual(self.suggest(me, "Le grand tam-tam", "famille").status_code, 409)
        self.assertIn(self.client.post("/game/suggestions", json={}).status_code, (400, 403))

    def test_suggestion_daily_limit(self):
        me = self.player("moi")
        for i in range(bank_db.SUGGESTION_DAILY_LIMIT):
            self.assertEqual(self.suggest(me, f"mot nouveau {chr(97 + i)}", "famille").status_code, 200)
        self.assertEqual(self.suggest(me, "encore un mot", "famille").status_code, 429)

    def test_experts_only_and_player_erasure(self):
        me = self.player("moi")
        self.suggest(me, "le grand fromage", "famille")
        self.assertEqual(self.client.get("/experts/api/suggestions").status_code, 403)
        self.client.post("/player/delete", headers=me)
        self.assertEqual(self.client.get("/experts/api/suggestions", headers=EXPERT).json()["suggestions"], [])


if __name__ == "__main__":
    unittest.main()

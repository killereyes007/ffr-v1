import json
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

import game_db
import player_api
import player_db


class PlayerApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name)
        env = patch.dict(os.environ, {"EXPERT_TOKENS": "Akpovi:jeton-expert-123456", "ADMIN_DASHBOARD_TOKEN": ""})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("DATABASE_URL", None)
        game_db.init_db(self.data_dir)
        player_api.configure(self.data_dir)
        app = FastAPI()
        app.include_router(player_api.router)
        self.client = TestClient(app)

    def tearDown(self):
        game_db.engine().dispose()
        self.tmp.cleanup()

    # -------------------------------------------------------------- aides ---

    def consent(self, speaker_id, key=None, **overrides):
        body = {
            "version": player_db.CONSENT_VERSION,
            "speaker_label": "Voix-1234",
            "age_confirmed": True,
            "voice_and_text": True,
            "profile": True,
            "publication": False,
        }
        body.update(overrides)
        headers = {"X-Speaker-Id": speaker_id}
        if key:
            headers["X-Speaker-Key"] = key
        return self.client.post("/player/consent", json=body, headers=headers)

    def add_contribution(self, speaker_id, fon_text="ɖè nǔ"):
        sample_id = str(uuid.uuid4())
        sample_dir = self.data_dir / "phrase-pairs" / sample_id
        sample_dir.mkdir(parents=True)
        (sample_dir / "fon_human_reading.wav").write_bytes(b"RIFF....WAVE")
        (sample_dir / "metadata.json").write_text(
            json.dumps({"sample_id": sample_id, "speaker_id": speaker_id, "review_status": "self-reviewed"}),
            encoding="utf-8",
        )
        game_db.record_contribution(
            sample_id, "sante", "le dos", fon_text, "audio_text", speaker_id, "Voix-1234", "self-reviewed", True,
        )
        return sample_id

    def expert(self):
        return {"X-Expert-Token": "jeton-expert-123456"}

    # --------------------------------------------------------- consentement ---

    def test_first_consent_returns_a_key_and_becomes_active(self):
        response = self.consent("joueur-1")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["speaker_key"])
        self.assertEqual(player_db.active_consent("joueur-1")["consent_version"], player_db.CONSENT_VERSION)

    def test_consent_requires_age_and_voice(self):
        self.assertEqual(self.consent("j", age_confirmed=False).status_code, 400)
        self.assertEqual(self.consent("j", voice_and_text=False).status_code, 400)
        self.assertIsNone(player_db.active_consent("j"))

    def test_old_consent_version_is_refused(self):
        self.assertEqual(self.consent("j", version="2020-01-01").status_code, 409)

    def test_cannot_change_someone_elses_consent_without_their_key(self):
        key = self.consent("joueur-1").json()["speaker_key"]
        self.assertEqual(self.consent("joueur-1").status_code, 403)
        self.assertEqual(self.consent("joueur-1", key="mauvaise-cle").status_code, 403)
        renewed = self.consent("joueur-1", key=key, publication=True)
        self.assertEqual(renewed.status_code, 200)
        self.assertIsNone(renewed.json()["speaker_key"])
        self.assertTrue(player_db.active_consent("joueur-1")["publication"])

    def test_consent_becomes_inactive_when_the_text_version_changes(self):
        self.consent("joueur-1")
        with patch.object(player_db, "CONSENT_VERSION", "2099-01-01"):
            self.assertIsNone(player_db.active_consent("joueur-1"))

    # -------------------------------------------------------------- profil ---

    def test_profile_needs_the_profile_consent(self):
        key = self.consent("j1", profile=False).json()["speaker_key"]
        headers = {"X-Speaker-Id": "j1", "X-Speaker-Key": key}
        response = self.client.post("/player/profile", json={"age_range": "25-34"}, headers=headers)
        self.assertEqual(response.status_code, 400)

        key2 = self.consent("j2").json()["speaker_key"]
        headers2 = {"X-Speaker-Id": "j2", "X-Speaker-Key": key2}
        ok = self.client.post(
            "/player/profile", json={"age_range": "25-34", "region": "Zou", "variant": "Fon d'Abomey"}, headers=headers2,
        )
        self.assertEqual(ok.status_code, 200)
        bad_age = self.client.post("/player/profile", json={"age_range": "12-15"}, headers=headers2)
        self.assertEqual(bad_age.status_code, 400)

    # ----------------------------------------------------- retrait / effacement ---

    def test_withdrawal_takes_contributions_out_of_the_corpus(self):
        key = self.consent("joueur-1").json()["speaker_key"]
        sample_id = self.add_contribution("joueur-1")
        headers = {"X-Speaker-Id": "joueur-1", "X-Speaker-Key": key}

        self.assertEqual(self.client.post("/player/withdraw", headers={"X-Speaker-Id": "joueur-1"}).status_code, 403)
        response = self.client.post("/player/withdraw", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["contributions_withdrawn"], 1)

        self.assertIsNone(player_db.active_consent("joueur-1"))
        self.assertEqual(self.client.get("/experts/api/queue", headers=self.expert()).json()["items"], [])
        meta = json.loads((self.data_dir / "phrase-pairs" / sample_id / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["review_status"], "retire")

    def test_withdrawal_wins_over_an_earlier_validation(self):
        key = self.consent("joueur-1").json()["speaker_key"]
        sample_id = self.add_contribution("joueur-1")
        self.client.post("/experts/api/decision", json={"contribution_id": sample_id, "decision": "valider"}, headers=self.expert())
        self.client.post("/player/withdraw", headers={"X-Speaker-Id": "joueur-1", "X-Speaker-Key": key})
        with game_db.engine().connect() as conn:
            status = conn.execute(
                game_db.select(game_db.contributions_t.c.review_status)
                .where(game_db.contributions_t.c.id == sample_id)
            ).scalar_one()
        self.assertEqual(status, "retire")

    def test_delete_removes_files_and_rows_but_keeps_a_trace(self):
        key = self.consent("joueur-1").json()["speaker_key"]
        sample_id = self.add_contribution("joueur-1")
        other = self.add_contribution("joueur-2")
        response = self.client.post("/player/delete", headers={"X-Speaker-Id": "joueur-1", "X-Speaker-Key": key})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["contributions_deleted"], 1)
        self.assertFalse((self.data_dir / "phrase-pairs" / sample_id).exists())
        self.assertTrue((self.data_dir / "phrase-pairs" / other).exists())
        with game_db.engine().connect() as conn:
            ids = [r[0] for r in conn.execute(game_db.select(game_db.contributions_t.c.id))]
            traces = conn.execute(game_db.select(player_db.data_deletions_t)).mappings().all()
        self.assertEqual(ids, [other])
        self.assertEqual(len(traces), 1)
        # La clé ne marche plus : le joueur a été effacé.
        again = self.client.post("/player/delete", headers={"X-Speaker-Id": "joueur-1", "X-Speaker-Key": key})
        self.assertEqual(again.status_code, 403)

    def test_player_sees_real_statuses(self):
        key = self.consent("joueur-1").json()["speaker_key"]
        first = self.add_contribution("joueur-1")
        second = self.add_contribution("joueur-1")
        self.client.post("/experts/api/decision", json={"contribution_id": first, "decision": "valider"}, headers=self.expert())
        self.client.post(
            "/experts/api/decision", json={"contribution_id": second, "decision": "rejeter", "reason": "Bruit"},
            headers=self.expert(),
        )
        items = self.client.get(
            "/player/contributions", headers={"X-Speaker-Id": "joueur-1", "X-Speaker-Key": key}
        ).json()["contributions"]
        self.assertEqual(sorted(i["status"] for i in items), ["rejete", "valide"])

    # -------------------------------------------------------------- experts ---

    def test_expert_routes_require_a_valid_token(self):
        self.assertEqual(self.client.get("/experts/api/queue").status_code, 403)
        self.assertEqual(self.client.get("/experts/api/queue", headers={"X-Expert-Token": "faux"}).status_code, 403)
        me = self.client.get("/experts/api/me", headers=self.expert())
        self.assertEqual(me.json()["name"], "Akpovi")

    def test_correction_keeps_the_original_and_is_traced(self):
        sample_id = self.add_contribution("joueur-1", fon_text="ɖe nu")
        queue = self.client.get("/experts/api/queue", headers=self.expert()).json()["items"]
        self.assertEqual([i["id"] for i in queue], [sample_id])

        missing = self.client.post(
            "/experts/api/decision", json={"contribution_id": sample_id, "decision": "corriger"}, headers=self.expert(),
        )
        self.assertEqual(missing.status_code, 400)
        response = self.client.post(
            "/experts/api/decision",
            json={"contribution_id": sample_id, "decision": "corriger", "fon_text_corrected": "ɖè nǔ", "reason": "Tons"},
            headers=self.expert(),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["review_status"], "valide")

        history = self.client.get(f"/experts/api/history/{sample_id}", headers=self.expert()).json()["decisions"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["expert_name"], "Akpovi")
        self.assertEqual(history[0]["fon_text_original"], "ɖe nu")
        self.assertEqual(history[0]["fon_text_corrected"], "ɖè nǔ")
        meta = json.loads((self.data_dir / "phrase-pairs" / sample_id / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["fon_text_corrected"], "ɖè nǔ")
        self.assertEqual(meta["reviewed_by"], "Akpovi")
        # Déjà traitée : une seconde décision est refusée.
        again = self.client.post(
            "/experts/api/decision", json={"contribution_id": sample_id, "decision": "valider"}, headers=self.expert(),
        )
        self.assertEqual(again.status_code, 409)

    def test_reject_needs_a_reason(self):
        sample_id = self.add_contribution("joueur-1")
        response = self.client.post(
            "/experts/api/decision", json={"contribution_id": sample_id, "decision": "rejeter"}, headers=self.expert(),
        )
        self.assertEqual(response.status_code, 400)

    def test_audio_route_rejects_path_tricks(self):
        sample_id = self.add_contribution("joueur-1")
        ok = self.client.get(f"/experts/api/audio/{sample_id}", headers=self.expert())
        self.assertEqual(ok.status_code, 200)
        bad = self.client.get("/experts/api/audio/..%2F..%2Fsecret", headers=self.expert())
        self.assertEqual(bad.status_code, 404)


if __name__ == "__main__":
    unittest.main()

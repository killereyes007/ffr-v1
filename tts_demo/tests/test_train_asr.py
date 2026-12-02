import json
import tempfile
import unittest
import wave
from pathlib import Path

import train_asr


def write_wav(path: Path, seconds: float = 2.0, rate: int = 16000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"\x00\x00" * int(seconds * rate))


class TrainAsrDataTests(unittest.TestCase):
    def test_text_is_normalized_but_keeps_fon_letters_and_tones(self):
        out = train_asr.normalize_text("  Ɖò, Xɔ́sú !  12 ")
        self.assertEqual(out, "ɖò xɔ́sú")

    def test_error_rates(self):
        r = train_asr.error_rates(["a b c d"], ["a x c d"])
        self.assertEqual(r["wer"], 0.25)
        self.assertEqual(train_asr.error_rates(["abc"], ["abc"]), {"wer": 0.0, "cer": 0.0})

    def test_split_is_stable_per_voice_and_covers_all_sets(self):
        self.assertEqual(train_asr.split_for("voix-1"), train_asr.split_for("voix-1"))
        names = {train_asr.split_for(f"v{i}") for i in range(200)}
        self.assertEqual(names, {"train", "validation", "test"})

    def test_prepare_filters_and_never_mixes_a_voice_across_splits(self):
        with tempfile.TemporaryDirectory() as tmp:
            corpus, out = Path(tmp) / "corpus", Path(tmp) / "out"
            rows = []
            for i in range(60):
                rid = f"c{i}"
                write_wav(corpus / rid / "fon_human_reading.wav")
                rows.append({"id": rid, "speaker_ref": f"voix{i % 12}", "fon_text": "mì dò ɖó",
                             "audio_seconds": 2.0, "audio_file": f"{rid}/fon_human_reading.wav"})
            write_wav(corpus / "vide" / "fon_human_reading.wav")
            rows.append({"id": "vide", "speaker_ref": "voix0", "fon_text": "", "audio_seconds": 2.0,
                         "audio_file": "vide/fon_human_reading.wav"})
            rows.append({"id": "court", "speaker_ref": "voix0", "fon_text": "mì", "audio_seconds": 0.2,
                         "audio_file": "court/fon_human_reading.wav"})
            (corpus / "corpus.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")

            stats = train_asr.prepare(corpus, out)
            self.assertEqual(stats["skipped"]["sans_texte"], 1)
            self.assertEqual(stats["skipped"]["audio_absent"], 1)
            self.assertEqual(sum(stats["clips"].values()), 60)

            seen: dict[str, str] = {}
            for name in ("train", "validation", "test"):
                for line in (out / f"{name}.jsonl").read_text(encoding="utf-8").splitlines():
                    ref = json.loads(line)["speaker_ref"]
                    self.assertEqual(seen.setdefault(ref, name), name, "une voix ne doit être que dans un ensemble")


if __name__ == "__main__":
    unittest.main()

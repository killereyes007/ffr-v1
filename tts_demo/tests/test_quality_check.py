import unittest

import numpy as np

import quality_check as q
from tests.audio_samples import voice, wav


class AudioChecks(unittest.TestCase):
    def reason(self, samples):
        with self.assertRaises(q.QualityError) as ctx:
            q.check_audio(wav(samples))
        return ctx.exception.code

    def test_good_voice_passes(self):
        measures = q.check_audio(wav(voice()))
        self.assertGreater(measures["duration"], 1.9)

    def test_too_short(self):
        self.assertEqual(self.reason(voice(0.3)), "trop_court")

    def test_too_long(self):
        self.assertEqual(self.reason(voice(31)), "trop_long")

    def test_silence(self):
        self.assertEqual(self.reason(np.zeros(32000)), "silence")

    def test_mostly_silence(self):
        samples = voice(10)
        samples[16000:] = 0.0
        self.assertEqual(self.reason(samples), "trop_de_silence")

    def test_too_quiet(self):
        self.assertEqual(self.reason(voice(amplitude=0.05, noise=0.0005)), "trop_bas")

    def test_clipped(self):
        self.assertEqual(self.reason(np.clip(voice(amplitude=3.0), -1, 1)), "sature")

    def test_noisy(self):
        self.assertEqual(self.reason(voice(amplitude=0.25, noise=0.12)), "trop_de_bruit")

    def test_garbage_bytes(self):
        with self.assertRaises(q.QualityError):
            q.check_audio(b"pas du wav")


class TextChecks(unittest.TestCase):
    def test_fon_letters_and_tones_pass(self):
        self.assertEqual(q.check_text("Ðè nǔ ɔ́ ɛ̀ ɣ ŋ"), "Ðè nǔ ɔ́ ɛ̀ ɣ ŋ")

    def test_normalizes_to_nfc_and_spaces(self):
        self.assertEqual(q.check_text("  é   a "), "é a")

    def test_empty(self):
        with self.assertRaises(q.QualityError):
            q.check_text("   ")

    def test_too_long(self):
        with self.assertRaises(q.QualityError):
            q.check_text("a" * 501)

    def test_forbidden_characters(self):
        for bad in ("salut <b>", "sûr 😀", "http://x.com/@", "你好"):
            with self.assertRaises(q.QualityError, msg=bad):
                q.check_text(bad)

    def test_only_digits_is_not_text(self):
        with self.assertRaises(q.QualityError):
            q.check_text("1234")


if __name__ == "__main__":
    unittest.main()

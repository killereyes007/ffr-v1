"""Enregistrements synthétiques pour les tests du contrôle automatique."""
import io
import wave

import numpy as np

RATE = 16_000


def wav(samples: np.ndarray) -> bytes:
    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
    return out.getvalue()


def voice(seconds=2.0, amplitude=0.4, noise=0.002, seed=1):
    """Voix simulée : sons modulés par à-coups sur un faible bruit de fond."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(RATE * seconds)) / RATE
    envelope = (np.sin(2 * np.pi * 2.5 * t) > -0.3).astype(float)
    tone = amplitude * envelope * np.sin(2 * np.pi * 180 * t)
    return tone + noise * rng.standard_normal(t.size)

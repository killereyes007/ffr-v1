"""Contrôle automatique des contributions (cahier des charges, rôle B).

Audio : durée, silence, volume, saturation. Texte : caractères autorisés et
longueur. Le contrôle trie, il ne valide jamais : une contribution qui passe
reste « Reçu » et attend un expert ; une contribution refusée reçoit un message
clair pour le joueur.

Fonctions pures (numpy seulement) : aucune dépendance au modèle ni à la base.
"""

import io
import re
import unicodedata
import wave

import numpy as np

# Libellés des statuts du cahier. Les valeurs sont celles de player_db
# ("unreviewed" et "self-reviewed" = Reçu).
STATUS_LABELS = {
    "unreviewed": "Reçu",
    "self-reviewed": "Reçu",
    "rejete_auto": "Rejeté automatiquement",
    "en_relecture": "En relecture",
    "a_valider": "À valider par un expert",
    "rejete_expert": "Rejeté par l'expert",
    "valide": "Validé",
    "retire": "Retiré",
}

# Statuts d'écrit
WRITTEN_NONE = "sans_texte"
WRITTEN_AUTHOR = "ecrit_auteur"
WRITTEN_OTHER = "ecrit_autre_joueur"
WRITTEN_EXPERT = "valide_expert"
WRITTEN_STATUSES = (WRITTEN_NONE, WRITTEN_AUTHOR, WRITTEN_OTHER, WRITTEN_EXPERT)

# Seuils (réglables ici, un seul endroit)
MIN_SECONDS = 0.6
MAX_SECONDS = 30.0
MIN_PEAK = 0.04            # crête sous 4 % de la pleine échelle : trop bas
MIN_RMS = 0.008            # niveau moyen de la partie parlée
CLIP_LEVEL = 0.985
MAX_CLIPPED_RATIO = 0.01   # plus de 1 % d'échantillons écrêtés : saturé
SILENCE_RMS = 0.01         # trame « silencieuse »
MAX_SILENT_RATIO = 0.85    # plus de 85 % de silence : on n'entend personne
MIN_SNR_DB = 6.0           # voix à peine plus forte que le bruit de fond
FRAME_SECONDS = 0.03

MAX_TEXT_LENGTH = 500
MIN_TEXT_LENGTH = 1

# Lettres latines (avec accents, ɖ ɛ ɔ ɣ ɓ ƒ ŋ ɩ ʋ), signes de ton combinants et ponctuation courante.
_ALLOWED_PUNCT = set(" .,;:!?'’\"«»()-–—…/")
_EXTRA_LETTERS = set("ɖɛɔɣɓƒŋɩʋɗɲƖƐƆƉƔƁƑŊƲ")


class QualityError(Exception):
    """Contribution refusée ; le message s'adresse au joueur."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _decode_wav(raw: bytes):
    try:
        with wave.open(io.BytesIO(raw), "rb") as wav:
            if wav.getcomptype() != "NONE" or wav.getsampwidth() != 2:
                raise QualityError("format", "Format audio non pris en charge, réessaie.")
            rate = wav.getframerate()
            channels = wav.getnchannels()
            frames = wav.readframes(wav.getnframes())
    except (EOFError, wave.Error) as error:
        raise QualityError("format", "L'enregistrement n'est pas lisible, réessaie.") from error
    samples = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples[: samples.size - samples.size % channels].reshape(-1, channels).mean(axis=1)
    return rate, samples


def analyze_audio(raw_wav: bytes) -> dict:
    """Mesures de l'enregistrement (utile aussi pour les tableaux de bord)."""
    rate, samples = _decode_wav(raw_wav)
    duration = samples.size / rate if rate else 0.0
    if samples.size == 0:
        return {"duration": 0.0, "peak": 0.0, "rms": 0.0, "clipped_ratio": 0.0,
                "silent_ratio": 1.0, "snr_db": 0.0}
    absolute = np.abs(samples)
    peak = float(absolute.max())
    clipped = float((absolute >= CLIP_LEVEL).mean())
    frame = max(1, int(rate * FRAME_SECONDS))
    count = samples.size // frame
    if count == 0:
        frames_rms = np.array([float(np.sqrt(np.mean(samples ** 2)))])
    else:
        trimmed = samples[: count * frame].reshape(count, frame)
        frames_rms = np.sqrt(np.mean(trimmed ** 2, axis=1))
    silent = float((frames_rms < SILENCE_RMS).mean())
    voiced = frames_rms[frames_rms >= SILENCE_RMS]
    rms_voice = float(np.sqrt(np.mean(voiced ** 2))) if voiced.size else 0.0
    # bruit de fond = 10 % des trames les plus faibles
    floor = float(np.percentile(frames_rms, 10))
    snr = 20 * np.log10(max(rms_voice, 1e-6) / max(floor, 1e-5)) if voiced.size else 0.0
    return {
        "duration": round(duration, 2), "peak": round(peak, 3), "rms": round(rms_voice, 4),
        "clipped_ratio": round(clipped, 4), "silent_ratio": round(silent, 3),
        "snr_db": round(float(snr), 1),
    }


def check_audio(raw_wav: bytes) -> dict:
    """Retourne les mesures ou lève QualityError avec un message clair."""
    m = analyze_audio(raw_wav)
    if m["duration"] < MIN_SECONDS:
        raise QualityError("trop_court", "Enregistrement trop court : parle un peu plus longtemps.")
    if m["duration"] > MAX_SECONDS:
        raise QualityError("trop_long", "Enregistrement trop long : coupe en deux parties.")
    if m["peak"] < MIN_PEAK or m["silent_ratio"] >= 0.995:
        raise QualityError("silence", "On n'entend rien : vérifie ton micro et réessaie.")
    if m["silent_ratio"] > MAX_SILENT_RATIO:
        raise QualityError("trop_de_silence", "Trop de silence : commence à parler dès le début.")
    if m["rms"] < MIN_RMS or m["peak"] < 0.1:
        raise QualityError("trop_bas", "Voix trop basse : rapproche-toi du micro.")
    if m["clipped_ratio"] > MAX_CLIPPED_RATIO:
        raise QualityError("sature", "Le son sature : éloigne-toi un peu du micro.")
    if m["snr_db"] < MIN_SNR_DB:
        raise QualityError("trop_de_bruit", "Trop de bruit autour : va dans un endroit plus calme.")
    return m


def _is_allowed_char(ch: str) -> bool:
    if ch in _ALLOWED_PUNCT or ch in _EXTRA_LETTERS:
        return True
    category = unicodedata.category(ch)
    if category.startswith("L") or category == "Mn":  # lettre ou signe combinant (tons, nasales)
        # lettres latines seulement
        return "LATIN" in unicodedata.name(ch, "") or category == "Mn"
    return category == "Nd"


def normalize_fon_text(value: str) -> str:
    """NFC + espaces compactés : le clavier fon compose les tons en NFC."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", value)).strip()


def check_text(value: str, label: str = "texte") -> str:
    """Valide un texte en fon et le retourne normalisé."""
    text = normalize_fon_text(value or "")
    if len(text) < MIN_TEXT_LENGTH:
        raise QualityError("texte_vide", f"Le {label} est vide.")
    if len(text) > MAX_TEXT_LENGTH:
        raise QualityError("texte_long", f"Le {label} dépasse {MAX_TEXT_LENGTH} caractères.")
    bad = sorted({ch for ch in text if not _is_allowed_char(ch)})
    if bad:
        shown = " ".join(bad[:5])
        raise QualityError(
            "caracteres", f"Caractères non autorisés dans le {label} : {shown}. Utilise le clavier fon."
        )
    if not any(unicodedata.category(ch).startswith("L") for ch in text):
        raise QualityError("sans_lettre", f"Le {label} doit contenir des lettres.")
    return text

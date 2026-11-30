"""Phrases en FRANÇAIS : au moins 200 « phrase » par domaine (assemblage des parties)."""

from content_phrases_a import PHRASES_A
from content_phrases_b import PHRASES_B
from content_phrases_c import PHRASES_C

try:
    from content_phrases_d import PHRASES_D
except ImportError:  # compléments facultatifs
    PHRASES_D = {}

EXTRA_PHRASES: dict[str, str] = {}
for _part in (PHRASES_A, PHRASES_B, PHRASES_C, PHRASES_D):
    for _domain, _block in _part.items():
        EXTRA_PHRASES[_domain] = EXTRA_PHRASES.get(_domain, "") + _block.strip("\n") + "\n"

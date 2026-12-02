"""Paragraphes en FRANÇAIS : 27 de plus par domaine (assemblage des parties)."""

from content_paragraphs_a import PARAGRAPHS_A
from content_paragraphs_b import PARAGRAPHS_B
from content_paragraphs_c import PARAGRAPHS_C
from content_paragraphs_d import PARAGRAPHS_D

EXTRA_PARAGRAPHS: dict[str, str] = {}
for _part in (PARAGRAPHS_A, PARAGRAPHS_B, PARAGRAPHS_C, PARAGRAPHS_D):
    for _domain, _block in _part.items():
        EXTRA_PARAGRAPHS[_domain] = EXTRA_PARAGRAPHS.get(_domain, "") + _block.strip() + "\n"

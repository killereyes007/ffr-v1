"""Exporte le corpus validé (rôle B) : seules les contributions « Validé » sortent.

    python export_corpus.py [dossier_de_sortie]

Crée `corpus-valide/` : un dossier par contribution (audio) et `corpus.jsonl`.
Les contributions retirées par leur auteur ne sortent jamais, même validées
(leur statut n'est plus « valide »). Le texte est celui corrigé par l'expert.
"""

import json
import shutil
import sys
from pathlib import Path

import assistant_app  # initialise la base et DATASET_DIR
import corpus_api
import game_db


def export(out_dir: Path) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    with open(out_dir / "corpus.jsonl", "w", encoding="utf-8") as handle:
        for row in game_db.validated_rows():
            source = assistant_app.DATASET_DIR / "phrase-pairs" / row["id"] / "fon_human_reading.wav"
            if not source.is_file():
                continue
            target = out_dir / row["id"]
            target.mkdir(exist_ok=True)
            shutil.copyfile(source, target / "fon_human_reading.wav")
            handle.write(json.dumps(corpus_api.export_record(row), ensure_ascii=False) + "\n")
            count += 1
    return count


if __name__ == "__main__":
    destination = Path(sys.argv[1]) if len(sys.argv) > 1 else assistant_app.DATASET_DIR / "corpus-valide"
    print(f"{export(destination)} contributions exportées vers {destination}")

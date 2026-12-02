"""Entraînement de la reconnaissance vocale du fon à partir du corpus validé.

Approche : affinage d'un ADAPTATEUR « fon » de facebook/mms-1b-all (le modèle de base
reste figé, seules les couches d'adaptation et la tête CTC sont entraînées). C'est la
voie adaptée aux petits corpus ; elle produit un dossier que `assistant_asr.py` peut
charger.

Trois étapes :

    python export_corpus.py corpus-valide                       # 1. export validé
    python train_asr.py prepare corpus-valide data/asr          # 2. tri + découpage par voix
    python train_asr.py train data/asr models/fon-adapter       # 3. entraînement (GPU conseillé)
    python train_asr.py evaluate data/asr models/fon-adapter    # 4. taux d'erreur sur le test

`prepare` et `--dry-run` fonctionnent sans torch. `train` et `evaluate` demandent
torch, transformers, safetensors et un GPU pour un temps raisonnable.

Règles de qualité (ne pas les contourner pour « avoir un résultat ») :
- seuls les couples voix + texte en fon VALIDÉS par un expert entrent dans l'entraînement ;
- les voix sont séparées : une voix n'est jamais à la fois en entraînement et en test ;
- le taux d'erreur se mesure sur des voix jamais entendues ;
- `train` refuse de tourner sous --min-hours d'audio (par défaut 1 h) sans --force.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
import wave
from pathlib import Path

BASE_MODEL = "facebook/mms-1b-all"
TARGET_LANG = "fon"
SAMPLE_RATE = 16_000
MIN_SECONDS, MAX_SECONDS = 1.0, 30.0
SPLITS = (("train", 0.8), ("validation", 0.1), ("test", 0.1))



def normalize_text(text: str) -> str:
    """Texte d'entraînement : NFC, minuscules, sans ponctuation ni chiffres."""
    text = unicodedata.normalize("NFC", text or "").lower()
    # On garde les lettres (dont ɔ ɛ ɖ), les accents combinants (tons sur ɔ, ɛ…) et les espaces.
    text = "".join(
        c if (c.isalpha() or unicodedata.category(c).startswith("M")) else " " for c in text
    )
    return re.sub(r"\s+", " ", text).strip()


def split_for(speaker_ref: str) -> str:
    """Découpage déterministe PAR VOIX : même voix, toujours le même ensemble."""
    bucket = int(hashlib.sha256(("split:" + speaker_ref).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    edge = 0.0
    for name, share in SPLITS:
        edge += share
        if bucket < edge:
            return name
    return SPLITS[-1][0]


# ------------------------------------------------------------- 1. préparation ---

def prepare(corpus_dir: Path, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    kept: dict[str, list[dict]] = {name: [] for name, _ in SPLITS}
    skipped = {"sans_texte": 0, "audio_absent": 0, "duree_hors_limites": 0, "texte_vide_apres_nettoyage": 0}
    seconds = {name: 0.0 for name, _ in SPLITS}
    speakers: dict[str, set] = {name: set() for name, _ in SPLITS}

    with open(corpus_dir / "corpus.jsonl", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if not (row.get("fon_text") or "").strip():
                skipped["sans_texte"] += 1
                continue
            audio = corpus_dir / row["audio_file"]
            if not audio.is_file():
                skipped["audio_absent"] += 1
                continue
            duration = float(row.get("audio_seconds") or 0.0)
            if not duration:
                with wave.open(str(audio), "rb") as wav:
                    duration = wav.getnframes() / float(wav.getframerate() or 1)
            if not MIN_SECONDS <= duration <= MAX_SECONDS:
                skipped["duree_hors_limites"] += 1
                continue
            text = normalize_text(row["fon_text"])
            if not text:
                skipped["texte_vide_apres_nettoyage"] += 1
                continue
            ref = row.get("speaker_ref") or row["id"]
            name = split_for(ref)
            kept[name].append({"id": row["id"], "audio": str(audio.resolve()), "text": text,
                               "speaker_ref": ref, "seconds": round(duration, 2)})
            seconds[name] += duration
            speakers[name].add(ref)

    for name, rows in kept.items():
        with open(out_dir / f"{name}.jsonl", "w", encoding="utf-8") as handle:
            for r in rows:
                handle.write(json.dumps(r, ensure_ascii=False) + "\n")

    chars = sorted({c for r in kept["train"] for c in r["text"] if c != " "})
    stats = {
        "clips": {n: len(r) for n, r in kept.items()},
        "hours": {n: round(s / 3600, 3) for n, s in seconds.items()},
        "speakers": {n: len(s) for n, s in speakers.items()},
        "skipped": skipped,
        "alphabet_train": "".join(chars),
    }
    (out_dir / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    return stats


def print_stats(stats: dict) -> None:
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    if stats["hours"]["train"] < 1:
        print("\nAttention : moins d'une heure d'entraînement. Le modèle ne sera pas fiable ; "
              "continue la collecte (et la validation) avant d'entraîner.", file=sys.stderr)
    if stats["speakers"]["test"] < 3:
        print("Attention : moins de 3 voix dans le test. Le taux d'erreur ne sera pas significatif.",
              file=sys.stderr)


# ------------------------------------------------------------------ mesures ---

def _edit_distance(a: list, b: list) -> int:
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def error_rates(references: list[str], hypotheses: list[str]) -> dict:
    """WER (mots) et CER (caractères), sans dépendance externe."""
    w_err = w_len = c_err = c_len = 0
    for ref, hyp in zip(references, hypotheses):
        rw, hw = ref.split(), hyp.split()
        w_err += _edit_distance(rw, hw)
        w_len += len(rw)
        rc, hc = list(ref), list(hyp)
        c_err += _edit_distance(rc, hc)
        c_len += len(rc)
    return {"wer": round(w_err / max(1, w_len), 4), "cer": round(c_err / max(1, c_len), 4)}


# ------------------------------------------------------------ audio et modèle ---

def load_audio(path: str):
    import numpy as np
    from scipy.signal import resample_poly

    with wave.open(path, "rb") as wav:
        rate, channels, frames = wav.getframerate(), wav.getnchannels(), wav.getnframes()
        raw = np.frombuffer(wav.readframes(frames), dtype="<i2")
    samples = raw.astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    if rate != SAMPLE_RATE:
        samples = resample_poly(samples, SAMPLE_RATE, rate).astype(np.float32)
    return samples


def _read_split(data_dir: Path, name: str) -> list[dict]:
    path = data_dir / f"{name}.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _require_ml():
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
        import safetensors  # noqa: F401
    except ImportError as error:
        raise SystemExit(
            f"Dépendance manquante ({error.name}). Installe : pip install torch transformers safetensors scipy"
        ) from error


# ------------------------------------------------------------- 3. entraînement ---

def train(data_dir: Path, out_dir: Path, args) -> None:
    stats = json.loads((data_dir / "stats.json").read_text(encoding="utf-8"))
    if stats["hours"]["train"] < args.min_hours and not args.force:
        raise SystemExit(
            f"Seulement {stats['hours']['train']} h d'entraînement (minimum {args.min_hours} h). "
            "Collecte et valide davantage, ou relance avec --force pour un essai technique."
        )
    if args.dry_run:
        print_stats(stats)
        print("\n--dry-run : rien n'a été entraîné.")
        return
    _require_ml()

    import torch
    from safetensors.torch import save_file
    from transformers import (
        Trainer, TrainingArguments, Wav2Vec2CTCTokenizer, Wav2Vec2FeatureExtractor,
        Wav2Vec2ForCTC, Wav2Vec2Processor,
    )
    from transformers.models.wav2vec2.modeling_wav2vec2 import WAV2VEC2_ADAPTER_SAFE_FILE

    train_rows, valid_rows = _read_split(data_dir, "train"), _read_split(data_dir, "validation")
    out_dir.mkdir(parents=True, exist_ok=True)

    vocab = {c: i for i, c in enumerate(sorted({c for r in train_rows for c in r["text"] if c != " "}))}
    vocab["|"] = len(vocab)
    vocab["[UNK]"] = len(vocab)
    vocab["[PAD]"] = len(vocab)
    vocab_file = out_dir / "vocab.json"
    vocab_file.write_text(json.dumps({TARGET_LANG: vocab}, ensure_ascii=False), encoding="utf-8")

    tokenizer = Wav2Vec2CTCTokenizer(
        str(vocab_file), unk_token="[UNK]", pad_token="[PAD]", word_delimiter_token="|", target_lang=TARGET_LANG,
    )
    extractor = Wav2Vec2FeatureExtractor(
        feature_size=1, sampling_rate=SAMPLE_RATE, padding_value=0.0, do_normalize=True, return_attention_mask=True,
    )
    processor = Wav2Vec2Processor(feature_extractor=extractor, tokenizer=tokenizer)

    def encode(row: dict) -> dict:
        values = processor(load_audio(row["audio"]), sampling_rate=SAMPLE_RATE).input_values[0]
        labels = tokenizer(row["text"]).input_ids
        return {"input_values": values, "labels": labels}

    class Dataset(torch.utils.data.Dataset):
        def __init__(self, rows):
            self.rows = rows

        def __len__(self):
            return len(self.rows)

        def __getitem__(self, i):
            return encode(self.rows[i])

    def collate(features):
        inputs = processor.pad([{"input_values": f["input_values"]} for f in features], padding=True, return_tensors="pt")
        longest = max(len(f["labels"]) for f in features)
        labels = torch.full((len(features), longest), -100, dtype=torch.long)
        for i, f in enumerate(features):
            labels[i, : len(f["labels"])] = torch.tensor(f["labels"])
        inputs["labels"] = labels
        return inputs

    def metrics(prediction):
        ids = prediction.predictions.argmax(axis=-1)
        prediction.label_ids[prediction.label_ids == -100] = tokenizer.pad_token_id
        hyp = tokenizer.batch_decode(ids)
        ref = tokenizer.batch_decode(prediction.label_ids, group_tokens=False)
        return error_rates(ref, hyp)

    model = Wav2Vec2ForCTC.from_pretrained(
        BASE_MODEL, attention_dropout=0.0, hidden_dropout=0.0, feat_proj_dropout=0.0, layerdrop=0.0,
        ctc_loss_reduction="mean", pad_token_id=tokenizer.pad_token_id, vocab_size=len(tokenizer),
        ignore_mismatched_sizes=True,
    )
    model.init_adapter_layers()
    model.freeze_base_model()
    for parameter in model._get_adapters().values():
        parameter.requires_grad = True

    arguments = TrainingArguments(
        output_dir=str(out_dir / "checkpoints"),
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        gradient_accumulation_steps=args.accumulation,
        learning_rate=args.learning_rate,
        num_train_epochs=args.epochs,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=2,
        logging_steps=25,
        warmup_steps=max(10, len(train_rows) // 20),
        fp16=torch.cuda.is_available(),
        gradient_checkpointing=True,
        group_by_length=False,
        load_best_model_at_end=bool(valid_rows),
        metric_for_best_model="wer",
        greater_is_better=False,
        report_to="none",
    )
    trainer = Trainer(
        model=model, args=arguments, data_collator=collate, compute_metrics=metrics,
        train_dataset=Dataset(train_rows), eval_dataset=Dataset(valid_rows) if valid_rows else None,
    )
    trainer.train()

    # Sortie : l'adaptateur + le processeur, au format attendu par load_adapter().
    adapter_weights = model._get_adapters()
    save_file(adapter_weights, str(out_dir / WAV2VEC2_ADAPTER_SAFE_FILE.format(TARGET_LANG)))
    processor.save_pretrained(str(out_dir))
    (out_dir / "training_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Adaptateur enregistré dans {out_dir}")


# ------------------------------------------------------------- 4. évaluation ---

def evaluate(data_dir: Path, model_dir: Path, args) -> None:
    _require_ml()
    import torch
    from transformers import AutoProcessor, Wav2Vec2ForCTC

    rows = _read_split(data_dir, args.split)
    if not rows:
        raise SystemExit(f"Aucun enregistrement dans le découpage « {args.split} ».")
    processor = AutoProcessor.from_pretrained(str(model_dir), target_lang=TARGET_LANG)
    model = Wav2Vec2ForCTC.from_pretrained(
        BASE_MODEL, vocab_size=len(processor.tokenizer), pad_token_id=processor.tokenizer.pad_token_id,
        ignore_mismatched_sizes=True,
    )
    model.init_adapter_layers()
    # L'adaptateur entraîné (couches d'adaptation + tête CTC) est relu depuis model_dir.
    from safetensors.torch import load_file
    from transformers.models.wav2vec2.modeling_wav2vec2 import WAV2VEC2_ADAPTER_SAFE_FILE

    weights = load_file(str(model_dir / WAV2VEC2_ADAPTER_SAFE_FILE.format(TARGET_LANG)))
    model.load_state_dict(weights, strict=False)
    model.eval()

    references, hypotheses = [], []
    for row in rows:
        inputs = processor(load_audio(row["audio"]), sampling_rate=SAMPLE_RATE, return_tensors="pt")
        with torch.no_grad():
            logits = model(**inputs).logits
        hypotheses.append(processor.batch_decode(logits.argmax(dim=-1))[0])
        references.append(row["text"])
    result = {"split": args.split, "clips": len(rows), **error_rates(references, hypotheses)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    for ref, hyp in list(zip(references, hypotheses))[:5]:
        print(f"  attendu : {ref}\n  obtenu  : {hyp}\n")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("prepare", help="trier le corpus validé et le découper par voix")
    p.add_argument("corpus_dir", type=Path)
    p.add_argument("out_dir", type=Path)

    t = sub.add_parser("train", help="affiner l'adaptateur fon")
    t.add_argument("data_dir", type=Path)
    t.add_argument("out_dir", type=Path)
    t.add_argument("--epochs", type=int, default=10)
    t.add_argument("--batch-size", type=int, default=4)
    t.add_argument("--accumulation", type=int, default=4)
    t.add_argument("--learning-rate", type=float, default=1e-3)
    t.add_argument("--min-hours", type=float, default=1.0)
    t.add_argument("--force", action="store_true", help="entraîner malgré un corpus trop petit (essai technique)")
    t.add_argument("--dry-run", action="store_true", help="afficher les statistiques sans entraîner")

    e = sub.add_parser("evaluate", help="mesurer WER et CER sur des voix jamais vues")
    e.add_argument("data_dir", type=Path)
    e.add_argument("model_dir", type=Path)
    e.add_argument("--split", default="test", choices=("test", "validation"))

    args = parser.parse_args(argv)
    if args.command == "prepare":
        print_stats(prepare(args.corpus_dir, args.out_dir))
    elif args.command == "train":
        train(args.data_dir, args.out_dir, args)
    else:
        evaluate(args.data_dir, args.model_dir, args)


if __name__ == "__main__":
    main()

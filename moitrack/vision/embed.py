"""Empreintes des images clés : PDQ (Meta, résiste au réencodage) + plongement DINOv2 (résiste au recadrage).

Pourquoi deux : PDQ est rapide, standard et partageable avec les plateformes, mais tombe à 0 % de rappel
sur un recadrage à 70 % ; un plongement DINOv2-S garde ~91 % dans le même test (arXiv 2610.04151, cf.
recherche du 29 nov.). On garde donc les deux et on les compare sur un banc réel (moitrack/vision/bench.py).

Entrée : `data/media_ocr.jsonl` (liste des images clés de chaque média).
Sorties : `data/vision/keyframes.parquet` (media_id, t, chemin, pdq, qualité_pdq) et
          `data/vision/dinov2.npy` (une ligne par image clé, même ordre, vecteurs normalisés).
Reprenable : les images déjà traitées ne sont pas recalculées.

    python -m moitrack.vision.embed
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("data/vision")
MODEL = "facebook/dinov2-small"


def keyframes_from_ocr(ocr_path: str | Path = "data/media_ocr.jsonl") -> pd.DataFrame:
    rows = []
    for line in Path(ocr_path).open(encoding="utf-8"):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        for k in r.get("keyframes") or []:
            rows.append({"media_id": r["media_id"], "kind": r.get("kind"), "t": k["t"], "path": k["path"]})
    return pd.DataFrame(rows, columns=["media_id", "kind", "t", "path"]).drop_duplicates(["media_id", "t"])


def pdq(img_rgb: np.ndarray) -> tuple[str, int]:
    import pdqhash
    bits, quality = pdqhash.compute(img_rgb)
    return np.packbits(bits.astype(np.uint8)).tobytes().hex(), int(quality)


def pdq_distance(a: str, b: str) -> int:
    return int(np.unpackbits(np.frombuffer(bytes.fromhex(a), np.uint8) ^ np.frombuffer(bytes.fromhex(b), np.uint8)).sum())


class Dino:
    def __init__(self, device: str | None = None):
        from ..media.gpu import setup_cuda
        setup_cuda()
        import torch
        from transformers import AutoImageProcessor, AutoModel
        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.proc = AutoImageProcessor.from_pretrained(MODEL)
        self.model = AutoModel.from_pretrained(MODEL).to(self.device).eval()  # fp32 : la GTX 1080 est lente en fp16

    def __call__(self, images: list) -> np.ndarray:
        with self.torch.no_grad():
            x = self.proc(images=images, return_tensors="pt").to(self.device)
            v = self.model(**x).pooler_output.float().cpu().numpy()
        return v / np.linalg.norm(v, axis=1, keepdims=True).clip(1e-8)


def _consolidate(out: Path, idx_p: Path, emb_p: Path) -> tuple[pd.DataFrame, np.ndarray]:
    """Index principal + morceaux sauvegardés en cours de route (out/morceaux/) → un seul index ; les
    morceaux sont supprimés une fois fusionnés. Sans morceau : l'index tel quel."""
    old = pd.read_parquet(idx_p) if idx_p.exists() else pd.DataFrame()
    old_emb = np.load(emb_p) if emb_p.exists() else np.zeros((0, 384), np.float32)
    parts = sorted((out / "morceaux").glob("kf_*.parquet")) if (out / "morceaux").exists() else []
    if not parts:
        return old, old_emb
    kfs = [old] + [pd.read_parquet(p) for p in parts]
    embs = [old_emb] + [np.load(p.with_name(p.name.replace("kf_", "emb_").replace(".parquet", ".npy"))) for p in parts]
    allx = pd.concat([k for k in kfs if len(k)], ignore_index=True)
    all_emb = np.vstack(embs).astype(np.float32)
    assert len(allx) == len(all_emb), "index et plongements désalignés"
    allx.to_parquet(idx_p, index=False)
    np.save(emb_p, all_emb)
    for p in parts:
        p.unlink()
        p.with_name(p.name.replace("kf_", "emb_").replace(".parquet", ".npy")).unlink()
    return allx, all_emb


def run(ocr_path: str = "data/media_ocr.jsonl", out: Path = OUT, batch: int = 32, save_every: int = 5000,
        dino: "Dino | None" = None) -> dict:
    """Reprenable À TOUT MOMENT : un morceau (images clés + plongements) est sauvegardé toutes les
    `save_every` images ; au lancement suivant, les morceaux sont fusionnés et les images déjà faites sautées."""
    from PIL import Image
    out.mkdir(parents=True, exist_ok=True)
    (out / "morceaux").mkdir(exist_ok=True)
    kf = keyframes_from_ocr(ocr_path)
    idx_p, emb_p = out / "keyframes.parquet", out / "dinov2.npy"
    old, _ = _consolidate(out, idx_p, emb_p)
    done = set(zip(old["media_id"], old["t"])) if len(old) else set()
    todo = kf[[(m, t) not in done for m, t in zip(kf["media_id"], kf["t"])]].reset_index(drop=True)
    dino = dino or Dino()
    rows, embs, errors, n_new, part = [], [], 0, 0, 0

    def flush():
        nonlocal rows, embs, part
        if rows:
            stamp = f"{datetime.now():%Y%m%d%H%M%S}_{part:04d}"
            pd.DataFrame(rows).drop(columns=["Index"], errors="ignore").to_parquet(
                out / "morceaux" / f"kf_{stamp}.parquet", index=False)
            np.save(out / "morceaux" / f"emb_{stamp}.npy", np.vstack(embs).astype(np.float32))
            part += 1
            print(f"{datetime.now():%H:%M:%S} {n_new} / {len(todo)} images clés indexées", flush=True)
        rows, embs = [], []
    for i in range(0, len(todo), batch):
        chunk = todo.iloc[i:i + batch]
        imgs, keep = [], []
        for r in chunk.itertuples():
            try:
                im = Image.open(r.path).convert("RGB")
                h, q = pdq(np.asarray(im))
                imgs.append(im)
                keep.append({**r._asdict(), "pdq": h, "pdq_qualite": q})
            except Exception:
                errors += 1
        if imgs:
            embs.append(dino(imgs))
            rows.extend(keep)
            n_new += len(keep)
        if sum(len(e) for e in embs) >= save_every:
            flush()
    flush()
    allx, _ = _consolidate(out, idx_p, emb_p)
    return {"images_cles": int(len(allx)), "nouvelles": n_new, "illisibles": errors,
            "medias": int(allx["media_id"].nunique()) if len(allx) else 0, "appareil": dino.device}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ocr", default="data/media_ocr.jsonl")
    a = ap.parse_args()
    print(json.dumps(run(a.ocr), ensure_ascii=False))


if __name__ == "__main__":
    main()

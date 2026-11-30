"""Recherche par l'image : retrouver dans NOS données les vidéos qu'un expert montre dans une capture.

Les experts (Antibot4Navalny…) publient des MOSAÏQUES d'images tirées des fausses vidéos d'une opération,
souvent recouvertes de leur filigrane rouge. Chaque vignette est comparée à toutes nos images clés (plongement
DINOv2, robuste au recadrage) ; les médias retrouvés → leurs posts → les comptes qui les ont publiés = graines
fondées sur le CONTENU (le signe que le lot 2 a montré fiable), et non sur le comportement.

Seuil : calibré sur un cas réel connu (mosaïque du 25 nov., opération Glucksmann, vidéos déjà collectées),
voir `docs/comptes_rendus.md`. Ce sont des correspondances à VÉRIFIER (l'outil montre la vignette et l'image
retrouvée côte à côte), pas des verdicts.

    python -m moitrack.vision.recherche --ref capture.jpg [--ref autre.jpg] --store data/store
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .embed import OUT, Dino

# PROVISOIRE (30 nov.) : mosaïque du 25 nov., index de 81 vidéos seulement → 2 vraies correspondances vérifiées
# à l'œil (cos 0,84 et 0,78, sous le filigrane rouge), meilleures fausses ≤ 0,65 (souvent même GABARIT, autre
# vidéo). À recalibrer sur l'index complet (vidéos d'humains comprises) avant toute conclusion.
SEUIL_COS = 0.75


def _runs(mask: np.ndarray, min_len: int) -> list[tuple[int, int]]:
    """Segments [début, fin) où mask est FAUX (= contenu), d'au moins min_len pixels."""
    out, start = [], None
    for i, sep in enumerate(list(mask) + [True]):
        if not sep and start is None:
            start = i
        elif sep and start is not None:
            if i - start >= min_len:
                out.append((start, i))
            start = None
    return out


def tiles(img: np.ndarray, tol: int = 14, frac: float = 0.97, min_part: float = 0.12) -> list[np.ndarray]:
    """Découpe une mosaïque (images séparées par des bandes unies) en vignettes ; une image simple → elle-même."""
    g = img.astype(np.int16).mean(axis=2) if img.ndim == 3 else img.astype(np.int16)
    border = np.median(np.concatenate([g[0], g[-1], g[:, 0], g[:, -1]]))
    flat = np.abs(g - border) <= tol
    rows = _runs(flat.mean(axis=1) >= frac, int(min_part * g.shape[0]))
    out = []
    for r0, r1 in rows:
        cols = _runs(flat[r0:r1].mean(axis=0) >= frac, int(min_part * g.shape[1]))
        out += [img[r0:r1, c0:c1] for c0, c1 in cols]
    return out or [img]


def search(ref_emb: np.ndarray, emb: np.ndarray, top: int = 5) -> list[list[tuple[int, float]]]:
    """Pour chaque vignette : les `top` images clés les plus proches (indice, cosinus)."""
    sims = ref_emb @ emb.T
    idx = np.argsort(-sims, axis=1)[:, :top]
    return [[(int(j), float(sims[i, j])) for j in idx[i]] for i in range(len(ref_emb))]


def media_accounts(store: Path) -> pd.DataFrame:
    m = pd.read_parquet(store / "media.parquet")[["media_id", "post_id", "account_id"]]
    a = pd.read_parquet(store / "accounts.parquet")[["account_id", "handle"]]
    return m.merge(a, on="account_id", how="left")


def run(refs: list[str], store: Path, vision_dir: Path = OUT, top: int = 5, seuil: float = SEUIL_COS,
        dino: Dino | None = None) -> pd.DataFrame:
    from PIL import Image
    kf = pd.read_parquet(vision_dir / "keyframes.parquet")
    emb = np.load(vision_dir / "dinov2.npy")
    dino = dino or Dino()
    rows = []
    for ref in refs:
        img = np.asarray(Image.open(ref).convert("RGB"))
        tl = tiles(img)
        res = search(dino([Image.fromarray(t) for t in tl]), emb, top)
        for k, hits in enumerate(res):
            for rank, (j, c) in enumerate(hits, 1):
                rows.append({"reference": Path(ref).name, "vignette": k, "rang": rank, "cos": round(c, 4),
                             "media_id": kf.iloc[j]["media_id"], "t": kf.iloc[j]["t"], "image_cle": kf.iloc[j]["path"]})
    out = pd.DataFrame(rows)
    if not len(out):
        return out
    out = out.merge(media_accounts(store), on="media_id", how="left")
    out["retenu"] = out["cos"] >= seuil
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ref", action="append", required=True, help="capture d'expert (mosaïque ou image)")
    ap.add_argument("--store", default="data/store")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--seuil", type=float, default=SEUIL_COS)
    ap.add_argument("--out", default="data/vision/recherche_references.csv")
    a = ap.parse_args()
    r = run(a.ref, Path(a.store), top=a.top, seuil=a.seuil)
    r.to_csv(a.out, index=False)
    ok = r[r["retenu"]] if len(r) else r
    print(json.dumps({"vignettes": int(r[["reference", "vignette"]].drop_duplicates().shape[0]) if len(r) else 0,
                      "correspondances_retenues": int(len(ok)),
                      "comptes": sorted(ok["handle"].dropna().unique().tolist()) if len(ok) else []},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

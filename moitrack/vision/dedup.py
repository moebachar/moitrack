"""Médias identiques ou presque, publiés par des comptes différents (même fausse vidéo, même fausse « une »).

Deux preuves indépendantes, sur les images clés :
  - DINOv2 : similarité cosinus ≥ `cos` (résiste au recadrage, au réencodage, aux bandeaux ajoutés) ;
  - PDQ    : distance de Hamming ≤ `pdq_max` sur 256 bits (le seuil 31 est celui recommandé par Meta).
Filtres de fiabilité :
  - images pauvres (qualité PDQ < `min_quality` : écran noir, aplat) ignorées ;
  - images « banales » qui ressemblent à plus de `max_df` médias différents (générique d'un vrai média,
    logo plein écran) ignorées : elles relieraient des contenus sans rapport ;
  - deux vidéos ne sont « la même » que si au moins 2 images clés concordent (1 seule pour les photos).
Sorties : `data/vision/doublons.parquet` (paires de médias + preuves) et `data/vision/groupes_medias.parquet`
(media_id → groupe de médias identiques).

    python -m moitrack.vision.dedup
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("data/vision")


def frame_matches(kf: pd.DataFrame, emb: np.ndarray, cos: float = 0.93, pdq_max: int = 31,
                  min_quality: int = 50, max_df: int = 20) -> pd.DataFrame:
    """Paires d'images clés concordantes entre médias DIFFÉRENTS (indices de lignes de kf/emb)."""
    import faiss
    ok = np.flatnonzero(kf["pdq_qualite"].to_numpy() >= min_quality)
    media = kf["media_id"].to_numpy()
    pairs: dict[tuple[int, int], dict] = {}
    if len(ok) < 2:
        return pd.DataFrame(columns=["i", "j", "cos", "pdq"])
    # 1) DINOv2 : recherche par rayon sur le produit scalaire (vecteurs normalisés = cosinus)
    x = np.ascontiguousarray(emb[ok].astype(np.float32))
    index = faiss.IndexFlatIP(x.shape[1])
    index.add(x)
    lims, dist, ids = index.range_search(x, cos)
    for q in range(len(ok)):
        for k in range(lims[q], lims[q + 1]):
            a, b = ok[q], ok[ids[k]]
            if a < b and media[a] != media[b]:
                pairs.setdefault((a, b), {})["cos"] = float(dist[k])
    # 2) PDQ : recherche par distance de Hamming
    bits = np.stack([np.frombuffer(bytes.fromhex(h), np.uint8) for h in kf["pdq"].to_numpy()[ok]])
    bindex = faiss.IndexBinaryFlat(256)
    bindex.add(bits)
    lims, dist, ids = bindex.range_search(bits, pdq_max + 1)
    for q in range(len(ok)):
        for k in range(lims[q], lims[q + 1]):
            a, b = ok[q], ok[ids[k]]
            if a < b and media[a] != media[b]:
                pairs.setdefault((a, b), {})["pdq"] = int(dist[k])
    df = pd.DataFrame([{"i": a, "j": b, "cos": v.get("cos"), "pdq": v.get("pdq")} for (a, b), v in pairs.items()],
                      columns=["i", "j", "cos", "pdq"])
    if not len(df):
        return df
    # 3) images banales : concordent avec trop de médias différents
    partners: dict[int, set] = defaultdict(set)
    for a, b in zip(df["i"], df["j"]):
        partners[a].add(media[b])
        partners[b].add(media[a])
    banal = {f for f, s in partners.items() if len(s) > max_df}
    return df[~df["i"].isin(banal) & ~df["j"].isin(banal)].reset_index(drop=True)


def media_pairs(kf: pd.DataFrame, fm: pd.DataFrame) -> pd.DataFrame:
    """Agrège au niveau des médias : nombre d'images concordantes, preuves, et décision."""
    if not len(fm):
        return pd.DataFrame(columns=["media_a", "media_b", "images_concordantes", "cos_max", "pdq_min", "preuve",
                                     "identiques"])
    m = kf["media_id"].to_numpy()
    d = fm.assign(a=m[fm["i"]], b=m[fm["j"]])
    d[["a", "b"]] = np.sort(d[["a", "b"]].to_numpy(), axis=1)
    g = d.groupby(["a", "b"]).agg(images_concordantes=("i", "size"), cos_max=("cos", "max"), pdq_min=("pdq", "min"))
    g = g.reset_index().rename(columns={"a": "media_a", "b": "media_b"})
    n_kf = kf.groupby("media_id").size()
    need = np.minimum(2, np.minimum(g["media_a"].map(n_kf), g["media_b"].map(n_kf)))
    g["identiques"] = g["images_concordantes"] >= need
    g["preuve"] = np.where(g["cos_max"].notna() & g["pdq_min"].notna(), "DINOv2 + PDQ",
                           np.where(g["pdq_min"].notna(), "PDQ", "DINOv2"))
    return g


def groups(pairs: pd.DataFrame) -> pd.DataFrame:
    """Groupes de médias identiques (union des paires « identiques »)."""
    parent: dict[str, str] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in pairs.loc[pairs["identiques"], ["media_a", "media_b"]].itertuples(index=False):
        parent[find(a)] = find(b)
    roots = {m: find(m) for m in list(parent)}
    ids = {r: i for i, r in enumerate(sorted(set(roots.values())))}
    return pd.DataFrame({"media_id": list(roots), "groupe_media": [ids[r] for r in roots.values()]})


def run(out: Path = OUT, **kw) -> dict:
    kf = pd.read_parquet(out / "keyframes.parquet")
    emb = np.load(out / "dinov2.npy")
    fm = frame_matches(kf, emb, **kw)
    mp = media_pairs(kf, fm)
    gr = groups(mp)
    mp.to_parquet(out / "doublons.parquet", index=False)
    gr.to_parquet(out / "groupes_medias.parquet", index=False)
    return {"images_cles": int(len(kf)), "paires_d_images": int(len(fm)), "paires_de_medias": int(len(mp)),
            "paires_identiques": int(mp["identiques"].sum()) if len(mp) else 0,
            "groupes": int(gr["groupe_media"].nunique()) if len(gr) else 0,
            "preuves": mp.loc[mp["identiques"], "preuve"].value_counts().to_dict() if len(mp) else {}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cos", type=float, default=0.93)
    ap.add_argument("--pdq-max", type=int, default=31)
    a = ap.parse_args()
    print(json.dumps(run(cos=a.cos, pdq_max=a.pdq_max), ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Gabarits visuels recyclés : la campagne réutilise ses mises en page (fausses « unes », habillage de
reportage aux couleurs d'un média) d'une vidéo à l'autre (« amalgame de contenus », ISD / CheckFirst 2025).

Méthode : plongements DINOv2 des images clés → réduction ACP (50 dimensions) → regroupement HDBSCAN
(densité, sans fixer le nombre de groupes ; les images isolées restent hors groupe).
Un gabarit est dit « de campagne » s'il contient au moins une image clé d'un média publié par un compte
CONFIRMÉ (étiqueté 1 : VIGINUM, expert, vérification à l'aveugle) et s'il n'est pas dominé par de gros
comptes (vrais médias, dont la mise en page est légitimement la leur).

    python -m moitrack.vision.templates --store data/store --labels verite_terrain/labels_analyste.csv
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("data/vision")


def cluster(emb: np.ndarray, min_cluster_size: int = 5, dims: int = 50, seed: int = 0) -> np.ndarray:
    from sklearn.cluster import HDBSCAN
    from sklearn.decomposition import PCA
    x = PCA(n_components=min(dims, emb.shape[1], max(len(emb) - 1, 1)), random_state=seed).fit_transform(emb) \
        if len(emb) > dims else emb
    return HDBSCAN(min_cluster_size=min_cluster_size, min_samples=3).fit_predict(x)


def label_templates(kf: pd.DataFrame, labels_kf: np.ndarray, media: pd.DataFrame, accounts: pd.DataFrame,
                    confirmed: set[str], big_account: int = 10000) -> pd.DataFrame:
    """Une ligne par gabarit : taille, comptes, part de gros comptes, présence de contenu confirmé."""
    k = kf.assign(gabarit=labels_kf)
    k = k[k["gabarit"] >= 0]
    owner = media.drop_duplicates("media_id").set_index("media_id")["account_id"]
    fol = pd.to_numeric(accounts.set_index("account_id")["followers"], errors="coerce")
    k = k.assign(account_id=k["media_id"].map(owner))
    k = k.assign(gros=k["account_id"].map(fol).fillna(0) >= big_account, confirme=k["account_id"].isin(confirmed))
    g = k.groupby("gabarit").agg(images=("media_id", "size"), medias=("media_id", "nunique"),
                                 comptes=("account_id", "nunique"), part_gros_comptes=("gros", "mean"),
                                 comptes_confirmes=("account_id", lambda s: int(s[k.loc[s.index, "confirme"]].nunique())))
    g["campagne"] = (g["comptes_confirmes"] > 0) & (g["part_gros_comptes"] < 0.5)
    return g.reset_index()


def run(store: str = "data/store", labels: str | None = None, out: Path = OUT, **kw) -> dict:
    kf = pd.read_parquet(out / "keyframes.parquet")
    emb = np.load(out / "dinov2.npy")
    media, accounts = pd.read_parquet(Path(store) / "media.parquet"), pd.read_parquet(Path(store) / "accounts.parquet")
    confirmed = set(accounts.loc[pd.to_numeric(accounts["label"], errors="coerce") == 1, "account_id"])
    if labels and Path(labels).exists():
        lab = pd.read_csv(labels)
        h2id = accounts.set_index("handle")["account_id"]
        confirmed |= set(h2id.reindex(lab.loc[lab["label"] == 1, "handle"]).dropna())
    lab_kf = cluster(emb, **kw)
    kf.assign(gabarit=lab_kf).to_parquet(out / "gabarits_images.parquet", index=False)
    g = label_templates(kf, lab_kf, media, accounts, confirmed)
    g.to_parquet(out / "gabarits.parquet", index=False)
    return {"images_cles": int(len(kf)), "gabarits": int(len(g)), "images_en_gabarit": int((lab_kf >= 0).sum()),
            "gabarits_de_campagne": int(g["campagne"].sum()), "comptes_confirmes_connus": len(confirmed)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", default="data/store")
    ap.add_argument("--labels", default="verite_terrain/labels_analyste.csv")
    ap.add_argument("--min-taille", type=int, default=5)
    a = ap.parse_args()
    print(json.dumps(run(a.store, a.labels, min_cluster_size=a.min_taille), ensure_ascii=False))


if __name__ == "__main__":
    main()

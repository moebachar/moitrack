"""Bibliothèque des récits de l'opération et rapprochement par le SENS (au lieu d'une expression régulière).

Récits connus, tirés de sources réelles :
  - les 38 opérations datées d'Antibot4Navalny (`verite_terrain/antibot4navalny_operations_2026.csv`) ;
  - des EXEMPLES réels : textes des posts et de leurs médias (texte lu à l'écran, voix) publiés par les
    comptes CONFIRMÉS (VIGINUM, expert, vérification à l'aveugle).
Rapprochement : plongements multilingues e5 (français, anglais, russe…) ; un post (texte + texte de ses
médias) est rapproché d'un récit si la similarité dépasse un seuil.

Calibrage honnête (`calibrate`) :
  - positifs : posts des comptes confirmés ; chaque compte est testé SANS ses propres exemples (on laisse
    de côté un compte à la fois), sinon le système se « reconnaîtrait lui-même » ;
  - négatifs : posts des humains vérifiés à l'aveugle ;
  - seuil = le plus bas qui ne déclenche sur AUCUN humain vérifié (avec une marge), et on rapporte le rappel.

    python -m moitrack.narratives --store data/store
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .textdup import E5, MIN_CHARS, preprocess


def library(ops_csv: str, posts: pd.DataFrame, confirmed: set[str], handles: dict) -> pd.DataFrame:
    ops = pd.read_csv(ops_csv)
    a = pd.DataFrame({"recit_id": [f"op_{d}_{i}" for i, d in enumerate(ops["date"])],
                      "operation": ops["date"] + " · " + ops["cible_ou_scrutin"], "source": "Antibot4Navalny",
                      "compte_source": None,
                      "texte": (ops["cible_ou_scrutin"].fillna("") + " : " + ops["resume"].fillna("")).tolist()})
    ex = posts[posts["account_id"].isin(confirmed)].copy()
    ex["full"] = (ex["text"].fillna("") + " " + ex.get("media_text", pd.Series("", index=ex.index)).fillna("")).str.strip()
    ex = ex[ex["full"].map(preprocess).str.len() >= 2 * MIN_CHARS]
    b = pd.DataFrame({"recit_id": "ex_" + ex["post_id"].str.rsplit("/", n=1).str[-1],
                      "operation": "exemple réel", "source": ex["post_id"],
                      "compte_source": ex["account_id"], "texte": ex["full"]})
    return pd.concat([a, b], ignore_index=True)


def similarities(texts: list[str], lib: pd.DataFrame, emb: E5) -> np.ndarray:
    q = emb([preprocess(t) for t in texts])
    l = emb([preprocess(t) for t in lib["texte"]])
    return q @ l.T


def calibrate(posts: pd.DataFrame, lib: pd.DataFrame, labels: pd.Series, emb: E5, margin: float = 0.01) -> dict:
    """labels : account_id → 1 (confirmé) / 0 (humain vérifié)."""
    p = posts[posts["account_id"].isin(labels.index)].copy()
    p["full"] = (p["text"].fillna("") + " " + p.get("media_text", pd.Series("", index=p.index)).fillna("")).str.strip()
    p = p[p["full"].map(preprocess).str.len() >= MIN_CHARS].reset_index(drop=True)
    if not len(p):
        return {"statut": "aucun texte étiqueté"}
    S = similarities(p["full"].tolist(), lib, emb)
    src = lib["compte_source"].to_numpy()
    own = (src[None, :] == p["account_id"].to_numpy()[:, None])  # exemples du même compte : exclus
    S = np.where(own, -1.0, S)
    best = S.max(axis=1)
    y = p["account_id"].map(labels).to_numpy()
    acc_best = pd.DataFrame({"account_id": p["account_id"], "best": best, "y": y}).groupby("account_id").agg(
        best=("best", "max"), y=("y", "first"))
    hum = acc_best.loc[acc_best["y"] == 0, "best"]
    pos = acc_best.loc[acc_best["y"] == 1, "best"]
    seuil = float(hum.max() + margin) if len(hum) else 0.9
    return {"seuil": round(seuil, 3), "comptes_humains": int(len(hum)), "comptes_confirmes_avec_texte": int(len(pos)),
            "rappel_comptes_confirmes": round(float((pos >= seuil).mean()), 3) if len(pos) else None,
            "humain_le_plus_proche": round(float(hum.max()), 3) if len(hum) else None,
            "confirmes": {k: round(float(v), 3) for k, v in pos.sort_values(ascending=False).items()}}


def match(posts: pd.DataFrame, lib: pd.DataFrame, emb: E5, seuil: float) -> pd.DataFrame:
    p = posts.copy()
    p["full"] = (p["text"].fillna("") + " " + p.get("media_text", pd.Series("", index=p.index)).fillna("")).str.strip()
    p = p[p["full"].map(preprocess).str.len() >= MIN_CHARS].reset_index(drop=True)
    S = similarities(p["full"].tolist(), lib, emb)
    src = lib["compte_source"].to_numpy()
    S = np.where(src[None, :] == p["account_id"].to_numpy()[:, None], -1.0, S)  # pas d'auto-rapprochement
    j = S.argmax(axis=1)
    sc = S[np.arange(len(S)), j]
    out = pd.DataFrame({"post_id": p["post_id"], "account_id": p["account_id"], "score_recit": sc.round(3),
                        "recit_id": lib["recit_id"].to_numpy()[j], "recit_operation": lib["operation"].to_numpy()[j],
                        "recit_source": lib["source"].to_numpy()[j]})
    return out[out["score_recit"] >= seuil].reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", default="data/store")
    ap.add_argument("--ops", default="verite_terrain/antibot4navalny_operations_2026.csv")
    ap.add_argument("--labels", default="verite_terrain/labels_analyste.csv")
    ap.add_argument("--out", default="data/narratives")
    a = ap.parse_args()
    from .media.features import attach, load_features
    st = Path(a.store)
    posts, media, accounts = (pd.read_parquet(st / f"{t}.parquet") for t in ("posts", "media", "accounts"))
    pp = attach(posts.rename(columns={"post_id": "uri"}), media, load_features()).rename(columns={"uri": "post_id"})
    h2id = accounts.set_index("handle")["account_id"]
    lab = pd.read_csv(a.labels)
    labels = pd.Series(lab["label"].to_numpy(), index=h2id.reindex(lab["handle"]).to_numpy()).dropna()
    labels = labels[labels.index.notna()]
    coll = accounts.loc[pd.to_numeric(accounts["label"], errors="coerce") == 1, "account_id"]
    labels = pd.concat([labels, pd.Series(1, index=coll)])
    labels = labels[~labels.index.duplicated(keep="last")]
    confirmed = set(labels[labels == 1].index)
    lib = library(a.ops, pp, confirmed, accounts.set_index("account_id")["handle"].to_dict())
    emb = E5()
    cal = calibrate(pp, lib, labels, emb)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    lib.to_parquet(out / "bibliotheque.parquet", index=False)
    m = match(pp, lib, emb, cal.get("seuil", 0.9)) if "seuil" in cal else pd.DataFrame()
    m.to_parquet(out / "rapprochements.parquet", index=False)
    (out / "calibrage.json").write_text(json.dumps(cal, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"recits": int(len(lib)), "dont_operations": int((lib["source"] == "Antibot4Navalny").sum()),
                      "calibrage": cal, "posts_rapproches": int(len(m)),
                      "comptes_rapproches": int(m["account_id"].nunique()) if len(m) else 0}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

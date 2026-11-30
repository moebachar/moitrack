"""Graphe hétérogène (phase 6) : plusieurs types de nœuds et de liens, pour le GNN (phase 7).

Nœuds   compte · post · media · domaine
Liens   compte –publie→ post · post –repond_a→ post · post –cite→ post · post –tague→ compte ·
        post –lien_vers→ domaine · post –contient→ media · media –identique→ media (PDQ + DINOv2) ·
        post –meme_texte→ post (méthode D3lta) · compte –coordonne→ compte (même action à moins de τ, ≥ r fois,
        méthode CooRTweet) ; chaque lien a son lien inverse pour que l'information circule dans les deux sens.
Caractéristiques des comptes rangées par FAMILLE (profil / comportement / contenu), pour les ablations
(ex. retirer le profil = cas des comptes piratés). Posts : plongement e5 du texte (+ texte des médias).
Médias : moyenne DINOv2 des images clés. Domaines : présent dans les indicateurs Storm-1516 ou non.

    python -m moitrack.hetero --comptes sorties/sortie_ref_v2/comptes.csv
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

OUT = Path("data/graph")
FAMILLE = {"compte": "profil", "comportement": "comportement", "contenu": "contenu"}


def account_features(accounts: pd.DataFrame, scored: pd.DataFrame, signature: str) -> tuple[pd.DataFrame, dict]:
    """Une ligne par compte ; renvoie aussi {colonne: famille}."""
    rules = yaml.safe_load(Path(signature).read_text(encoding="utf-8"))["regles"]
    A = accounts.set_index("account_id")
    f = pd.DataFrame(index=A.index)
    fol = pd.to_numeric(A["followers"], errors="coerce")
    f["log_abonnes"] = np.log1p(fol.fillna(0))
    f["log_abonnements"] = np.log1p(pd.to_numeric(A["follows"], errors="coerce").fillna(0))
    f["log_posts_total"] = np.log1p(pd.to_numeric(A["posts_count"], errors="coerce").fillna(0))
    created = pd.to_datetime(A["created_at"], utc=True, errors="coerce")
    f["anciennete_ans"] = ((pd.Timestamp("2026-11-27", tz="UTC") - created).dt.days / 365).fillna(0).clip(0, 25)
    f["sans_bio_"] = A["description"].fillna("").astype(str).str.strip().eq("").astype(float)
    f["profil_inconnu"] = fol.isna().astype(float)
    fam = {c: "profil" for c in f.columns}
    S = scored.set_index("did")
    regles = S["regles"].reindex(f.index).fillna("")
    for r in rules:
        f[f"r_{r['id']}"] = regles.map(lambda s, r=r["id"]: float(r in [x.strip() for x in s.split(",")]))
        fam[f"r_{r['id']}"] = FAMILLE.get(r["famille"], "comportement")
    f["is_target"] = A["is_target"].fillna(False).astype(float)
    fam["is_target"] = "comportement"
    return f.astype(np.float32), fam


def coordination(posts: pd.DataFrame, tau_s: int = 600, r: int = 2, max_actors: int = 50) -> pd.DataFrame:
    """Paires de comptes qui font la MÊME action (répondre au même post, citer le même post, partager le
    même domaine) à moins de `tau_s` secondes, au moins `r` fois (méthode CooRTweet). Les actions faites par
    plus de `max_actors` comptes (post viral, domaine très courant) sont ignorées : trop banales."""
    p = posts.copy()
    # secondes depuis 1970, indépendamment de l'unité interne de pandas (µs en pandas 3, ns avant) :
    # un « astype(int64) // 10**9 » donnait des milliers de secondes et une fenêtre de 7 jours au lieu de 10 min
    p["ts"] = (pd.to_datetime(p["created_at"], utc=True, errors="coerce")
               - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1)
    acts = []
    for col, kind in (("reply_to_post", "repond"), ("quote_post", "cite")):
        s = p.dropna(subset=[col])
        acts.append(pd.DataFrame({"objet": kind + ":" + s[col].astype(str), "account_id": s["account_id"], "ts": s["ts"]}))
    s = p[["account_id", "ts", "link_domains"]].explode("link_domains").dropna(subset=["link_domains"])
    acts.append(pd.DataFrame({"objet": "lien:" + s["link_domains"].astype(str), "account_id": s["account_id"], "ts": s["ts"]}))
    acts = pd.concat(acts, ignore_index=True)
    n_act = acts.groupby("objet")["account_id"].nunique()
    acts = acts[acts["objet"].map(n_act).between(2, max_actors)]
    count: dict[tuple, int] = defaultdict(int)
    for _, g in acts.sort_values("ts").groupby("objet"):
        a, t = g["account_id"].to_numpy(), g["ts"].to_numpy()
        for i in range(len(a)):
            j = i + 1
            while j < len(a) and t[j] - t[i] <= tau_s:
                if a[i] != a[j]:
                    count[tuple(sorted((a[i], a[j])))] += 1
                j += 1
    rows = [(x, y, n) for (x, y), n in count.items() if n >= r]
    return pd.DataFrame(rows, columns=["compte_a", "compte_b", "fois"])


def post_embeddings(posts: pd.DataFrame, cache: Path) -> np.ndarray:
    """Plongement e5 du texte du post + du texte lu dans ses médias (écran, voix).
    Cache reconnu par une EMPREINTE du contenu exact (identifiants + textes) : la moindre différence
    (nouveau post, nouveau texte lu) force le recalcul (avant : seul le NOMBRE de posts était comparé)."""
    import hashlib
    full = (posts["text"].fillna("") + " " + posts.get("media_text", pd.Series("", index=posts.index)).fillna(""))
    h = hashlib.sha256("\x1f".join(posts["post_id"].astype(str) + "\x1e" + full).encode("utf-8")).hexdigest()
    key = cache.with_suffix(".empreinte")
    if cache.exists() and key.exists() and key.read_text(encoding="utf-8") == h:
        return np.load(cache)
    from .textdup import E5, preprocess
    e = E5()([preprocess(t) or "vide" for t in full])
    np.save(cache, e.astype(np.float32))
    key.write_text(h, encoding="utf-8")
    return e


def with_media_text(posts: pd.DataFrame, media: pd.DataFrame, ocr: str | Path, audio: str | Path) -> pd.DataFrame:
    """Ajoute aux posts du modèle unifié le texte lu dans leurs médias (même fonction que le pipeline)."""
    from .media.features import attach, load_features
    out = attach(posts.assign(uri=posts["post_id"]), media, load_features(ocr, audio))
    return out.drop(columns=["uri"])


def build(store: str = "data/store", comptes_csv: str = "sorties/sortie_ref_v2/comptes.csv",
          signature: str = "signatures/matriochka_v3.yaml", vision: str = "data/vision",
          textdup: str = "data/textdup", iocs: str = "signatures/storm1516_iocs.yaml", out: Path = OUT,
          ocr: str = "data/media_ocr.jsonl", audio: str = "data/media_audio.jsonl"):
    import torch
    from torch_geometric.data import HeteroData
    import torch_geometric.transforms as T
    from .ioc import load_iocs
    out.mkdir(parents=True, exist_ok=True)
    st = Path(store)
    acc, posts, media, edges = (pd.read_parquet(st / f"{t}.parquet") for t in ("accounts", "posts", "media", "edges"))
    posts = with_media_text(posts, media, ocr, audio)
    scored = pd.read_csv(comptes_csv)
    aidx = {a: i for i, a in enumerate(acc["account_id"])}
    pidx = {p: i for i, p in enumerate(posts["post_id"])}
    mu = media.drop_duplicates("media_id").reset_index(drop=True)
    midx = {m: i for i, m in enumerate(mu["media_id"])}
    doms = sorted({d for ds in posts["link_domains"] for d in (ds if isinstance(ds, (list, np.ndarray)) else [])})
    didx = {d: i for i, d in enumerate(doms)}

    data = HeteroData()
    fa, fam = account_features(acc, scored, signature)
    data["compte"].x = torch.tensor(fa.reindex(acc["account_id"]).fillna(0).to_numpy())
    pe = post_embeddings(posts, out / "post_e5.npy")
    extra = np.stack([posts["n_media"].fillna(0).to_numpy(), np.log1p(pd.to_numeric(posts["views"], errors="coerce").fillna(0)),
                      posts["reply_to_post"].notna().to_numpy(), posts["quote_post"].notna().to_numpy()], axis=1)
    data["post"].x = torch.tensor(np.hstack([pe, extra]).astype(np.float32))
    mfeat = np.zeros((len(mu), 384 + 3), np.float32)
    kfp = Path(vision) / "keyframes.parquet"
    if kfp.exists():
        kf, emb = pd.read_parquet(kfp), np.load(Path(vision) / "dinov2.npy")
        mean = pd.DataFrame(emb).groupby(kf["media_id"].to_numpy()).mean()
        common = [m for m in mean.index if m in midx]
        mfeat[[midx[m] for m in common], :384] = mean.loc[common].to_numpy()
    for k, kind in enumerate(("photo", "video", "gif")):
        mfeat[:, 384 + k] = (mu["kind"] == kind).to_numpy()
    data["media"].x = torch.tensor(mfeat)
    ioc = load_iocs(iocs)["domains"]
    data["domaine"].x = torch.tensor([[float(d in ioc)] for d in doms] or [[0.0]], dtype=torch.float32)

    def put(rel, src_idx, dst_idx, pairs):
        pairs = [(src_idx[a], dst_idx[b]) for a, b in pairs if a in src_idx and b in dst_idx]
        if pairs:
            data[rel].edge_index = torch.tensor(np.array(pairs).T, dtype=torch.long)
    E = edges
    put(("compte", "publie", "post"), aidx, pidx, E.loc[E["type"] == "publie", ["src", "dst"]].itertuples(index=False))
    put(("post", "repond_a", "post"), pidx, pidx, E.loc[E["type"] == "repond_a", ["src", "dst"]].itertuples(index=False))
    put(("post", "cite", "post"), pidx, pidx, E.loc[E["type"] == "cite", ["src", "dst"]].itertuples(index=False))
    tg = E.loc[E["type"] == "tague", ["src", "dst"]]
    put(("post", "tague", "compte"), pidx, aidx, tg.itertuples(index=False))
    lk = E.loc[E["type"] == "lien_vers", ["src", "dst"]].assign(dst=lambda d: d["dst"].str.removeprefix("dom:"))
    put(("post", "lien_vers", "domaine"), pidx, didx, lk.itertuples(index=False))
    put(("post", "contient", "media"), pidx, midx, media[["post_id", "media_id"]].itertuples(index=False))
    if (Path(vision) / "doublons.parquet").exists():
        dd = pd.read_parquet(Path(vision) / "doublons.parquet")
        put(("media", "identique", "media"), midx, midx, dd.loc[dd["identiques"], ["media_a", "media_b"]].itertuples(index=False))
    if (Path(textdup) / "paires.parquet").exists():
        tp = pd.read_parquet(Path(textdup) / "paires.parquet")
        put(("post", "meme_texte", "post"), pidx, pidx, tp[["post_a", "post_b"]].itertuples(index=False))
    co = coordination(posts)
    put(("compte", "coordonne", "compte"), aidx, aidx, co[["compte_a", "compte_b"]].itertuples(index=False))
    data = T.ToUndirected()(data)  # liens inverses : l'information circule dans les deux sens

    torch.save(data, out / "hetero.pt")
    acc[["account_id", "handle"]].to_parquet(out / "index_comptes.parquet", index=False)
    (out / "familles.json").write_text(json.dumps(fam, ensure_ascii=False, indent=1), encoding="utf-8")
    kpi = {"noeuds": {t: int(data[t].num_nodes) for t in data.node_types},
           "liens": {"·".join(k): int(v.size(1)) for k, v in data.edge_index_dict.items() if not k[1].startswith("rev_")},
           "paires_coordonnees": int(len(co)),
           "caracteristiques_compte_par_famille": pd.Series(fam).value_counts().to_dict()}
    (out / "kpi.json").write_text(json.dumps(kpi, ensure_ascii=False, indent=2), encoding="utf-8")
    return data, kpi


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--comptes", default="sorties/sortie_ref_v2/comptes.csv")
    ap.add_argument("--signature", default="signatures/matriochka_v3.yaml")
    a = ap.parse_args()
    _, kpi = build(comptes_csv=a.comptes, signature=a.signature)
    print(json.dumps(kpi, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

"""Banc d'essai des empreintes d'images, sur de VRAIES images clés de nos données.

Question : si un compte republie un média légèrement modifié (recadré, recompressé, réduit, avec un bandeau
ajouté), chaque méthode le retrouve-t-elle ? Et déclare-t-elle des « doublons » qui n'en sont pas ?

  - requêtes : images clés des médias de comptes CONFIRMÉS (campagne) + un échantillon d'autres images ;
  - transformations : recadrage central 70 %, JPEG qualité 25, réduction 50 %, bandeau noir 15 % ;
  - rappel@1 : la plus proche image de la base est-elle l'original ?
  - faux doublons : on ignore l'original ; la plus proche image d'un AUTRE média passe-t-elle le seuil alors
    que son contenu est DIFFÉRENT de l'original (ni PDQ ≤ 31, ni cosinus DINOv2 ≥ 0,85 avec l'original) ?
    Attention : 35,6 % de nos images clés ont une copie exacte dans un autre média (vraies republications) ;
    une première version de ce banc les comptait à tort comme des erreurs.
Méthodes comparées : pHash 64 bits (ancienne méthode, seuil 8), PDQ (seuil 31), DINOv2-S (cosinus 0,93).

Les transformations s'appliquent à de vraies images : ce n'est pas une donnée inventée, c'est un test de
robustesse sur des données réelles.

    python -m moitrack.vision.bench --n 200
"""
from __future__ import annotations

import argparse
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

OUT = Path("data/vision")
SEUILS = {"pHash (ancien)": 8, "PDQ": 31, "DINOv2": 0.93}


def transforms() -> dict:
    def crop(im):
        w, h = im.size
        return im.crop((int(w * .15), int(h * .15), int(w * .85), int(h * .85)))

    def jpeg(im):
        b = io.BytesIO()
        im.save(b, "JPEG", quality=25)
        return Image.open(io.BytesIO(b.getvalue())).convert("RGB")

    def small(im):
        return im.resize((max(im.width // 2, 32), max(im.height // 2, 32)))

    def banner(im):
        a = np.asarray(im).copy()
        a[: int(a.shape[0] * .15)] = 0
        return Image.fromarray(a)
    return {"recadrage 70 %": crop, "JPEG q25": jpeg, "réduction 50 %": small, "bandeau 15 %": banner}


def run(n: int = 200, seed: int = 0, store: str = "data/store", labels: str = "verite_terrain/labels_analyste.csv") -> dict:
    import imagehash
    from .embed import Dino, pdq, pdq_distance
    kf = pd.read_parquet(OUT / "keyframes.parquet")
    emb = np.load(OUT / "dinov2.npy")
    kf = kf[kf["pdq_qualite"] >= 50].copy()
    emb = emb[kf.index]
    kf = kf.reset_index(drop=True)
    media, accounts = pd.read_parquet(Path(store) / "media.parquet"), pd.read_parquet(Path(store) / "accounts.parquet")
    confirmed = set(accounts.loc[pd.to_numeric(accounts["label"], errors="coerce") == 1, "account_id"])
    if Path(labels).exists():
        lab = pd.read_csv(labels)
        confirmed |= set(accounts.set_index("handle")["account_id"].reindex(lab.loc[lab["label"] == 1, "handle"]).dropna())
    owner = media.drop_duplicates("media_id").set_index("media_id")["account_id"]
    camp = kf.index[kf["media_id"].map(owner).isin(confirmed)]
    rng = np.random.default_rng(seed)
    others = rng.choice(np.setdiff1d(kf.index, camp), size=min(n, len(kf) - len(camp)), replace=False)
    queries = np.concatenate([camp.to_numpy(), others])
    ph = [imagehash.phash(Image.open(p).convert("RGB")) for p in kf["path"]]
    bits = np.stack([np.unpackbits(np.frombuffer(bytes.fromhex(h), np.uint8)) for h in kf["pdq"]]).astype(bool)
    dino = Dino()
    media_of = kf["media_id"].to_numpy()

    def different(a: int, b: int) -> bool:
        """Contenus réellement différents (et pas une republication du même média)."""
        return media_of[a] != media_of[b] and int((bits[a] ^ bits[b]).sum()) > 31 and float(emb[a] @ emb[b]) < 0.85
    res = {m: {t: {"retrouves": 0, "faux_doublons": 0} for t in transforms()} for m in SEUILS}
    for q in queries:
        im = Image.open(kf.at[q, "path"]).convert("RGB")
        for tname, f in transforms().items():
            ti = f(im)
            # pHash
            tph = imagehash.phash(ti)
            dist = np.array([tph - h for h in ph])
            order = np.argsort(dist)
            res["pHash (ancien)"][tname]["retrouves"] += int(order[0] == q or dist[q] == dist[order[0]] or not different(q, order[0]))
            alt = order[1] if order[0] == q else order[0]
            res["pHash (ancien)"][tname]["faux_doublons"] += int(dist[alt] <= SEUILS["pHash (ancien)"] and different(q, alt))
            # PDQ
            h, _ = pdq(np.asarray(ti))
            hb = np.unpackbits(np.frombuffer(bytes.fromhex(h), np.uint8)).astype(bool)
            dist = (bits ^ hb).sum(axis=1)
            order = np.argsort(dist)
            res["PDQ"][tname]["retrouves"] += int(order[0] == q or dist[q] == dist[order[0]] or not different(q, order[0]))
            alt = order[1] if order[0] == q else order[0]
            res["PDQ"][tname]["faux_doublons"] += int(dist[alt] <= SEUILS["PDQ"] and different(q, alt))
            # DINOv2
            v = dino([ti])[0]
            sim = emb @ v
            order = np.argsort(-sim)
            res["DINOv2"][tname]["retrouves"] += int(order[0] == q or sim[q] == sim[order[0]] or not different(q, order[0]))
            alt = order[1] if order[0] == q else order[0]
            res["DINOv2"][tname]["faux_doublons"] += int(sim[alt] >= SEUILS["DINOv2"] and different(q, alt))
    nq = len(queries)
    table = {m: {t: {"rappel@1": round(v["retrouves"] / nq, 3), "faux_doublons": round(v["faux_doublons"] / nq, 3)}
                 for t, v in d.items()} for m, d in res.items()}
    out = {"requetes": int(nq), "dont_campagne": int(len(camp)), "base": int(len(kf)), "resultats": table}
    (OUT / "banc_doublons.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def to_markdown(r: dict) -> str:
    ts = list(next(iter(r["resultats"].values())))
    lines = [f"Banc doublons : {r['requetes']} requêtes réelles (dont {r['dont_campagne']} de la campagne), base de "
             f"{r['base']} images clés.", "", "| Méthode | " + " | ".join(f"{t} : rappel@1 / faux doublons" for t in ts) + " |",
             "|---" * (len(ts) + 1) + "|"]
    for m, d in r["resultats"].items():
        lines.append(f"| {m} | " + " | ".join(f"{d[t]['rappel@1']} / {d[t]['faux_doublons']}" for t in ts) + " |")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=200)
    a = ap.parse_args()
    print(to_markdown(run(a.n)))


if __name__ == "__main__":
    main()

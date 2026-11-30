"""Téléchargement des médias, reprenable, sans doublon, par ordre de priorité.

Chaque média (identifié par `media_id`, cf. schema.py) est téléchargé une seule fois dans
`data/media/<media_id>.<ext>` ; le journal `data/media/manifest.jsonl` garde pour chacun : chemin,
taille, empreinte SHA-256 (le même fichier publié par deux comptes a la même empreinte), état, erreur.
Une interruption ne perd rien : on reprend là où on s'était arrêté.

Ordre de priorité : (0) médias des comptes étiquetés / posts signalés par un expert ; (1) médias des
comptes classés suspects (fichier comptes.csv, colonne score) ; (2) le reste.

    python -m moitrack.media.store --store data/store --priorite sorties/sortie_ref_v2/comptes.csv --max 2000
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

MANIFEST = "manifest.jsonl"


def _ext(url: str, kind: str) -> str:
    path = url.split("?")[0].lower()
    for e in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".m3u8"):
        if path.endswith(e):
            return e
    return ".mp4" if kind in ("video", "gif") else ".jpg"


def safe_name(media_id: str) -> str:
    return media_id.replace(":", "_")


def read_manifest(media_dir: Path) -> dict[str, dict]:
    p = media_dir / MANIFEST
    out = {}
    if p.exists():
        for line in p.open(encoding="utf-8"):
            try:
                r = json.loads(line)
                out[r["media_id"]] = r
            except json.JSONDecodeError:
                continue
    return out


def prioritize(media: pd.DataFrame, posts: pd.DataFrame, accounts: pd.DataFrame,
               scores: pd.DataFrame | None = None) -> pd.DataFrame:
    """Une ligne par média unique, triée par priorité (0 = le plus important)."""
    m = media.drop_duplicates("media_id").copy()
    labelled = set(accounts.loc[accounts["label"].notna(), "account_id"]) if "label" in accounts else set()
    flagged = set(posts.loc[posts["role"] == "signale_par_expert", "post_id"])
    prio = pd.Series(2, index=m.index)
    if scores is not None and len(scores):
        suspects = set(scores.loc[pd.to_numeric(scores["score"], errors="coerce") >= 0.3, "did"])
        prio[m["account_id"].isin(suspects)] = 1
    prio[m["account_id"].isin(labelled) | m["post_id"].isin(flagged)] = 0
    m["priorite"] = prio
    kind_order = m["kind"].map({"video": 0, "photo": 1, "gif": 2}).fillna(3)
    return m.assign(_k=kind_order).sort_values(["priorite", "_k"]).drop(columns="_k")


def download(todo: pd.DataFrame, media_dir: str | Path, max_n: int | None = None, pause_s: float = 0.2,
             session: requests.Session | None = None) -> dict:
    media_dir = Path(media_dir)
    media_dir.mkdir(parents=True, exist_ok=True)
    done = read_manifest(media_dir)
    s = session or requests.Session()
    s.headers.setdefault("User-Agent", "moitrack-research/0.1")
    stats = {"deja_presents": 0, "telecharges": 0, "echecs": 0, "non_supportes": 0, "octets": 0}
    n = 0
    with (media_dir / MANIFEST).open("a", encoding="utf-8") as log:
        for r in todo.itertuples():
            if max_n is not None and n >= max_n:
                break
            if r.media_id in done and done[r.media_id].get("etat") == "ok":
                stats["deja_presents"] += 1
                continue
            n += 1
            ext = _ext(r.url, r.kind)
            rec = {"media_id": r.media_id, "kind": r.kind, "url": r.url,
                   "at": datetime.now(timezone.utc).isoformat()}
            if str(r.url).startswith("tg://"):  # média Telegram : téléchargé par le collecteur (budget Telegram)
                rec.update(etat="telegram", path=None)
                stats["non_supportes"] += 1
            elif ext == ".m3u8":  # flux vidéo segmenté (Bluesky) : lu directement par PyAV à l'extraction
                rec.update(etat="flux", path=r.url)
                stats["non_supportes"] += 1
            else:
                try:
                    resp = None
                    for attempt in range(3):
                        resp = s.get(r.url, timeout=60)
                        if resp.status_code in (429, 500, 502, 503):
                            time.sleep(3 * (attempt + 1))
                            continue
                        break
                    resp.raise_for_status()
                    path = media_dir / f"{safe_name(r.media_id)}{ext}"
                    path.write_bytes(resp.content)
                    rec.update(etat="ok", path=str(path), octets=len(resp.content),
                               sha256=hashlib.sha256(resp.content).hexdigest())
                    stats["telecharges"] += 1
                    stats["octets"] += len(resp.content)
                except Exception as ex:
                    rec.update(etat="echec", erreur=f"{type(ex).__name__}: {ex}"[:300])
                    stats["echecs"] += 1
                time.sleep(pause_s)
            log.write(json.dumps(rec, ensure_ascii=False) + "\n")
            log.flush()
    return stats


def coverage(media: pd.DataFrame, media_dir: str | Path) -> dict:
    done = read_manifest(Path(media_dir))
    u = media.drop_duplicates("media_id")
    ok = u["media_id"].map(lambda m: done.get(m, {}).get("etat") == "ok")
    return {"medias_uniques": int(len(u)), "telecharges": int(ok.sum()),
            "couverture": round(float(ok.mean()), 3) if len(u) else None,
            "par_type": {k: f"{int(ok[u['kind'] == k].sum())}/{int((u['kind'] == k).sum())}"
                         for k in sorted(u["kind"].dropna().unique())},
            "echecs": int(sum(1 for v in done.values() if v.get("etat") == "echec"))}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", default="data/store")
    ap.add_argument("--media-dir", default="data/media")
    ap.add_argument("--priorite", help="comptes.csv (colonnes did, score) pour passer les suspects en premier")
    ap.add_argument("--max", type=int, default=None)
    a = ap.parse_args()
    st = Path(a.store)
    media, posts, accounts = (pd.read_parquet(st / f"{t}.parquet") for t in ("media", "posts", "accounts"))
    scores = pd.read_csv(a.priorite) if a.priorite else None
    todo = prioritize(media, posts, accounts, scores)
    print("à faire par priorité :", todo["priorite"].value_counts().sort_index().to_dict())
    stats = download(todo, a.media_dir, a.max)
    print("passage :", stats)
    print("couverture :", json.dumps(coverage(media, a.media_dir), ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Collecte Tumblr (phase 2), API v2 officielle avec la clé d'application de l'utilisateur.

Prudence (cf. base.py) : ≤ 1 requête / 8 s, ≤ 1 500 / jour (limite officielle : 1 000 / h, 5 000 / jour).
Collecte : posts par TAG (ex. « glucksmann »), en remontant le temps jusqu'à la date de début, puis infos des
blogs auteurs (le TITRE du blog compte : Antibot4Navalny, 6 nov. 2026 : comptes jetables nommés « Sans titre »).
Sortie : JSONL brut (« platform »: « tumblr »), lu par normalize.py.

Constat du 30 nov. 2026 : les blogs de l'opération sont SUPPRIMÉS en quelques jours (les 5 blogs montrés par
Antibot4Navalny le 10 nov., x.com/i/status/2119949260137566214, renvoient tous 404 ; aucun n'est archivé sur
archive.org) et leurs tags disparaissent avec eux. D'où le mode « experts » : les noms de blogs sont lus (OCR)
dans les captures d'écran que les experts publient sur X, confirmés par l'API, et collectés tout de suite
(+ 1 saut vers les blogs repartagés). À relancer juste après chaque collecte X des comptes experts.

    python -m moitrack.collectors.tumblr --tag glucksmann --depuis 2026-11-15
    python -m moitrack.collectors.tumblr --depuis-experts --store data/store --depuis 2026-11-01
    python -m moitrack.collectors.tumblr --blog nomdublog --depuis 2026-11-01
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .base import BudgetEpuise, RateLimiter, backoff_or_stop, read_access


class Tumblr:
    def __init__(self):
        import pytumblr
        self.client = pytumblr.TumblrRestClient(read_access()["tumblr_consumer_key"])
        self.rl = RateLimiter("tumblr")

    def call(self, fn, *args, **kw):
        for _ in range(3):
            self.rl.wait()
            r = fn(*args, **kw)
            if isinstance(r, dict) and (r.get("meta") or {}).get("status") == 429:
                backoff_or_stop("tumblr", 3600)   # limite horaire : on arrête (attente > 5 min)
                continue
            return r
        raise BudgetEpuise("tumblr : trop de refus 429 de suite")

    def tagged(self, tag: str, since_ts: int, max_posts: int = 500) -> list[dict]:
        out, before = [], int(datetime.now(timezone.utc).timestamp())
        while len(out) < max_posts:
            page = self.call(self.client.tagged, tag, before=before)
            if not isinstance(page, list) or not page:
                break
            out += [p for p in page if p.get("timestamp", 0) >= since_ts]
            oldest = min(p.get("timestamp", before) for p in page)
            if oldest < since_ts or oldest >= before:
                break
            before = oldest
        return out[:max_posts]

    def blog(self, name: str) -> dict:
        r = self.call(self.client.blog_info, name)
        if (r or {}).get("blog"):
            return r["blog"]
        return {"name": name, "introuvable": True, "statut": ((r or {}).get("meta") or {}).get("status")}

    def blog_posts(self, name: str, since_ts: int, max_posts: int = 200) -> list[dict]:
        out, offset = [], 0
        while len(out) < max_posts:
            r = self.call(self.client.posts, name, offset=offset, limit=20, reblog_info=True, notes_info=False)
            page = (r or {}).get("posts") or []
            if not page:
                break
            out += [p for p in page if p.get("timestamp", 0) >= since_ts]
            if min(p.get("timestamp", 0) for p in page) < since_ts:
                break
            offset += len(page)
        return out[:max_posts]


def reblog_sources(p: dict) -> set[str]:
    """Blogs dont un post est repartagé (repartage = lien de coordination possible entre blogs)."""
    names = {p.get("reblogged_from_name"), p.get("reblogged_root_name")}
    names |= {(t.get("blog") or {}).get("name") for t in p.get("trail") or []}
    return {n for n in names if n and n != p.get("blog_name")}


# Nom de blog Tumblr : lettres minuscules, chiffres, tirets, sans espace. Dans l'interface Tumblr, le nom du
# blog est sur la MÊME LIGNE que le bouton « Follow », à sa gauche : c'est ce qu'on cherche dans les boîtes de
# l'OCR (un mot quelconque de la capture n'est jamais retenu). L'API confirme ensuite que le blog existe.
_NOM = re.compile(r"^[a-z0-9][a-z0-9-]{2,31}$")


def blog_names_from_lines(lines: list[dict], max_gap_px: int = 600) -> list[str]:
    """`lines` = boîtes OCR {text, box: [x0, y0, x1, y1]} ; renvoie les noms placés juste à gauche d'un « Follow »."""
    out = []
    for f in lines:
        if f["text"].strip().lower() not in ("follow", "+ follow", "follow +"):
            continue
        fx0, fy0, _, fy1 = f["box"]
        cy, h = (fy0 + fy1) / 2, max(fy1 - fy0, 1)
        left = [b for b in lines if b is not f and b["box"][2] <= fx0 + 2 and fx0 - b["box"][2] <= max_gap_px
                and abs((b["box"][1] + b["box"][3]) / 2 - cy) <= 0.6 * h]
        if left:
            name = max(left, key=lambda b: b["box"][2])["text"].strip()
            if _NOM.match(name) and name not in out:
                out.append(name)
    return out


def candidates_from_experts(store: Path, experts: set[str], media_dir: Path = Path("data/media"), ocr=None) -> list[dict]:
    """Fils d'experts qui parlent de Tumblr → noms de blogs lus dans LEURS images (+ post source, pour la traçabilité)."""
    import pandas as pd
    from ..media.store import read_manifest
    p = pd.read_parquet(store / "posts.parquet")
    a = pd.read_parquet(store / "accounts.parquet")
    handle = dict(zip(a["account_id"], a["handle"].str.lower()))
    p = p[p["account_id"].map(handle).isin(experts)]
    roots = set(p.loc[p["text"].str.contains("tumblr", case=False, na=False), "post_id"])
    thread = p[p["post_id"].isin(roots) | p["root_post"].isin(roots) | p["reply_to_post"].isin(roots)]
    media = pd.read_parquet(store / "media.parquet")
    media = media[media["post_id"].isin(set(thread["post_id"])) & (media["kind"] == "photo")]
    man = read_manifest(media_dir)
    if ocr is None:
        from ..media.extract import Ocr
        ocr = Ocr(gpu=False)          # quelques images : le processeur suffit, le GPU reste à l'extraction
    import cv2
    out = []
    for m in media.itertuples():
        path = man.get(m.media_id, {}).get("path")
        if man.get(m.media_id, {}).get("etat") == "ok" and path:
            img = cv2.imread(path)
            if img is not None:
                out += [{"blog": n, "post_expert": m.post_id} for n in blog_names_from_lines(ocr.lines(img))]
    return out


def collect_blogs(blogs: list[str], since: str, out_path: Path, hops: int = 1, max_blogs: int = 60,
                  max_posts: int = 200, source: dict | None = None) -> dict:
    """Graines = noms de blogs (signalés par des experts) ; + 1 saut vers les blogs qu'elles repartagent."""
    tb = Tumblr()
    since_ts = int(datetime.fromisoformat(since).replace(tzinfo=timezone.utc).timestamp())
    now = datetime.now(timezone.utc).isoformat()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    stats = {"blogs_vus": 0, "introuvables": 0, "posts": 0, "arret": None}
    queue, seen = [(b, 0) for b in blogs], set()
    with out_path.open("a", encoding="utf-8") as f:
        def write(kind, data, **ctx):
            f.write(json.dumps({"platform": "tumblr", "collected_at": now, "kind": kind, "data": data, **ctx},
                               ensure_ascii=False) + "\n")
            f.flush()
        try:
            while queue and stats["blogs_vus"] < max_blogs:
                name, hop = queue.pop(0)
                if name in seen:
                    continue
                seen.add(name)
                stats["blogs_vus"] += 1
                info = tb.blog(name)
                role = "graine_expert" if hop == 0 else "voisin_repartage"
                write("profile", info, role=role, **({"source": (source or {}).get(name)} if source else {}))
                if info.get("introuvable"):
                    stats["introuvables"] += 1
                    continue
                for p in tb.blog_posts(name, since_ts, max_posts):
                    write("post", p, role=role)
                    stats["posts"] += 1
                    if hop < hops:
                        queue += [(n, hop + 1) for n in reblog_sources(p) if n not in seen]
        except BudgetEpuise as ex:
            stats["arret"] = str(ex)
    return stats


def collect(tags: list[str], since: str, out_path: Path, max_posts: int = 500) -> dict:
    tb = Tumblr()
    since_ts = int(datetime.fromisoformat(since).replace(tzinfo=timezone.utc).timestamp())
    now = datetime.now(timezone.utc).isoformat()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    seen, blogs = set(), set()
    stats = {"tags": len(tags), "posts": 0, "blogs": 0, "arret": None}
    with out_path.open("a", encoding="utf-8") as f:
        def write(kind, data, **ctx):
            f.write(json.dumps({"platform": "tumblr", "collected_at": now, "kind": kind, "data": data, **ctx},
                               ensure_ascii=False) + "\n")
            f.flush()
        try:
            for t in tags:
                for p in tb.tagged(t, since_ts, max_posts):
                    if p.get("id_string") in seen:
                        continue
                    seen.add(p.get("id_string"))
                    blogs.add(p.get("blog_name"))
                    write("post", p, role="tag", query=t)
                    stats["posts"] += 1
            for b in sorted(x for x in blogs if x):
                write("profile", tb.blog(b))
                stats["blogs"] += 1
        except BudgetEpuise as ex:
            stats["arret"] = str(ex)
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tag", action="append", help="recherche par tag")
    ap.add_argument("--blog", action="append", help="graine : nom de blog")
    ap.add_argument("--depuis-experts", action="store_true",
                    help="graines = noms de blogs lus dans les captures d'écran des experts (posts X sur Tumblr)")
    ap.add_argument("--experts", default="antibot4navalny")
    ap.add_argument("--store", default="data/store")
    ap.add_argument("--media-dir", default="data/media")
    ap.add_argument("--depuis", required=True)
    ap.add_argument("--out", default="data/raw_tumblr.jsonl")
    ap.add_argument("--max", type=int, default=500)
    a = ap.parse_args()
    if a.tag:
        print(json.dumps(collect(a.tag, a.depuis, Path(a.out), a.max), ensure_ascii=False))
    blogs, source = list(a.blog or []), {}
    if a.depuis_experts:
        cands = candidates_from_experts(Path(a.store), set(a.experts.lower().split(",")), Path(a.media_dir))
        source = {c["blog"]: c["post_expert"] for c in cands}
        blogs += list(source)
        print(f"{len(source)} nom(s) de blog lus dans les captures des experts : {', '.join(source)}")
    if blogs:
        print(json.dumps(collect_blogs(blogs, a.depuis, Path(a.out), source=source or None), ensure_ascii=False))


if __name__ == "__main__":
    main()

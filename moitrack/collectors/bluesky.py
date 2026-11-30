"""Collecte Bluesky (phase 2) avec le compte de l'utilisateur (mot de passe D'APPLICATION).

Prudence (cf. base.py) : une seule connexion, la session est sauvegardée dans `config/bluesky.session`
(fichier local, secret) et réutilisée ; ≤ 1 requête / s ; arrêt si Bluesky répond 429 avec une longue attente.
Collecte : recherche de posts (mots-clés de la campagne, période), puis profils des auteurs, réponses et
citations des posts trouvés avec média. Sortie : JSONL brut (« platform »: « bluesky »), lu par normalize.py.

    python -m moitrack.collectors.bluesky --requete "Glucksmann" --depuis 2026-11-15 --jusqu-a 2026-12-01
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from .base import BudgetEpuise, RateLimiter, backoff_or_stop, read_access

SESSION = Path("config/bluesky.session")


def to_dict(model) -> dict:
    """Vue atproto → dict JSON (avec les clés « $type » attendues par normalize.py)."""
    return json.loads(model.model_dump_json(by_alias=True, exclude_none=True))


class Bsky:
    def __init__(self):
        from atproto import Client, SessionEvent
        self.rl = RateLimiter("bluesky")
        self.client = Client()

        def save(event, session):
            if event in (SessionEvent.CREATE, SessionEvent.REFRESH):
                SESSION.write_text(self.client.export_session_string(), encoding="utf-8")
        self.client.on_session_change(save)
        if SESSION.exists():
            self.rl.wait()
            self.client.login(session_string=SESSION.read_text(encoding="utf-8"))
        else:
            acc = read_access()
            self.rl.wait()
            self.client.login(acc["bluesky_identifiant"], acc["bluesky_mot_de_passe_app"])
            SESSION.write_text(self.client.export_session_string(), encoding="utf-8")

    def call(self, fn, params: dict):
        from atproto_client.exceptions import RequestException
        for _ in range(3):
            self.rl.wait()
            try:
                return fn(params=params)
            except RequestException as ex:
                resp = getattr(ex, "response", None)
                if resp is not None and resp.status_code == 429:
                    reset = resp.headers.get("ratelimit-reset") if resp.headers else None
                    wait = max(float(reset) - datetime.now(timezone.utc).timestamp(), 60) if reset else 60
                    backoff_or_stop("bluesky", wait)
                    continue
                raise
        raise BudgetEpuise("bluesky : trop de refus 429 de suite")

    def search(self, q: str, since: str, until: str, max_posts: int = 500) -> list:
        out, cursor = [], None
        while len(out) < max_posts:
            p = {"q": q, "since": f"{since}T00:00:00Z", "until": f"{until}T00:00:00Z", "limit": 100, "sort": "latest"}
            if cursor:
                p["cursor"] = cursor
            r = self.call(self.client.app.bsky.feed.search_posts, p)
            out += r.posts
            cursor = r.cursor
            if not cursor or not r.posts:
                break
        return out[:max_posts]

    def profiles(self, actors: list[str]) -> list:
        out = []
        for i in range(0, len(actors), 25):
            out += self.call(self.client.app.bsky.actor.get_profiles, {"actors": actors[i:i + 25]}).profiles
        return out

    def quotes(self, uri: str, max_n: int = 100) -> list:
        return self.call(self.client.app.bsky.feed.get_quotes, {"uri": uri, "limit": min(max_n, 100)}).posts

    def replies(self, uri: str) -> list:
        th = self.call(self.client.app.bsky.feed.get_post_thread, {"uri": uri, "depth": 1, "parent_height": 0}).thread
        return [r.post for r in (getattr(th, "replies", None) or []) if getattr(r, "post", None)]


def has_media(post: dict) -> bool:
    t = ((post.get("embed") or {}).get("$type") or "")
    return any(k in t for k in ("images", "video", "recordWithMedia"))


def collect(queries: list[str], since: str, until: str, out_path: Path, max_posts: int = 500,
            expand: bool = True) -> dict:
    bs = Bsky()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    seen, authors = set(), set()
    stats = {"requetes": len(queries), "posts": 0, "reponses_citations": 0, "profils": 0, "arret": None}
    with out_path.open("a", encoding="utf-8") as f:
        def write(kind, data, **ctx):
            f.write(json.dumps({"platform": "bluesky", "collected_at": now, "kind": kind, "data": data, **ctx},
                               ensure_ascii=False) + "\n")
            f.flush()
        try:
            for q in queries:
                for p in bs.search(q, since, until, max_posts):
                    d = to_dict(p)
                    if d["uri"] in seen:
                        continue
                    seen.add(d["uri"])
                    authors.add(d["author"]["did"])
                    write("post", d, role="recherche", query=q)
                    stats["posts"] += 1
                    if expand and has_media(d):  # les posts avec média : qui les relaie ?
                        for rel, fn in (("reponse_a_suspect", bs.replies), ("cite", bs.quotes)):
                            for r in fn(d["uri"]):
                                rd = to_dict(r)
                                if rd["uri"] not in seen:
                                    seen.add(rd["uri"])
                                    authors.add(rd["author"]["did"])
                                    write("post", rd, role=rel, parent=d["uri"])
                                    stats["reponses_citations"] += 1
            for pr in bs.profiles(sorted(authors)):
                write("profile", to_dict(pr))
                stats["profils"] += 1
        except BudgetEpuise as ex:
            stats["arret"] = str(ex)
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--requete", action="append", required=True)
    ap.add_argument("--depuis", required=True)
    ap.add_argument("--jusqu-a", dest="jusqua", required=True)
    ap.add_argument("--out", default="data/raw_bluesky.jsonl")
    ap.add_argument("--max", type=int, default=500)
    ap.add_argument("--sans-expansion", action="store_true")
    a = ap.parse_args()
    print(json.dumps(collect(a.requete, a.depuis, a.jusqua, Path(a.out), a.max, not a.sans_expansion),
                     ensure_ascii=False))


if __name__ == "__main__":
    main()

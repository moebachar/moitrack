"""Collecte Bluesky autour d'une liste de comptes cibles (médias, fact-checkers).

À lancer sur ta machine (l'API publique de Bluesky ne demande pas de compte pour ces appels) :

    python -m moitrack.collect_bluesky --targets targets/cibles.txt --days 14 --out data/raw.jsonl

Pour chaque cible : ses posts récents, puis les réponses et citations de chaque post,
puis les posts cités dans ces réponses (les « semeurs » potentiels), puis les profils
de tous les auteurs. Tout est écrit tel quel (JSON brut) dans un fichier JSONL.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

API = "https://public.api.bsky.app/xrpc/"
PAUSE_S = 0.25


def _get(method: str, params: dict, retries: int = 4) -> dict:
    for attempt in range(retries):
        r = requests.get(API + method, params=params, timeout=30)
        if r.status_code == 429:  # limite de débit : on attend et on réessaie
            time.sleep(5 * (attempt + 1))
            continue
        if r.status_code >= 500:
            time.sleep(2 * (attempt + 1))
            continue
        r.raise_for_status()
        time.sleep(PAUSE_S)
        return r.json()
    raise RuntimeError(f"Échec répété sur {method} {params}")


def _parse_time(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def author_posts(actor: str, since: datetime) -> list[dict]:
    """Posts (hors réponses) d'un compte depuis `since`."""
    out, cursor = [], None
    while True:
        params = {"actor": actor, "limit": 100, "filter": "posts_no_replies"}
        if cursor:
            params["cursor"] = cursor
        data = _get("app.bsky.feed.getAuthorFeed", params)
        stop = False
        for item in data.get("feed", []):
            post = item["post"]
            if item.get("reason"):  # repost par la cible : on l'ignore
                continue
            if _parse_time(post["record"]["createdAt"]) < since:
                stop = True
                break
            out.append(post)
        cursor = data.get("cursor")
        if stop or not cursor:
            return out


def replies(uri: str) -> list[dict]:
    """Réponses directes à un post."""
    data = _get("app.bsky.feed.getPostThread", {"uri": uri, "depth": 1, "parentHeight": 0})
    thread = data.get("thread", {})
    return [r["post"] for r in thread.get("replies", []) if r.get("post")]


def quotes(uri: str) -> list[dict]:
    """Posts qui citent un post."""
    out, cursor = [], None
    while True:
        params = {"uri": uri, "limit": 100}
        if cursor:
            params["cursor"] = cursor
        data = _get("app.bsky.feed.getQuotes", params)
        out.extend(data.get("posts", []))
        cursor = data.get("cursor")
        if not cursor or not data.get("posts"):
            return out


def posts_by_uri(uris: list[str]) -> list[dict]:
    out = []
    for i in range(0, len(uris), 25):
        out.extend(_get("app.bsky.feed.getPosts", {"uris": uris[i:i + 25]}).get("posts", []))
    return out


def profiles(actors: list[str]) -> list[dict]:
    out = []
    for i in range(0, len(actors), 25):
        out.extend(_get("app.bsky.actor.getProfiles", {"actors": actors[i:i + 25]}).get("profiles", []))
    return out


def quoted_uri(post: dict) -> str | None:
    emb = post.get("record", {}).get("embed") or {}
    t = emb.get("$type", "")
    if t == "app.bsky.embed.record":
        return emb.get("record", {}).get("uri")
    if t == "app.bsky.embed.recordWithMedia":
        return emb.get("record", {}).get("record", {}).get("uri")
    return None


def collect(targets: list[str], days: int, out_path: Path) -> None:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    seen, authors = set(), set()

    with out_path.open("w", encoding="utf-8") as f:
        def write(kind: str, data: dict, **ctx):
            f.write(json.dumps({"kind": kind, "data": data, **ctx}, ensure_ascii=False) + "\n")

        target_profiles = profiles(targets)
        for p in target_profiles:
            write("profile", p, is_target=True)
            authors.add(p["did"])

        for tp in target_profiles:
            print(f"[cible] {tp['handle']}")
            for post in author_posts(tp["did"], since):
                if post["uri"] in seen:
                    continue
                seen.add(post["uri"])
                write("post", post, target_did=tp["did"], role="target_post")
                for rel, fetch in (("reply", replies), ("quote", quotes)):
                    for r in fetch(post["uri"]):
                        if r["uri"] in seen:
                            continue
                        seen.add(r["uri"])
                        authors.add(r["author"]["did"])
                        write("post", r, target_did=tp["did"], role=rel, target_post_uri=post["uri"])

        # posts cités dans les réponses : semeurs potentiels
        # (on relit le fichier pour récupérer les URI citées)
    cited = set()
    for line in out_path.open(encoding="utf-8"):
        rec = json.loads(line)
        if rec["kind"] == "post" and rec.get("role") in ("reply", "quote"):
            q = quoted_uri(rec["data"])
            if q and q not in seen:
                cited.add(q)
    with out_path.open("a", encoding="utf-8") as f:
        for p in posts_by_uri(sorted(cited)):
            seen.add(p["uri"])
            authors.add(p["author"]["did"])
            f.write(json.dumps({"kind": "post", "data": p, "role": "cited"}, ensure_ascii=False) + "\n")
        known = {json.loads(l)["data"]["did"] for l in out_path.open(encoding="utf-8")
                 if json.loads(l)["kind"] == "profile"}
        for p in profiles(sorted(authors - known)):
            f.write(json.dumps({"kind": "profile", "data": p}, ensure_ascii=False) + "\n")
    print(f"Terminé : {len(seen)} posts, {len(authors)} comptes → {out_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--targets", required=True, help="fichier texte : un handle Bluesky par ligne")
    ap.add_argument("--days", type=int, default=14, help="profondeur de collecte en jours")
    ap.add_argument("--out", default="data/raw.jsonl")
    a = ap.parse_args()
    targets = [l.strip() for l in Path(a.targets).read_text(encoding="utf-8").splitlines()
               if l.strip() and not l.startswith("#")]
    collect(targets, a.days, Path(a.out))


if __name__ == "__main__":
    main()

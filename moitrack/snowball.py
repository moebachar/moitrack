"""Collecte « boule de neige » sur X autour de comptes déjà connus pour appartenir à un MOI.

Pourquoi : la recherche X par mots-clés semble écarter les comptes de bots (cf.
verite_terrain/premiers_cas_reels_nov2026.md §3). On part donc de graines sûres et on tire le fil.

Graines :
  1. des comptes connus (CSV handle,source : comptes VIGINUM, posts désignés par un expert…) ;
  2. des posts SIGNALÉS PAR DES EXPERTS : quand un expert (ex. @antibot4navalny) répond dans une
     conversation, le post à l'origine de cette conversation devient une graine faible.
     C'est un indice, pas une preuve : l'expert peut aussi répondre à une personne ordinaire.

Pour chaque compte suspect, dans la limite d'un budget :
  - son historique récent (posts + réponses) → sert aussi au signe « réveil brutal » ;
  - les réponses à ses posts vidéo/image de la période → comptes qui l'amplifient ;
  - les comptes auxquels il répond ou qu'il cite → on continue avec eux s'ils ne sont pas de gros comptes.
Les comptes tagués par un post suspect avec média sont enregistrés comme CIBLES (médias, personnes visées).

    python -m moitrack.snowball --seeds verite_terrain/graines_x.csv --targets targets/cibles_x.txt \
        --experts antibot4navalny --since 2026-11-19 --until 2026-11-27 --out data/raw_x_boule.jsonl
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import heapq
import itertools
import json
from datetime import datetime, timezone
from pathlib import Path

GROS_COMPTE = 20_000  # abonnés : au-delà, on n'étend pas la boule de neige (médias, personnalités)


def _js(model) -> dict:
    return json.loads(model.json())


def has_media(tw: dict) -> bool:
    m = tw.get("media") or {}
    return bool(m.get("videos") or m.get("photos") or m.get("animated"))


def in_window(tw: dict, since: str, until: str) -> bool:
    return since <= str(tw["date"])[:10] < until


class Store:
    """Écrit le JSONL au fil de l'eau ; un profil est réécrit quand on apprend quelque chose de nouveau."""

    def __init__(self, f):
        self.f = f
        self.now = datetime.now(timezone.utc).isoformat()
        self.posts: set[str] = set()
        self.written: set[str] = set()
        self.meta: dict[str, dict] = {}      # uid -> étiquettes / cible
        self.followers: dict[str, int] = {}
        self.handles: dict[str, str] = {}
        self.targets: set[str] = set()
        self.profiles: dict[str, dict] = {}

    def _write(self, rec: dict) -> None:
        self.f.write(json.dumps({"platform": "x", "collected_at": self.now, **rec}, ensure_ascii=False) + "\n")
        self.f.flush()

    def user(self, u: dict, **ctx) -> None:
        uid = u["id_str"]
        self.handles[uid] = u["username"]
        self.followers[uid] = u.get("followersCount", 0)
        self.profiles[uid] = u
        if uid in self.written and not ctx:
            return
        self.meta.setdefault(uid, {}).update(ctx)
        self.written.add(uid)
        self._write({"kind": "profile", "data": u, **self.meta[uid]})

    def target(self, ref: dict, source: str) -> None:
        if ref["id_str"] in self.targets:
            return
        self.targets.add(ref["id_str"])
        self._write({"kind": "target", "data": {"id_str": ref["id_str"], "username": ref.get("username")},
                     "target_source": source})

    def post(self, tw: dict, role: str, **ctx) -> bool:
        if tw["id_str"] in self.posts:
            return False
        self.posts.add(tw["id_str"])
        self.user(tw["user"])
        self._write({"kind": "post", "data": tw, "role": role, **ctx})
        if tw.get("quotedTweet"):
            self.post(tw["quotedTweet"], "cited")
        return True


def priority(u: dict | None, replied_to_suspect: bool, since: str) -> int:
    """Suspicion rapide, sur le profil seul, pour explorer d'abord les comptes les plus suspects
    (le budget de requêtes X est limité). Plus c'est haut, plus on explore tôt."""
    p = 3 if replied_to_suspect else 0
    if u is None:
        return p
    p += (u.get("followersCount", 0) <= 50) + (u.get("friendsCount", 0) <= 10)
    p += not (u.get("rawDescription") or "").strip()
    p += 2 * (str(u.get("created", ""))[:10] >= since)  # compte créé pendant la période observée
    p -= 3 * (u.get("followersCount", 0) > GROS_COMPTE)
    return p


async def collect(seeds: list[dict], targets: list[str], experts: list[str], since: str, until: str,
                  out_path: Path, db: str, max_accounts: int, max_depth: int, per_account: int) -> None:
    from twscrape import API

    api = API(db)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    expanded: set[str] = set()
    heap: list = []  # (-priorité, ordre, id du compte, profondeur, raison)
    order = itertools.count()

    def push(uid: str, depth: int, why: str, prio: int) -> None:
        heapq.heappush(heap, (-prio, next(order), uid, depth, why))

    with out_path.open("w", encoding="utf-8") as f:
        st = Store(f)

        for h in targets:  # cibles déclarées
            u = await api.user_by_login(h)
            if u:
                st.user(_js(u))
                st.target(_js(u), "targets/cibles_x.txt")

        for s in seeds:  # graines : comptes connus
            u = await api.user_by_login(s["handle"])
            if u is None:
                print(f"[graine] @{s['handle']} introuvable (suspendu ou supprimé)")
                continue
            st.user(_js(u), label=1, label_source=s["source"])
            push(u.id_str, 0, s["source"], 100)

        for e in experts:  # graines : posts signalés par des experts
            q = f"from:{e} filter:replies since:{since} until:{until}"
            n = 0
            async for rep in api.search(q, limit=200):
                d = _js(rep)
                st.post(d, "reponse_expert", query=q)
                root_id = d.get("conversationIdStr")
                if not root_id or root_id == d["id_str"]:
                    continue
                root = await api.tweet_details(int(root_id))
                if root is None or root.user.username.lower() == e.lower():
                    continue
                r = _js(root)
                st.post(r, "signale_par_expert", expert=e, expert_post=d["url"])
                if r["user"]["followersCount"] < GROS_COMPTE and has_media(r):
                    st.user(r["user"], label_weak=1, label_source=f"conversation où répond @{e} : {d['url']}")
                    push(r["user"]["id_str"], 0, f"post signalé par @{e}", 50)
                    n += 1
            print(f"[expert @{e}] {n} graine(s) faible(s)")

        while heap and len(expanded) < max_accounts:  # boule de neige, les plus suspects d'abord
            _, _, uid, depth, why = heapq.heappop(heap)
            if uid in expanded or uid in st.targets:
                continue
            if st.followers.get(uid, 0) > GROS_COMPTE and depth > 0:
                continue
            expanded.add(uid)
            neighbours, n_posts, repliers = set(), 0, set()
            try:
                async for tw in api.user_tweets_and_replies(int(uid), limit=per_account):
                    d = _js(tw)
                    if d.get("retweetedTweet"):
                        continue
                    st.post(d, "historique", depth=depth)
                    n_posts += 1
                    if not in_window(d, since, until):
                        continue
                    for ref in (d.get("inReplyToUser"), (d.get("quotedTweet") or {}).get("user")):
                        if ref and ref.get("id_str") and ref["id_str"] != uid:
                            neighbours.add(ref["id_str"])
                    if has_media(d) and not d.get("inReplyToTweetIdStr"):
                        for m in d.get("mentionedUsers") or []:  # un post semeur tague ses cibles
                            st.target(m, f"tagué par un post suspect : {d['url']}")
                        async for r in api.tweet_replies(int(d["id_str"]), limit=40):
                            rd = _js(r)
                            if rd["user"]["id_str"] != uid:
                                st.post(rd, "reponse_a_suspect", depth=depth + 1, parent_suspect=uid)
                                neighbours.add(rd["user"]["id_str"])
                                repliers.add(rd["user"]["id_str"])
            except Exception as ex:  # compte suspendu, protégé, limite… : on continue
                print(f"  [!] {uid}: {type(ex).__name__} {ex}")
            print(f"[{len(expanded):>3}/{max_accounts}] prof. {depth} @{st.handles.get(uid, uid)} : "
                  f"{n_posts} posts, {len(neighbours)} voisins ({why})")
            if depth + 1 <= max_depth:
                for nid in neighbours - expanded - st.targets:
                    push(nid, depth + 1, f"voisin de @{st.handles.get(uid, uid)}",
                         priority(st.profiles.get(nid), nid in repliers, since))

    print(f"Terminé : {len(st.posts)} posts, {len(st.written)} comptes, {len(expanded)} explorés, "
          f"{len(st.targets)} cibles → {out_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", required=True, help="CSV handle,source")
    ap.add_argument("--targets", default="targets/cibles_x.txt")
    ap.add_argument("--experts", default="antibot4navalny", help="comptes experts, séparés par des virgules")
    ap.add_argument("--since", required=True)
    ap.add_argument("--until", required=True)
    ap.add_argument("--out", default="data/raw_x_boule.jsonl")
    ap.add_argument("--db", default="data/x_accounts.db")
    ap.add_argument("--max-comptes", type=int, default=80)
    ap.add_argument("--profondeur", type=int, default=2)
    ap.add_argument("--posts-par-compte", type=int, default=60)
    a = ap.parse_args()
    seeds = list(csv.DictReader(open(a.seeds, encoding="utf-8")))
    targets = [l.strip().lstrip("@") for l in Path(a.targets).read_text(encoding="utf-8").splitlines()
               if l.strip() and not l.strip().startswith("#")]
    experts = [e.strip() for e in a.experts.split(",") if e.strip()]
    asyncio.run(collect(seeds, targets, experts, a.since, a.until, Path(a.out), a.db,
                        a.max_comptes, a.profondeur, a.posts_par_compte))


if __name__ == "__main__":
    main()

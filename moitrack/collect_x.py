"""Collecte X (via twscrape) autour d'une liste de comptes cibles.

Préparation, une seule fois, avec un compte X SECONDAIRE (jamais un compte personnel) :
connecte-toi à x.com avec ce compte dans le navigateur, copie les cookies auth_token et ct0
(outils de développement → Application → Cookies), puis :

    twscrape --db data/x_accounts.db add_cookie compte_secondaire
    (colle « auth_token=…; ct0=… » quand c'est demandé : rien n'est écrit dans l'historique)

Le fichier data/x_accounts.db contient la session du compte : ne pas le partager.

Collecte :

    python -m moitrack.collect_x --targets targets/cibles_x.txt \
        --since 2026-11-19 --until 2026-11-25 --out data/raw_x.jsonl

Pour chaque cible, trois recherches X : ses posts (from:), les réponses qui lui sont
adressées (to:) et les mentions hors réponses (@cible). Les posts cités dans ces réponses
(semeurs potentiels) et les profils des auteurs viennent avec chaque post. Tout est écrit
au fur et à mesure dans un JSONL (format brut de twscrape), lu ensuite par normalize.py.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

QUERIES = (  # (rôle, requête X) ; until est exclusif côté X
    ("target_post", "from:{h} since:{s} until:{u}"),
    ("reply", "to:{h} since:{s} until:{u}"),
    ("mention", "@{h} -from:{h} -to:{h} since:{s} until:{u}"),
)


def _js(model) -> dict:
    """Objet twscrape → dict JSON (dates en texte), exactement comme tw.json()."""
    return json.loads(model.json())


async def collect(targets: list[str], since: str, until: str, out_path: Path,
                  db: str, limit: int, roles: tuple[str, ...] | None = None) -> None:
    from twscrape import API  # import ici : le reste du projet marche sans twscrape

    api = API(db)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    seen_posts, seen_users = set(), set()
    now = datetime.now(timezone.utc).isoformat()

    with out_path.open("w", encoding="utf-8") as f:
        def write(rec: dict) -> None:
            f.write(json.dumps({"platform": "x", "collected_at": now, **rec}, ensure_ascii=False) + "\n")
            f.flush()  # si la collecte s'arrête, ce qui est écrit reste utilisable

        def write_user(u: dict, is_target: bool = False) -> None:
            if u["id_str"] not in seen_users:
                seen_users.add(u["id_str"])
                write({"kind": "profile", "data": u, "is_target": is_target})

        def write_post(tw: dict, role: str, target_id: str | None, query: str | None) -> None:
            if tw["id_str"] in seen_posts:
                return
            seen_posts.add(tw["id_str"])
            write_user(tw["user"])
            write({"kind": "post", "data": tw, "role": role,
                   "target_did": f"x:{target_id}" if target_id else None, "query": query})

        resolved = []
        for h in targets:
            u = await api.user_by_login(h)
            if u is None:
                print(f"[!] cible introuvable sur X : @{h} (handle à vérifier)")
                continue
            ud = _js(u)
            write_user(ud, is_target=True)
            resolved.append((h, ud["id_str"]))

        for h, tid in resolved:
            for role, tpl in QUERIES:
                if roles and role not in roles:
                    continue
                q = tpl.format(h=h, s=since, u=until)
                n = 0
                async for tw in api.search(q, limit=limit):
                    if tw.retweetedTweet is not None:  # simple repost : rien à analyser
                        continue
                    d = _js(tw)
                    write_post(d, role, tid, q)
                    if d.get("quotedTweet"):  # le post cité = semeur potentiel
                        write_post(d["quotedTweet"], "cited", None, None)
                    n += 1
                print(f"[{h}] {role:<11} {n:>5} posts  ({q})")

    print(f"Terminé : {len(seen_posts)} posts, {len(seen_users)} comptes → {out_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--targets", required=True, help="fichier texte : un handle X par ligne (sans @)")
    ap.add_argument("--since", required=True, help="date de début AAAA-MM-JJ (incluse)")
    ap.add_argument("--until", required=True, help="date de fin AAAA-MM-JJ (exclue, comme sur X)")
    ap.add_argument("--out", default="data/raw_x.jsonl")
    ap.add_argument("--db", default="data/x_accounts.db", help="base de comptes twscrape")
    ap.add_argument("--limit", type=int, default=3000, help="nombre max de posts par requête")
    ap.add_argument("--seulement-leurs-posts", action="store_true",
                    help="uniquement les posts des comptes (from:), ex. suivre les comptes experts à peu de frais")
    a = ap.parse_args()
    targets = [l.strip().lstrip("@") for l in Path(a.targets).read_text(encoding="utf-8").splitlines()
               if l.strip() and not l.strip().startswith("#")]
    if not targets:
        raise SystemExit(f"Aucune cible dans {a.targets} : ajoute des handles X vérifiés.")
    asyncio.run(collect(targets, a.since, a.until, Path(a.out), a.db, a.limit,
                        ("target_post",) if a.seulement_leurs_posts else None))


if __name__ == "__main__":
    main()

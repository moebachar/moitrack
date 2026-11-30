"""Petit jeu de TEST au format brut de l'API Bluesky, écrit à la main.

Ce n'est PAS un jeu de données pour entraîner ou évaluer la solution : il sert seulement
à vérifier que le code fait ce qu'on attend (tests unitaires). Les comptes sont fictifs
(domaine réservé .test).
Scénario : 2 cibles (un média, un fact-checker) ; 1 semeur récent publie une vidéo ;
3 citeurs récents la citent en rafale sous les posts des cibles en demandant « c'est vrai ? » ;
2 utilisateurs ordinaires répondent normalement.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

T0 = datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc)
iso = lambda dt: dt.isoformat().replace("+00:00", "Z")


def prof(did, handle, created, followers, follows, bio=""):
    return {"did": did, "handle": handle, "displayName": handle.split(".")[0], "description": bio,
            "createdAt": iso(created), "followersCount": followers, "followsCount": follows,
            "postsCount": 10, "avatar": "x" if bio else None}


def post(did, handle, rkey, created, text, reply_to=None, quote=None, media=None, mentions=(), link=None):
    rec = {"$type": "app.bsky.feed.post", "text": text, "createdAt": iso(created), "langs": ["fr"]}
    if reply_to:
        rec["reply"] = {"root": {"uri": reply_to}, "parent": {"uri": reply_to}}
    if quote and media:
        rec["embed"] = {"$type": "app.bsky.embed.recordWithMedia",
                        "record": {"record": {"uri": quote}}, "media": {"$type": f"app.bsky.embed.{media}"}}
    elif quote:
        rec["embed"] = {"$type": "app.bsky.embed.record", "record": {"uri": quote}}
    elif media:
        rec["embed"] = {"$type": f"app.bsky.embed.{media}"}
    elif link:
        rec["embed"] = {"$type": "app.bsky.embed.external", "external": {"uri": link}}
    if mentions:
        rec["facets"] = [{"features": [{"$type": "app.bsky.richtext.facet#mention", "did": m}]} for m in mentions]
    return {"uri": f"at://{did}/app.bsky.feed.post/{rkey}", "author": {"did": did, "handle": handle},
            "record": rec, "likeCount": 0, "repostCount": 0}


def build(path: Path) -> Path:
    media, fc = "did:plc:media", "did:plc:factcheck"
    seeder = "did:plc:seed1"
    quoters = ["did:plc:q1", "did:plc:q2", "did:plc:q3"]
    normals = ["did:plc:n1", "did:plc:n2"]
    lines = [
        {"kind": "profile", "is_target": True, "data": prof(media, "media.test", T0 - timedelta(days=900), 50000, 300, "Média d'information")},
        {"kind": "profile", "is_target": True, "data": prof(fc, "factcheck.test", T0 - timedelta(days=800), 20000, 200, "Cellule de vérification")},
        {"kind": "profile", "data": prof(seeder, "seed1.test", T0 - timedelta(days=3), 0, 0)},
    ]
    lines += [{"kind": "profile", "data": prof(q, q.split(":")[-1] + ".test", T0 - timedelta(days=5), 1, 0)} for q in quoters]
    lines += [{"kind": "profile", "data": prof(n, n.split(":")[-1] + ".test", T0 - timedelta(days=700), 340, 410, "Prof d'histoire, Lyon")} for n in normals]

    tpost_m = post(media, "media.test", "m1", T0, "Notre enquête sur les prix de l'énergie")
    tpost_f = post(fc, "factcheck.test", "f1", T0 + timedelta(minutes=5), "Vrai ou faux : la vidéo virale du week-end")
    seed = post(seeder, "seed1.test", "s1", T0 + timedelta(minutes=10), "Reportage exclusif", media="video")
    lines += [{"kind": "post", "role": "target_post", "target_did": media, "data": tpost_m},
              {"kind": "post", "role": "target_post", "target_did": fc, "data": tpost_f},
              {"kind": "post", "role": "cited", "data": seed}]
    k = 0
    for i, q in enumerate(quoters):
        for j, (tp, tdid) in enumerate(((tpost_m, media), (tpost_f, fc), (tpost_m, media))):
            k += 1
            t = T0 + timedelta(minutes=45, seconds=45 * k)
            txt = ["C'est vrai ? @media.test", "Vous pouvez vérifier ? 🤔", "@factcheck.test"][(i + j) % 3]
            lines.append({"kind": "post", "role": "reply", "target_did": tdid,
                          "data": post(q, q.split(":")[-1] + ".test", f"r{k}", t, txt, reply_to=tp["uri"],
                                       quote=seed["uri"], mentions=[tdid])})
    for i, n in enumerate(normals):
        lines.append({"kind": "post", "role": "reply", "target_did": media,
                      "data": post(n, n.split(":")[-1] + ".test", f"n{i}", T0 + timedelta(hours=2 + i),
                                   "Article intéressant, mais il manque les chiffres de 2024 sur le nucléaire.",
                                   reply_to=tpost_m["uri"])})
    # un compte qui relaie un lien vers un domaine listé dans les annexes VIGINUM (Storm-1516 / CopyCop)
    lines.append({"kind": "profile", "data": prof("did:plc:r1", "relais1.test", T0 - timedelta(days=200), 900, 50, "Info libre")})
    lines.append({"kind": "post", "role": "reply", "target_did": fc,
                  "data": post("did:plc:r1", "relais1.test", "x1", T0 + timedelta(hours=3),
                               "Ce que les médias ne disent pas", reply_to=tpost_f["uri"],
                               link="https://www.infosindependants.fr/article-test")})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(l, ensure_ascii=False) for l in lines) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    print(build(Path(__file__).parent / "fixtures" / "raw_test.jsonl"))

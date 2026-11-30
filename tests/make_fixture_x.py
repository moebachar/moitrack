"""Petit jeu de TEST au format brut de twscrape (X), écrit à la main.

Comme make_fixture.py : sert seulement à vérifier le code, pas à évaluer la détection.
Comptes fictifs (pseudos *_test, identifiants inventés).
Particularités de X reproduites : dans une réponse, X ajoute « @cible » au début du texte
(displayTextRange indique où commence le vrai texte) et un lien t.co à la fin quand le post
cite un autre post. Les dates sont écrites comme twscrape (str(datetime)).
Scénario : 2 cibles ; 1 semeur récent publie une vidéo ; 3 citeurs récents la citent en rafale
en réponse aux cibles ; l'un d'eux mentionne aussi une cible hors réponse ; 2 utilisateurs
ordinaires répondent normalement ; 1 compte partage un lien vers un domaine CopyCop.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

T0 = datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc)
AVATAR = "https://pbs.twimg.com/profile_images/1/photo.jpg"
NO_AVATAR = "https://abs.twimg.com/sticky/default_profile_images/default_profile_normal.png"


def user(uid, name, created, followers, follows, bio=""):
    return {"id": uid, "id_str": str(uid), "url": f"https://x.com/{name}", "username": name,
            "displayname": name, "rawDescription": bio, "created": str(created),
            "followersCount": followers, "friendsCount": follows, "statusesCount": 10,
            "favouritesCount": 0, "listedCount": 0, "mediaCount": 0, "location": "",
            "profileImageUrl": AVATAR if bio else NO_AVATAR, "descriptionLinks": [], "pinnedIds": []}


def ref(u):
    return {"id": u["id"], "id_str": u["id_str"], "username": u["username"], "displayname": u["displayname"]}


def tweet(tid, u, created, text, reply_to=None, quote=None, video=False, mentions=(), link=None,
          lang="fr", views=100, auto_users=None):
    raw, start = text, 0
    auto_users = auto_users or ([reply_to["user"]] if reply_to else [])
    if reply_to:  # X préfixe automatiquement les pseudos des personnes à qui l'on répond
        prefix = "".join(f"@{a['username']} " for a in auto_users)
        raw, start = prefix + text, len(prefix)
    if quote or video:
        raw += " https://t.co/abc123"
    links = [{"url": link, "text": link.split("/")[2], "tcourl": "https://t.co/zzz"}] if link else []
    if link:
        raw += " https://t.co/zzz"
    auto = [ref(a) for a in auto_users] if reply_to else []
    return {
        "id": tid, "id_str": str(tid), "url": f"https://x.com/{u['username']}/status/{tid}",
        "date": str(created), "user": u, "lang": lang, "rawContent": raw,
        "replyCount": 0, "retweetCount": 0, "likeCount": 0, "quoteCount": 0, "bookmarkedCount": 0,
        "conversationId": reply_to["conversationId"] if reply_to else tid,
        "conversationIdStr": reply_to["conversationIdStr"] if reply_to else str(tid),
        "hashtags": [], "cashtags": [], "mentionedUsers": auto + [ref(m) for m in mentions],
        "links": links, "viewCount": views,
        "media": {"photos": [], "videos": [{"thumbnailUrl": "t.jpg", "variants": [], "duration": 30}] if video else [],
                  "animated": []},
        "retweetedTweet": None, "quotedTweet": quote,
        "quotedTweetId": quote["id"] if quote else None, "quotedTweetIdStr": quote["id_str"] if quote else None,
        "inReplyToTweetId": reply_to["id"] if reply_to else None,
        "inReplyToTweetIdStr": reply_to["id_str"] if reply_to else None,
        "inReplyToUser": ref(reply_to["user"]) if reply_to else None,
        "displayTextRange": [start, len(raw)],
    }


def build(path: Path) -> Path:
    media = user(1001, "media_test", T0 - timedelta(days=900), 50000, 300, "Média d'information")
    fc = user(1002, "factcheck_test", T0 - timedelta(days=800), 20000, 200, "Cellule de vérification")
    seeder = user(2001, "seed_test", T0 - timedelta(days=3), 0, 0)
    quoters = [user(3001 + i, f"q{i + 1}_test", T0 - timedelta(days=5), 1, 0) for i in range(3)]
    normals = [user(4001 + i, f"n{i + 1}_test", T0 - timedelta(days=700), 340, 410, "Prof d'histoire, Lyon")
               for i in range(2)]
    relay = user(5001, "relais1_test", T0 - timedelta(days=200), 900, 50, "Info libre")

    lines = [{"kind": "profile", "data": u, "is_target": True} for u in (media, fc)]
    lines += [{"kind": "profile", "data": u} for u in [seeder, *quoters, *normals, relay]]

    def add(tw, role, target=None):
        lines.append({"kind": "post", "data": tw, "role": role,
                      "target_did": f"x:{target['id_str']}" if target else None})

    tm = tweet(9001, media, T0, "Notre enquête sur les prix de l'énergie")
    tf = tweet(9002, fc, T0 + timedelta(minutes=5), "Vrai ou faux : la vidéo virale du week-end")
    seed = tweet(9100, seeder, T0 + timedelta(minutes=10), "Reportage exclusif", video=True)
    add(tm, "target_post", media)
    add(tf, "target_post", fc)
    add(seed, "cited")

    k = 0
    for i, q in enumerate(quoters):
        for j, (tp, tu) in enumerate(((tm, media), (tf, fc), (tm, media))):
            k += 1
            t = T0 + timedelta(minutes=45, seconds=45 * k)
            other = fc if tu is media else media
            txt, ment = [("C'est vrai ?", ()), ("Vous pouvez vérifier ? 🤔", ()),
                         (f"@{other['username']}", (other,))][(i + j) % 3]
            add(tweet(9200 + k, q, t, txt, reply_to=tp, quote=seed, mentions=ment), "reply", tu)
    # mention d'une cible hors réponse
    add(tweet(9300, quoters[0], T0 + timedelta(minutes=55), f"@{fc['username']} c'est vrai ?",
              quote=seed, mentions=(fc,)), "mention", fc)
    for i, n in enumerate(normals):
        add(tweet(9400 + i, n, T0 + timedelta(hours=2 + i),
                  "Article intéressant, mais il manque les chiffres de 2024 sur le nucléaire.",
                  reply_to=tm), "reply", media)
    add(tweet(9500, relay, T0 + timedelta(hours=3), "Ce que les médias ne disent pas", reply_to=tf,
              link="https://www.infosindependants.fr/article-test"), "reply", fc)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps({"platform": "x", **l}, ensure_ascii=False) for l in lines) + "\n",
                    encoding="utf-8")
    return path


def build_2026(path: Path) -> Path:
    """Schéma observé en nov. 2026 (cf. verite_terrain/premiers_cas_reels_nov2026.md), comptes fictifs :
    un vieux compte piraté (historique en arabe, silence) publie en anglais une fausse vidéo qui tague
    6 comptes et reprend la phrase-type ; vues gonflées. Le post est signalé par un expert. Dessous :
    un compte créé le jour même demande à Grok de vérifier ; un lecteur ordinaire dément ;
    l'expert répond."""
    T = datetime(2026, 11, 25, 15, 0, tzinfo=timezone.utc)
    perso = user(7001, "perso_test", T - timedelta(days=3000), 49000, 900, "Député")
    media = user(7002, "media_test", T - timedelta(days=5000), 900000, 500, "Agence de presse")
    autres = [user(7010 + i, f"media{i}_test", T - timedelta(days=4000), 100000, 100, "Média") for i in range(4)]
    grok = user(7099, "grok_test", T - timedelta(days=900), 5000000, 1, "IA")
    vieux = user(7100, "vieux_test", datetime(2019, 4, 9, tzinfo=timezone.utc), 152, 80, "")
    alerte = user(7200, "alerte_test", T - timedelta(hours=1), 0, 5, "Marre des fake news ? Suis-moi !")
    lecteur = user(7300, "lecteur_test", T - timedelta(days=2000), 300, 400, "Prof, Nantes")
    expert = user(7400, "expert_test", T - timedelta(days=1500), 16000, 300, "Nous traquons les bots")

    lines = [{"kind": "profile", "data": u} for u in (perso, media, *autres, grok, vieux, alerte, lecteur, expert)]
    lines += [{"kind": "target", "data": {"id_str": u["id_str"], "username": u["username"]},
               "target_source": "test"} for u in (perso, media)]

    def add(tw, role, **ctx):
        lines.append({"kind": "post", "data": tw, "role": role, **ctx})

    for i in range(5):  # historique : politique égyptienne en arabe, 2019
        add(tweet(8000 + i, vieux, datetime(2019, 9, 20, 22, i, tzinfo=timezone.utc), "منشور قديم", lang="ar"),
            "historique")
    tagged = [perso, media, *autres]
    seed = tweet(8100, vieux, T, "Jérôme X, a member of Raphaël Glucksmann’s campaign team, earned millions "
                 + " ".join(f"@{u['username']}" for u in tagged), video=True, mentions=tagged, lang="en",
                 views=141423)
    add(seed, "signale_par_expert", expert="expert_test")
    add(tweet(8200, alerte, T + timedelta(minutes=38), "@grok_test, peux-tu vérifier cette affirmation ?",
              reply_to=seed, auto_users=[vieux, *tagged], mentions=[grok]), "reponse_a_suspect")
    add(tweet(8300, lecteur, T + timedelta(hours=2), "C'est un faux, le logo du média est truqué.",
              reply_to=seed, auto_users=[vieux]), "reponse_a_suspect")
    add(tweet(8400, expert, T + timedelta(hours=6), "This post is part of a Kremlin-aligned operation.",
              reply_to=seed, auto_users=[vieux], lang="en"), "reponse_expert")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps({"platform": "x", **l}, ensure_ascii=False) for l in lines) + "\n",
                    encoding="utf-8")
    return path


if __name__ == "__main__":
    print(build(Path(__file__).parent / "fixtures" / "raw_test_x.jsonl"))

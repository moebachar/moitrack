"""Transforme le JSONL brut (Bluesky ou X/twscrape) en deux tables : posts et comptes."""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd


def _embed_info(record: dict) -> tuple[str, str | None]:
    """Type de média joint et URI du post cité (s'il y en a un)."""
    emb = record.get("embed") or {}
    t = emb.get("$type", "")
    if t == "app.bsky.embed.record":
        return "quote", emb.get("record", {}).get("uri")
    if t == "app.bsky.embed.recordWithMedia":
        media = (emb.get("media") or {}).get("$type", "")
        kind = "quote+video" if "video" in media else "quote+images"
        return kind, emb.get("record", {}).get("record", {}).get("uri")
    if "video" in t:
        return "video", None
    if "images" in t:
        return "images", None
    if "external" in t:
        return "external", None
    return "none", None


def _mentions(record: dict) -> list[str]:
    out = []
    for facet in record.get("facets") or []:
        for feat in facet.get("features") or []:
            if feat.get("$type") == "app.bsky.richtext.facet#mention":
                out.append(feat.get("did"))
    return out


def _links(record: dict) -> list[str]:
    """Domaines des liens présents dans le post (lien enrichi + liens dans le texte)."""
    from urllib.parse import urlparse
    urls = []
    emb = record.get("embed") or {}
    for e in (emb, emb.get("media") or {}):
        ext = e.get("external") or {}
        if ext.get("uri"):
            urls.append(ext["uri"])
    for facet in record.get("facets") or []:
        for feat in facet.get("features") or []:
            if feat.get("$type") == "app.bsky.richtext.facet#link" and feat.get("uri"):
                urls.append(feat["uri"])
    out = []
    for u in urls:
        host = (urlparse(u).hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        if host:
            out.append(host)
    return sorted(set(out))


def _author_of(uri: str | None) -> str | None:
    # at://did:plc:xxx/app.bsky.feed.post/rkey → did:plc:xxx
    if not isinstance(uri, str) or not uri.startswith("at://"):
        return None
    return uri[5:].split("/")[0]


# --- X (format brut de twscrape : tw.json()) ---------------------------------------------
# Identifiants internes : comptes « x:<id numérique> », posts « https://x.com/i/status/<id> »
# (lien cliquable et stable, même si le compte change de pseudo).

def _x_did(user_id) -> str | None:
    return f"x:{user_id}" if user_id else None


def _x_uri(tweet_id) -> str | None:
    return f"https://x.com/i/status/{tweet_id}" if tweet_id else None


_TCO_FIN = re.compile(r"(\s*https://t\.co/\w+)+\s*$")


def _x_visible_text(tw: dict) -> str:
    """Texte réellement écrit par l'auteur.

    Dans une réponse, X ajoute automatiquement « @cible » au début du texte ; X ajoute aussi
    un lien t.co à la fin quand le post cite un autre post ou contient un média. Sans ce
    nettoyage, les règles texte_court et tague_des_cibles se déclencheraient sur toute réponse.
    """
    text = tw.get("rawContent") or ""
    rng = tw.get("displayTextRange")
    if rng:
        text = text[rng[0]:]
    return _TCO_FIN.sub("", text).strip()


def _x_embed(tw: dict) -> str:
    m = tw.get("media") or {}
    kind = "video" if (m.get("videos") or m.get("animated")) else "images" if m.get("photos") else None
    if tw.get("quotedTweetIdStr"):
        return f"quote+{kind}" if kind else "quote"
    if kind:
        return kind
    return "external" if tw.get("links") else "none"


def _x_media(tw: dict) -> list[dict]:
    """Médias d'un post X (format twscrape) : une entrée par photo / vidéo / gif, avec l'adresse du
    fichier le plus léger utile à l'analyse (vidéo : la variante mp4 de plus faible débit)."""
    m = tw.get("media") or {}
    out = []
    for ph in m.get("photos") or []:
        out.append({"kind": "photo", "url": ph.get("url"), "thumb": ph.get("url"), "duration_s": None,
                    "width": ph.get("width"), "height": ph.get("height"), "alt": ph.get("altText")})
    for v in m.get("videos") or []:
        mp4 = [x for x in v.get("variants") or [] if x.get("contentType") == "video/mp4"]
        # qualité ≈ 480p (≤ 1,1 Mb/s) : assez nette pour lire le texte à l'écran, sans fichiers énormes ;
        # à défaut, la plus légère
        ok = [x for x in mp4 if (x.get("bitrate") or 0) <= 1_100_000]
        best = (max(ok, key=lambda x: x.get("bitrate") or 0) if ok
                else min(mp4, key=lambda x: x.get("bitrate") or 0))["url"] if mp4 else None
        dur = v.get("duration")  # twscrape : millisecondes (video_info.duration_millis)
        out.append({"kind": "video", "url": best, "thumb": v.get("thumbnailUrl"),
                    "duration_s": round(dur / 1000, 1) if dur else None,
                    "width": v.get("width"), "height": v.get("height"), "alt": v.get("altText")})
    for g in m.get("animated") or []:
        out.append({"kind": "gif", "url": g.get("videoUrl"), "thumb": g.get("thumbnailUrl"), "duration_s": None,
                    "width": g.get("width"), "height": g.get("height"), "alt": g.get("altText")})
    return out


def _bsky_media(view: dict) -> list[dict]:
    """Médias d'un post Bluesky, lus dans la « vue » renvoyée par l'API (adresses du CDN)."""
    emb = view.get("embed") or {}
    if "media" in emb:  # citation + média
        emb = emb["media"] or {}
    t = emb.get("$type", "")
    out = []
    for im in emb.get("images") or []:
        out.append({"kind": "photo", "url": im.get("fullsize"), "thumb": im.get("thumb"), "duration_s": None,
                    "width": (im.get("aspectRatio") or {}).get("width"),
                    "height": (im.get("aspectRatio") or {}).get("height"), "alt": im.get("alt")})
    if "video" in t:
        out.append({"kind": "video", "url": emb.get("playlist"), "thumb": emb.get("thumbnail"), "duration_s": None,
                    "width": (emb.get("aspectRatio") or {}).get("width"),
                    "height": (emb.get("aspectRatio") or {}).get("height"), "alt": emb.get("alt")})
    return out


_HTML = re.compile(r"<[^>]+>")


def _strip_html(s: str | None) -> str:
    import html
    return html.unescape(_HTML.sub(" ", s or "")).strip()


def _tumblr_did(name: str | None) -> str | None:
    return f"tumblr:{name}" if name else None


def _tumblr_post(rec: dict) -> dict:
    """Post Tumblr (API v2, format classique). Un reblog est traité comme une citation du post d'origine."""
    p = rec["data"]
    media = [{"kind": "photo", "url": (ph.get("original_size") or {}).get("url"),
              "thumb": (ph.get("alt_sizes") or [{}])[-1].get("url"), "duration_s": None,
              "width": (ph.get("original_size") or {}).get("width"),
              "height": (ph.get("original_size") or {}).get("height"), "alt": ph.get("caption")}
             for ph in p.get("photos") or []]
    if p.get("video_url"):
        media.append({"kind": "video", "url": p["video_url"], "thumb": p.get("thumbnail_url"),
                      "duration_s": p.get("duration"), "width": p.get("thumbnail_width"),
                      "height": p.get("thumbnail_height"), "alt": None})
    text = p.get("summary") or _strip_html(p.get("caption") or p.get("body") or "")
    kind = "video" if any(m["kind"] == "video" for m in media) else "images" if media else "none"
    reblog = p.get("reblogged_from_url")
    return {
        "uri": p.get("post_url") or f"tumblr:{p.get('blog_name')}/{p.get('id_string')}",
        "author_did": _tumblr_did(p.get("blog_name")), "author_handle": p.get("blog_name"),
        "created_at": datetime_from_ts(p.get("timestamp")), "text": text, "langs": "",
        "reply_parent_uri": None, "reply_root_uri": None,
        "embed_type": f"quote+{kind}" if reblog and kind != "none" else ("quote" if reblog else kind),
        "quote_uri": reblog, "quote_author": _tumblr_did(p.get("reblogged_from_name")),
        "mentions": [], "link_domains": [], "role": rec.get("role"), "target_did": None,
        "likes": p.get("note_count", 0), "reposts": None, "views": None, "platform": "tumblr",
        "media": media, "collected_at": rec.get("collected_at"), "tags": p.get("tags") or [],
        "reply_parent_author": None, "reply_root_author": None,
    }


def _tumblr_profile(rec: dict) -> dict:
    b = rec["data"]
    return {"did": _tumblr_did(b.get("name")), "handle": b.get("name"), "display_name": b.get("title") or "",
            "description": _strip_html(b.get("description")), "has_avatar": None, "created_at": None,
            "followers": None, "follows": None, "posts_count": b.get("posts"), "verified": False,
            "is_target": bool(rec.get("is_target")), "label": rec.get("label"), "label_weak": None,
            "label_source": rec.get("label_source")}


def _telegram_post(rec: dict) -> dict:
    """Message d'une chaîne Telegram publique. Un message TRANSFÉRÉ depuis une autre chaîne est traité comme
    une citation (c'est le mécanisme de relais de la campagne)."""
    m = rec["data"]
    ch = m.get("channel")
    kind = m.get("media_kind")
    media = []
    if kind in ("photo", "video", "gif"):
        media.append({"kind": kind, "url": f"tg://{ch}/{m.get('id')}", "thumb": None,
                      "duration_s": m.get("duration_s"), "width": None, "height": None, "alt": None})
    domains = set()
    for u in m.get("urls") or []:
        host = (urlparse(u).hostname or "").lower().removeprefix("www.")
        if host:
            domains.add(host)
    fwd = m.get("fwd_from_channel")
    return {
        "uri": f"https://t.me/{ch}/{m.get('id')}", "author_did": f"telegram:{ch}", "author_handle": ch,
        "created_at": m.get("date"), "text": m.get("text") or "", "langs": "",
        "reply_parent_uri": None, "reply_root_uri": None,
        "embed_type": {"video": "video", "gif": "video", "photo": "images"}.get(kind, "none"),
        "quote_uri": f"telegram:transfert:{fwd}:{m.get('id')}" if fwd else None,
        "quote_author": f"telegram:id:{fwd}" if fwd else None,
        "mentions": [], "link_domains": sorted(domains), "role": rec.get("role"), "target_did": None,
        "likes": None, "reposts": m.get("forwards"), "views": m.get("views"), "platform": "telegram",
        "media": media, "collected_at": rec.get("collected_at"),
        "reply_parent_author": None, "reply_root_author": None,
    }


def _telegram_profile(rec: dict) -> dict:
    c = rec["data"]
    return {"did": f"telegram:{c.get('username')}", "handle": c.get("username"), "display_name": c.get("title") or "",
            "description": "", "has_avatar": None, "created_at": c.get("date"), "followers": None, "follows": None,
            "posts_count": None, "verified": bool(c.get("verified")), "is_target": False, "label": rec.get("label"),
            "label_weak": None, "label_source": rec.get("source")}


def datetime_from_ts(ts) -> str | None:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(int(ts), timezone.utc).isoformat() if ts else None


def _x_post(rec: dict) -> dict:
    tw = rec["data"]
    text = _x_visible_text(tw)
    low = text.lower()
    # seules les mentions écrites par l'auteur comptent (pas celles ajoutées par X)
    mentions = [_x_did(m["id_str"]) for m in tw.get("mentionedUsers") or []
                if f"@{m['username'].lower()}" in low]
    domains = set()
    for link in tw.get("links") or []:
        host = (urlparse(link.get("url") or "").hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        if host:
            domains.add(host)
    parent = tw.get("inReplyToTweetIdStr")
    parent_user = (tw.get("inReplyToUser") or {}).get("id_str")
    root = tw.get("conversationIdStr") if parent else None
    quoted = tw.get("quotedTweet") or {}
    return {
        "uri": _x_uri(tw["id_str"]),
        "author_did": _x_did(tw["user"]["id_str"]),
        "author_handle": tw["user"]["username"],
        "created_at": tw["date"],
        "text": text,
        "langs": tw.get("lang") or "",
        "reply_parent_uri": _x_uri(parent),
        "reply_root_uri": _x_uri(root),
        "embed_type": _x_embed(tw),
        "quote_uri": _x_uri(tw.get("quotedTweetIdStr")),
        "mentions": mentions,
        "link_domains": sorted(domains),
        "role": rec.get("role"),
        "target_did": rec.get("target_did"),
        "likes": tw.get("likeCount", 0),
        "reposts": tw.get("retweetCount", 0),
        "views": tw.get("viewCount"),
        "platform": "x",
        "media": _x_media(tw),
        "collected_at": rec.get("collected_at"),
        "reply_parent_author": _x_did(parent_user),
        # la racine du fil est connue si la réponse est directe ; sinon on la cherche plus bas
        "reply_root_author": _x_did(parent_user) if root and root == parent else None,
        "quote_author": _x_did((quoted.get("user") or {}).get("id_str")),
    }


def _x_profile(rec: dict) -> dict:
    u = rec["data"]
    return {
        "did": _x_did(u["id_str"]),
        "handle": u["username"],
        "display_name": u.get("displayname") or "",
        "description": u.get("rawDescription") or "",
        "has_avatar": "default_profile_images" not in (u.get("profileImageUrl") or "default_profile_images"),
        "created_at": u.get("created"),
        "followers": u.get("followersCount", 0),
        "follows": u.get("friendsCount", 0),
        "posts_count": u.get("statusesCount", 0),
        "verified": bool(u.get("verified") or u.get("blue")),
        "is_target": bool(rec.get("is_target")),
        # étiquettes posées à la collecte (graines) : 1 = MOI confirmé par une source, faible = indice d'expert
        "label": rec.get("label"),
        "label_weak": rec.get("label_weak"),
        "label_source": rec.get("label_source"),
    }


def _merge(old: dict | None, new: dict) -> dict:
    """Un compte peut apparaître plusieurs fois : on garde le profil le plus récent
    sans perdre ce qu'on savait déjà (cible, étiquettes)."""
    if not old:
        return new
    out = {**old, **{k: v for k, v in new.items() if v is not None}}
    out["is_target"] = bool(old.get("is_target") or new.get("is_target"))
    return out


def load(raw_path: str | Path, stats: dict | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Lit un ou plusieurs JSONL bruts. Si `stats` est fourni, il reçoit les chiffres de lecture
    (lignes lues, lignes illisibles, enregistrements par type) pour le tableau de bord."""
    posts, accounts = {}, {}
    bad = n_lines = 0
    kinds: dict[str, int] = {}
    paths = raw_path if isinstance(raw_path, (list, tuple)) else [raw_path]
    lines = (line for path in paths for line in Path(path).open(encoding="utf-8"))
    for line in lines:
        n_lines += 1
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:  # ex. dernière ligne coupée si la collecte a été interrompue
            bad += 1
            continue
        kinds[rec.get("kind", "?")] = kinds.get(rec.get("kind", "?"), 0) + 1
        if rec.get("kind") == "meta":
            continue
        d = rec["data"]
        if rec.get("platform") == "telegram":
            if rec["kind"] == "profile":
                a = _telegram_profile(rec)
                accounts[a["did"]] = _merge(accounts.get(a["did"]), a)
            elif rec["kind"] == "post":
                p = _telegram_post(rec)
                posts.setdefault(p["uri"], p)
            continue
        if rec.get("platform") == "tumblr":
            if rec["kind"] == "profile":
                a = _tumblr_profile(rec)
                accounts[a["did"]] = _merge(accounts.get(a["did"]), a)
            elif rec["kind"] == "post":
                p = _tumblr_post(rec)
                posts.setdefault(p["uri"], p)
            continue
        if rec.get("platform") == "x":
            if rec["kind"] == "profile":
                a = _x_profile(rec)
                accounts[a["did"]] = _merge(accounts.get(a["did"]), a)
            elif rec["kind"] == "target":  # compte cible connu seulement par son id (ex. tagué par un semeur)
                did = _x_did(d["id_str"])
                accounts[did] = _merge(accounts.get(did), {
                    "did": did, "handle": d.get("username"), "display_name": None, "description": None,
                    "has_avatar": None, "created_at": None, "followers": None, "follows": None,
                    "posts_count": None, "is_target": True})
            elif rec["kind"] == "post":
                p = _x_post(rec)
                posts.setdefault(p["uri"], p)
            continue
        if rec["kind"] == "profile":
            accounts[d["did"]] = {
                "did": d["did"],
                "handle": d.get("handle"),
                "display_name": d.get("displayName") or "",
                "description": d.get("description") or "",
                "has_avatar": bool(d.get("avatar")),
                "created_at": d.get("createdAt"),
                "followers": d.get("followersCount", 0),
                "follows": d.get("followsCount", 0),
                "posts_count": d.get("postsCount", 0),
                "is_target": bool(rec.get("is_target")),
            }
        elif rec["kind"] == "post":
            r = d.get("record", {})
            reply = r.get("reply") or {}
            embed_type, quote_uri = _embed_info(r)
            posts[d["uri"]] = {
                "uri": d["uri"],
                "author_did": d["author"]["did"],
                "author_handle": d["author"].get("handle"),
                "created_at": r.get("createdAt"),
                "text": r.get("text", ""),
                "langs": ",".join(r.get("langs") or []),
                "reply_parent_uri": (reply.get("parent") or {}).get("uri"),
                "reply_root_uri": (reply.get("root") or {}).get("uri"),
                "embed_type": embed_type,
                "quote_uri": quote_uri,
                "mentions": _mentions(r),
                "link_domains": _links(r),
                "role": rec.get("role"),
                "target_did": rec.get("target_did"),
                "likes": d.get("likeCount", 0),
                "reposts": d.get("repostCount", 0),
                "platform": "bluesky",
                "media": _bsky_media(d),
                "collected_at": rec.get("collected_at"),
            }
    if bad:
        print(f"[normalize] {bad} ligne(s) illisible(s) ignorée(s) dans {raw_path}")
    if stats is not None:
        stats.update({"fichiers": len(paths), "lignes_lues": n_lines, "lignes_illisibles": bad,
                      "enregistrements_par_type": kinds,
                      "doublons_de_posts_fusionnes": kinds.get("post", 0) - len(posts)})
    p = pd.DataFrame(posts.values())
    a = pd.DataFrame(accounts.values())
    if not p.empty:
        p["created_at"] = pd.to_datetime(p["created_at"], utc=True, format="ISO8601")
        # Bluesky : l'auteur se lit dans l'URI (at://did/...). X : déjà rempli plus haut.
        for col, src in (("reply_parent_author", "reply_parent_uri"),
                         ("reply_root_author", "reply_root_uri"),
                         ("quote_author", "quote_uri")):
            derived = p[src].map(_author_of)
            p[col] = p[col].fillna(derived) if col in p else derived
            # sinon : auteur du post référencé, s'il a été collecté
            p[col] = p[col].fillna(p[src].map(dict(zip(p["uri"], p["author_did"]))))
    if not a.empty:
        a["created_at"] = pd.to_datetime(a["created_at"], utc=True, format="ISO8601", errors="coerce")
    return p, a

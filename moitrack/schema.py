"""Modèle de données unifié, commun à toutes les plateformes (X, Bluesky, Telegram, Tumblr…).

Tables (Parquet), identifiants préfixés par la plateforme :
  accounts        un compte          account_id (« x:123 », « did:plc:… »), plateforme, profil, cible, étiquette
  posts           un post            post_id, account_id, date, texte, langue, réponse / citation, compteurs
  media           un média d'un post media_id (empreinte de l'adresse), post_id, type, adresse, miniature, durée
  media_features  ce qu'on lit dans un média (rempli par l'extraction, phase 3) : texte lu, transcription…
  edges           liens typés et horodatés : publie, repond_a, cite, tague, lien_vers, contient_media
  narratives      récits connus (rempli phase 5)

Le JSONL brut reste la source de vérité : ces tables se reconstruisent à tout moment.

    python -m moitrack.schema --raw data/raw_x_boule.jsonl … --out data/store
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

import pandas as pd

ACCOUNT_COLS = ["account_id", "platform", "handle", "display_name", "description", "created_at", "followers",
                "follows", "posts_count", "verified", "has_avatar", "is_target", "label", "label_source"]
POST_COLS = ["post_id", "platform", "account_id", "created_at", "text", "lang", "reply_to_post", "reply_to_account",
             "root_post", "root_account", "quote_post", "quote_account", "embed_type", "n_media", "mentions",
             "link_domains", "views", "likes", "reposts", "role", "collected_at"]
MEDIA_COLS = ["media_id", "post_id", "account_id", "platform", "position", "kind", "url", "thumb", "duration_s",
              "width", "height", "alt"]
FEATURE_COLS = ["media_id", "ocr_text", "transcript", "lang", "keyframes", "pdq", "logos", "template_cluster",
                "processed_at", "error"]
EDGE_COLS = ["src", "dst", "type", "ts", "post_id"]
NARRATIVE_COLS = ["narrative_id", "operation", "date", "label", "text", "source"]


def platform_of(identifier: str) -> str:
    s = str(identifier)
    if s.startswith("did:"):
        return "bluesky"
    return s.split(":", 1)[0] if ":" in s and not s.startswith("http") else "inconnue"


_X_VIDEO = re.compile(r"video\.twimg\.com/(?:amplify_video|ext_tw_video)/(\d+)/")


def media_key(url: str) -> str:
    """Clé STABLE d'un média : ne dépend pas de la variante choisie. Une vidéo X existe en plusieurs qualités
    (320p, 480p, 720p…) sous des adresses différentes mais avec le même numéro de vidéo : la clé est ce numéro.
    (Bug du 30 nov. : l'identifiant suivait l'adresse de la variante ; changer de qualité changeait l'identifiant
    de 2 422 vidéos et décrochait leur texte lu de leur post.)"""
    m = _X_VIDEO.search(url)
    return f"x-video/{m.group(1)}" if m else url.split("?")[0]


def media_id(platform: str, url: str | None) -> str | None:
    if not url:
        return None
    return f"{platform}:media:{hashlib.sha1(media_key(url).encode()).hexdigest()[:16]}"


def _col(df: pd.DataFrame, name: str, default=None) -> pd.Series:
    return df[name] if name in df else pd.Series(default, index=df.index)


def build(posts: pd.DataFrame, accounts: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """posts / accounts : sorties de normalize.load. Renvoie les tables unifiées."""
    acc = pd.DataFrame({
        "account_id": accounts["did"], "platform": accounts["did"].map(platform_of),
        "handle": accounts["handle"], "display_name": _col(accounts, "display_name"),
        "description": _col(accounts, "description"), "created_at": _col(accounts, "created_at"),
        "followers": _col(accounts, "followers"), "follows": _col(accounts, "follows"),
        "posts_count": _col(accounts, "posts_count"), "verified": _col(accounts, "verified"),
        "has_avatar": _col(accounts, "has_avatar"), "is_target": _col(accounts, "is_target", False),
        "label": _col(accounts, "label"), "label_source": _col(accounts, "label_source")})[ACCOUNT_COLS]

    platform = _col(posts, "platform").fillna(posts["author_did"].map(platform_of))
    media_lists = _col(posts, "media").map(lambda m: m if isinstance(m, list) else [])
    pst = pd.DataFrame({
        "post_id": posts["uri"], "platform": platform, "account_id": posts["author_did"],
        "created_at": posts["created_at"], "text": posts["text"], "lang": _col(posts, "langs"),
        "reply_to_post": posts["reply_parent_uri"], "reply_to_account": posts["reply_parent_author"],
        "root_post": posts["reply_root_uri"], "root_account": posts["reply_root_author"],
        "quote_post": posts["quote_uri"], "quote_account": posts["quote_author"],
        "embed_type": posts["embed_type"], "n_media": media_lists.map(len),
        "mentions": posts["mentions"].map(lambda m: list(m) if isinstance(m, list) else []),
        "link_domains": posts["link_domains"].map(lambda m: list(m) if isinstance(m, list) else []),
        "views": pd.to_numeric(_col(posts, "views"), errors="coerce"),
        "likes": _col(posts, "likes"), "reposts": _col(posts, "reposts"), "role": posts["role"],
        "collected_at": _col(posts, "collected_at")})[POST_COLS]

    media_rows = []
    for pid, aid, plat, ms in zip(pst["post_id"], pst["account_id"], pst["platform"], media_lists):
        for i, m in enumerate(ms):
            media_rows.append({"media_id": media_id(plat, m.get("url") or m.get("thumb")), "post_id": pid,
                               "account_id": aid, "platform": plat, "position": i, **{k: m.get(k) for k in
                               ("kind", "url", "thumb", "duration_s", "width", "height", "alt")}})
    med = pd.DataFrame(media_rows, columns=MEDIA_COLS)

    edges = [pd.DataFrame({"src": pst["account_id"], "dst": pst["post_id"], "type": "publie",
                           "ts": pst["created_at"], "post_id": pst["post_id"]})]
    for col, typ in (("reply_to_post", "repond_a"), ("quote_post", "cite")):
        s = pst[pst[col].notna()]
        edges.append(pd.DataFrame({"src": s["post_id"], "dst": s[col], "type": typ, "ts": s["created_at"],
                                   "post_id": s["post_id"]}))
    for col, typ, prefix in (("mentions", "tague", ""), ("link_domains", "lien_vers", "dom:")):
        s = pst[["post_id", "created_at", col]].explode(col).dropna(subset=[col])
        edges.append(pd.DataFrame({"src": s["post_id"], "dst": prefix + s[col].astype(str), "type": typ,
                                   "ts": s["created_at"], "post_id": s["post_id"]}))
    if len(med):
        edges.append(pd.DataFrame({"src": med["post_id"], "dst": med["media_id"], "type": "contient_media",
                                   "ts": med["post_id"].map(dict(zip(pst["post_id"], pst["created_at"]))),
                                   "post_id": med["post_id"]}))
    edg = pd.concat(edges, ignore_index=True)[EDGE_COLS]

    return {"accounts": acc, "posts": pst, "media": med,
            "media_features": pd.DataFrame(columns=FEATURE_COLS), "edges": edg,
            "narratives": pd.DataFrame(columns=NARRATIVE_COLS)}


def check(t: dict[str, pd.DataFrame]) -> dict:
    """Contrôles de qualité : volumes, doublons, champs vides, cohérence des liens entre tables."""
    acc, pst, med, edg = t["accounts"], t["posts"], t["media"], t["edges"]
    acc_ids, post_ids = set(acc["account_id"]), set(pst["post_id"])
    known_dst = acc_ids | post_ids | set(med["media_id"].dropna()) | set(edg.loc[edg["type"] == "lien_vers", "dst"])
    ref = edg[edg["type"].isin(["repond_a", "cite"])]
    return {
        "lignes": {k: int(len(v)) for k, v in t.items()},
        "plateformes_posts": pst["platform"].value_counts().to_dict(),
        "doublons": {"accounts": int(acc["account_id"].duplicated().sum()),
                     "posts": int(pst["post_id"].duplicated().sum())},
        "posts_sans_auteur_connu": int((~pst["account_id"].isin(acc_ids)).sum()),
        "posts_sans_date": int(pst["created_at"].isna().sum()),
        "posts_avec_media": int((pst["n_media"] > 0).sum()),
        "media_par_type": med["kind"].value_counts().to_dict(),
        "media_uniques": int(med["media_id"].nunique()),
        "media_sans_adresse": int(med["url"].isna().sum()),
        "media_rattaches_a_un_post_connu": round(float(med["post_id"].isin(post_ids).mean()), 3) if len(med) else None,
        "liens_par_type": edg["type"].value_counts().to_dict(),
        "reponses_citations_vers_post_collecte": round(float(ref["dst"].isin(post_ids).mean()), 3) if len(ref) else None,
        "extremites_de_liens_connues": round(float(edg["dst"].isin(known_dst).mean()), 3),
    }


def write(t: dict[str, pd.DataFrame], out: str | Path) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, df in t.items():
        d = df.copy()
        for c in d.columns:  # Parquet veut des types homogènes : dates en texte ISO, objets mixtes en texte
            if pd.api.types.is_datetime64_any_dtype(d[c]):
                d[c] = d[c].astype(str)
        d.to_parquet(out / f"{name}.parquet", index=False)
    kpi = check(t)
    (out / "kpi.json").write_text(json.dumps(kpi, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return kpi


def main() -> None:
    from .normalize import load
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", nargs="+", required=True)
    ap.add_argument("--out", default="data/store")
    a = ap.parse_args()
    posts, accounts = load(a.raw)
    kpi = write(build(posts, accounts), a.out)
    print(json.dumps(kpi, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()

"""Téléchargement des médias Telegram par l'aperçu web PUBLIC des chaînes (t.me), sans compte.

Pourquoi : Telegram est le « centre de diffusion » de l'opération (CheckFirst, juin 2025) ; ses vidéos
apparaissent souvent là avant X. Les télécharger permet de relier un même média entre plateformes.
Pourquoi par t.me : télécharger par l'API (Telethon) coûterait des centaines de requêtes sur le compte de
l'utilisateur (risque de blocage). La page publique `https://t.me/<chaîne>/<id>?embed=1&single=1` donne
directement l'adresse du fichier (photo, vidéo), comme dans un navigateur ; aucun compte n'est utilisé.

Prudence : ≤ 1 requête / 1,5 s (page et fichier comptent chacun), budget quotidien, arrêt si t.me demande
d'attendre plus de 5 min. Les grosses vidéos que t.me ne sert pas : on garde la miniature (état « miniature »).
Reprenable : le journal `data/media/manifest.jsonl` est partagé avec moitrack.media.store.

    python -m moitrack.media.telegram_web --store data/store_multi
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from ..collectors.base import BudgetEpuise, RateLimiter, backoff_or_stop
from .store import MANIFEST, read_manifest, safe_name

_VIDEO = re.compile(r'<video[^>]*\ssrc="([^"]+)"')
_PHOTO = re.compile(r"tgme_widget_message_photo_wrap[^>]*background-image:url\('([^']+)'\)")
_THUMB = re.compile(r"(?:message_video_thumb|message_roundvideo_thumb)[^>]*background-image:url\('([^']+)'\)")


def page_url(tg_url: str) -> str:
    """tg://<chaîne>/<id> → page d'aperçu public d'un seul élément."""
    ch, mid = tg_url.removeprefix("tg://").split("/", 1)
    return f"https://t.me/{ch}/{mid}?embed=1&mode=tme&single=1"


def parse(page: str, kind: str) -> tuple[str | None, str]:
    """Adresse du fichier dans la page et état : ('…', 'ok'), ('…', 'miniature') ou (None, 'absent')."""
    if kind in ("video", "gif"):
        m = _VIDEO.search(page)
        if m:
            return html.unescape(m.group(1)), "ok"
        m = _THUMB.search(page) or _PHOTO.search(page)
        return (html.unescape(m.group(1)), "miniature") if m else (None, "absent")
    m = _PHOTO.search(page)
    return (html.unescape(m.group(1)), "ok") if m else (None, "absent")


def _get(s: requests.Session, rl: RateLimiter, url: str, timeout: int) -> requests.Response:
    for _ in range(3):
        rl.wait()
        r = s.get(url, timeout=timeout)
        if r.status_code == 429:
            backoff_or_stop("telegram_web", float(r.headers.get("Retry-After", 60)))
            continue
        return r
    return r


def download(todo: pd.DataFrame, media_dir: str | Path = "data/media", max_n: int | None = None,
             session: requests.Session | None = None, rl: RateLimiter | None = None) -> dict:
    media_dir = Path(media_dir)
    media_dir.mkdir(parents=True, exist_ok=True)
    done = read_manifest(media_dir)
    s = session or requests.Session()
    s.headers.setdefault("User-Agent", "Mozilla/5.0 (moitrack-research)")
    rl = rl or RateLimiter("telegram_web")
    stats = {"deja_faits": 0, "ok": 0, "miniature": 0, "absent": 0, "echec": 0, "octets": 0, "arret": None}
    n = 0
    with (media_dir / MANIFEST).open("a", encoding="utf-8") as log:
        try:
            for r in todo.itertuples():
                if done.get(r.media_id, {}).get("etat") in ("ok", "miniature", "absent"):
                    stats["deja_faits"] += 1
                    continue
                if max_n is not None and n >= max_n:
                    break
                n += 1
                rec = {"media_id": r.media_id, "kind": r.kind, "url": r.url, "source": "t.me (aperçu public)",
                       "at": datetime.now(timezone.utc).isoformat()}
                try:
                    p = _get(s, rl, page_url(r.url), 30)
                    p.raise_for_status()
                    file_url, etat = parse(p.text, r.kind)
                    if file_url is None:
                        rec.update(etat="absent")      # message supprimé, chaîne fermée ou média non servi
                    else:
                        f = _get(s, rl, file_url, 120)
                        f.raise_for_status()
                        ext = ".mp4" if etat == "ok" and r.kind in ("video", "gif") else ".jpg"
                        path = media_dir / f"{safe_name(r.media_id)}{ext}"
                        path.write_bytes(f.content)
                        rec.update(etat=etat, path=str(path), octets=len(f.content),
                                   sha256=hashlib.sha256(f.content).hexdigest())
                        stats["octets"] += len(f.content)
                    stats[rec["etat"]] += 1
                except BudgetEpuise:
                    raise
                except Exception as ex:
                    rec.update(etat="echec", erreur=f"{type(ex).__name__}: {ex}"[:300])
                    stats["echec"] += 1
                log.write(json.dumps(rec, ensure_ascii=False) + "\n")
                log.flush()
        except BudgetEpuise as ex:
            stats["arret"] = str(ex)
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", default="data/store")
    ap.add_argument("--media-dir", default="data/media")
    ap.add_argument("--max", type=int, default=None)
    a = ap.parse_args()
    m = pd.read_parquet(Path(a.store) / "media.parquet")
    m = m[m["url"].str.startswith("tg://")].drop_duplicates("media_id")
    order = m["kind"].map({"video": 0, "photo": 1, "gif": 2}).fillna(3)
    todo = m.assign(_k=order).sort_values("_k")
    print("médias Telegram à traiter :", todo["kind"].value_counts().to_dict())
    print(json.dumps(download(todo, a.media_dir, a.max), ensure_ascii=False))


if __name__ == "__main__":
    main()

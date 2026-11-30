"""Collecte Telegram (phase 2) : LECTURE SEULE de chaînes publiques, avec le compte de l'utilisateur.

Telegram est le « centre de diffusion » de l'opération (CheckFirst, juin 2025) ; graines : les 673 chaînes de
leur liste publique (`data/externe/checkfirst_channels.txt`, github.com/CheckFirstHQ/Overload-June-2025-report).

Prudence (Telegram ne publie pas ses limites ; des attentes forcées de ~20 h sont rapportées après des usages
massifs) : ≤ 1 requête / 2 s ; ≤ 50 chaînes par passage (la résolution d'un nom de chaîne est la requête la
plus surveillée) ; on ne REJOINT jamais une chaîne ; arrêt TOTAL si Telegram impose plus de 5 min d'attente.
Les chaînes déjà traitées sont mémorisées : chaque passage reprend la suite de la liste.

Première fois seulement (à lancer par l'utilisateur dans SON terminal : Telegram envoie un code) :
    python -m moitrack.collectors.telegram --connexion
Ensuite :
    python -m moitrack.collectors.telegram --depuis 2026-11-15 --chaines 50
"""
from __future__ import annotations

import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from .base import BudgetEpuise, RateLimiter, backoff_or_stop, read_access

SESSION = "config/telegram"          # Telethon ajoute « .session »
CHAINES = Path("data/externe/checkfirst_channels.txt")
FAITES = Path("data/telegram_chaines_faites.txt")


def _client():
    from telethon import TelegramClient
    acc = read_access()
    c = TelegramClient(SESSION, int(acc["telegram_api_id"]), acc["telegram_api_hash"])
    c.flood_sleep_threshold = 0   # aucune attente automatique : c'est nous qui décidons (base.backoff_or_stop)
    return c, acc


async def connexion() -> None:
    c, acc = _client()
    await c.start(phone=acc["telegram_telephone"])   # demande le code reçu sur le téléphone (et le mot de passe 2FA)
    me = await c.get_me()
    print(f"Connecté (session enregistrée dans {SESSION}.session) : compte n° {me.id}")
    await c.disconnect()


def _msg_dict(m, channel: str) -> dict:
    d = {"id": m.id, "channel": channel, "date": m.date.isoformat() if m.date else None, "text": m.message or "",
         "views": m.views, "forwards": m.forwards, "media": type(m.media).__name__ if m.media else None,
         "urls": [], "fwd_from_channel": None, "reply_to": getattr(m.reply_to, "reply_to_msg_id", None) if m.reply_to else None}
    if m.media is not None:
        doc = getattr(m.media, "document", None)
        mime = getattr(doc, "mime_type", "") if doc else ""
        d["media_kind"] = "video" if mime.startswith("video") else "photo" if type(m.media).__name__ == "MessageMediaPhoto" \
            else ("gif" if "gif" in mime else "autre")
        dur = [a.duration for a in getattr(doc, "attributes", []) or [] if hasattr(a, "duration")] if doc else []
        d["duration_s"] = dur[0] if dur else None
    for e in m.entities or []:
        url = getattr(e, "url", None)
        if url:
            d["urls"].append(url)
    if m.fwd_from and getattr(m.fwd_from, "from_id", None) is not None:
        d["fwd_from_channel"] = getattr(m.fwd_from.from_id, "channel_id", None)
    return d


async def collect(since: str, n_channels: int, out_path: Path, max_msgs: int = 300) -> dict:
    from telethon.errors import FloodWaitError, UsernameInvalidError, UsernameNotOccupiedError, ChannelPrivateError
    rl = RateLimiter("telegram")
    c, _ = _client()
    await c.connect()
    if not await c.is_user_authorized():
        raise SystemExit("Pas encore connecté : lancer d'abord « python -m moitrack.collectors.telegram --connexion »")
    since_dt = datetime.fromisoformat(since).replace(tzinfo=timezone.utc)
    done = set(FAITES.read_text(encoding="utf-8").split()) if FAITES.exists() else set()
    todo = [x.strip() for x in CHAINES.read_text(encoding="utf-8").split() if x.strip() and x.strip() not in done][:n_channels]
    now = datetime.now(timezone.utc).isoformat()
    stats = {"chaines": 0, "introuvables": 0, "messages": 0, "arret": None}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("a", encoding="utf-8") as f, FAITES.open("a", encoding="utf-8") as fd:
        def write(kind, data, **ctx):
            f.write(json.dumps({"platform": "telegram", "collected_at": now, "kind": kind, "data": data, **ctx},
                               ensure_ascii=False, default=str) + "\n")
            f.flush()
        try:
            for name in todo:
                try:
                    rl.wait()
                    ent = await c.get_entity(name)
                    write("profile", {"username": getattr(ent, "username", None) or name, "id": ent.id,
                                      "title": getattr(ent, "title", ""), "date": getattr(ent, "date", None),
                                      "verified": getattr(ent, "verified", False), "scam": getattr(ent, "scam", False),
                                      "fake": getattr(ent, "fake", False)}, source="CheckFirst 2025")
                    n = 0
                    rl.wait()
                    async for m in c.iter_messages(ent, limit=max_msgs, wait_time=2):
                        if m.date and m.date < since_dt:
                            break
                        write("post", _msg_dict(m, getattr(ent, "username", None) or name), role="chaine")
                        n += 1
                    stats["messages"] += n
                    stats["chaines"] += 1
                except (UsernameInvalidError, UsernameNotOccupiedError, ChannelPrivateError, ValueError):
                    stats["introuvables"] += 1
                except FloodWaitError as ex:
                    backoff_or_stop("telegram", ex.seconds)
                    continue
                fd.write(name + "\n")
                fd.flush()
        except BudgetEpuise as ex:
            stats["arret"] = str(ex)
    await c.disconnect()
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--connexion", action="store_true")
    ap.add_argument("--depuis", default="2026-11-15")
    ap.add_argument("--chaines", type=int, default=50)
    ap.add_argument("--out", default="data/raw_telegram.jsonl")
    a = ap.parse_args()
    if a.connexion:
        asyncio.run(connexion())
    else:
        print(json.dumps(asyncio.run(collect(a.depuis, a.chaines, Path(a.out))), ensure_ascii=False))


if __name__ == "__main__":
    main()

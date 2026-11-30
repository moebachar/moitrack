"""Suivi en temps réel : toutes les N minutes, recollecte autour des cibles, relance toute l'analyse,
signale les NOUVELLES alertes, et le rapport se rafraîchit tout seul dans le navigateur.

    python -m moitrack.watch --targets targets/cibles_x.txt --base data/raw_x_boule.jsonl --minutes 30
    python -m moitrack.watch ... --once        # un seul passage (démo, tests)

Chaque passage :
  1. collecte X des dernières 24 h autour des cibles (posts, réponses, mentions) → data/live/passage_<date>.jsonl ;
  2. analyse complète sur les données de base (boule de neige) + tous les passages → sorties/sortie_live/ ;
  3. compare aux alertes déjà vues → sorties/sortie_live/nouvelles_alertes.csv (horodaté) + affichage.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import cli
from .collect_x import collect


def new_alerts(accounts, state_file: Path) -> list[dict]:
    """Alertes jamais vues lors des passages précédents (l'état est gardé dans un petit fichier)."""
    seen = set(json.loads(state_file.read_text(encoding="utf-8"))) if state_file.exists() else set()
    current = accounts[accounts["alerte"]] if len(accounts) else accounts
    fresh = [r for r in current.to_dict("records") if r["did"] not in seen]
    state_file.write_text(json.dumps(sorted(seen | set(current["did"]))), encoding="utf-8")
    return fresh


def one_pass(targets: list[str], base: list[str], out: Path, live: Path, db: str, limit: int,
             refresh_s: int, collect_now: bool = True, videos: str | None = None) -> list[dict]:
    live.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    if collect_now:
        f = live / f"passage_{now:%Y%m%d_%H%M}.jsonl"
        asyncio.run(collect(targets, f"{now - timedelta(days=1):%Y-%m-%d}", f"{now + timedelta(days=1):%Y-%m-%d}",
                            f, db, limit))
    raws = [p for p in base if Path(p).exists()] + sorted(str(p) for p in live.glob("passage_*.jsonl"))
    res = cli.run(raws, "signatures/matriochka.yaml", out, iocs="signatures/storm1516_iocs.yaml", videos=videos,
                  run_root=Path(out) / "runs")
    fresh = new_alerts(res.accounts, out / "alertes_vues.json")
    log = out / "nouvelles_alertes.csv"
    new_file = not log.exists()
    with log.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new_file:
            w.writerow(["detectee_le", "handle", "role", "score", "regles"])
        for r in fresh:
            w.writerow([f"{now:%Y-%m-%d %H:%M}", r["handle"], r["role"], r["score"], r["regles"]])
    report = out / "rapport.html"  # la page se recharge toute seule pendant le suivi
    html = report.read_text(encoding="utf-8")
    report.write_text(html.replace("<meta charset=\"utf-8\">",
                                   f"<meta charset=\"utf-8\"><meta http-equiv=\"refresh\" content=\"{refresh_s}\">", 1),
                      encoding="utf-8")
    print(f"[{now:%H:%M}] {len(fresh)} nouvelle(s) alerte(s)"
          + "".join(f"\n   ⚠ @{r['handle']} ({r['role']}, score {r['score']}) : {r['regles']}" for r in fresh))
    return fresh


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--targets", default="targets/cibles_x.txt")
    ap.add_argument("--base", nargs="*", default=["data/raw_x_boule.jsonl", "data/raw_x_boule2.jsonl"])
    ap.add_argument("--out", default="sorties/sortie_live")
    ap.add_argument("--live", default="data/live")
    ap.add_argument("--db", default="data/x_accounts.db")
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--limit", type=int, default=200, help="posts max par recherche et par cible")
    ap.add_argument("--videos", default="data/videos_boule.jsonl", help="texte lu dans les vidéos (moitrack.video)")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--sans-collecte", action="store_true", help="réanalyse seulement (démo hors ligne)")
    a = ap.parse_args()
    targets = [l.strip().lstrip("@") for l in Path(a.targets).read_text(encoding="utf-8").splitlines()
               if l.strip() and not l.strip().startswith("#")]
    while True:
        one_pass(targets, a.base, Path(a.out), Path(a.live), a.db, a.limit, int(a.minutes * 60),
                 collect_now=not a.sans_collecte, videos=a.videos)
        if a.once:
            break
        time.sleep(a.minutes * 60)


if __name__ == "__main__":
    main()

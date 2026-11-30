"""Socle commun des collecteurs : accès (config/acces.local) et limiteur de débit prudent.

Limites officielles relevées le 30 nov. 2026 et budgets retenus (nettement en dessous) :
  - Bluesky : createSession 30 / 5 min et 300 / jour par compte ; 3 000 requêtes / 5 min par IP
    (docs.bsky.app/docs/advanced-guides/rate-limits). Budget : 1 connexion réutilisée (session sauvegardée),
    ≤ 1 requête / s (10 % du plafond IP), ≤ 20 000 / jour.
  - Tumblr : 1 000 appels / h et 5 000 / jour par clé (tumblr.com/docs/api/v2). Budget : ≤ 1 requête / 8 s
    (450 / h) et ≤ 1 500 / jour.
  - Telegram : aucune limite publiée ; des attentes forcées (« FloodWait ») allant jusqu'à ~20 h sont rapportées
    après des usages massifs. Budget : ≤ 1 requête / 2 s, ≤ 2 000 / jour, lecture seule des chaînes publiques
    (jamais rejoindre), arrêt TOTAL si une attente forcée dépasse 5 min.
Les compteurs sont gardés sur le disque (`data/limites_debit.json`) : un redémarrage ne remet pas le budget à 0.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

ACCES = Path("config/acces.local")
COMPTEURS = Path("data/limites_debit.json")

BUDGETS = {  # intervalle minimal (s), maximum par heure, maximum par jour
    "bluesky": {"intervalle_s": 1.0, "par_heure": 6000, "par_jour": 20000},
    "tumblr": {"intervalle_s": 8.0, "par_heure": 450, "par_jour": 1500},
    "telegram": {"intervalle_s": 2.0, "par_heure": 600, "par_jour": 2000},
    # pages publiques t.me (aperçu web des chaînes) : AUCUN compte utilisé, seule l'adresse IP est exposée
    "telegram_web": {"intervalle_s": 1.5, "par_heure": 2400, "par_jour": 20000},
}


class BudgetEpuise(RuntimeError):
    """Le budget prudent est atteint : on arrête proprement (on reprendra plus tard)."""


def read_access(path: Path = ACCES) -> dict[str, str]:
    vals = {}
    if not path.exists():
        raise FileNotFoundError(f"{path} absent : copier config/acces.local.exemple et le remplir")
    for line in path.open(encoding="utf-8"):
        line = line.split("#", 1)[0].strip()
        if "=" in line:
            k, v = line.split("=", 1)
            if v.strip():
                vals[k.strip()] = v.strip()
    return vals


class RateLimiter:
    def __init__(self, platform: str, store: Path = COMPTEURS, clock=time.time, sleep=time.sleep):
        self.platform = platform
        self.b = BUDGETS[platform]
        self.store, self.clock, self.sleep = store, clock, sleep
        self.last = 0.0

    def _load(self) -> dict:
        if self.store.exists():
            try:
                return json.loads(self.store.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass
        return {}

    def _save(self, d: dict) -> None:
        self.store.parent.mkdir(parents=True, exist_ok=True)
        self.store.write_text(json.dumps(d, indent=1), encoding="utf-8")

    def wait(self) -> None:
        """À appeler AVANT chaque requête : attend l'intervalle minimal, vérifie les budgets horaire et quotidien."""
        now = self.clock()
        d = self._load()
        c = d.setdefault(self.platform, {"heure": "", "n_heure": 0, "jour": "", "n_jour": 0})
        dt = datetime.fromtimestamp(now, timezone.utc)
        h, j = dt.strftime("%Y-%m-%dT%H"), dt.strftime("%Y-%m-%d")
        if c["heure"] != h:
            c["heure"], c["n_heure"] = h, 0
        if c["jour"] != j:
            c["jour"], c["n_jour"] = j, 0
        if c["n_jour"] >= self.b["par_jour"]:
            raise BudgetEpuise(f"{self.platform} : budget quotidien prudent atteint ({self.b['par_jour']})")
        if c["n_heure"] >= self.b["par_heure"]:
            raise BudgetEpuise(f"{self.platform} : budget horaire prudent atteint ({self.b['par_heure']})")
        gap = self.b["intervalle_s"] - (now - self.last)
        if gap > 0:
            self.sleep(gap)
        self.last = self.clock()
        c["n_heure"] += 1
        c["n_jour"] += 1
        self._save(d)


def backoff_or_stop(platform: str, wait_s: float, max_wait_s: float = 300) -> None:
    """La plateforme demande d'attendre (429 / FloodWait) : on attend si c'est court, sinon on arrête tout."""
    if wait_s > max_wait_s:
        raise BudgetEpuise(f"{platform} demande d'attendre {int(wait_s)} s : arrêt complet par prudence")
    time.sleep(wait_s + 1)

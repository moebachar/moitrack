"""Pré-calcule les réponses de l'IA pour la démo (questions d'exemple + synthèses), quand la carte graphique est libre.

    .venv\\Scripts\\python -m plateforme.api.precalcul [--delai 900] [--question "…"] [--refaire]

Les réponses sont gardées dans data/plateforme.sqlite pour le passage affiché : la page IA les rend ensuite
instantanément (mention « réponse déjà calculée le … »). Sans délai serré ici : on attend le temps qu'il faut.
"""
from __future__ import annotations

import argparse
import sys
import time

from . import main


def lancer(questions: list[str], delai: int, refaire: bool) -> int:
    echecs = 0
    for q in questions:
        t = time.time()
        r = main.calculer_question(q, "precalcul", delai=delai, refaire=refaire)
        ok = "erreur" not in r
        echecs += not ok
        print(f"{'OK ' if ok else 'ÉCHEC'} {time.time() - t:5.0f} s  {q}" + ("" if ok else f"  → {r['erreur']}"), flush=True)
    for cle in ("passage", "groupe"):
        t = time.time()
        r = main.calculer_synthese(cle, refaire=refaire, delai=delai)
        ok = "erreur" not in r
        echecs += not ok
        print(f"{'OK ' if ok else 'ÉCHEC'} {time.time() - t:5.0f} s  synthèse « {cle} »" + ("" if ok else f"  → {r['erreur']}"),
              flush=True)
    return echecs


def principal() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--delai", type=int, default=900, help="secondes d'attente maximale par réponse")
    ap.add_argument("--question", action="append", help="question en plus des exemples (répétable)")
    ap.add_argument("--refaire", action="store_true", help="recalculer même si une réponse est déjà gardée")
    a = ap.parse_args()
    print(f"Passage : {main.D.passage['nom']}", flush=True)
    qs = [e["q"] for e in main.EXEMPLES_IA] + (a.question or [])
    sys.exit(1 if lancer(qs, a.delai, a.refaire) else 0)


if __name__ == "__main__":
    principal()

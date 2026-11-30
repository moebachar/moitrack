"""Tableau de bord unique du projet : TOUS les chiffres au même endroit, recalculés à partir des fichiers réels.

    python -m moitrack.tableau          → écrit TABLEAU_DE_BORD.md à la racine du projet

Rassemble : avancement des phases, données par plateforme, progression de l'extraction des médias, banc
vision, comparaison de toutes les méthodes (règles, IA, GNN, LLM), lots vérifiés à l'aveugle, budgets de
débit des plateformes, lien vers le dernier passage détaillé (runs/…/kpi_pipeline.md).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd

OUT = Path("TABLEAU_DE_BORD.md")


def _n_lines(p: str | Path) -> int:
    p = Path(p)
    return sum(1 for _ in p.open(encoding="utf-8")) if p.exists() else 0


def _json(p: str | Path):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def section_donnees() -> list[str]:
    rows = []
    for name, files in (("X", ["data/raw_x_boule.jsonl", "data/raw_x_boule2.jsonl", "data/raw_x_lot2_cibles.jsonl"]),
                        ("Bluesky", ["data/raw_bluesky.jsonl", "data/raw_bluesky_essai.jsonl"]),
                        ("Tumblr", ["data/raw_tumblr.jsonl", "data/raw_tumblr_essai.jsonl"]),
                        ("Telegram", ["data/raw_telegram.jsonl"])):
        posts = prof = 0
        for f in files:
            if Path(f).exists():
                for line in Path(f).open(encoding="utf-8"):
                    k = line[:200]
                    posts += '"kind": "post"' in k
                    prof += '"kind": "profile"' in k
        rows.append(f"| {name} | {posts} | {prof} |")
    st = _json("data/store/kpi.json") or {}
    l = st.get("lignes", {})
    return ["## 2. Données collectées", "", "| Plateforme | Posts bruts | Profils bruts |", "|---|---|---|", *rows, "",
            f"Modèle unifié (`data/store`) : {l.get('posts', '?')} posts, {l.get('accounts', '?')} comptes, "
            f"{l.get('media', '?')} médias, {l.get('edges', '?')} liens ; doublons {st.get('doublons')}, "
            f"posts sans auteur connu : {st.get('posts_sans_auteur_connu')}.", ""]


def section_extraction() -> list[str]:
    man = [json.loads(l) for l in Path("data/media/manifest.jsonl").open(encoding="utf-8")] if Path("data/media/manifest.jsonl").exists() else []
    ok = {m["media_id"]: m["kind"] for m in man if m.get("etat") == "ok"}
    fail = sum(1 for m in man if m.get("etat") == "echec")
    ocr = [json.loads(l) for l in Path("data/media_ocr.jsonl").open(encoding="utf-8")] if Path("data/media_ocr.jsonl").exists() else []
    aud = _n_lines("data/media_audio.jsonl")
    by = pd.Series([v for v in ok.values()]).value_counts().to_dict() if ok else {}
    done = pd.Series([r["kind"] for r in ocr]).value_counts().to_dict() if ocr else {}
    lines = ["## 3. Extraction du contenu des médias", "",
             "| Type | Téléchargés | Lus (OCR) | Progression |", "|---|---|---|---|"]
    for k in ("photo", "video", "gif"):
        t, d = by.get(k, 0), done.get(k, 0)
        lines.append(f"| {k} | {t} | {d} | {round(100 * d / t) if t else 0} % |")
    nv = by.get("video", 0)
    lines += [f"| voix (vidéos) | {nv} | {aud} transcrites | {round(100 * aud / nv) if nv else 0} % |", "",
              f"Médias disparus ou bloqués : {fail}. Images clés vision : "
              f"{len(pd.read_parquet('data/vision/keyframes.parquet')) if Path('data/vision/keyframes.parquet').exists() else 0}.", ""]
    return lines


def section_methodes() -> list[str]:
    lines = ["## 4. Comparaison des méthodes (protocole figé, notes hors pli)", ""]
    for title, p in (("Ligne de base (29 nov.)", "runs/reference_29nov/evaluation.md"),
                     ("GNN (dernier entraînement)", "data/graph/evaluation_gnn.md")):
        if Path(p).exists():
            t = Path(p).read_text(encoding="utf-8").split("\n")
            first = t.index(next(x for x in t if x.startswith("|")))
            table = []
            for x in t[first:]:          # seulement le premier tableau (s'arrête à la première ligne vide)
                if not x.startswith("|"):
                    break
                table.append(x)
            lines += [f"**{title}** (`{p}`)", "", *table, ""]
    llm = _json("data/llm/evaluation.json")
    if llm:
        lines += [f"**LLM (lecture structurée, critère v2)** : bots repérés {llm['bots_reperes']}/{llm['comptes_bots']} ; "
                  f"humains repérés à tort {llm['humains_reperes']}/{llm['comptes_humains']} "
                  f"(IC95 {llm['fausses_alertes_ic95']}).", ""]
    bench = _json("data/vision/banc_doublons.json")
    if bench:
        r = bench["resultats"]
        lines += ["**Vision — retrouver une image modifiée (rappel@1)**", "",
                  "| Méthode | " + " | ".join(next(iter(r.values())).keys()) + " |", "|---" * (1 + len(next(iter(r.values())))) + "|"]
        for m, d in r.items():
            lines.append(f"| {m} | " + " | ".join(str(v["rappel@1"]) for v in d.values()) + " |")
        lines.append("")
    return lines


def section_lots() -> list[str]:
    lines = ["## 5. Vérifications à l'aveugle", "", "| Lot : famille | Comptes | Bots MOI | Humains |", "|---|---|---|---|"]
    for p in sorted(Path("verite_terrain").glob("verification_lot*_resultats.csv")):
        m = pd.read_csv(p)
        for g, s in m.groupby("groupe"):
            lines.append(f"| {p.stem.replace('_resultats', '')} : {g} | {len(s)} | {(s['verdict'] == 'bot_moi').sum()} | "
                         f"{(s['verdict'] == 'humain').sum()} |")
    lab = pd.read_csv("verite_terrain/labels_analyste.csv") if Path("verite_terrain/labels_analyste.csv").exists() else None
    if lab is not None:
        lines += ["", f"Étiquettes vérifiées : {int((lab['label'] == 1).sum())} bots, {int((lab['label'] == 0).sum())} "
                      "humains (+ comptes VIGINUM étiquetés à la collecte)."]
    return lines + [""]


def section_budgets() -> list[str]:
    d = _json("data/limites_debit.json") or {}
    from .collectors.base import BUDGETS
    lines = ["## 6. Budgets de débit des plateformes (aujourd'hui)", "", "| Plateforme | Requêtes aujourd'hui | Budget prudent / jour |",
             "|---|---|---|"]
    for p, b in BUDGETS.items():
        lines.append(f"| {p} | {d.get(p, {}).get('n_jour', 0)} | {b['par_jour']} |")
    return lines + [""]


PHASES = [("0", "Tableau de bord + banc d'évaluation", "runs/reference_29nov/evaluation.md"),
          ("1", "Modèle de données unifié", "data/store/kpi.json"),
          ("2", "Autres plateformes (Bluesky, Tumblr, Telegram)", "data/raw_telegram.jsonl"),
          ("3", "Extraction (OCR, voix)", "data/media_audio.jsonl"),
          ("4", "Vision robuste (doublons, gabarits, logos)", "data/vision/galerie_logos.parquet"),
          ("5", "Règles de contenu v3", "signatures/matriochka_v3.yaml"),
          ("6", "Graphe hétérogène", "data/graph/hetero.pt"),
          ("7", "GNN", "data/graph/evaluation_gnn.md"),
          ("8", "LLM local", "data/llm/evaluation.json"),
          ("9", "Export JSON (future page web)", "*/export/run.json"),
          ("10", "Lot 3 à l'aveugle", "verite_terrain/verification_lot3_resultats.csv")]


def etat(n: str, p: str) -> str:
    """État réel d'une phase : terminée, en cours (avec pourcentage) ou à faire."""
    if n == "2":
        done = _n_lines("data/telegram_chaines_faites.txt")
        total = _n_lines("data/externe/checkfirst_channels.txt")
        return f"⏳ en cours — Bluesky ✅, Tumblr ⚠️ (tags vides), Telegram {done}/{total} chaînes"
    if n == "3":
        man = Path("data/media/manifest.jsonl")
        n_ok = sum('"etat": "ok"' in l for l in man.open(encoding="utf-8")) if man.exists() else 0
        n_ocr, n_aud = _n_lines("data/media_ocr.jsonl"), _n_lines("data/media_audio.jsonl")
        pct = round(100 * n_ocr / n_ok) if n_ok else 0
        return f"⏳ en cours — OCR {pct} % des médias, voix {n_aud} vidéos" if pct < 100 else "✅ terminée"
    if n == "4":
        return "⏳ code ✅, banc ✅ ; galerie de logos et doublons sur tout : après l'extraction"             if not Path(p).exists() else "✅"
    if n == "9":
        ex = sorted(Path(".").glob("sorties/*/export/run.json"))
        return f"✅ code fait ({ex[-1].parent.parent}/export) — à régénérer à chaque passage" if ex else "⏳ à faire"
    if n in ("5", "7", "8"):
        return "✅ fait — à valider sur le lot 3" if Path(p).exists() else "⏳ à faire"
    return "✅ terminée" if Path(p).exists() else "⏳ à faire"


def main() -> None:
    lines = [f"# Tableau de bord moitrack — mis à jour le {datetime.now():%d/%m/%Y à %H:%M}", "",
             "Régénérer : `.venv\\Scripts\\python -m moitrack.tableau`. Récit détaillé : `docs/comptes_rendus.md`.", "",
             "## 1. Avancement des phases", "", "| Phase | Contenu | État |", "|---|---|---|"]
    lines += [f"| {n} | {t} | {etat(n, p)} |" for n, t, p in PHASES]
    lines.append("")
    for sec in (section_donnees, section_extraction, section_methodes, section_lots, section_budgets):
        try:
            lines += sec()
        except Exception as ex:  # un fichier en cours d'écriture ne doit pas empêcher le reste
            lines += [f"*(section {sec.__name__} indisponible : {type(ex).__name__})*", ""]
    runs = sorted(Path("runs").glob("*/kpi_pipeline.md"))
    if runs:
        lines += ["## 7. Dernier passage détaillé (flux entre étapes, traçabilité d'éléments réels)", "", f"`{runs[-1]}`", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"écrit : {OUT}")


if __name__ == "__main__":
    main()

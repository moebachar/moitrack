"""Page IA : questions en français sur les données, et synthèses prêtes. LLM local (Qwen3-8B via Ollama).

Garde-fous (comme moitrack/llm.py) :
- l'IA ne voit QUE des extraits numérotés tirés des données (comptes, preuves, lectures de vidéos, opérations) ;
- elle doit citer ses extraits ; un numéro qui n'existe pas est retiré, une phrase sans source valide est retirée ;
- si l'IA locale n'est pas démarrée, occupée ou trop lente, on le dit : aucune réponse n'est inventée à sa place.

Recette du 2 déc. : la carte graphique est partagée avec la lecture des vidéos (OCR, voix) → délai maximal
(MOITRACK_IA_DELAI, 90 s par défaut), une seule demande à la fois (sinon « IA occupée » tout de suite), et les
réponses déjà calculées sont gardées (voir main.py et precalcul.py pour la démo).
"""
from __future__ import annotations

import json
import os
import re
import threading
import unicodedata
from collections import Counter

import requests

from . import config
from .donnees import Donnees

SCHEMA = {
    "type": "object",
    "properties": {
        "suffisant": {"type": "boolean"},
        "phrases": {"type": "array", "items": {
            "type": "object",
            "properties": {"texte": {"type": "string"}, "sources": {"type": "array", "items": {"type": "integer"}}},
            "required": ["texte", "sources"]}},
    },
    "required": ["suffisant", "phrases"],
}

SYSTEME = (
    "Tu es l'assistant d'une équipe d'analystes qui suit la campagne de désinformation Matriochka. "
    "On te donne des EXTRAITS numérotés tirés des données de l'outil, puis une question. Réponds en français, "
    "en 2 à 5 phrases courtes et factuelles, UNIQUEMENT à partir des extraits. Chaque phrase doit citer, dans "
    "« sources », les numéros des extraits qui la justifient. N'invente aucun nom, chiffre ni date. Ce sont des "
    "indices, pas des verdicts : n'écris jamais qu'un compte est coupable ; dis « signalé », « indice », « preuve ». "
    "Si les extraits ne suffisent pas, mets « suffisant » à false et explique en une phrase ce qui manque.")

MOTS_VIDES = set("""le la les un une des de du d l et ou a à au aux en dans sur pour par avec ce cet cette ces qui que quoi
quel quelle quels quelles est sont ont été il elle ils elles on nous vous je tu se sa son ses leur leurs pas ne plus moins
comment pourquoi combien quand où y a-t-il t il-y-a resume résume résumer donne dis moi liste montre""".split())

DELAI_S = int(os.environ.get("MOITRACK_IA_DELAI", "90"))
_occupee = threading.Lock()          # une seule demande à la fois : la carte graphique est partagée avec le pipeline

OCCUPEE = ("L'IA est occupée : une autre question est en cours de calcul. Réessayez dans une minute ; les réponses "
           "et synthèses déjà calculées restent lisibles.")
TROP_LONG = (f"L'IA est occupée : elle n'a pas répondu en {DELAI_S} secondes, car la carte graphique sert en ce moment "
             "à la lecture des vidéos. Réessayez plus tard ; les réponses déjà calculées restent disponibles.")
ARRETEE = "L'IA locale n'est pas démarrée (serveur Ollama). Le reste de la plateforme fonctionne normalement."


class IAIndisponible(Exception):
    """Message à montrer tel quel à l'analyste."""


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def _mots(s: str) -> list[str]:
    return [m for m in re.findall(r"[a-z0-9_@.]{2,}", _norm(s)) if m not in MOTS_VIDES]


def cle_question(q: str) -> str:
    """Clé de cache : la question sans casse, accents ni ponctuation."""
    return " ".join(re.findall(r"[a-z0-9@_.]+", _norm(q)))


MOIS = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "aout": 8,
        "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12, "nov": 11, "oct": 10, "sept": 9, "dec": 12}


def _dates(q: str) -> list[str]:
    out = []
    for j, m in re.findall(r"\b(\d{1,2})\s+([a-zéû]+)", _norm(q)):
        if m in MOIS:
            out.append(f"2026-{MOIS[m]:02d}-{int(j):02d}")
    return out


def _v(x) -> str | None:
    """Valeur lisible ou None : filtre None, NaN, « nan », chaîne vide (recette du 2 déc. : « indiqués comme 'nan' »)."""
    if x is None or (isinstance(x, float) and x != x):
        return None
    t = str(x).strip()
    return None if not t or t.lower() in ("nan", "none", "null") else t


def disponible() -> dict:
    try:
        tags = requests.get(f"{config.OLLAMA}/api/tags", timeout=3).json()
        noms = [m["name"] for m in tags.get("models", [])]
        ok = any(n.startswith(config.MODELE.split(":")[0]) for n in noms)
        return {"disponible": ok, "occupee": _occupee.locked(), "delai_s": DELAI_S,
                "message": None if ok else "Le modèle de l'IA locale n'est pas installé."}
    except Exception:
        return {"disponible": False, "occupee": False, "delai_s": DELAI_S, "message": ARRETEE}


def _chat(messages: list[dict], delai: int | None = None) -> dict:
    if not _occupee.acquire(blocking=False):
        raise IAIndisponible(OCCUPEE)
    try:
        body = {"model": config.MODELE, "messages": messages, "stream": False, "think": False, "format": SCHEMA,
                "options": {"temperature": 0.0, "num_ctx": 8192}, "keep_alive": "10m"}
        try:
            r = requests.post(f"{config.OLLAMA}/api/chat", json=body, timeout=(5, delai or DELAI_S))
        except requests.Timeout:
            raise IAIndisponible(TROP_LONG)
        except requests.ConnectionError:
            raise IAIndisponible(ARRETEE)
        r.raise_for_status()
        return json.loads(r.json()["message"]["content"])
    finally:
        _occupee.release()


# ---------------------------------------------------------------- documents interrogeables
def documents(d: Donnees) -> list[dict]:
    """Un document = un extrait citable, avec le lien vers sa page dans la plateforme."""
    docs = []
    for c in d.comptes.values():
        if not (c.get("alerte") or c.get("groupe") is not None or c.get("etiquette") == 1):
            continue
        raisons = "; ".join(f"{p['libelle']} ({p['preuve']})" for p in c["preuves"][:5])
        etiq = {1: " Déjà confirmé comme bot par une vérification.", 0: " Vérifié comme humain."}.get(c.get("etiquette"), "")
        groupe = f", groupe suspect {c['groupe'] + 1}" if c.get("groupe") is not None else ""
        docs.append({"type": "Fiche compte", "titre": f"@{c['pseudo']}", "lien": f"/comptes/{c['id']}",
                     "texte": f"Compte @{c['pseudo']} ({c['plateforme']}), {'en alerte' if c['alerte'] else 'retenu'}"
                              f"{groupe}. Raisons : {raisons}.{etiq}",
                     "detail": f"{len(c['preuves'])} raisons"})
        for lec in c.get("lectures_llm") or []:
            resume = _v(lec.get("resume"))
            if not resume:
                continue
            p = d.post(lec["post_id"]) or {}
            jour = (p.get("date") or "")[:10]
            texte = f"Publication de @{c['pseudo']}{' du ' + jour if jour else ''} : {resume}"
            if _v(lec.get("personne_visee")):
                texte += f" Personne visée : {_v(lec.get('personne_visee'))}."
            if _v(lec.get("media_presente_comme_source")):
                texte += f" Média présenté comme source : {_v(lec.get('media_presente_comme_source'))}."
            docs.append({"type": "Publication", "titre": f"@{c['pseudo']} — lecture du contenu",
                         "lien": f"/comptes/{c['id']}", "date": jour, "texte": texte, "detail": jour})
    for g in d.groupes.values():
        docs.append({"type": "Réseau", "titre": f"Groupe suspect {g['groupe'] + 1}", "lien": "/reseau",
                     "texte": f"Groupe suspect {g['groupe'] + 1} : {g['n_comptes']} comptes ({g['comptes']}), "
                              f"{g['n_alertes']} en alerte. Pourquoi : {g['pourquoi']}.",
                     "detail": f"{g['n_comptes']} comptes"})
    for o in d.operations_documentees:
        docs.append({"type": "Opération", "titre": o["cible"], "lien": f"/operations/{o['id']}", "date": o["date"],
                     "texte": f"Opération documentée par Antibot4Navalny le {o['date']} ({o['moi']}), cible : "
                              f"{o['cible']}, plateformes : {', '.join(o['plateformes']) or 'non précisées'}. {o['resume']}",
                     "detail": o["date"], "operation": True})
    return docs


RECENT = re.compile(r"\b(recente?s?|derniere?s?)\b")


def chercher(d: Donnees, question: str, n: int = 8) -> list[dict]:
    mots = _mots(question)
    dates = _dates(question)
    docs = documents(d)
    df = Counter(m for doc in docs for m in set(_mots(doc["texte"])))
    # « l'opération la plus récente », « la dernière opération » : les opérations les plus récentes d'abord
    bonus: dict[int, float] = {}
    if RECENT.search(_norm(question)):
        ops = sorted((x for x in docs if x.get("operation")), key=lambda x: x.get("date") or "", reverse=True)
        bonus = {id(x): 3.0 - i for i, x in enumerate(ops[:3])}
    scores = []
    for doc in docs:
        t = _norm(doc["texte"])
        s = sum(1.0 / (1 + df.get(m, 0)) ** 0.5 for m in mots if m.lstrip("@") in t)
        if dates and doc.get("date") in dates:
            s += 3
        s += bonus.get(id(doc), 0)
        if s > 0:
            scores.append((s, doc))
    scores.sort(key=lambda x: -x[0])
    return [doc for _, doc in scores[:n]]


def repondre(d: Donnees, question: str, delai: int | None = None) -> dict:
    etat = disponible()
    if not etat["disponible"]:
        return {"erreur": etat["message"]}
    sources = chercher(d, question)
    if not sources:
        return {"suffisant": False, "phrases": [{"texte": "Je n'ai trouvé aucun élément des données qui corresponde à "
                                                 "cette question. Essayez de citer un compte, une date ou un média.",
                                                 "sources": []}], "sources": []}
    extraits = "\n".join(f"[{i + 1}] ({s['type']}) {s['texte'][:900]}" for i, s in enumerate(sources))
    try:
        out = _chat([{"role": "system", "content": SYSTEME},
                     {"role": "user", "content": f"EXTRAITS :\n{extraits}\n\nQUESTION : {question}"}], delai)
    except IAIndisponible as e:
        return {"erreur": str(e), "occupee": True}
    return _verifier(out, sources)


def _verifier(out: dict, sources: list[dict]) -> dict:
    phrases, utilises = [], set()
    for ph in out.get("phrases") or []:
        refs = sorted({int(n) for n in ph.get("sources") or [] if isinstance(n, int) and 1 <= n <= len(sources)})
        texte = (ph.get("texte") or "").strip()
        if not texte:
            continue
        if not refs and out.get("suffisant", True):
            continue                     # phrase sans source valide : retirée
        phrases.append({"texte": texte, "sources": refs})
        utilises.update(refs)
    if not phrases:
        phrases = [{"texte": "L'IA n'a pas pu produire de réponse sourcée à partir des données.", "sources": []}]
    # renumérote les sources effectivement citées
    ordre = {n: i + 1 for i, n in enumerate(sorted(utilises))}
    for ph in phrases:
        ph["sources"] = [ordre[n] for n in ph["sources"]]
    srcs = [{**{k: sources[n - 1][k] for k in ("type", "titre", "lien")}, "detail": sources[n - 1].get("detail"),
             "n": ordre[n]} for n in sorted(utilises)]
    return {"suffisant": bool(out.get("suffisant", True)), "phrases": phrases, "sources": srcs}


# ---------------------------------------------------------------- synthèses prêtes
def faits_du_passage(d: Donnees, suivis: dict) -> list[dict]:
    p = d.passage
    alertes = [c for c in d.comptes.values() if c["alerte"]]
    regles = Counter(pv["libelle"] for c in alertes for pv in c["preuves"][:1])
    statuts = Counter((suivis.get(c["id"]) or {}).get("statut", "nouveau") for c in alertes)
    medias = d.medias_imites()[:3]
    ops = d.operations_documentees[:3]
    faits = [
        {"type": "Alertes", "titre": "Dernière analyse", "lien": "/alertes",
         "texte": f"L'analyse du {p['exporte_le'][:10]} a examiné {p['comptes_analyses']} comptes et en a signalé "
                  f"{p['alertes']}.",
         "detail": f"{p['alertes']} alertes"},
        {"type": "Alertes", "titre": "Raisons principales", "lien": "/alertes",
         "texte": "Raison principale la plus fréquente : " + "; ".join(f"{k} ({v} comptes)" for k, v in regles.most_common(3)),
         "detail": "raisons"},
        {"type": "Alertes", "titre": "Suivi par l'équipe", "lien": "/alertes",
         "texte": "Statut des alertes : " + ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in statuts.items()),
         "detail": "statuts"},
    ]
    if medias:
        faits.append({"type": "Preuves", "titre": "Médias imités", "lien": "/preuves",
                      "texte": "Médias dont le nom est lu dans des vidéos de comptes retenus : "
                               + ", ".join(f"{m['nom']} ({m['n']} vidéos)" for m in medias), "detail": "galerie"})
    for g in list(d.groupes.values())[:2]:
        faits.append({"type": "Réseau", "titre": f"Groupe suspect {g['groupe'] + 1}", "lien": "/reseau",
                      "texte": f"Groupe suspect {g['groupe'] + 1} : {g['n_comptes']} comptes, {g['n_alertes']} en alerte ; "
                               f"{g['pourquoi'][:300]}", "detail": f"{g['n_comptes']} comptes"})
    for o in ops:
        faits.append({"type": "Opération", "titre": o["cible"], "lien": f"/operations/{o['id']}",
                      "texte": f"Opération documentée le {o['date']} : {o['cible']} — {o['resume']}", "detail": o["date"]})
    return faits


def synthese_ia(faits: list[dict], consigne: str, delai: int | None = None) -> dict:
    etat = disponible()
    if not etat["disponible"]:
        return {"erreur": etat["message"]}
    extraits = "\n".join(f"[{i + 1}] ({f['type']}) {f['texte']}" for i, f in enumerate(faits))
    try:
        out = _chat([{"role": "system", "content": SYSTEME},
                     {"role": "user", "content": f"EXTRAITS :\n{extraits}\n\nQUESTION : {consigne}"}], delai)
    except IAIndisponible as e:
        return {"erreur": str(e), "occupee": True}
    except Exception as e:
        return {"erreur": f"L'IA locale n'a pas pu répondre ({type(e).__name__})."}
    return _verifier(out, faits)

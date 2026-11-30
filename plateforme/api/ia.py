"""Page IA : questions en français sur les données, et synthèses prêtes. LLM local (Qwen3-8B via Ollama).

Garde-fous (comme moitrack/llm.py) :
- l'IA ne voit QUE des extraits numérotés tirés des données (comptes, preuves, lectures de vidéos, opérations) ;
- elle doit citer ses extraits ; un numéro qui n'existe pas est retiré, une phrase sans source valide est retirée ;
- si l'IA locale n'est pas démarrée, on le dit : aucune réponse n'est inventée à sa place.
"""
from __future__ import annotations

import json
import re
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


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def _mots(s: str) -> list[str]:
    return [m for m in re.findall(r"[a-z0-9_@.]{2,}", _norm(s)) if m not in MOTS_VIDES]


MOIS = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "aout": 8,
        "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12, "nov": 11, "oct": 10, "sept": 9, "dec": 12}


def _dates(q: str) -> list[str]:
    out = []
    for j, m in re.findall(r"\b(\d{1,2})\s+([a-zéû]+)", _norm(q)):
        if m in MOIS:
            out.append(f"2026-{MOIS[m]:02d}-{int(j):02d}")
    return out


def disponible() -> dict:
    try:
        tags = requests.get(f"{config.OLLAMA}/api/tags", timeout=3).json()
        noms = [m["name"] for m in tags.get("models", [])]
        ok = any(n.startswith(config.MODELE.split(":")[0]) for n in noms)
        return {"disponible": ok, "modele": config.MODELE,
                "message": None if ok else f"Le modèle {config.MODELE} n'est pas installé dans Ollama."}
    except Exception:
        return {"disponible": False, "modele": config.MODELE,
                "message": "L'IA locale n'est pas démarrée (serveur Ollama). Voir plateforme/README.md."}


def _chat(messages: list[dict], timeout: int = 240) -> dict:
    body = {"model": config.MODELE, "messages": messages, "stream": False, "think": False, "format": SCHEMA,
            "options": {"temperature": 0.0, "num_ctx": 8192}}
    r = requests.post(f"{config.OLLAMA}/api/chat", json=body, timeout=timeout)
    r.raise_for_status()
    return json.loads(r.json()["message"]["content"])


# ---------------------------------------------------------------- documents interrogeables
def documents(d: Donnees) -> list[dict]:
    """Un document = un extrait citable, avec le lien vers sa page dans la plateforme."""
    docs = []
    for c in d.comptes.values():
        if not (c.get("alerte") or c.get("groupe") is not None or c.get("etiquette") == 1):
            continue
        raisons = "; ".join(f"{p['libelle']} ({p['preuve']})" for p in c["preuves"][:5])
        etiq = {1: " Déjà confirmé comme bot par une vérification.", 0: " Vérifié comme humain."}.get(c.get("etiquette"), "")
        docs.append({"type": "Fiche compte", "titre": f"@{c['pseudo']}", "lien": f"/comptes/{c['id']}",
                     "texte": f"Compte @{c['pseudo']} ({c['plateforme']}), {'en alerte' if c['alerte'] else 'retenu'}"
                              f"{', groupe suspect n° ' + str(c['groupe']) if c.get('groupe') is not None else ''}. "
                              f"Raisons : {raisons}.{etiq}",
                     "detail": f"{len(c['preuves'])} raisons"})
        for lec in c.get("lectures_llm") or []:
            if lec.get("resume"):
                p = d.post(lec["post_id"]) or {}
                docs.append({"type": "Publication", "titre": f"@{c['pseudo']} — lecture du contenu",
                             "lien": f"/comptes/{c['id']}", "date": (p.get("date") or "")[:10],
                             "texte": f"Publication de @{c['pseudo']} du {(p.get('date') or '?')[:10]} : {lec['resume']}"
                                      f" Personne visée : {lec.get('personne_visee') or 'aucune'}. Média présenté comme "
                                      f"source : {lec.get('media_presente_comme_source') or 'aucun'}.",
                             "detail": (p.get("date") or "")[:10]})
    for g in d.groupes.values():
        docs.append({"type": "Réseau", "titre": f"Groupe suspect n° {g['groupe']}", "lien": "/reseau",
                     "texte": f"Groupe suspect n° {g['groupe']} : {g['n_comptes']} comptes ({g['comptes']}), "
                              f"{g['n_alertes']} en alerte. Pourquoi : {g['pourquoi']}.",
                     "detail": f"{g['n_comptes']} comptes"})
    for o in d.operations_documentees:
        docs.append({"type": "Opération", "titre": o["cible"], "lien": f"/operations/{o['id']}", "date": o["date"],
                     "texte": f"Opération documentée par Antibot4Navalny le {o['date']} ({o['moi']}), cible : "
                              f"{o['cible']}, plateformes : {', '.join(o['plateformes'])}. {o['resume']}",
                     "detail": o["date"]})
    return docs


def chercher(d: Donnees, question: str, n: int = 8) -> list[dict]:
    mots = _mots(question)
    dates = _dates(question)
    docs = documents(d)
    df = Counter(m for doc in docs for m in set(_mots(doc["texte"])))
    scores = []
    for doc in docs:
        t = _norm(doc["texte"])
        s = sum(1.0 / (1 + df.get(m, 0)) ** 0.5 for m in mots if m.lstrip("@") in t)
        if dates and doc.get("date") in dates:
            s += 3
        if s > 0:
            scores.append((s, doc))
    scores.sort(key=lambda x: -x[0])
    return [doc for _, doc in scores[:n]]


def repondre(d: Donnees, question: str) -> dict:
    etat = disponible()
    if not etat["disponible"]:
        return {"erreur": etat["message"]}
    sources = chercher(d, question)
    if not sources:
        return {"suffisant": False, "phrases": [{"texte": "Je n'ai trouvé aucun élément des données qui corresponde à "
                                                 "cette question. Essayez de citer un compte, une date ou un média.",
                                                 "sources": []}], "sources": []}
    extraits = "\n".join(f"[{i + 1}] ({s['type']}) {s['texte'][:900]}" for i, s in enumerate(sources))
    out = _chat([{"role": "system", "content": SYSTEME},
                 {"role": "user", "content": f"EXTRAITS :\n{extraits}\n\nQUESTION : {question}"}])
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
        {"type": "Alertes", "titre": f"Passage {p['nom']}", "lien": "/alertes",
         "texte": f"Le passage du {p['exporte_le'][:10]} a analysé {p['comptes_analyses']} comptes et signalé "
                  f"{p['alertes']} comptes (signature {p['signature']['moi']} v{p['signature']['version']}).",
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
        faits.append({"type": "Réseau", "titre": f"Groupe n° {g['groupe']}", "lien": "/reseau",
                      "texte": f"Groupe suspect n° {g['groupe']} : {g['n_comptes']} comptes, {g['n_alertes']} en alerte ; "
                               f"{g['pourquoi'][:300]}", "detail": f"{g['n_comptes']} comptes"})
    for o in ops:
        faits.append({"type": "Opération", "titre": o["cible"], "lien": f"/operations/{o['id']}",
                      "texte": f"Opération documentée le {o['date']} : {o['cible']} — {o['resume']}", "detail": o["date"]})
    return faits


def synthese_ia(faits: list[dict], consigne: str) -> dict:
    etat = disponible()
    if not etat["disponible"]:
        return {"erreur": etat["message"]}
    extraits = "\n".join(f"[{i + 1}] ({f['type']}) {f['texte']}" for i, f in enumerate(faits))
    try:
        out = _chat([{"role": "system", "content": SYSTEME},
                     {"role": "user", "content": f"EXTRAITS :\n{extraits}\n\nQUESTION : {consigne}"}])
    except requests.Timeout:
        return {"erreur": "L'IA locale met trop de temps à répondre : la carte graphique est sans doute occupée par "
                          "le pipeline (lecture des vidéos). Réessayez quand elle sera libre."}
    except Exception as e:
        return {"erreur": f"L'IA locale n'a pas pu répondre ({type(e).__name__})."}
    return _verifier(out, faits)

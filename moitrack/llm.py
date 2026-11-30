"""LLM local et souverain (phase 8) : Qwen3-8B servi par Ollama sur la GTX 1080 — rien ne sort de la machine.

Il CROISE les parties du pipeline, avec des garde-fous :
  1. lecture structurée d'un récit : à partir du texte du post + texte lu à l'écran + voix transcrite, il
     remplit un schéma imposé (personne visée, accusation, média imité, appel à vérifier…) ;
  2. explication d'un groupe suspect : à partir des preuves (signes, textes, identifiants de posts), un
     résumé en français qui CITE les posts ; chaque citation est vérifiée (un identifiant inventé est rejeté) ;
  3. rapprochement DISARM : choix dans une liste FERMÉE de techniques (référentiel DISARM-FR de VIGINUM) ;
     un code hors liste est rejeté.
Le LLM suggère ; il ne modifie aucun score, sauf si une ablation (moitrack/evaluate.py) prouve un gain.

Serveur (version portable d'Ollama 0.40, dans tools/ollama) — sur cette machine, lancer avec le moteur VULKAN :
    OLLAMA_VULKAN=1 CUDA_VISIBLE_DEVICES=-1 OLLAMA_MODELS=X:/moi_track/data/ollama_models tools/ollama/ollama.exe serve
Le moteur CUDA d'Ollama plante sur la GTX 1080 avec le pilote 566.36 (« PTX compiled with an unsupported
toolchain » : compilé pour un CUDA plus récent que le pilote, sans code natif Pascal). Modèle : `qwen3:8b`
(Q4, ~5 Go) ; ~20 s par post une fois chargé (GPU partagé avec l'OCR et Whisper).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import requests

URL = "http://127.0.0.1:11434"
MODEL = "qwen3:8b"

RECIT_SCHEMA = {
    "type": "object",
    "properties": {
        "accusation_contre_une_personne": {"type": "boolean"},
        "personne_visee": {"type": ["string", "null"]},
        "lien_avec": {"type": ["string", "null"], "description": "organisation, parti ou équipe de campagne associée"},
        "accusation": {"type": ["string", "null"]},
        "media_presente_comme_source": {"type": ["string", "null"]},
        "source_dans_le_media": {"type": "boolean",
                                 "description": "le média source apparaît dans le TEXTE À L'ÉCRAN ou la VOIX (habillage), pas seulement cité dans le texte du post"},
        "denonce_ou_refute": {"type": "boolean",
                              "description": "le post dénonce, réfute ou analyse le contenu comme faux ou manipulé"},
        "appel_a_verifier": {"type": "boolean"},
        "resume": {"type": "string"},
    },
    "required": ["accusation_contre_une_personne", "personne_visee", "lien_avec", "accusation",
                 "media_presente_comme_source", "source_dans_le_media", "denonce_ou_refute", "appel_a_verifier",
                 "resume"],
}


def chat(messages: list[dict], schema: dict | None = None, temperature: float = 0.0, timeout: int = 300) -> str:
    body = {"model": MODEL, "messages": messages, "stream": False, "think": False,
            "options": {"temperature": temperature, "num_ctx": 8192}}
    if schema:
        body["format"] = schema
    r = requests.post(f"{URL}/api/chat", json=body, timeout=timeout)
    r.raise_for_status()
    return r.json()["message"]["content"]


def available() -> bool:
    try:
        tags = requests.get(f"{URL}/api/tags", timeout=5).json()
        return any(m["name"].startswith(MODEL.split(":")[0]) for m in tags.get("models", []))
    except Exception:
        return False


# ---------------------------------------------------------------- 1. récit structuré
SYSTEME_RECIT = (
    "Tu es analyste en lutte contre les manipulations de l'information. On te donne le contenu d'un post de "
    "réseau social : son texte, le texte affiché dans ses images ou vidéos (lu par OCR, peut contenir des fautes) "
    "et la voix transcrite. Remplis le schéma JSON uniquement à partir de ce contenu, sans rien inventer. "
    "« accusation_contre_une_personne » est vrai seulement si le contenu ACCUSE une personne nommée d'un acte "
    "grave (crime, corruption, scandale). « media_presente_comme_source » : le média dont le contenu reprend "
    "l'habillage ou le nom comme source (ex. « 20 Minutes »), sinon null. « source_dans_le_media » est vrai si ce "
    "média apparaît dans le TEXTE À L'ÉCRAN ou la VOIX (le contenu se présente lui-même comme un reportage de ce "
    "média), faux s'il est seulement cité dans le texte du post (ex. « selon Mediapart »). « denonce_ou_refute » est "
    "vrai si le post présente le contenu comme faux, manipulé ou mensonger. Réponds en français.")


def lire_recit(texte: str, texte_ecran: str = "", voix: str = "") -> dict:
    contenu = f"TEXTE DU POST :\n{texte or '(vide)'}\n\nTEXTE À L'ÉCRAN (OCR) :\n{texte_ecran or '(aucun)'}\n\nVOIX :\n{voix or '(aucune)'}"
    out = json.loads(chat([{"role": "system", "content": SYSTEME_RECIT}, {"role": "user", "content": contenu[:6000]}],
                          schema=RECIT_SCHEMA))
    return {k: out.get(k) for k in RECIT_SCHEMA["properties"]}


# ---------------------------------------------------------------- 2. explication d'un groupe, citations vérifiées
CITE = re.compile(r"\[(post:[^\]\s]+)\]")


def verifier_citations(texte: str, ids_valides: set[str]) -> dict:
    cites = CITE.findall(texte)
    bad = [c for c in cites if c.removeprefix("post:") not in ids_valides]
    return {"citations": len(cites), "invalides": bad, "valide": bool(cites) and not bad}


def expliquer_groupe(comptes: list[dict], posts: list[dict]) -> dict:
    """comptes : [{handle, signes}] ; posts : [{id, handle, texte}]. Le résumé doit citer [post:<id>]."""
    lignes = [f"- @{c['handle']} : signes = {c['signes']}" for c in comptes]
    extraits = [f"[post:{p['id']}] @{p['handle']} : {p['texte'][:400]}" for p in posts]
    prompt = ("Voici un groupe de comptes que l'outil a relevés ensemble, avec leurs signes et des extraits de "
              "leurs posts. Explique en 5 phrases maximum, en français simple, ce qui les relie et ce qu'ils "
              "diffusent. Chaque affirmation doit citer au moins un post sous la forme [post:<id>] en utilisant "
              "UNIQUEMENT les identifiants fournis. N'affirme pas que ce sont des bots : ce sont des indices.\n\n"
              "COMPTES :\n" + "\n".join(lignes) + "\n\nEXTRAITS :\n" + "\n".join(extraits))
    txt = chat([{"role": "user", "content": prompt}], temperature=0.1)
    check = verifier_citations(txt, {p["id"] for p in posts})
    return {"resume": txt, **check}


# ---------------------------------------------------------------- 3. DISARM (liste fermée)
def disarm_techniques(path: str | Path = "data/externe/disarm_fr.csv") -> dict[str, str]:
    p = Path(path)
    if not p.exists():
        return {}
    import pandas as pd
    d = pd.read_csv(p)
    return dict(zip(d["id"], d["nom"]))


def proposer_disarm(description: str, techniques: dict[str, str], max_n: int = 3) -> dict:
    if not techniques:
        return {"techniques": [], "rejetees": [], "note": "référentiel DISARM-FR absent"}
    liste = "\n".join(f"{k} : {v}" for k, v in techniques.items())
    schema = {"type": "object", "properties": {"techniques": {"type": "array", "items": {"type": "string"}, "maxItems": max_n}},
              "required": ["techniques"]}
    out = json.loads(chat([{"role": "user", "content":
                            "Parmi les techniques DISARM ci-dessous (identifiant : nom), choisis au plus "
                            f"{max_n} identifiants qui décrivent le mieux ce comportement. Réponds uniquement avec "
                            f"des identifiants de la liste.\n\nCOMPORTEMENT :\n{description}\n\nLISTE :\n{liste}"}],
                          schema=schema))
    ok = [t for t in out.get("techniques", []) if t in techniques]
    return {"techniques": [{"id": t, "nom": techniques[t]} for t in ok],
            "rejetees": [t for t in out.get("techniques", []) if t not in techniques]}

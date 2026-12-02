"""Base SQLite de la plateforme : suivi des alertes (statut, assignation), avis des analystes, journal, synthèses.

Seule écriture du serveur. Fichier data/plateforme.sqlite (hors de git : avis sur des comptes réels).
Cycle d'une alerte : nouveau → en_cours (prise en charge) → decide, ou a_trancher (« je ne sais pas » ou
avis divergents entre analystes).
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone

from . import config

STATUTS = ("nouveau", "en_cours", "a_trancher", "decide")
VERDICTS = {"bot": "Bot de la campagne", "humain": "Humain", "autre": "Autre faux compte", "nsp": "Je ne sais pas"}

_verrou = threading.Lock()


def maintenant() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connexion() -> sqlite3.Connection:
    config.BASE.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(config.BASE, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


_cx = connexion()
_cx.executescript("""
CREATE TABLE IF NOT EXISTS suivi (compte_id TEXT PRIMARY KEY, statut TEXT NOT NULL DEFAULT 'nouveau',
    assigne TEXT, maj TEXT);
CREATE TABLE IF NOT EXISTS avis (id INTEGER PRIMARY KEY AUTOINCREMENT, compte_id TEXT NOT NULL, analyste TEXT NOT NULL,
    verdict TEXT NOT NULL, commentaire TEXT, passage TEXT, le TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS journal (id INTEGER PRIMARY KEY AUTOINCREMENT, compte_id TEXT, analyste TEXT,
    action TEXT NOT NULL, detail TEXT, le TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS syntheses (cle TEXT PRIMARY KEY, passage TEXT, contenu TEXT NOT NULL, le TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reponses (cle TEXT NOT NULL, passage TEXT NOT NULL, contenu TEXT NOT NULL, le TEXT NOT NULL,
    PRIMARY KEY (cle, passage));
CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, analyste TEXT, question TEXT,
    reponse TEXT, le TEXT NOT NULL);
""")
_cx.commit()
_cx.close()

# Une connexion PAR FIL : le serveur traite plusieurs requêtes à la fois, et une connexion partagée mélangeait les
# lignes lues (recette du 2 déc. : erreur 500 « tuple index out of range » sur /api/session).
_local = threading.local()


def _c() -> sqlite3.Connection:
    cx = getattr(_local, "cx", None)
    if cx is None:
        cx = _local.cx = connexion()
    return cx


def _ecrire(sql: str, args: tuple = ()) -> None:
    with _verrou:
        _c().execute(sql, args)
        _c().commit()


def suivis() -> dict[str, dict]:
    return {r["compte_id"]: dict(r) for r in _c().execute("SELECT * FROM suivi")}


def suivi(cid: str) -> dict:
    r = _c().execute("SELECT * FROM suivi WHERE compte_id=?", (cid,)).fetchone()
    return dict(r) if r else {"compte_id": cid, "statut": "nouveau", "assigne": None, "maj": None}


def journaliser(cid: str | None, analyste: str | None, action: str, detail: str | None = None) -> None:
    _ecrire("INSERT INTO journal (compte_id, analyste, action, detail, le) VALUES (?,?,?,?,?)",
            (cid, analyste, action, detail, maintenant()))


def assigner(cid: str, analyste: str | None, par: str | None) -> dict:
    s = suivi(cid)
    statut = s["statut"]
    if analyste and statut == "nouveau":
        statut = "en_cours"
    _ecrire("INSERT INTO suivi (compte_id, statut, assigne, maj) VALUES (?,?,?,?) "
            "ON CONFLICT(compte_id) DO UPDATE SET statut=excluded.statut, assigne=excluded.assigne, maj=excluded.maj",
            (cid, statut, analyste, maintenant()))
    journaliser(cid, par, "assignation", analyste or "personne")
    return suivi(cid)


def avis_de(cid: str) -> list[dict]:
    return [dict(r) for r in _c().execute("SELECT * FROM avis WHERE compte_id=? ORDER BY le", (cid,))]


def donner_avis(cid: str, analyste: str, verdict: str, commentaire: str | None, passage: str) -> dict:
    if verdict not in VERDICTS:
        raise ValueError("verdict inconnu")
    _ecrire("INSERT INTO avis (compte_id, analyste, verdict, commentaire, passage, le) VALUES (?,?,?,?,?,?)",
            (cid, analyste, verdict, (commentaire or "").strip() or None, passage, maintenant()))
    # dernier avis de chaque analyste
    derniers: dict[str, str] = {}
    for a in avis_de(cid):
        derniers[a["analyste"]] = a["verdict"]
    tranches = {v for v in derniers.values() if v != "nsp"}
    if verdict == "nsp" or len(tranches) > 1:
        statut = "a_trancher"
    else:
        statut = "decide"
    s = suivi(cid)
    _ecrire("INSERT INTO suivi (compte_id, statut, assigne, maj) VALUES (?,?,?,?) "
            "ON CONFLICT(compte_id) DO UPDATE SET statut=excluded.statut, maj=excluded.maj",
            (cid, statut, s.get("assigne") or analyste, maintenant()))
    journaliser(cid, analyste, "avis", VERDICTS[verdict])
    return suivi(cid)


def synthese(cle: str, passage: str) -> dict | None:
    r = _c().execute("SELECT * FROM syntheses WHERE cle=? AND passage=?", (cle, passage)).fetchone()
    return {**json.loads(r["contenu"]), "le": r["le"]} if r else None


def garder_synthese(cle: str, passage: str, contenu: dict) -> None:
    _ecrire("INSERT OR REPLACE INTO syntheses (cle, passage, contenu, le) VALUES (?,?,?,?)",
            (cle, passage, json.dumps(contenu, ensure_ascii=False), maintenant()))


def reponse(cle: str, passage: str) -> dict | None:
    """Réponse de l'IA déjà calculée pour cette question et ce passage."""
    r = _c().execute("SELECT * FROM reponses WHERE cle=? AND passage=?", (cle, passage)).fetchone()
    return json.loads(r["contenu"]) if r else None


def garder_reponse(cle: str, passage: str, contenu: dict) -> None:
    _ecrire("INSERT OR REPLACE INTO reponses (cle, passage, contenu, le) VALUES (?,?,?,?)",
            (cle, passage, json.dumps(contenu, ensure_ascii=False), maintenant()))


def garder_question(analyste: str | None, question: str, reponse: dict) -> None:
    _ecrire("INSERT INTO questions (analyste, question, reponse, le) VALUES (?,?,?,?)",
            (analyste, question, json.dumps(reponse, ensure_ascii=False), maintenant()))

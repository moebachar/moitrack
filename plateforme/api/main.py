"""Serveur de la plateforme moitrack (FastAPI).

    .venv\\Scripts\\python -m uvicorn plateforme.api.main:app --port 8600

Il lit les sorties du pipeline (dernier export, data/store, médias) et n'écrit que dans data/plateforme.sqlite.
Si l'interface a été construite (plateforme/web/dist), elle est servie à la racine : http://localhost:8600
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import timedelta
from urllib.parse import unquote

import pandas as pd
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import acces, base, config, ia
from .donnees import Donnees, _iso, _num, _txt

app = FastAPI(title="moitrack — plateforme", docs_url="/api/docs", openapi_url="/api/openapi.json")
acces.installer(app)      # lien public : code d'accès + lecture seule (voir acces.py)
D = Donnees()

LIB_STATUT = {"nouveau": "Nouveau", "en_cours": "En cours", "a_trancher": "À trancher", "decide": "Décidé"}


# ------------------------------------------------------------------ équipe et session
def equipe() -> list[dict]:
    p = config.EQUIPE if config.EQUIPE.exists() else config.EQUIPE_EXEMPLE
    return json.loads(p.read_text(encoding="utf-8"))


VISITEUR = {"id": "visiteur", "nom": "Visiteur", "role": "Lecteur"}


def qui(x_analyste: str | None) -> dict | None:
    if acces.lecture_seule():          # visiteur du lien public : toujours Lecteur, quoi qu'il choisisse
        return next((m for m in equipe() if m.get("role") == "Lecteur"), VISITEUR)
    if not x_analyste:
        return None
    ident = unquote(x_analyste)
    return next((m for m in equipe() if m["id"] == ident), None)


def nom(ident: str | None) -> str | None:
    if not ident:
        return None
    return next((m["nom"] for m in equipe() if m["id"] == ident), ident)


def _frais() -> None:
    D.a_jour()


def _plat_ok(cid: str, plateforme: str | None) -> bool:
    return not plateforme or plateforme == "toutes" or D.plateforme(cid) == plateforme


def _alertes(plateforme: str | None = None) -> list[dict]:
    return [c for c in D.comptes.values() if c["alerte"] and _plat_ok(c["id"], plateforme)]


def statut_de(c: dict, s: dict) -> str:
    """Statut de l'alerte : celui donné par l'équipe ; sinon « décidé » si le compte est DÉJÀ vérifié (bot confirmé
    ou humain vérifié, verite_terrain), sinon « nouveau » (recette du 2 déc. : humains vérifiés affichés « Nouveau »)."""
    st = s.get(c["id"])
    if st and st.get("statut"):
        return st["statut"]
    return "decide" if c.get("etiquette") in (0, 1) else "nouveau"


def ligne_alerte(c: dict, s: dict) -> dict:
    st = s.get(c["id"]) or {}
    deja = {1: "Déjà vérifié : bot de la campagne", 0: "Déjà vérifié : humain"}.get(c.get("etiquette"))
    return {**D.resume_compte(c["id"]), "raison": D.raison_principale(c), "n_raisons": len(c["preuves"]),
            "statut": statut_de(c, s), "deja_verifie": deja if not st else None,
            "assigne": st.get("assigne"), "assigne_nom": nom(st.get("assigne")),
            "derniere_publication": D.derniere_publication(c["id"]), "score": c.get("score_regles")}


def passage_public() -> dict:
    """Le passage tel que l'analyste le voit : une date, et le nom technique seulement pour l'info-bulle."""
    return {**D.passage, "libelle": "Analyse du " + D.passage["exporte_le"][:10]}


@app.get("/api/session")
def session(plateforme: str | None = None, x_analyste: str | None = Header(None)):
    _frais()
    s = base.suivis()
    moi = qui(x_analyste)
    al = _alertes(plateforme)
    return {"passage": passage_public(), "avertissement": D.avertissement, "equipe": equipe(), "moi": moi,
            "a_traiter": sum(1 for c in al if statut_de(c, s) != "decide")}


# ------------------------------------------------------------------ accueil
@app.get("/api/accueil")
def accueil(plateforme: str | None = None, x_analyste: str | None = Header(None)):
    _frais()
    s = base.suivis()
    moi = qui(x_analyste)
    al = _alertes(plateforme)
    stat = lambda c: statut_de(c, s)
    a_traiter = [c for c in al if stat(c) != "decide"]
    a_moi = [c for c in a_traiter if moi and (s.get(c["id"]) or {}).get("assigne") == moi["id"]]
    fin = pd.Timestamp(D.passage["exporte_le"]).tz_convert("Europe/Paris").normalize()

    # MÊME population pour la courbe et le calendrier (recette du 2 déc. : 178 ≠ 165 sans explication) :
    # comptes en alerte, dans un groupe suspect ou bots confirmés, humains vérifiés exclus ; jours à l'heure de Paris
    susp = {c["id"] for c in D.comptes.values() if c.get("etiquette") != 0 and _plat_ok(c["id"], plateforme)
            and (c["alerte"] or c.get("groupe") is not None or c.get("etiquette") == 1)}
    ps = D.posts_retenus[D.posts_retenus["account_id"].isin(susp)]
    # jours CALENDAIRES à Paris (dates simples) : avec des heures, le changement d'heure du 25 oct. décalait tout
    # le calendrier d'une heure et le vidait (recette : courbe 164, calendrier 0 pour le même jour)
    par_jour = ps.groupby(ps["ts"].dt.tz_convert("Europe/Paris").dt.date).size().to_dict()
    f = fin.date()
    activite = [{"jour": (f - timedelta(days=k)).isoformat(), "n": int(par_jour.get(f - timedelta(days=k), 0))}
                for k in range(29, -1, -1)]
    debut = f - timedelta(days=f.weekday() + 7 * 8)
    calendrier = [{"jour": (debut + timedelta(days=k)).isoformat(), "n": int(par_jour.get(debut + timedelta(days=k), 0)),
                   "futur": debut + timedelta(days=k) > f} for k in range(63)]

    plat = D.posts.groupby("platform").size().to_dict()
    plateformes = [{"plateforme": p, "n": int(plat.get(p, 0))} for p in ("x", "telegram", "bluesky", "tumblr")]

    statuts = Counter(stat(c) for c in al)
    dernieres = sorted((ligne_alerte(c, s) for c in al), key=lambda r: r["derniere_publication"] or "", reverse=True)[:5]
    ops = D.operations_documentees
    recentes = [o for o in ops if o["date"] and pd.Timestamp(o["date"], tz="Europe/Paris") >= fin - timedelta(days=30)]
    return {
        "passage": passage_public(),
        "n_comptes_courbe": len(susp),
        "kpi": {"a_traiter": len(a_traiter), "nouvelles": statuts.get("nouveau", 0), "a_moi": len(a_moi),
                "a_moi_trancher": sum(1 for c in a_moi if stat(c) == "a_trancher"),
                "alertes": len(al), "comptes_retenus": sum(1 for c in D.comptes.values() if _plat_ok(c["id"], plateforme)),
                "comptes_analyses": D.passage["comptes_analyses"],
                "operations_recentes": len(recentes), "operations": len(ops)},
        "activite": activite,
        "statuts": [{"statut": k, "libelle": LIB_STATUT[k], "n": statuts.get(k, 0)} for k in base.STATUTS],
        "plateformes": plateformes,
        "medias_imites": D.medias_imites([c for c in D.comptes.values() if _plat_ok(c["id"], plateforme)])[:5],
        "dernieres": dernieres,
        "calendrier": calendrier,
        # toutes les opérations des 30 derniers jours (le texte annonce ce nombre ; recette : 9 annoncées, 6 montrées)
        "operations": [{"id": o["id"], "date": o["date"], "titre": o["cible"], "resume": o["resume"],
                        "plateformes": o["plateformes"]} for o in (recentes or ops[:6])],
    }


# ------------------------------------------------------------------ alertes
@app.get("/api/alertes")
def alertes(onglet: str = "traiter", plateforme: str | None = None, x_analyste: str | None = Header(None)):
    _frais()
    s = base.suivis()
    moi = qui(x_analyste)
    lignes = [ligne_alerte(c, s) for c in _alertes(plateforme)]
    totaux = {"traiter": sum(1 for l in lignes if l["statut"] != "decide"),
              "moi": sum(1 for l in lignes if moi and l["assigne"] == moi["id"] and l["statut"] != "decide"),
              "toutes": len(lignes)}
    if onglet == "traiter":
        lignes = [l for l in lignes if l["statut"] != "decide"]
    elif onglet == "moi":
        lignes = [l for l in lignes if moi and l["assigne"] == moi["id"] and l["statut"] != "decide"]
    ordre = {"a_trancher": 0, "nouveau": 1, "en_cours": 2, "decide": 3}
    lignes.sort(key=lambda l: (ordre[l["statut"]], -(l["score"] or 0)))
    return {"lignes": lignes, "totaux": totaux}


@app.get("/api/alertes/prochaine")
def prochaine(apres: str | None = None, x_analyste: str | None = Header(None)):
    """Prochaine alerte à ouvrir : d'abord les miennes non décidées, puis les nouvelles sans personne."""
    _frais()
    s = base.suivis()
    moi = qui(x_analyste)
    lignes = [ligne_alerte(c, s) for c in _alertes()]
    lignes.sort(key=lambda l: (l["statut"] == "decide", -(l["score"] or 0)))
    cands = [l for l in lignes if moi and l["assigne"] == moi["id"] and l["statut"] != "decide"]
    cands += [l for l in lignes if not l["assigne"] and l["statut"] == "nouveau"]
    cands += [l for l in lignes if l["statut"] == "a_trancher"]
    cands = [l for l in cands if l["id"] != apres]
    return {"id": cands[0]["id"] if cands else None}


# ------------------------------------------------------------------ fiche compte
def _extraits(c: dict, pv: dict) -> list[dict]:
    """Ce que « voir la preuve » montre : les publications citées dans la preuve, avec le texte lu dans leurs médias."""
    out = []
    for url in D.urls(pv.get("preuve") or ""):
        p = D.post(url)
        if p:
            lu = [m.get("texte_lu") for m in p["medias"] if m.get("texte_lu")]
            out.append({"date": p["date"], "lien": url, "texte": p["texte"][:500],
                        "contexte": (f"Répond à @{p['repond_a']}" if p["repond_a"] else "Publication")
                                    + (f" en citant @{p['cite']}" if p["cite"] else ""),
                        "texte_lu": lu[0][:400] if lu else None, "medias": [m["id"] for m in p["medias"]]})
    if not out and pv["regle"] in ("meme_video", "meme_texte", "amplifie_un_signale"):
        # « même vidéo que @a, @b » : la preuve vient de la comparaison des images (empreintes) ; on montre les
        # médias de ce compte, et pour chacun les autres comptes qui ont publié EXACTEMENT le même fichier
        med = D.media[(D.media["account_id"] == c["id"]) & D.media["sha"].notna()]
        med = med.assign(n=med["sha"].map(lambda h: len(D.comptes_par_sha.get(h, [])))).sort_values("n", ascending=False)
        for r in med.drop_duplicates("sha").head(3).itertuples():
            p = D.post(r.post_id) or {}
            autres = [D.pseudo(a) for a in D.comptes_par_sha.get(r.sha, []) if a != c["id"]]
            out.append({"date": p.get("date"), "lien": r.post_id, "texte": (p.get("texte") or "")[:300],
                        "contexte": ("Même fichier publié aussi par " + ", ".join("@" + x for x in autres[:6])) if autres
                                    else "Média de ce compte (ressemblance d'image avec les comptes cités)",
                        "texte_lu": (D.texte_lu.get(r.media_id) or "")[:300] or None, "medias": [r.media_id]})
    if not out and pv["regle"] in REGLES_REPONSES:   # les réponses qui citent le post d'un autre compte
        pr = D.posts_retenus[(D.posts_retenus["account_id"] == c["id"]) & D.posts_retenus["reply_to_account"].notna()
                             & D.posts_retenus["quote_account"].notna()].head(3)
        for r in pr.itertuples():
            out.append({"date": r.ts.isoformat() if pd.notna(r.ts) else None, "lien": r.post_id,
                        "texte": (_txt(r.text) or "")[:500],
                        "contexte": f"Répond à @{D.pseudo(r.reply_to_account)} en citant @{D.pseudo(r.quote_account)}",
                        "texte_lu": None, "medias": []})
    return out


PSEUDO = __import__("re").compile(r"@([A-Za-z0-9_.]{2,40}[A-Za-z0-9_])")
LIB_LIEN = {"meme_video": "même vidéo", "meme_texte": "même texte", "cite_un_semeur": "cité en réponse",
            "amplifie_un_signale": "amplifié par ce compte"}

REGLES_REPONSES = {"cite_un_semeur", "multi_cibles", "rafale", "texte_court", "semeur_media", "cible_media"}


@app.get("/api/comptes/{cid:path}")
def fiche(cid: str, x_analyste: str | None = Header(None)):
    _frais()
    c = D.comptes.get(cid)
    if not c:
        raise HTTPException(404, "Ce compte n'a pas de fiche dans le dernier passage.")
    st = D.compte_store(cid)
    s = base.suivi(cid)
    pubs = D.posts_retenus[D.posts_retenus["account_id"] == cid]
    med = D.media[D.media["account_id"] == cid]
    voisins = sorted(D.voisins.get(cid, set()), key=lambda v: (not D.comptes.get(v, {}).get("alerte"), D.pseudo(v)))
    groupe = D.groupes.get(c.get("groupe")) if c.get("groupe") is not None else None
    membres = []
    if groupe:
        # membres du groupe : par leur pseudo dans run.json (tous, même ceux sans fiche), puis ceux du même groupe
        noms = [h.strip().lstrip("@") for h in str(groupe.get("comptes") or "").split(",") if h.strip()]
        membres = [D.par_pseudo[h.lower()] for h in noms if h.lower() in D.par_pseudo]
        membres += [v for v, x in D.comptes.items() if x.get("groupe") == c["groupe"]]
        membres = [v for v in dict.fromkeys(membres) if v != cid]
    # comptes cités dans les raisons (« même vidéo que @a, @b »…)
    cites: dict[str, str] = {}
    for pv in c["preuves"]:
        for h in PSEUDO.findall(pv.get("preuve") or ""):
            aid = D.par_pseudo.get(h.lower())
            if aid and aid != cid:
                cites.setdefault(aid, LIB_LIEN.get(pv["regle"], "cité dans une raison"))
    lies = list(dict.fromkeys(voisins + list(cites) + membres))
    raisons = [{**pv, "poids": D.regles.get(pv["regle"], {}).get("poids"), "famille": D.regles.get(pv["regle"], {}).get("famille"),
                "extraits": _extraits(c, pv),
                "comptes_cites": [{"pseudo": h, **({"id": D.par_pseudo[h.lower()], "retenu": D.par_pseudo[h.lower()] in D.comptes}
                                                   if h.lower() in D.par_pseudo else {})}
                                  for h in dict.fromkeys(PSEUDO.findall(pv.get("preuve") or ""))]}
               for pv in c["preuves"]]
    avis = [{**a, "analyste_nom": nom(a["analyste"]), "verdict_libelle": base.VERDICTS[a["verdict"]]}
            for a in base.avis_de(cid)]
    moi = qui(x_analyste)
    # preuve visuelle : correspondance d'une image d'expert (recherche par l'image), sinon la vidéo aux couleurs d'un média
    visuelle = None
    if D.correspondances.get(cid):
        r = sorted(D.correspondances[cid], key=lambda r: -float(r.get("cos") or 0))[0]
        visuelle = {"type": "correspondance", "reference": r.get("reference"), "media": r.get("media_id"),
                    "cos": _num(r.get("cos")), "t": _num(r.get("t"))}
    else:
        for pv in c["preuves"]:
            if pv["regle"] == "video_aux_couleurs_d_un_media":
                for url in D.urls(pv["preuve"]):
                    p = D.post(url)
                    if p and p["medias"]:
                        m = p["medias"][0]
                        visuelle = {"type": "media", "media": m["id"], "media_type": m.get("type"), "post": url,
                                    "date": p["date"], "nom_lu": pv["preuve"].split("»")[0].strip("« ").strip(),
                                    "texte_lu": m.get("texte_lu"), "lecture_ia": p.get("lecture_ia")}
                        break
            if visuelle:
                break
    return {
        **D.resume_compte(cid),
        "description": _txt(st.get("description")), "cree_le": _iso(st.get("created_at")),
        "abonnes": _num(st.get("followers")), "abonnements": _num(st.get("follows")),
        "n_publications_plateforme": _num(st.get("posts_count")),
        "n_publications": int(len(pubs)), "n_medias": int(len(med)),
        "role": c.get("role"), "score_regles": c.get("score_regles"), "signes": c.get("signes"),
        "raisons": raisons, "scores": c.get("scores"), "rangs": c.get("rangs"),
        "pourquoi_retenu": c.get("pourquoi_retenu"), "source_etiquette": c.get("source_etiquette"),
        "lectures_ia": c.get("lectures_llm") or [],
        "publications": [D.post(p) for p in pubs["post_id"].head(8)],
        "medias": [D.media_resume(m) for m in med["media_id"].head(12)],
        "comptes_lies": [{**D.resume_compte(v), "lien": D.types_liens.get((cid, v))
                          or ([cites[v]] if v in cites else ["même groupe suspect"] if v in membres else [])}
                         for v in lies[:80]],
        "n_comptes_lies": len(lies),
        "groupe": groupe,
        "visuelle": visuelle,
        "suivi": {**s, "statut": statut_de(c, {cid: s} if s.get("maj") else {}),
                  "statut_libelle": LIB_STATUT[statut_de(c, {cid: s} if s.get("maj") else {})],
                  "assigne_nom": nom(s.get("assigne"))},
        "avis": avis,
        "mon_avis": next((a for a in reversed(avis) if moi and a["analyste"] == moi["id"]), None),
        "signale_le": D.passage["exporte_le"],
        "passage": D.passage["nom"],
    }


@app.get("/api/publications/{cid:path}")
def publications(cid: str, limite: int = Query(50, le=500)):
    _frais()
    pubs = D.posts_retenus[D.posts_retenus["account_id"] == cid]
    return {"total": int(len(pubs)), "publications": [D.post(p) for p in pubs["post_id"].head(limite)]}


class Avis(BaseModel):
    verdict: str
    commentaire: str | None = None


class Assignation(BaseModel):
    analyste: str | None = None


def _ecriture_permise(x_analyste: str | None) -> dict:
    moi = qui(x_analyste)
    if not moi:
        raise HTTPException(401, "Choisissez d'abord votre profil (en haut à droite).")
    if moi.get("role") == "Lecteur":
        raise HTTPException(403, "Le profil Lecteur consulte sans modifier.")
    return moi


@app.post("/api/avis/{cid:path}")
def donner_avis(cid: str, a: Avis, x_analyste: str | None = Header(None)):
    moi = _ecriture_permise(x_analyste)
    if cid not in D.comptes:
        raise HTTPException(404, "compte inconnu")
    try:
        s = base.donner_avis(cid, moi["id"], a.verdict, a.commentaire, D.passage["nom"])
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {**s, "statut_libelle": LIB_STATUT[s["statut"]]}


@app.post("/api/assigner/{cid:path}")
def assigner(cid: str, a: Assignation, x_analyste: str | None = Header(None)):
    moi = _ecriture_permise(x_analyste)
    if a.analyste and a.analyste not in {m["id"] for m in equipe()}:
        raise HTTPException(400, "membre de l'équipe inconnu")
    s = base.assigner(cid, a.analyste, moi["id"])
    return {**s, "statut_libelle": LIB_STATUT[s["statut"]], "assigne_nom": nom(s.get("assigne"))}


# ------------------------------------------------------------------ opérations
def _op_detectee(o: dict) -> dict:
    try:
        citeurs = json.loads(o.get("quoters", "[]").replace("'", '"'))
    except Exception:
        citeurs = []
    citeurs = [q for q in dict.fromkeys(citeurs) if q != o["seeder"]]
    comptes = [o["seeder"]] + citeurs
    texte = " ".join((o.get("seed_text") or "").split())
    extrait = (texte[:90] + "…") if len(texte) > 90 else texte
    # titre = le début de la publication poussée (recette : « même titre partout ») ; compte = auteur + reprises
    return {"id": o["operation"], "type": "detectee", "date": (o.get("seed_time") or "")[:10],
            "titre": f"« {extrait} »" if extrait else f"Publication de @{D.pseudo(o['seeder'])}",
            "sous_titre": f"Publiée par @{D.pseudo(o['seeder'])}, reprise par {len(citeurs)} compte{'s' if len(citeurs) > 1 else ''}",
            "cible": f"{o.get('n_targets')} cible(s) visée(s) par les réponses", "n_reprises": len(citeurs),
            "recit": (o.get("seed_text") or "").strip(), "lien": o.get("seed_uri"),
            "media": o.get("seed_media"), "n_comptes": len(comptes), "comptes": comptes,
            "delai_min": _num(o.get("first_quote_delay_min")), "ecart_median_s": _num(o.get("median_gap_s"))}


def _op_documentee(o: dict) -> dict:
    refs = [r for r in D.references if o["post_id"] and o["post_id"] in (r.get("source") or "")]
    if not refs:
        refs = [r for r in D.references if r.get("date") == o["date"]]
    return {"id": o["id"], "type": "documentee", "date": o["date"], "titre": o["cible"], "cible": o["cible"],
            "recit": o["resume"], "lien": o["source"], "plateformes": o["plateformes"], "moi": o["moi"],
            "captures": [{"fichier": r["fichier"], "contenu": r.get("contenu"), "operation": r.get("operation")} for r in refs]}


@app.get("/api/operations")
def operations():
    _frais()
    return {"documentees": [_op_documentee(o) for o in D.operations_documentees],
            "detectees": sorted((_op_detectee(o) for o in D.operations_detectees), key=lambda x: x["date"], reverse=True)}


@app.get("/api/operations/{oid}")
def operation(oid: str):
    _frais()
    o = next((x for x in D.operations_documentees if x["id"] == oid), None)
    if o:
        r = _op_documentee(o)
        # médias imités : noms cités dans le contenu des captures d'experts et le résumé
        return {**r, "comptes": []}
    o = next((x for x in D.operations_detectees if x["operation"] == oid), None)
    if not o:
        raise HTTPException(404, "opération inconnue")
    r = _op_detectee(o)
    cs = [D.comptes.get(c) or {"id": c, "preuves": []} for c in r["comptes"]]
    return {**r, "comptes": [D.resume_compte(c) for c in r["comptes"]],
            "medias_imites": D.medias_imites([c for c in cs if c.get("preuves") is not None])[:5],
            "publication": D.post(o.get("seed_uri") or "")}


@app.get("/api/references/{fichier}")
def reference(fichier: str):
    p = (config.REFERENCES / fichier).resolve()
    if p.parent != config.REFERENCES.resolve() or not p.exists():
        raise HTTPException(404)
    return FileResponse(p)


# ------------------------------------------------------------------ réseau
@app.get("/api/reseau")
def reseau(plateforme: str | None = None):
    _frais()
    # NB : dans graphe.json, « groupe » est la communauté du graphe ; le groupe SUSPECT est celui de run.json
    lies = set(D.voisins)
    suspect = lambda i: (D.comptes.get(i) or {}).get("groupe")
    garder = [n for n in D.graphe.get("noeuds", [])
              if (n["id"] in lies or n.get("alerte") or suspect(n["id"]) is not None) and _plat_ok(n["id"], plateforme)]
    ids = {n["id"] for n in garder}
    return {"noeuds": [{"id": n["id"], "pseudo": n.get("pseudo") or D.pseudo(n["id"]), "alerte": bool(n.get("alerte")),
                        "groupe": suspect(n["id"]), "etiquette": n.get("etiquette"), "score": n.get("score"),
                        "plateforme": D.plateforme(n["id"]), "degre": len(D.voisins.get(n["id"], ()))} for n in garder],
            "liens": [l for l in D.graphe.get("liens", []) if l["source"] in ids and l["cible"] in ids],
            "groupes": list(D.groupes.values())}


# ------------------------------------------------------------------ preuves (galerie)
def _galerie(plateforme: str | None) -> list[dict]:
    ids = {c["id"] for c in D.comptes.values() if c["alerte"] or c.get("etiquette") == 1 or c.get("groupe") is not None}
    m = D.media[D.media["account_id"].isin(ids) & D.media["fichier"].notna()]
    if plateforme and plateforme != "toutes":
        m = m[m["platform"] == plateforme]
    m = m.drop_duplicates("sha")
    out = []
    for r in m.itertuples():
        comptes = D.comptes_par_sha.get(r.sha, [r.account_id])
        premier = D.premiere_publication(r.sha) or {"compte": r.account_id, "date": None}
        out.append({"id": r.media_id, "type": "video" if r.kind in ("video", "gif") else "image",
                    "plateforme": r.platform, "n_comptes": len(comptes),
                    # le compte affiché est le PREMIER à l'avoir publié (recette : carte et panneau se contredisaient)
                    "auteur": D.pseudo(premier["compte"]), "auteur_plateforme": D.plateforme(premier["compte"]),
                    "date": premier["date"],
                    "texte_lu": (D.texte_lu.get(r.media_id) or "")[:160] or None})
    out.sort(key=lambda x: (-x["n_comptes"], x["date"] or ""), reverse=False)
    # même vidéo réencodée (fichiers différents, même texte à l'écran) : une seule carte, la plus partagée
    vus, garde = set(), []
    for x in out:
        cle = " ".join((x["texte_lu"] or "").lower().split())[:80] or x["id"]
        if cle not in vus:
            vus.add(cle)
            garde.append(x)
    return garde


@app.get("/api/preuves")
def preuves(plateforme: str | None = None, q: str | None = None):
    _frais()
    g = _galerie(plateforme)
    if q and q.strip():
        # recherche d'un média imité (« BFM ») : texte lu à l'écran
        t = q.strip().lower()
        g = [x for x in g if t in (D.texte_lu.get(x["id"]) or "").lower()]
    return {"medias": g, "total": len(g), "references": D.references}


@app.get("/api/preuves/{mid:path}")
def preuve(mid: str):
    _frais()
    if mid not in D.media_par_id.index:
        raise HTTPException(404)
    m = D.media_resume(mid)
    sha = _txt(D.media_par_id.loc[mid]["sha"])
    comptes = D.comptes_par_sha.get(sha, [m.get("compte")]) if sha else [m.get("compte")]
    meme = D.media[D.media["sha"] == sha] if sha else D.media[D.media["media_id"] == mid]
    pubs = []
    for r in meme.itertuples():
        p = D.posts_par_id.loc[r.post_id] if r.post_id in D.posts_par_id.index else None
        pubs.append({"compte": D.resume_compte(r.account_id), "post": r.post_id,
                     "date": p["ts"].isoformat() if p is not None and pd.notna(p["ts"]) else None})
    pubs.sort(key=lambda x: x["date"] or "9999")
    vu = set()
    pubs = [p for p in pubs if not (p["compte"]["id"] in vu or vu.add(p["compte"]["id"]))]
    post = D.post(m.get("post")) if m.get("post") else None
    return {**m, "n_comptes": len(comptes), "publications": pubs, "lecture_ia": post.get("lecture_ia") if post else None,
            "texte_post": post.get("texte") if post else None}


@app.get("/api/media/{mid:path}")
def media(mid: str, vignette: bool = False):
    _frais()
    p = D.fichier_media(mid, vignette)
    if not p:
        raise HTTPException(404, "média non téléchargé")
    if vignette:
        # miniature légère (480 px), gardée en cache : les originaux font jusqu'à plusieurs Mo (recette : vignettes
        # grises pendant plus de 10 s)
        if p.suffix.lower() in (".mp4", ".m3u8", ".webm", ".mov"):
            raise HTTPException(404, "pas d'image clé pour cette vidéo")
        cache = config.RACINE / "data" / "plateforme_cache" / "vignettes" / (mid.replace(":", "_").replace("/", "_") + ".jpg")
        if not cache.exists():
            try:
                from PIL import Image
                cache.parent.mkdir(parents=True, exist_ok=True)
                im = Image.open(p).convert("RGB")
                im.thumbnail((480, 480))
                im.save(cache, "JPEG", quality=82)
            except Exception:
                return FileResponse(p)
        return FileResponse(cache, headers={"Cache-Control": "max-age=86400"})
    return FileResponse(p)


# ------------------------------------------------------------------ recherche
@app.get("/api/recherche")
def recherche(q: str = ""):
    _frais()
    q2 = q.strip().lstrip("@").lower()
    if len(q2) < 2:
        return {"comptes": [], "operations": [], "medias": []}
    # médias imités (« BFM » → BFMTV) : mène à la galerie des preuves filtrée sur ce nom
    medias = [m for m in D.medias_imites() if q2 in m["nom"].lower()][:3]
    comptes = []
    for c in D.comptes.values():
        st = D.compte_store(c["id"])
        if q2 in (c["pseudo"] or "").lower() or q2 in (_txt(st.get("display_name")) or "").lower():
            comptes.append(D.resume_compte(c["id"]))
    comptes.sort(key=lambda r: (not r["alerte"], r["pseudo"].lower()))
    # opérations : avec un extrait du récit, pour distinguer deux opérations au même titre
    ops = [{"id": o["id"], "titre": o["cible"], "date": o["date"], "extrait": (o["resume"] or "")[:90]}
           for o in D.operations_documentees
           if q2 in (o["cible"] or "").lower() or q2 in (o["resume"] or "").lower()]
    return {"comptes": comptes[:8], "operations": ops[:5], "medias": medias}


# ------------------------------------------------------------------ IA
class Question(BaseModel):
    question: str


EXEMPLES_IA = [
    {"q": "Résume l'opération la plus récente", "sous": "à propos des opérations documentées"},
    {"q": "Quels comptes relaient des vidéos aux couleurs de BFMTV ?", "sous": "à propos des preuves"},
    {"q": "Quels comptes agissent en groupe, et pourquoi ?", "sous": "à propos du réseau"},
]


@app.get("/api/ia/etat")
def ia_etat():
    return ia.disponible()


@app.get("/api/ia/exemples")
def ia_exemples():
    _frais()
    p = D.passage["nom"]
    return {"exemples": [{**e, "prete": bool(base.reponse(ia.cle_question(e["q"]), p))} for e in EXEMPLES_IA]}


def calculer_question(texte: str, analyste: str | None = None, delai: int | None = None, refaire: bool = False) -> dict:
    """Réponse gardée si elle existe pour ce passage (instantané, utile en démo), sinon calculée par l'IA locale."""
    passage = D.passage["nom"]
    cle = ia.cle_question(texte)
    if not refaire:
        deja = base.reponse(cle, passage)
        if deja:
            return {**deja, "question": texte, "deja_calculee": True}
    try:
        r = ia.repondre(D, texte, delai)
    except Exception as e:  # réponse illisible du modèle, etc.
        return {"erreur": f"L'IA locale n'a pas pu répondre ({type(e).__name__}).", "question": texte}
    if "erreur" in r:
        return {**r, "question": texte}
    r = {**r, "genere_le": base.maintenant()}
    base.garder_reponse(cle, passage, r)
    base.garder_question(analyste, texte, r)
    return {**r, "question": texte}


@app.post("/api/ia/question")
def ia_question(q: Question, x_analyste: str | None = Header(None)):
    _frais()
    texte = q.question.strip()[:500]
    if not texte:
        raise HTTPException(400, "question vide")
    return calculer_question(texte, x_analyste)


SYNTHESES = {
    "passage": {"titre": "Résumé de la dernière analyse", "desc": "Ce qu'il faut retenir : alertes, raisons, médias imités, opérations."},
    "groupe": {"titre": "Explication d'un groupe de comptes", "desc": "Pourquoi des comptes agissent ensemble."},
    "video": {"titre": "Récit d'une vidéo", "desc": "Qui est accusé, de quoi, quel média est présenté comme source."},
}


def _video_la_plus_partagee() -> dict | None:
    meilleur = None
    for post_id, lec in D.lectures.items():
        if not lec.get("accusation_contre_une_personne") or lec.get("denonce_ou_refute"):
            continue
        p = D.post(post_id)
        if not p or not p["medias"]:
            continue
        n = max(m.get("n_comptes") or 1 for m in p["medias"])
        if meilleur is None or n > meilleur[0]:
            meilleur = (n, p, lec)
    return meilleur


@app.get("/api/ia/syntheses")
def ia_syntheses():
    _frais()
    out = []
    for cle, s in SYNTHESES.items():
        deja = base.synthese(cle, D.passage["nom"])
        out.append({"cle": cle, **s, "prete": bool(deja) or cle == "video"})
    return {"syntheses": out}


@app.post("/api/ia/syntheses/{cle}")
def ia_synthese(cle: str, refaire: bool = False):
    _frais()
    return calculer_synthese(cle, refaire)


def calculer_synthese(cle: str, refaire: bool = False, delai: int | None = None) -> dict:
    if cle not in SYNTHESES:
        raise HTTPException(404)
    passage = D.passage["nom"]
    if cle == "video":
        # lecture faite par le pipeline (phase 8), relue ici telle quelle
        v = _video_la_plus_partagee()
        if not v:
            return {"erreur": "Aucune vidéo lue par l'IA dans ce passage."}
        n, p, lec = v
        return {"titre": SYNTHESES[cle]["titre"], "sous": f"Publiée par @{p['pseudo']} le {(p['date'] or '')[:10]} · "
                                                       f"retrouvée chez {n} compte(s)",
                "champs": [{"nom": "Qui est accusé", "valeur": ia._v(lec.get("personne_visee")) or "—"},
                           {"nom": "Lien avec", "valeur": ia._v(lec.get("lien_avec")) or "—"},
                           {"nom": "De quoi", "valeur": ia._v(lec.get("accusation")) or "—"},
                           {"nom": "Média présenté comme source", "valeur": ia._v(lec.get("media_presente_comme_source")) or "—"}],
                "phrases": [{"texte": ia._v(lec.get("resume")) or "", "sources": [1]}],
                "sources": [{"n": 1, "type": "Fiche compte", "titre": f"@{p['pseudo']}", "lien": f"/comptes/{p['compte']}",
                             "detail": (p["date"] or "")[:10]},
                            {"n": 2, "type": "Preuve", "titre": "La vidéo et ses comptes", "lien": f"/preuves?media={p['medias'][0]['id']}",
                             "detail": f"{n} compte(s)"}],
                "media": p["medias"][0]["id"], "genere_le": D.passage["exporte_le"]}
    deja = None if refaire else base.synthese(cle, passage)
    if deja:
        return deja
    if cle == "passage":
        faits = ia.faits_du_passage(D, base.suivis())
        r = ia.synthese_ia(faits, "Résume ce qu'il faut retenir de cette analyse pour l'équipe, en 4 phrases.", delai)
        sous = f"Analyse du {D.passage['exporte_le'][:10]}"
    else:
        g = max(D.groupes.values(), key=lambda g: (g.get("n_alertes") or 0, g.get("n_comptes") or 0), default=None)
        if not g:
            return {"erreur": "Aucun groupe suspect dans ce passage."}
        membres = [c for c in D.comptes.values() if c.get("groupe") == g["groupe"]]
        faits = [{"type": "Réseau", "titre": f"Groupe suspect {g['groupe'] + 1}", "lien": "/reseau",
                  "texte": f"Groupe de {g['n_comptes']} comptes ({g['comptes']}), {g['n_alertes']} en alerte. Liens : {g['pourquoi']}",
                  "detail": f"{g['n_comptes']} comptes"}]
        faits += [{"type": "Fiche compte", "titre": f"@{c['pseudo']}", "lien": f"/comptes/{c['id']}",
                   "texte": f"@{c['pseudo']} : " + "; ".join(f"{p['libelle']} ({p['preuve']})" for p in c["preuves"][:4]),
                   "detail": f"{len(c['preuves'])} raisons"} for c in membres[:8]]
        r = ia.synthese_ia(faits, "Explique simplement pourquoi ces comptes semblent agir ensemble, en 3 ou 4 phrases. "
                                  "Termine par une hypothèse prudente, à confirmer par un analyste.", delai)
        sous = f"Groupe de {g['n_comptes']} comptes"
    if "erreur" in r:
        return r
    contenu = {"titre": SYNTHESES[cle]["titre"], "sous": sous, **r, "genere_le": base.maintenant()}
    base.garder_synthese(cle, passage, contenu)
    return contenu


# ------------------------------------------------------------------ interface construite
if config.WEB_DIST.exists():
    app.mount("/assets", StaticFiles(directory=config.WEB_DIST / "assets"), name="assets")

    @app.get("/{chemin:path}", include_in_schema=False)
    def interface(chemin: str):
        if chemin.startswith("api/"):
            raise HTTPException(404)
        f = (config.WEB_DIST / chemin).resolve()
        # jamais en dehors du dossier de l'interface (chemins du type « ../ »)
        if chemin and f.is_file() and f.is_relative_to(config.WEB_DIST.resolve()):
            return FileResponse(f)
        return FileResponse(config.WEB_DIST / "index.html")

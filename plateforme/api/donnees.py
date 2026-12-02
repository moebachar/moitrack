"""Lecture des sorties du pipeline (export du dernier passage + modèle de données Parquet + médias).

Tout est chargé en mémoire au démarrage (quelques secondes) et rechargé automatiquement quand un nouveau
passage est exporté. Rien n'est écrit ici.
"""
from __future__ import annotations

import csv
import json
import re
import threading
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

from . import config

URL_POST = re.compile(r"https?://[^\s)»,;]+/status/\d+")
NOM_LU = re.compile(r"«\s*([^»]+?)\s*»\s*lu")


def _txt(v) -> str | None:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    return str(v)


def _num(v) -> float | None:
    try:
        f = float(v)
        return None if pd.isna(f) else f
    except (TypeError, ValueError):
        return None


def _iso(v) -> str | None:
    s = _txt(v)
    if not s:
        return None
    try:
        return pd.Timestamp(s).tz_convert("UTC").isoformat() if pd.Timestamp(s).tzinfo else pd.Timestamp(s).tz_localize("UTC").isoformat()
    except Exception:
        return s


MEDIAS_CONNUS = {"bfm": "BFMTV", "bfmtv": "BFMTV", "bfm tv": "BFMTV", "le monde": "Le Monde", "cnews": "CNews",
                 "liberation": "Libération", "libération": "Libération", "le figaro": "Le Figaro", "figaro": "Le Figaro",
                 "mediapart": "Mediapart", "france 24": "France 24", "france24": "France 24", "2min": "2 Minutes",
                 "20 minutes": "20 Minutes", "euronews": "Euronews", "lacroix": "La Croix", "la croix": "La Croix",
                 "le parisien": "Le Parisien", "les echos": "Les Échos", "rfi": "RFI", "afp": "AFP", "dw": "DW",
                 "franceinfo": "franceinfo", "france info": "franceinfo", "lci": "LCI", "tf1": "TF1", "ft": "FT"}


PRIORITE = {"recit_connu": 0, "meme_video": 1, "meme_texte": 2, "video_aux_couleurs_d_un_media": 3}


def nom_media(brut: str) -> str:
    b = " ".join(brut.lower().split())
    return MEDIAS_CONNUS.get(b, brut.strip().title())


def dernier_export() -> Path:
    if config.PASSAGE:
        p = config.SORTIES / config.PASSAGE / "export" / "run.json"
        if not p.exists():
            raise FileNotFoundError(f"passage introuvable : {p}")
        return p
    # Passage CHOISI (2 déc.) : `sorties/plateforme.txt` contient le nom du passage affiché. Sans lui, un passage
    # d'essai (évaluation d'une signature) remplaçait sans prévenir ce que voyaient les analystes. Relu à chaque
    # appel : changer de passage ne demande pas de redémarrer le serveur.
    choix = config.SORTIES / "plateforme.txt"
    if choix.exists():
        p = config.SORTIES / choix.read_text(encoding="utf-8").strip() / "export" / "run.json"
        if p.exists():
            return p
    runs = sorted(config.SORTIES.glob("*/export/run.json"), key=lambda p: p.stat().st_mtime)
    if not runs:
        raise FileNotFoundError("aucun export : lancer le pipeline jusqu'à l'étape export (moitrack/export.py)")
    return runs[-1]


class Donnees:
    def __init__(self) -> None:
        self._verrou = threading.Lock()
        self._cle: tuple | None = None
        self.a_jour()

    # ------------------------------------------------------------------ chargement
    def a_jour(self) -> None:
        run_p = dernier_export()
        cle = (str(run_p), run_p.stat().st_mtime)
        if cle == self._cle:
            return
        with self._verrou:
            if cle != self._cle:
                self._charger(run_p)
                self._cle = cle

    def _charger(self, run_p: Path) -> None:
        self.__dict__.pop("_premiers", None)          # cache calculé à la demande, à refaire pour un nouveau passage
        run = json.loads(run_p.read_text(encoding="utf-8"))
        gp = run_p.parent / "graphe.json"
        graphe = json.loads(gp.read_text(encoding="utf-8")) if gp.exists() else {"noeuds": [], "liens": []}
        self.run_path = run_p
        self.passage = run["passage"]
        self.passage["nom"] = run_p.parent.parent.name
        self.avertissement = run.get("avertissement")
        self.regles = {r["id"]: r for r in run.get("regles", [])}
        self.groupes = {g["groupe"]: g for g in run.get("groupes", [])}
        self.operations_detectees = run.get("operations", [])
        self.graphe = graphe
        # ordre d'affichage des raisons : d'abord les signes de CONTENU propres à la campagne (les seuls qui n'ont
        # touché aucun humain vérifié au lot 2, cf. verite_terrain/premiers_cas_reels_nov2026.md §8), puis le poids
        poids = lambda pv: (PRIORITE.get(pv["regle"], 9), -(self.regles.get(pv["regle"], {}).get("poids") or 0))
        self.comptes: dict[str, dict] = {}
        for c in run.get("comptes", []):
            c = dict(c)
            c["preuves"] = sorted(c.get("preuves") or [], key=poids)
            self.comptes[c["id"]] = c
        ids = set(self.comptes)

        # --- modèle de données unifié
        acc = pd.read_parquet(config.STORE / "accounts.parquet",
                              columns=["account_id", "platform", "handle", "display_name", "description",
                                       "created_at", "followers", "follows", "posts_count", "label", "label_source"])
        self.accounts = acc.drop_duplicates("account_id").set_index("account_id")
        # pseudo (sans casse) → compte ; les comptes retenus d'abord en cas d'homonymie entre plateformes
        self.par_pseudo: dict[str, str] = {}
        for aid, h in zip(acc["account_id"], acc["handle"]):
            if isinstance(h, str) and h and (h.lower() not in self.par_pseudo or aid in self.comptes):
                self.par_pseudo[h.lower()] = aid
        posts = pd.read_parquet(config.STORE / "posts.parquet",
                                columns=["post_id", "platform", "account_id", "created_at", "text", "reply_to_account",
                                         "quote_post", "quote_account", "root_post", "n_media", "views"])
        posts["ts"] = pd.to_datetime(posts["created_at"], utc=True, errors="coerce")
        self.posts = posts
        self.posts_par_id = posts.drop_duplicates("post_id").set_index("post_id")
        self.posts_retenus = posts[posts["account_id"].isin(ids)].sort_values("ts", ascending=False)
        prem = self.posts_retenus.dropna(subset=["ts"]).drop_duplicates("account_id")
        self._derniere = {a: t.isoformat() for a, t in zip(prem["account_id"], prem["ts"])}

        media = pd.read_parquet(config.STORE / "media.parquet",
                                columns=["media_id", "post_id", "account_id", "platform", "kind", "url", "duration_s"])
        manifest = {}
        mp = config.MEDIA / "manifest.jsonl"
        if mp.exists():
            for line in mp.open(encoding="utf-8"):
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if r.get("etat") == "ok" and r.get("path"):
                    manifest[r["media_id"]] = r
        media["fichier"] = media["media_id"].map(lambda m: manifest.get(m, {}).get("path"))
        media["sha"] = media["media_id"].map(lambda m: manifest.get(m, {}).get("sha256"))
        self.media = media
        self.media_par_id = media.drop_duplicates("media_id").set_index("media_id")
        loc = media.dropna(subset=["sha"])
        self.comptes_par_sha = loc.groupby("sha")["account_id"].agg(lambda s: sorted(set(s))).to_dict()

        # vignette de chaque vidéo : l'image clé du MILIEU (la première est souvent noire ou blanche)
        self.vignette: dict[str, str] = {}
        if config.KEYFRAMES.exists():
            kf = pd.read_parquet(config.KEYFRAMES, columns=["media_id", "t", "path"]).sort_values(["media_id", "t"])
            kf["rang"] = kf.groupby("media_id").cumcount()
            kf["n"] = kf.groupby("media_id")["t"].transform("size")
            kf = kf[kf["rang"] == kf["n"] // 2]
            self.vignette = dict(zip(kf["media_id"], kf["path"]))

        # texte lu à l'écran (OCR) et voix, pour les médias des comptes retenus seulement
        utiles = set(media.loc[media["account_id"].isin(ids), "media_id"])
        self.texte_lu = self._lire_pistes(config.OCR, utiles, "text")
        self.voix = self._lire_pistes(config.AUDIO, utiles, "text")

        # lectures du LLM (récit structuré par post), tirées de l'export
        self.lectures: dict[str, dict] = {}
        for c in self.comptes.values():
            for lec in c.get("lectures_llm") or []:
                if lec.get("post_id"):
                    self.lectures[lec["post_id"]] = {**lec, "compte": c["id"]}

        # voisins dans le graphe des comptes
        self.voisins: dict[str, set] = defaultdict(set)
        self.types_liens: dict[tuple, list] = {}
        for l in graphe.get("liens", []):
            a, b = l["source"], l["cible"]
            self.voisins[a].add(b)
            self.voisins[b].add(a)
            self.types_liens[(a, b)] = self.types_liens[(b, a)] = l.get("types", [])

        self.operations_documentees = self._lire_operations()
        self.references = self._lire_references()
        self.correspondances = self._lire_recherche_image()

    @staticmethod
    def _lire_pistes(chemin: Path, utiles: set, champ: str) -> dict[str, str]:
        out: dict[str, str] = {}
        if not chemin.exists():
            return out
        for line in chemin.open(encoding="utf-8"):
            if '"media_id"' not in line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            mid = r.get("media_id")
            if mid not in utiles:
                continue
            morceaux = []
            for seg in r.get("piste") or r.get("segments") or []:
                t = (seg.get(champ) or "").strip()
                if t and (not morceaux or morceaux[-1] != t):
                    morceaux.append(t)
            if not morceaux:
                brut = (r.get(champ) or r.get("transcript") or "").strip()
                morceaux = [brut] if brut else []
            if morceaux:
                out[mid] = " · ".join(morceaux)[:3000]
        return out

    def _lire_operations(self) -> list[dict]:
        if not config.OPERATIONS_CSV.exists():
            return []
        ops = []
        with config.OPERATIONS_CSV.open(encoding="utf-8") as f:
            for i, r in enumerate(csv.DictReader(f)):
                ops.append({"id": f"doc_{i + 1:02d}", "date": r.get("date"), "post_id": r.get("post_id"),
                            "moi": r.get("moi"), "cible": r.get("cible_ou_scrutin"),
                            "plateformes": [p.strip() for p in (r.get("plateformes") or "").split(";") if p.strip()],
                            "resume": r.get("resume"),
                            "source": f"https://x.com/antibot4navalny/status/{r.get('post_id')}"})
        return sorted(ops, key=lambda o: o["date"] or "", reverse=True)

    def _lire_references(self) -> list[dict]:
        p = config.REFERENCES / "sources.csv"
        if not p.exists():
            return []
        # « contenu » contient parfois des virgules sans guillemets : on recolle les morceaux en trop
        # (recette du 2 déc. : légende coupée « 3 vidéos : présidentielle 2027 (Attal »)
        with p.open(encoding="utf-8") as f:
            out = []
            for r in csv.DictReader(f, restkey="_suite"):
                r = dict(r)
                suite = r.pop("_suite", None)
                if suite:
                    r["contenu"] = ",".join([r.get("contenu") or ""] + suite)
                out.append(r)
            return out

    def _lire_recherche_image(self) -> dict[str, list[dict]]:
        """Correspondances retenues de la recherche par l'image (vignette d'expert ↔ image clé chez un compte)."""
        out: dict[str, list[dict]] = defaultdict(list)
        if not config.RECHERCHE_IMAGE.exists():
            return out
        df = pd.read_csv(config.RECHERCHE_IMAGE)
        if "retenu" in df:
            df = df[df["retenu"].astype(str).str.lower() == "true"]
        for r in df.to_dict("records"):
            if r.get("account_id"):
                out[r["account_id"]].append(r)
        return out

    # ------------------------------------------------------------------ petits accès
    def compte_store(self, cid: str) -> dict:
        if cid in self.accounts.index:
            return self.accounts.loc[cid].to_dict()
        return {}

    def pseudo(self, cid: str) -> str:
        c = self.comptes.get(cid)
        if c and c.get("pseudo"):
            return c["pseudo"]
        s = self.compte_store(cid)
        return _txt(s.get("handle")) or cid.split(":", 1)[-1]

    def plateforme(self, cid: str) -> str:
        c = self.comptes.get(cid)
        if c:
            return c.get("plateforme") or "x"
        return _txt(self.compte_store(cid).get("platform")) or cid.split(":", 1)[0]

    def resume_compte(self, cid: str) -> dict:
        s = self.compte_store(cid)
        c = self.comptes.get(cid, {})
        return {"id": cid, "pseudo": self.pseudo(cid), "nom": _txt(s.get("display_name")),
                "plateforme": self.plateforme(cid), "alerte": bool(c.get("alerte")),
                "retenu": cid in self.comptes, "etiquette": c.get("etiquette")}

    def raison_principale(self, c: dict) -> str:
        return c["preuves"][0]["libelle"] if c.get("preuves") else "Classé parmi les plus suspects par les méthodes"

    def derniere_publication(self, cid: str) -> str | None:
        return self._derniere.get(cid)

    def post(self, post_id: str) -> dict | None:
        if post_id not in self.posts_par_id.index:
            return None
        r = self.posts_par_id.loc[post_id]
        med = self.media[self.media["post_id"] == post_id]
        return {"id": post_id, "url": post_id if post_id.startswith("http") else None,
                "compte": r["account_id"], "pseudo": self.pseudo(r["account_id"]),
                "plateforme": r["platform"], "date": r["ts"].isoformat() if pd.notna(r["ts"]) else None,
                "texte": _txt(r["text"]) or "",
                "cite": self.pseudo(r["quote_account"]) if _txt(r["quote_account"]) else None,
                "repond_a": self.pseudo(r["reply_to_account"]) if _txt(r["reply_to_account"]) else None,
                "vues": _num(r["views"]),
                "medias": [self.media_resume(m) for m in med["media_id"].tolist()],
                "lecture_ia": self.lectures.get(post_id)}

    def media_resume(self, mid: str) -> dict:
        if mid not in self.media_par_id.index:
            return {"id": mid}
        m = self.media_par_id.loc[mid]
        sha = _txt(m["sha"])
        return {"id": mid, "type": "video" if m["kind"] in ("video", "gif") else "image",
                "disponible": bool(_txt(m["fichier"])), "post": m["post_id"], "compte": m["account_id"],
                "plateforme": m["platform"],
                "n_comptes": len(self.comptes_par_sha.get(sha, [])) if sha else 1,
                "texte_lu": self.texte_lu.get(mid), "voix": self.voix.get(mid)}

    def premiere_publication(self, sha: str | None) -> dict | None:
        """Premier compte à avoir publié ce fichier (même empreinte), avec la date."""
        if not sha:
            return None
        if not hasattr(self, "_premiers"):
            m = self.media.dropna(subset=["sha"])[["sha", "post_id", "account_id"]]
            ts = self.posts_par_id["ts"]
            m = m.assign(ts=m["post_id"].map(lambda x: ts.get(x))).dropna(subset=["ts"]).sort_values("ts")
            prem = m.drop_duplicates("sha")
            self._premiers = {h: {"compte": a, "date": t.isoformat()} for h, a, t in zip(prem["sha"], prem["account_id"], prem["ts"])}
        return self._premiers.get(sha)

    def fichier_media(self, mid: str, vignette: bool) -> Path | None:
        if vignette and mid in self.vignette:
            p = config.RACINE / self.vignette[mid]
            if p.exists():
                return p
        if mid in self.media_par_id.index:
            f = _txt(self.media_par_id.loc[mid]["fichier"])
            if f:
                p = config.RACINE / f
                if p.exists():
                    return p
        return None

    def medias_imites(self, comptes: list[dict] | None = None) -> list[dict]:
        """Noms de médias lus dans les vidéos (règle video_aux_couleurs_d_un_media), par nombre de vidéos."""
        n: Counter = Counter()
        for c in comptes if comptes is not None else self.comptes.values():
            if c.get("etiquette") == 0:          # humain vérifié : exclu
                continue
            for pv in c["preuves"]:
                if pv["regle"] == "video_aux_couleurs_d_un_media":
                    m = NOM_LU.search(pv.get("preuve") or "")
                    if m:
                        n[nom_media(m.group(1))] += 1
        return [{"nom": k, "n": v} for k, v in n.most_common()]

    @staticmethod
    def urls(texte: str) -> list[str]:
        return list(dict.fromkeys(URL_POST.findall(texte or "")))

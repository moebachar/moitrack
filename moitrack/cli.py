"""Lance l'analyse complète sur un ou plusieurs fichiers collectés, avec tableau de bord.

    python -m moitrack.cli --raw data/raw.jsonl [data/raw2.jsonl …] --signature signatures/matriochka.yaml \
        --out sorties/sortie/ [--labels labels.csv] [--videos data/videos.jsonl]

Sorties dans --out : comptes.csv, operations.csv, rapport.html, graphe.html, graphe.gexf, groupes.csv,
ia.json, evaluation.md / evaluation.json, kpi_pipeline.md.
Tableau de bord complet du passage (KPI par étape, flux, traçabilité) : runs/<horodatage>_<nom>/.
"""
from __future__ import annotations

import argparse
import collections
import json
import shutil
from pathlib import Path

import pandas as pd

from . import graph
from .detect import Signature, detect
from .evaluate import evaluate_method, labels_by_handle, to_markdown
from .ioc import load_iocs, match
from .normalize import load
from .observe import Run, _clean
from .report import write_report


def collected_labels(accounts: pd.DataFrame) -> pd.DataFrame:
    """Étiquettes posées à la collecte (label = 1 : compte attribué au MOI par une source citée)."""
    if "label" not in accounts:
        return pd.DataFrame(columns=["handle", "label", "source"])
    lab = accounts[accounts["label"].notna()]
    return pd.DataFrame({"handle": lab["handle"], "label": lab["label"].astype(int),
                         "source": lab.get("label_source")})


def _post(posts: pd.DataFrame, uri: str):
    m = posts[posts["uri"] == uri]
    return m.iloc[0] if len(m) else None


def _account_of(posts: pd.DataFrame, accounts_ids: set, tid: str):
    """Un traceur est soit un compte (son identifiant), soit un post (on suit alors son auteur)."""
    if tid in accounts_ids:
        return tid
    p = _post(posts, tid)
    return p["author_did"] if p is not None else None


def run(raw, signature, out, labels=None, iocs=None, videos=None, run_root="runs",
        contenu: tuple[str, str] | None = None, media_dir: str = "data/media"):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    R = Run(out.name, root=run_root)
    tracers = R.tracers

    # 1. Chargement
    with R.stage("chargement") as st:
        stats = {}
        posts, accounts = load(raw, stats)
        acc_ids = set(accounts["did"])
        st.kpi(**stats, posts=len(posts), comptes=len(accounts),
               cibles=int(accounts["is_target"].fillna(False).astype(bool).sum()),
               comptes_etiquetes_collecte=int(accounts["label"].notna().sum()) if "label" in accounts else 0,
               posts_par_plateforme=posts.get("platform", pd.Series("bluesky", index=posts.index))
               .fillna("bluesky").value_counts().to_dict(),
               posts_avec_media=int(posts["embed_type"].str.contains("video|images", na=False).sum()))
        st.flux(stats.get("lignes_lues"), len(posts), "lignes → posts", "doublons fusionnés, lignes illisibles ignorées")
        for tid in tracers:
            p = _post(posts, tid)
            if p is not None:
                st.trace(tid, auteur=p["author_handle"], date=p["created_at"], type=p["embed_type"],
                         role=p["role"], texte=str(p["text"])[:90])
            elif tid in set(accounts["did"]):
                a = accounts.set_index("did").loc[tid]
                st.trace(tid, pseudo=a["handle"], abonnes=a["followers"], cree_le=a["created_at"],
                         posts_collectes=int((posts["author_did"] == tid).sum()))

    # 1 bis. Modèle de données unifié : contrôle de qualité (doublons, orphelins, médias, liens typés)
    with R.stage("schema") as st:
        from .schema import build as build_tables, check
        tables = build_tables(posts, accounts)
        q = check(tables)
        st.kpi(**q)
        st.flux(len(posts), q["lignes"]["media"], "posts → médias répertoriés")
        med = tables["media"]
        for tid in tracers:
            m = med[med["post_id"] == tid]
            if len(m):
                st.trace(tid, medias=", ".join(f"{k} ({d or '?'} s)" if k == "video" else k
                                                 for k, d in zip(m["kind"], m["duration_s"])))

    # 2. Vidéos (texte lu à l'écran, empreintes)
    if videos and Path(videos).exists():
        with R.stage("videos") as st:
            from .video import attach
            posts = attach(posts, videos)
            n_vid = int(posts["embed_type"].str.contains("video", na=False).sum())
            n_read = int(posts["video_text"].notna().sum())
            clusters = posts.dropna(subset=["video_cluster"]).groupby("video_cluster")["author_did"].nunique()
            st.kpi(posts_video=n_vid, videos_lues=n_read, couverture=round(n_read / n_vid, 3) if n_vid else None,
                   groupes_meme_video_multi_comptes=int((clusters >= 2).sum()))
            st.flux(n_vid, n_read, "vidéos", "vidéos dont le texte affiché a été lu")
            for tid in tracers:
                p = _post(posts, tid)
                if p is not None:
                    st.trace(tid, texte_lu_dans_la_video=str(p["video_text"])[:120] if pd.notna(p["video_text"]) else "non lue",
                             groupe_video=p["video_cluster"])

    # 2 bis. Contenu des médias : texte lu à l'écran (photos, vidéos) + voix transcrite
    if contenu and any(Path(p).exists() for p in contenu):
        with R.stage("contenu") as st:
            from .media.features import attach as attach_content, coverage, load_features
            from .media.store import read_manifest
            feats = load_features(*contenu)
            posts = attach_content(posts, tables["media"], feats)
            from .media.features import attach_evidence
            posts, ev_stats = attach_evidence(posts, tables["media"])
            st.kpi(**ev_stats)
            cov = coverage(tables["media"], feats, read_manifest(Path(media_dir)))
            n_txt = int(posts["media_text"].notna().sum())
            st.kpi(**cov, posts_avec_texte_de_media=n_txt)
            st.flux(int((posts["embed_type"].str.contains("video|images", na=False)).sum()), n_txt,
                    "posts avec média → posts dont le contenu est lu")
            for tid in tracers:
                p = _post(posts, tid)
                if p is not None and pd.notna(p.get("media_text")):
                    st.trace(tid, texte_affiche=str(p["media_ocr_text"] or "")[:110],
                             voix=str(p["media_transcript"] or "")[:110])

    # 3. Détection par règles
    sig = Signature.load(signature)
    with R.stage("detection") as st:
        res = detect(posts, accounts, sig)
        A = res.accounts
        fired = collections.Counter(r.strip() for s in A["regles"].dropna() for r in s.split(",") if r.strip())
        st.kpi(signature=Path(signature).name, version=sig.version,
               comptes_analyses=len(A), alertes=int(A["alerte"].sum()), operations=len(res.operations),
               alertes_par_role=A.loc[A["alerte"], "role"].value_counts().to_dict(),
               comptes_par_signe=dict(fired.most_common()))
        st.flux(len(A), int(A["alerte"].sum()), "comptes → alertes")
        Ai = A.set_index("did")
        for tid in tracers:
            did = _account_of(posts, acc_ids, tid)
            if did in Ai.index:
                r = Ai.loc[did]
                st.trace(tid, compte=r["handle"], role=r["role"], score=r["score"], alerte=bool(r["alerte"]),
                         signes=r["regles"])
    res.accounts.to_csv(out / "comptes.csv", index=False)
    res.operations.to_csv(out / "operations.csv", index=False)
    (out / "preuves.json").write_text(json.dumps(res.evidence, ensure_ascii=False, default=str), encoding="utf-8")

    lab = collected_labels(accounts)
    if labels:
        lab = pd.concat([lab, pd.read_csv(labels)], ignore_index=True).drop_duplicates("handle", keep="last")
    if len(lab):  # l'IA apprend aussi des étiquettes vérifiées (bots ET humains confirmés)
        known = dict(zip(lab["handle"], lab["label"]))
        res.accounts["label"] = res.accounts["handle"].map(known).astype(float)

    # 4. Indicateurs publiés (Storm-1516)
    ioc_hits = None
    if iocs:
        with R.stage("indicateurs") as st:
            ioc_hits = match(posts, accounts, load_iocs(iocs))
            ioc_hits.to_csv(out / "correspondances_indicateurs.csv", index=False)
            res.ioc_hits = ioc_hits
            st.kpi(correspondances=len(ioc_hits), comptes=int(ioc_hits["author_did"].nunique()),
                   par_type=ioc_hits["type"].value_counts().to_dict())
            st.flux(len(posts), len(ioc_hits), "posts → correspondances")

    # 5. Graphe
    with R.stage("graphe") as st:
        g = graph.build(posts, accounts, res)
        kinds = collections.Counter(d["kind"] for _, d in g.nodes(data=True))
        types = collections.Counter(t for _, _, d in g.edges(data=True) for t in d["types"].split(","))
        st.kpi(noeuds=g.number_of_nodes(), noeuds_par_type=dict(kinds), liens=g.number_of_edges(),
               liens_par_type=dict(types))
        st.flux(len(posts), g.number_of_edges(), "posts → liens entre comptes")

    # 6. IA (prototype : compte + voisins)
    ia = None
    with R.stage("ia") as st:
        try:
            from . import learn
            ia = learn.run(res, accounts, g, list(sig.rules))
            (out / "ia.json").write_text(json.dumps(ia, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
            res.accounts.to_csv(out / "comptes.csv", index=False)
            st.kpi(**{k: v for k, v in ia.items() if k != "signes_les_plus_importants"} if "statut" in ia else
                   {"comptes_entraines": ia["complet"]["n_entrainement"],
                    "signes_les_plus_importants": ia["signes_les_plus_importants"]})
        except ImportError:
            st.error("scikit-learn absent : étape IA sautée")
        Ai = res.accounts.set_index("did")
        for tid in tracers:
            did = _account_of(posts, acc_ids, tid)
            if did in Ai.index and "score_ia" in Ai:
                st.trace(tid, score_ia=Ai.loc[did, "score_ia"], score_ia_sans_profil=Ai.loc[did].get("score_ia_sans_profil"))

    # 7. Groupes suspects + export du graphe
    with R.stage("groupes") as st:
        gstats = graph.write(g, out, sig.moi, posts)
        grp = gstats["groupes"]
        st.kpi(groupes_suspects=len(grp), comptes_en_groupe=int(grp["n_comptes"].sum()) if len(grp) else 0,
               noeuds_affiches_dans_la_vue=None)
        st.flux(int(res.accounts["alerte"].sum()), int(grp["n_comptes"].sum()) if len(grp) else 0,
                "alertes → comptes en groupe")
        for tid in tracers:
            did = _account_of(posts, acc_ids, tid)
            if did in g:
                st.trace(tid, liens_entrants=g.in_degree(did), liens_sortants=g.out_degree(did),
                         groupe_suspect=g.nodes[did].get("groupe_suspect", "aucun"))

    # 8. Évaluation (protocole figé, moitrack/evaluate.py)
    ev = None
    with R.stage("evaluation") as st:
        labs = labels_by_handle(lab) if len(lab) else pd.Series(dtype=int)
        if len(labs):
            methods = [evaluate_method("règles", res.accounts, "score", labs, "alerte")]
            for col, name in (("score_ia", "IA complète"), ("score_ia_sans_profil", "IA sans signes de profil")):
                if col in res.accounts:
                    methods.append(evaluate_method(name, res.accounts, col, labs))
            ev = {"methodes": methods}
            (out / "evaluation.json").write_text(json.dumps(_clean(ev), indent=2, ensure_ascii=False), encoding="utf-8")
            md = to_markdown(methods)
            (out / "evaluation.md").write_text(md, encoding="utf-8")
            (R.dir / "evaluation.md").write_text(md, encoding="utf-8")
            for m in methods:
                st.kpi(**{f"{m['methode']} · rappel@100": m["rappel@100"],
                          f"{m['methode']} · humains top100": m["humains_dans_top100"],
                          f"{m['methode']} · PR-AUC": m.get("pr_auc_etiquetes")})
            st.flux(len(labs), int((labs == 1).sum()), "comptes étiquetés → dont bots")

    # 9. Rapport
    with R.stage("rapport") as st:
        legacy_ev = None
        if ev and ev["methodes"][0].get("alertes"):
            a = ev["methodes"][0]["alertes"]
            legacy_ev = {"n_labelled": ev["methodes"][0]["n_bots_etiquetes"] + ev["methodes"][0]["n_humains_verifies"],
                         "precision": a["precision"], "recall": a["rappel"], "tp": a["vrais_positifs"],
                         "fp": a["faux_positifs"], "fn": a["oublies"]}
        report = write_report(res, posts, accounts, sig, out / "rapport.html", legacy_ev, ioc_hits, gstats, ia)
        st.kpi(fichiers=sorted(p.name for p in out.iterdir() if p.is_file()))
        for tid in tracers:
            did = _account_of(posts, acc_ids, tid)
            if did in set(res.accounts["did"]):
                r = res.accounts.set_index("did").loc[did]
                st.trace(tid, dans_le_rapport="fiche « compte » avec ses signes" if r["regles"] else "listé sans signe",
                         alerte=bool(r["alerte"]))
    # 10. Export JSON documenté (future page web) : relu depuis les fichiers du passage
    with R.stage("export") as st:
        from .export import write as write_export
        st.kpi(**write_export(out, signature, R.dir))
    shutil.copy(R.dir / "kpi_pipeline.md", out / "kpi_pipeline.md")

    n_alert = int(res.accounts["alerte"].sum()) if len(res.accounts) else 0
    print(f"{len(posts)} posts, {len(res.accounts)} comptes analysés, {len(res.operations)} opération(s), "
          f"{n_alert} en alerte, {len(gstats['groupes'])} groupe(s) suspect(s) → {report}")
    print(f"tableau de bord : {R.dir / 'kpi_pipeline.md'}")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, nargs="+", help="un ou plusieurs JSONL bruts (fusionnés)")
    ap.add_argument("--signature", default="signatures/matriochka.yaml")
    ap.add_argument("--out", default="sorties/sortie")
    ap.add_argument("--labels", help="CSV handle,label (1 = MOI confirmé, 0 = légitime)")
    ap.add_argument("--iocs", default="signatures/storm1516_iocs.yaml",
                    help="indicateurs publiés d'un MOI (domaines, comptes) ; '' pour désactiver")
    ap.add_argument("--videos", help="résultats de moitrack.video (texte lu dans les vidéos, empreintes)")
    ap.add_argument("--runs", default="runs", help="dossier des tableaux de bord")
    ap.add_argument("--ocr", default="data/media_ocr.jsonl", help="texte lu dans les médias (moitrack.media.extract)")
    ap.add_argument("--audio", default="data/media_audio.jsonl", help="voix transcrites (moitrack.media.extract)")
    ap.add_argument("--media-dir", default="data/media")
    ap.add_argument("--sans-contenu", action="store_true", help="ignorer le contenu extrait des médias")
    a = ap.parse_args()
    run(a.raw, a.signature, a.out, a.labels, a.iocs or None, a.videos, a.runs,
        contenu=(a.ocr, a.audio) if not a.sans_contenu else None, media_dir=a.media_dir)


if __name__ == "__main__":
    main()

"""Phase 9 — sorties structurées : un passage complet exporté en JSON documenté, prêt pour une page web.

Tout est relu depuis les FICHIERS d'un passage (rien n'est recalculé, rien n'est inventé) :
  <sortie>/comptes.csv, preuves.json, operations.csv, groupes.csv, graphe.gexf, ia.json, evaluation.json
  runs/<passage>/<étape>/kpi.json, tracage.json ; la signature (règles sourcées) ;
  en option : data/graph/scores_gnn.csv (GNN), data/llm/lectures.jsonl (lecture des récits par le LLM).

Sorties dans <sortie>/export/ :
  run.json     — passage, règles, comptes retenus (avec preuves et scores), groupes, opérations, LLM, KPI
  graphe.json  — sous-graphe des comptes retenus et des liens entre eux (nœuds + liens typés)
Le champ `_documentation` de run.json décrit chaque champ ; `CHAMPS` ci-dessous en est la source.

Comptes retenus : en alerte, OU dans un groupe suspect, OU étiquetés, OU parmi les N premiers d'un score
(règles, IA, GNN). Ce sont des INDICES pour l'analyste, jamais des verdicts.

    python -m moitrack.export --sortie sorties/sortie_v3 --signature signatures/matriochka_v3.yaml
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

VERSION_FORMAT = "1.0"

CHAMPS = {
    "passage": "identifiant, date, signature (MOI, version), fichiers sources, nombre de comptes / posts analysés",
    "regles": "règles de la signature : id, libellé, poids (0–10), source (rapport, page), famille",
    "comptes": "un objet par compte retenu : id (plateforme:id), pseudo, plateforme, rôle, score_regles (0–1, "
               "1 − Π(1 − poids/10)), alerte, signes (liste d'id de règles), preuves [{regle, libelle, preuve, "
               "source}], scores {ia, ia_sans_profil, gnn, gnn_sans_profil, pagerank}, rangs (1 = plus suspect), "
               "groupe (id de groupe suspect ou null), etiquette (1 bot confirmé, 0 humain vérifié, null inconnu), "
               "source_etiquette, lectures_llm [récit structuré par post], pourquoi_retenu",
    "groupes": "groupes suspects : id, comptes, nombre d'alertes, pourquoi (lien direct, même post poussé…)",
    "operations": "opérations repérées (même contenu poussé par plusieurs comptes) telles que la détection les sort",
    "evaluation": "méthodes comparées sur les comptes étiquetés (protocole figé de moitrack/evaluate.py)",
    "kpi_etapes": "par étape du passage : durée, flux (entrée → sortie), KPI",
    "tracage": "quelques éléments réels suivis de la source au rapport, étape par étape",
    "graphe.json": "noeuds [{id, pseudo, type, score, alerte, groupe, etiquette}] + liens [{source, cible, types}]",
}


def _clean(o):
    """JSON strict : NaN / inf → null, types numpy → Python."""
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if hasattr(o, "item") and not isinstance(o, (str, bytes)):
        o = o.item()
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    return o


def _json(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _signes(s) -> list[str]:
    return [x.strip() for x in str(s).split(",") if x.strip()] if isinstance(s, str) else []


def _int(v):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else int(v)


def _rank(s: pd.Series) -> pd.Series:
    """Rang pessimiste (ex æquo → le moins bon rang), 1 = le plus suspect ; null si pas de score."""
    return s.rank(ascending=False, method="max")


def regles(signature: str | Path) -> tuple[dict, list[dict]]:
    s = yaml.safe_load(Path(signature).read_text(encoding="utf-8"))
    out = [{"id": r["id"], "libelle": r.get("libelle"), "poids": r.get("poids"), "source": r.get("source"),
            "famille": r.get("famille") or r.get("type")} for r in s["regles"]]
    return {"moi": s.get("moi"), "version": s.get("version"), "fichier": Path(signature).name}, out


def select(acc: pd.DataFrame, top: int) -> pd.Series:
    keep = acc["alerte"].fillna(False).astype(bool) | acc["label"].notna()
    if "groupe" in acc:
        keep |= acc["groupe"].notna()
    for c in ("score", "score_ia", "score_ia_sans_profil", "score_gnn", "score_gnn_sans_profil"):
        if c in acc:
            keep |= _rank(acc[c]) <= top
    return keep


def build(sortie: str | Path, signature: str | Path, run_dir: str | Path | None = None,
          gnn: str | Path | None = "data/graph/scores_gnn.csv", llm: str | Path | None = "data/llm/lectures.jsonl",
          top: int = 100) -> tuple[dict, dict]:
    sortie = Path(sortie)
    acc = pd.read_csv(sortie / "comptes.csv")
    preuves = _json(sortie / "preuves.json") or {}
    grp = pd.read_csv(sortie / "groupes.csv") if (sortie / "groupes.csv").exists() else pd.DataFrame()
    ops = pd.read_csv(sortie / "operations.csv") if (sortie / "operations.csv").exists() else pd.DataFrame()

    # groupe suspect de chaque compte (par pseudo, tel qu'écrit dans groupes.csv)
    if len(grp):
        g_of = {h.strip(): int(r.groupe) for r in grp[grp["suspect"]].itertuples() for h in str(r.comptes).split(",")}
        acc["groupe"] = acc["handle"].map(g_of)
    if gnn and Path(gnn).exists():
        G = pd.read_csv(gnn).drop(columns=["label"], errors="ignore").drop_duplicates("handle")
        acc = acc.merge(G, on="handle", how="left")
    lect: dict[str, list] = {}
    if llm and Path(llm).exists():
        for line in Path(llm).open(encoding="utf-8"):
            r = json.loads(line)
            lect.setdefault(r.get("handle"), []).append({k: v for k, v in r.items() if k not in ("handle", "label")})

    keep = select(acc, top)
    A = acc[keep].copy()
    scores = {"regles": "score", "ia": "score_ia", "ia_sans_profil": "score_ia_sans_profil", "gnn": "score_gnn",
              "gnn_sans_profil": "score_gnn_sans_profil", "pagerank": "score_ppr"}
    ranks = {k: _rank(acc[c]) for k, c in scores.items() if c in acc}
    comptes = []
    for i, r in A.iterrows():
        why = []
        if r.get("alerte") is True or r.get("alerte") == 1:
            why.append("alerte des règles")
        if pd.notna(r.get("groupe")):
            why.append("groupe suspect")
        if pd.notna(r.get("label")):
            why.append("étiqueté")
        why += [f"top {top} {k}" for k, rk in ranks.items() if rk.get(i, math.inf) <= top]
        comptes.append({
            "id": r["did"], "pseudo": r["handle"], "plateforme": str(r["did"]).split(":")[0],
            "role": r.get("role"), "score_regles": r.get("score"), "alerte": bool(r.get("alerte")),
            "signes": _signes(r.get("regles")),
            "preuves": [{"regle": p[0], "libelle": p[1], "preuve": p[2], "source": p[3]} for p in preuves.get(r["did"], [])],
            "scores": {k: r.get(c) for k, c in scores.items() if c in A},
            "rangs": {k: _int(rk.get(i)) for k, rk in ranks.items()},
            "groupe": _int(r.get("groupe")), "etiquette": _int(r.get("label")),
            "source_etiquette": r.get("label_source"),
            "lectures_llm": lect.get(r["handle"], []), "pourquoi_retenu": why})
    comptes.sort(key=lambda c: -(c["score_regles"] or 0))

    kpi, trace = {}, None
    if run_dir and Path(run_dir).exists():
        for p in sorted(Path(run_dir).glob("*/kpi.json")):
            d = _json(p)
            kpi[d.get("etape", p.parent.name)] = {k: d.get(k) for k in ("duree_s", "flux", "kpi", "erreurs") if k in d}
        trace = _json(Path(run_dir) / "tracage.json")
    sig_info, rules = regles(signature)
    run = {
        "format": VERSION_FORMAT,
        "_documentation": CHAMPS,
        "avertissement": "Indices pour l'analyste, pas des verdicts. Chaque règle cite sa source.",
        "passage": {"id": Path(run_dir).name if run_dir else sortie.name, "sortie": str(sortie),
                    "exporte_le": datetime.now(timezone.utc).isoformat(timespec="seconds"), "signature": sig_info,
                    "comptes_analyses": int(len(acc)), "comptes_retenus": len(comptes),
                    "alertes": int(acc["alerte"].fillna(False).astype(bool).sum()), "critere_top": top},
        "regles": rules,
        "comptes": comptes,
        "groupes": grp.to_dict("records") if len(grp) else [],
        "operations": ops.to_dict("records") if len(ops) else [],
        "evaluation": _json(sortie / "evaluation.json"),
        "ia": _json(sortie / "ia.json"),
        "kpi_etapes": kpi,
        "tracage": trace,
    }
    graphe = subgraph(sortie / "graphe.gexf", {c["id"] for c in comptes})
    return _clean(run), _clean(graphe)


def subgraph(gexf: Path, ids: set[str]) -> dict:
    if not gexf.exists():
        return {"noeuds": [], "liens": []}
    import networkx as nx
    g = nx.read_gexf(gexf)
    h = g.subgraph(n for n in g if n in ids)
    nodes = [{"id": n, "pseudo": d.get("handle"), "type": d.get("kind"), "score": d.get("score"),
              "alerte": d.get("alerte"), "groupe": d.get("groupe"),
              "etiquette": None if str(d.get("label")) in ("-1", "None", "nan") else d.get("label")}
             for n, d in h.nodes(data=True)]
    links = [{"source": u, "cible": v, "types": [t for t in str(d.get("types", "")).split(",") if t]}
             for u, v, d in h.edges(data=True)]
    return {"noeuds": nodes, "liens": links}


def write(sortie: str | Path, signature: str | Path, run_dir=None, **kw) -> dict:
    run, graphe = build(sortie, signature, run_dir, **kw)
    d = Path(sortie) / "export"
    d.mkdir(parents=True, exist_ok=True)
    (d / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "graphe.json").write_text(json.dumps(graphe, ensure_ascii=False), encoding="utf-8")
    return {"comptes_retenus": len(run["comptes"]), "groupes": len(run["groupes"]),
            "noeuds": len(graphe["noeuds"]), "liens": len(graphe["liens"]),
            "comptes_avec_preuves": sum(1 for c in run["comptes"] if c["preuves"]),
            "comptes_avec_lecture_llm": sum(1 for c in run["comptes"] if c["lectures_llm"]),
            "octets_run_json": (d / "run.json").stat().st_size}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--signature", required=True)
    ap.add_argument("--run", help="dossier runs/<passage> (KPI par étape) ; par défaut le plus récent de ce nom")
    ap.add_argument("--top", type=int, default=100)
    a = ap.parse_args()
    run_dir = a.run or next(iter(sorted(Path("runs").glob(f"*_{Path(a.sortie).name}"), reverse=True)), None)
    print(json.dumps(write(a.sortie, a.signature, run_dir, top=a.top), ensure_ascii=False))


if __name__ == "__main__":
    main()

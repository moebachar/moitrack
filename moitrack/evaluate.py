"""Banc d'évaluation FIGÉ : le même protocole pour toutes les méthodes (règles v1/v2, IA, GNN, vision…).

Étiquettes : 1 = compte attribué au MOI par une source (VIGINUM, expert, vérification à l'aveugle),
0 = humain vérifié. Les notes des comptes étiquetés doivent être « hors pli » pour les méthodes qui
apprennent (le modèle ne les a jamais vus) : learn.py et gnn.py les fournissent ainsi.

Mesures (toutes rapportées, aucune choisie après coup) :
  - rang de chaque bot étiqueté parmi TOUS les comptes (ex æquo : rang le plus défavorable) ;
  - rappel@50/100/500 : part des bots étiquetés classés dans les k premiers ;
  - humains vérifiés dans les k premiers (fausses pistes que l'analyste devrait écarter) ;
  - précision moyenne (PR-AUC) sur les comptes étiquetés (bots vs humains vérifiés) ;
  - si la méthode produit des alertes : précision, rappel, taux de fausses alertes sur les humains vérifiés,
    avec intervalle de Wilson à 95 % (les effectifs sont petits : l'intervalle le montre) ;
  - lots à l'aveugle : part de bots par famille de comptes, avec intervalle de Wilson.

    python -m moitrack.evaluate --methode v1=sorties/sortie_x_v1/comptes.csv:score:alerte \
        --methode ia=sorties/sortie_x_v2/comptes.csv:score_ia_sans_profil --labels verite_terrain/labels_analyste.csv \
        --lots verite_terrain/verification_lot1_resultats.csv verite_terrain/verification_lot2_resultats.csv \
        --out runs/evaluation
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

KS = (50, 100, 500)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    """Intervalle de confiance à 95 % d'une proportion k/n (méthode de Wilson, fiable pour n petit)."""
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(max(0.0, c - h), 3), round(min(1.0, c + h), 3)


def labels_by_handle(*frames: pd.DataFrame) -> pd.Series:
    """Fusionne des tables (handle, label) ; la dernière source l'emporte en cas de doublon."""
    lab = pd.concat([f[["handle", "label"]] for f in frames if f is not None and len(f)], ignore_index=True)
    lab = lab.dropna(subset=["label"]).drop_duplicates("handle", keep="last")
    return lab.set_index("handle")["label"].astype(int)


def rank_metrics(scores: pd.Series, labels: pd.Series) -> dict:
    """scores : note par handle (tous les comptes) ; labels : 1/0 par handle."""
    from sklearn.metrics import average_precision_score
    s = pd.to_numeric(scores, errors="coerce").fillna(0.0)
    lab = labels[labels.index.isin(s.index)]
    pos, neg = lab[lab == 1].index, lab[lab == 0].index
    ranks = {h: int((s >= s[h]).sum()) for h in pos}  # rang pessimiste
    out = {"n_comptes": int(len(s)), "n_bots_etiquetes": int(len(pos)), "n_humains_verifies": int(len(neg)),
           "rangs_des_bots": dict(sorted(ranks.items(), key=lambda kv: kv[1]))}
    for k in KS:
        out[f"rappel@{k}"] = round(sum(r <= k for r in ranks.values()) / len(pos), 3) if len(pos) else None
        top = set(s.sort_values(ascending=False).index[:k])
        out[f"humains_dans_top{k}"] = int(len(top & set(neg)))
    if len(pos) and len(neg):
        out["pr_auc_etiquetes"] = round(float(average_precision_score(lab.astype(int), s[lab.index])), 3)
        out["pr_auc_hasard"] = round(len(pos) / len(lab), 3)
    return out


def alert_metrics(alerts: pd.Series, labels: pd.Series) -> dict:
    a = alerts.astype(bool)
    lab = labels[labels.index.isin(a.index)]
    tp = int((a[lab.index] & (lab == 1)).sum())
    fp = int((a[lab.index] & (lab == 0)).sum())
    fn = int((~a[lab.index] & (lab == 1)).sum())
    n_h = int((lab == 0).sum())
    return {"n_alertes": int(a.sum()), "vrais_positifs": tp, "faux_positifs": fp, "oublies": fn,
            "precision": round(tp / (tp + fp), 3) if tp + fp else None, "precision_ic95": wilson(tp, tp + fp),
            "rappel": round(tp / (tp + fn), 3) if tp + fn else None, "rappel_ic95": wilson(tp, tp + fn),
            "taux_fausses_alertes_humains": round(fp / n_h, 3) if n_h else None,
            "taux_fausses_alertes_ic95": wilson(fp, n_h)}


def blind_lots(paths: list[str | Path]) -> dict:
    """Résultats des lots à l'aveugle (sortie de moitrack.verification) : part de bots MOI par famille."""
    out = {}
    for p in paths:
        m = pd.read_csv(p)
        for g, sub in m.groupby("groupe"):
            k = int((sub["verdict"] == "bot_moi").sum())
            decided = int(sub["verdict"].isin(["bot_moi", "humain"]).sum())
            out[f"{Path(p).stem}:{g}"] = {"n": len(sub), "bot_moi": k, "tranches": decided,
                                         "part_bot_moi": round(k / decided, 3) if decided else None,
                                         "ic95": wilson(k, decided)}
    return out


def evaluate_method(name: str, table: pd.DataFrame, score_col: str, labels: pd.Series,
                    alert_col: str | None = None) -> dict:
    t = table.drop_duplicates("handle").set_index("handle")
    res = {"methode": name, "note": score_col, **rank_metrics(t[score_col], labels)}
    if alert_col and alert_col in t:
        res["alertes"] = alert_metrics(t[alert_col], labels)
    return res


def to_markdown(results: list[dict], lots: dict | None = None) -> str:
    lines = ["# Banc d'évaluation (protocole figé)", "",
             "| Méthode | Bots étiquetés | Rappel@50 | Rappel@100 | Rappel@500 | Humains dans top 100 | "
             "PR-AUC (hasard) | Alertes : précision [IC95] | Fausses alertes humains [IC95] |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        a = r.get("alertes") or {}
        pa = f"{a.get('precision')} {a.get('precision_ic95')}" if a else "—"
        fa = f"{a.get('taux_fausses_alertes_humains')} {a.get('taux_fausses_alertes_ic95')}" if a else "—"
        lines.append(f"| {r['methode']} | {r['n_bots_etiquetes']} | {r['rappel@50']} | {r['rappel@100']} | "
                     f"{r['rappel@500']} | {r['humains_dans_top100']} | {r.get('pr_auc_etiquetes')} "
                     f"({r.get('pr_auc_hasard')}) | {pa} | {fa} |")
    if lots:
        lines += ["", "## Lots vérifiés à l'aveugle (part de bots MOI parmi les comptes tranchés)", "",
                  "| Lot : famille | Comptes | Bots MOI | Tranchés | Part [IC95] |", "|---|---|---|---|---|"]
        for k, v in lots.items():
            lines.append(f"| {k} | {v['n']} | {v['bot_moi']} | {v['tranches']} | {v['part_bot_moi']} {v['ic95']} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--methode", action="append", required=True,
                    help="nom=chemin/comptes.csv:colonne_note[:colonne_alerte]")
    ap.add_argument("--labels", nargs="*", default=["verite_terrain/labels_analyste.csv"])
    ap.add_argument("--lots", nargs="*", default=[])
    ap.add_argument("--out", default="runs/evaluation")
    a = ap.parse_args()
    results, label_frames = [], [pd.read_csv(p) for p in a.labels]
    for spec in a.methode:
        name, rest = spec.split("=", 1)
        path, score, *alert = rest.split(":")
        table = pd.read_csv(path)
        collected = table.loc[table["label"].notna(), ["handle", "label"]] if "label" in table else None
        labels = labels_by_handle(collected, *label_frames)
        results.append(evaluate_method(name, table, score, labels, alert[0] if alert else None))
    lots = blind_lots(a.lots) if a.lots else None
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "kpi.json").write_text(json.dumps({"methodes": results, "lots": lots}, indent=2, ensure_ascii=False,
                                             default=lambda o: o.item() if isinstance(o, np.generic) else str(o)),
                                  encoding="utf-8")
    md = to_markdown(results, lots)
    (out / "evaluation.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()

"""IA (prototype) : un modèle qui apprend à reconnaître les comptes du MOI, à partir du compte lui-même
ET de ses voisins dans le graphe (version simple d'un réseau de neurones sur graphe : on agrège
les caractéristiques des voisins, comme une couche de GraphSAGE, puis régression logistique).

Étiquettes (feuille de route, étape 3) :
  - fortes : comptes attribués au MOI par une source citée (VIGINUM, expert, vérification) → 1, poids 5 ;
    humains confirmés par une vérification → 0, poids 5 ;
  - faibles, tirées des règles : score ≥ 0.7 → 1 ; score < 0.15 et compte établi → 0 → poids 1.
Évaluation honnête : validation croisée en 5 plis sur les étiquettes FORTES (bots ET humains vérifiés) :
chaque compte étiqueté est noté par un modèle qui ne l'a jamais vu ; on rapporte son rang parmi tous
les comptes, et les notes « hors pli » servent au banc d'évaluation (moitrack/evaluate.py).

Expérience « comptes piratés » : on retire au modèle les signes de PROFIL (compte récent, sans bio,
peu d'abonnés…), qui cassent quand le MOI utilise de vieux comptes piratés. Le graphe suffit-il ?
"""
from __future__ import annotations

import numpy as np
import pandas as pd

PROFIL = ["compte_recent", "sans_bio", "sans_abonnes", "sans_abonnements"]


def features(res, accounts: pd.DataFrame, g, rules: list[str]) -> pd.DataFrame:
    A = res.accounts.set_index("did")
    acc = accounts.set_index("did")
    X = pd.DataFrame(index=A.index)
    for r in rules:
        X[r] = A["regles"].fillna("").map(lambda s, r=r: float(r in [x.strip() for x in s.split(",")]))
    fol = pd.to_numeric(acc["followers"].reindex(X.index), errors="coerce").fillna(0)
    X["log_abonnes"] = np.log1p(fol)
    X["log_posts"] = np.log1p(A["n_posts"].fillna(0))
    deg_in = {n: g.in_degree(n) for n in X.index if n in g}
    deg_out = {n: g.out_degree(n) for n in X.index if n in g}
    X["log_degre_entrant"] = np.log1p(pd.Series(deg_in).reindex(X.index).fillna(0))
    X["log_degre_sortant"] = np.log1p(pd.Series(deg_out).reindex(X.index).fillna(0))
    # agrégation des voisins (hors cibles) : moyenne de leurs signes et de leur score de règles
    score = A["score"]
    neigh_cols = rules + ["score_regles"]
    base = X[rules].assign(score_regles=score)
    # moyenne sur les voisins = une multiplication par la matrice d'adjacence normalisée (rapide)
    from scipy import sparse
    pos = {n: i for i, n in enumerate(X.index)}
    rows, cols = [], []
    for u, v in g.edges():
        if u in pos and v in pos and u != v:
            for a, b in ((u, v), (v, u)):
                if not g.nodes[b].get("is_target"):
                    rows.append(pos[a]), cols.append(pos[b])
    adj = sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(pos), len(pos)))
    adj.data[:] = 1.0  # un lien compte une fois, même s'il apparaît dans les deux sens
    deg = np.asarray(adj.sum(axis=1)).ravel()
    norm = sparse.diags(np.divide(1.0, deg, out=np.zeros_like(deg), where=deg > 0))
    V = pd.DataFrame(norm @ adj @ base[neigh_cols].fillna(0).to_numpy(), index=X.index,
                     columns=neigh_cols).add_prefix("voisins_")
    return pd.concat([X, V], axis=1)


def labels(res) -> tuple[pd.Series, pd.Series]:
    A = res.accounts.set_index("did")
    y = pd.Series(np.nan, index=A.index)
    w = pd.Series(0.0, index=A.index)
    lab = pd.to_numeric(A["label"], errors="coerce") if "label" in A else pd.Series(np.nan, index=A.index)
    strong = lab == 1
    strong_neg = lab == 0  # humains confirmés par une vérification
    weak_pos = A["score"] >= 0.7
    weak_neg = A["score"] < 0.15
    y[weak_neg], w[weak_neg] = 0, 1.0
    y[weak_pos], w[weak_pos] = 1, 1.0
    y[strong], w[strong] = 1, 5.0
    y[strong_neg], w[strong_neg] = 0, 5.0
    return y, w, strong, strong_neg


def _folds(X, y, w, known, strong, strong_neg, n_splits: int = 5, seed: int = 0):
    """Découpe les comptes fortement étiquetés en plis stratifiés ; pour chaque pli, entraîne sans eux et
    renvoie (comptes testés, notes de ce modèle pour TOUS les comptes)."""
    from sklearn.model_selection import StratifiedKFold
    lab_ids = strong[strong | strong_neg].index
    lab_y = strong[lab_ids].astype(int)
    k = min(n_splits, int(lab_y.sum()), int((1 - lab_y).sum()))
    if k < 2:
        return []
    out = []
    for _, test in StratifiedKFold(n_splits=k, shuffle=True, random_state=seed).split(lab_ids, lab_y):
        test_ids = lab_ids[test]
        kn = known.copy()
        kn[test_ids] = False
        mdl = _fit(X.loc[kn], y[kn], w[kn])
        out.append((test_ids, pd.Series(mdl.predict_proba(X)[:, 1], index=X.index)))
    return out


def _fit(X, y, w):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    m = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=2000, C=0.5))
    m.fit(X, y, logisticregression__sample_weight=w)
    return m


def run(res, accounts, g, rules: list[str]) -> dict:
    """Entraîne, note tous les comptes (colonne score_ia), évalue sur les étiquettes fortes."""
    X = features(res, accounts, g, rules)
    y, w, strong, strong_neg = labels(res)
    known = y.notna()
    if y[known].nunique() < 2:
        return {"statut": "pas assez d'étiquettes pour entraîner"}
    out = {}
    for name, cols in (("complet", list(X.columns)),
                       ("sans_signes_de_profil", [c for c in X.columns
                                                  if not any(c == p or c == f"voisins_{p}" for p in PROFIL)])):
        model = _fit(X.loc[known, cols], y[known], w[known])
        proba = pd.Series(model.predict_proba(X[cols])[:, 1], index=X.index)
        col = "score_ia" if name == "complet" else "score_ia_sans_profil"
        res.accounts[col] = res.accounts["did"].map(proba).round(3)
        if name == "complet":
            coefs = pd.Series(model[-1].coef_[0], index=cols).sort_values()
            out["signes_les_plus_importants"] = coefs.tail(8)[::-1].round(2).to_dict()
        # Validation croisée sur TOUTES les étiquettes fortes (bots ET humains vérifiés) : chaque compte
        # étiqueté est noté par un modèle qui ne l'a jamais vu (ni son étiquette forte, ni la faible).
        # Rang = nombre de comptes notés au moins aussi haut par ce modèle (ex æquo : rang défavorable).
        ranks = []
        for test_ids, p in _folds(X[cols], y, w, known, strong, strong_neg):
            for did in test_ids:
                res.accounts.loc[res.accounts["did"] == did, col] = round(float(p[did]), 3)
                if strong[did]:
                    ranks.append({"compte": res.accounts.set_index("did").loc[did, "handle"],
                                  "rang": int((p >= p[did]).sum()), "sur": len(p), "proba": round(float(p[did]), 3)})
        out[name] = {"comptes_etiquetes_testes": ranks,
                     "dans_le_top_5_pourcent": sum(r["rang"] <= max(1, 0.05 * r["sur"]) for r in ranks),
                     "n_entrainement": int(known.sum())}
    return out

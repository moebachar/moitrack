"""GNN hétérogène (phase 7), adapté au très petit nombre d'étiquettes.

Méthode (choisie d'après la recherche du 29 nov. : avec ~10 positifs, un GNN entraîné « à froid » apprend
par cœur ; les méthodes validées pré-entraînent sans étiquettes puis ajustent) :
  1. ENCODEUR : projection linéaire par type de nœud, puis 2 couches HeteroConv (SAGE, moyenne) sur tous les
     types de liens du graphe hétérogène (moitrack/hetero.py) ;
  2. PRÉ-ENTRAÎNEMENT SANS ÉTIQUETTES : prédiction de liens masqués (publie, répond à, tague, coordonne),
     avec échantillons négatifs — le modèle apprend la structure du graphe entier ;
  3. AJUSTEMENT « positifs-non-étiquetés » : bots confirmés = 1 (poids fort), humains vérifiés = 0 (poids
     fort), comptes non étiquetés = 0 avec un poids très faible (la plupart sont des humains, pas tous) ;
     les règles sont des ENTRÉES, pas des étiquettes (pas de circularité) ;
  4. ÉVALUATION identique au reste du projet : mêmes 5 plis stratifiés sur les étiquettes fortes, notes « hors
     pli », plusieurs graines moyennées (la variance d'un GNN avec 10 positifs est forte : on la rapporte).
Lignes de base comparées : PageRank personnalisé depuis les bots du pli d'entraînement.

    python -m moitrack.gnn --labels verite_terrain/labels_analyste.csv
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("data/graph")


def load_graph(drop_profile: bool = False):
    import torch
    data = torch.load(OUT / "hetero.pt", weights_only=False)
    fam = json.loads((OUT / "familles.json").read_text(encoding="utf-8"))
    if drop_profile:  # cas des comptes piratés : le modèle ne voit plus les signes de profil
        keep = [i for i, f in enumerate(fam.values()) if f != "profil"]
        data["compte"].x = data["compte"].x[:, keep]
    return data


def labels_vector(handles: pd.Series, label_frames: list[pd.DataFrame]) -> np.ndarray:
    """-1 = inconnu, 0 = humain vérifié, 1 = bot confirmé (dans l'ordre des nœuds « compte »)."""
    lab = pd.concat(label_frames, ignore_index=True).dropna(subset=["label"]).drop_duplicates("handle", keep="last")
    m = handles.map(lab.set_index("handle")["label"]).fillna(-1).astype(int)
    return m.to_numpy()


def make_model(data, hidden: int = 64):
    import torch
    from torch import nn
    from torch_geometric.nn import HeteroConv, SAGEConv

    class Model(nn.Module):
        def __init__(self):
            super().__init__()
            self.proj = nn.ModuleDict({t: nn.Linear(data[t].x.size(1), hidden) for t in data.node_types})
            self.convs = nn.ModuleList([HeteroConv({et: SAGEConv((hidden, hidden), hidden) for et in data.edge_types},
                                                   aggr="mean") for _ in range(2)])
            self.head = nn.Sequential(nn.Linear(hidden, hidden), nn.ReLU(), nn.Linear(hidden, 1))

        def encode(self, x_dict, ei_dict):
            h = {t: torch.relu(self.proj[t](x)) for t, x in x_dict.items()}
            for conv in self.convs:
                new = conv(h, ei_dict)
                h = {t: torch.relu(new[t]) + h[t] if t in new else h[t] for t in h}  # connexion résiduelle
            return h

        def forward(self, x_dict, ei_dict):
            return self.head(self.encode(x_dict, ei_dict)["compte"]).squeeze(-1)
    return Model()


PRETRAIN_RELS = [("compte", "publie", "post"), ("post", "repond_a", "post"), ("post", "tague", "compte"),
                 ("compte", "coordonne", "compte")]


def pretrain(model, data, epochs: int = 60, lr: float = 5e-3, device: str = "cuda", seed: int = 0) -> list[float]:
    """Prédiction de liens masqués : 15 % des liens de chaque relation sont retirés du graphe et doivent
    être retrouvés (produit scalaire des représentations), contre autant de paires tirées au hasard."""
    import torch
    torch.manual_seed(seed)
    rels = [r for r in PRETRAIN_RELS if r in data.edge_types]
    g = torch.Generator().manual_seed(seed)
    held, ei = {}, {k: v for k, v in data.edge_index_dict.items()}
    for r in rels:
        e = data[r].edge_index
        perm = torch.randperm(e.size(1), generator=g)
        k = max(1, int(0.15 * e.size(1)))
        held[r] = e[:, perm[:k]]
        ei[r] = e[:, perm[k:]]
        rev = (r[2], "rev_" + r[1], r[0])
        if rev in ei:  # on retire aussi les liens inverses correspondants
            ei[rev] = ei[r].flip(0)
    x = {t: v.to(device) for t, v in data.x_dict.items()}
    ei = {k: v.to(device) for k, v in ei.items()}
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    losses = []
    for _ in range(epochs):
        model.train()
        opt.zero_grad()
        h = model.encode(x, ei)
        loss = 0
        for r in rels:
            pos = held[r].to(device)
            neg = torch.stack([torch.randint(0, data[r[0]].num_nodes, (pos.size(1),), device=device),
                               torch.randint(0, data[r[2]].num_nodes, (pos.size(1),), device=device)])
            sp = (h[r[0]][pos[0]] * h[r[2]][pos[1]]).sum(-1)
            sn = (h[r[0]][neg[0]] * h[r[2]][neg[1]]).sum(-1)
            loss = loss + torch.nn.functional.binary_cross_entropy_with_logits(
                torch.cat([sp, sn]), torch.cat([torch.ones_like(sp), torch.zeros_like(sn)]))
        loss.backward()
        opt.step()
        losses.append(float(loss))
    return losses


def finetune(model, data, y: np.ndarray, train_mask: np.ndarray, epochs: int = 150, lr: float = 3e-3,
             w_strong: float = 5.0, w_unlabeled: float = 0.02, device: str = "cuda") -> np.ndarray:
    import torch
    x = {t: v.to(device) for t, v in data.x_dict.items()}
    ei = {k: v.to(device) for k, v in data.edge_index_dict.items()}
    yt = torch.tensor(np.where(y == 1, 1.0, 0.0), dtype=torch.float32, device=device)
    w = np.where(train_mask & (y >= 0), w_strong, 0.0) + np.where(y == -1, w_unlabeled, 0.0)
    w = np.where(train_mask | (y == -1), w, 0.0)  # les comptes étiquetés du pli de test ne comptent pas
    pos_w = w[(y == 1) & train_mask].sum()
    neg_w = w[(y != 1) & (w > 0)].sum()
    w = np.where(y == 1, w * (neg_w / max(pos_w, 1e-9)), w)  # équilibre des classes
    wt = torch.tensor(w, dtype=torch.float32, device=device)
    opt = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)
    for _ in range(epochs):
        model.train()
        opt.zero_grad()
        logit = model(x, ei)
        loss = (torch.nn.functional.binary_cross_entropy_with_logits(logit, yt, reduction="none") * wt).sum() / wt.sum()
        loss.backward()
        opt.step()
    model.eval()
    with torch.no_grad():
        return torch.sigmoid(model(x, ei)).cpu().numpy()


def folds(y: np.ndarray, n_splits: int = 5, seed: int = 0):
    from sklearn.model_selection import StratifiedKFold
    lab = np.flatnonzero(y >= 0)
    k = min(n_splits, int((y == 1).sum()), int((y == 0).sum()))
    return [lab[te] for _, te in StratifiedKFold(k, shuffle=True, random_state=seed).split(lab, y[lab])]


def ppr_scores(data, y: np.ndarray, train_mask: np.ndarray, alpha: float = 0.85) -> np.ndarray:
    """Ligne de base : PageRank personnalisé depuis les bots du pli d'entraînement, sur le graphe des comptes
    (répond à / cite / tague / coordination), projeté depuis le graphe hétérogène."""
    import networkx as nx
    n = data["compte"].num_nodes
    pub = data["compte", "publie", "post"].edge_index.numpy()
    author = np.full(data["post"].num_nodes, -1)
    author[pub[1]] = pub[0]
    G = nx.Graph()
    G.add_nodes_from(range(n))
    for r in (("post", "repond_a", "post"), ("post", "cite", "post")):
        if r in data.edge_types:
            e = data[r].edge_index.numpy()
            for a, b in zip(author[e[0]], author[e[1]]):
                if a >= 0 and b >= 0 and a != b:
                    G.add_edge(int(a), int(b))
    if ("post", "tague", "compte") in data.edge_types:
        e = data["post", "tague", "compte"].edge_index.numpy()
        for a, b in zip(author[e[0]], e[1]):
            if a >= 0 and a != b:
                G.add_edge(int(a), int(b))
    if ("compte", "coordonne", "compte") in data.edge_types:
        e = data["compte", "coordonne", "compte"].edge_index.numpy()
        G.add_edges_from(zip(e[0].tolist(), e[1].tolist()))
    seeds = np.flatnonzero((y == 1) & train_mask)
    if not len(seeds):
        return np.zeros(n)
    pr = nx.pagerank(G, alpha=alpha, personalization={int(s): 1.0 for s in seeds})
    return np.array([pr.get(i, 0.0) for i in range(n)])


def cross_validated(y: np.ndarray, scorer, seeds=(0, 1, 2)) -> np.ndarray:
    """Notes hors pli : chaque compte étiqueté est noté par un modèle qui ne l'a pas vu ; les comptes non
    étiquetés reçoivent la moyenne des notes des 5 modèles. Moyenne sur plusieurs graines."""
    out = np.zeros(len(y))
    for seed in seeds:
        acc_unl = np.zeros(len(y))
        fs = folds(y, seed=seed)
        for test in fs:
            train = np.ones(len(y), bool)
            train[test] = False
            s = scorer(train, seed)
            out[test] += s[test] / len(seeds)
            acc_unl += s / len(fs)
        out[y < 0] += acc_unl[y < 0] / len(seeds)
    return out


def run(labels_paths: list[str], epochs_pre: int = 60, epochs_ft: int = 150, seeds=(0, 1, 2)) -> pd.DataFrame:
    import torch
    from .media.gpu import setup_cuda
    setup_cuda()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    handles = pd.read_parquet(OUT / "index_comptes.parquet")["handle"]
    acc = pd.read_parquet("data/store/accounts.parquet")
    collected = acc.loc[pd.to_numeric(acc["label"], errors="coerce").notna(), ["handle", "label"]]
    y = labels_vector(handles, [collected] + [pd.read_csv(p) for p in labels_paths])
    res = pd.DataFrame({"handle": handles, "label": np.where(y >= 0, y, np.nan)})
    for name, drop in (("score_gnn", False), ("score_gnn_sans_profil", True)):
        data = load_graph(drop_profile=drop)
        base = {}

        def scorer(train, seed, data=data, base=base):
            if seed not in base:  # un pré-entraînement par graine, réutilisé pour les 5 plis
                torch.manual_seed(seed)
                m = make_model(data).to(device)
                pretrain(m, data, epochs=epochs_pre, device=device, seed=seed)
                base[seed] = m
            m = copy.deepcopy(base[seed])
            return finetune(m, data, y, train, epochs=epochs_ft, device=device)
        res[name] = cross_validated(y, scorer, seeds)
    data = load_graph()
    res["score_ppr"] = cross_validated(y, lambda train, seed: ppr_scores(data, y, train), seeds=(0,))
    res.to_csv(OUT / "scores_gnn.csv", index=False)
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--labels", nargs="*", default=["verite_terrain/labels_analyste.csv"])
    ap.add_argument("--epochs-pre", type=int, default=60)
    ap.add_argument("--epochs-ft", type=int, default=150)
    a = ap.parse_args()
    res = run(a.labels, a.epochs_pre, a.epochs_ft)
    from .evaluate import evaluate_method, labels_by_handle, to_markdown
    labs = labels_by_handle(res.dropna(subset=["label"])[["handle", "label"]])
    methods = [evaluate_method(n, res, c, labs) for n, c in (("GNN", "score_gnn"), ("GNN sans profil", "score_gnn_sans_profil"),
                                                             ("PageRank personnalisé", "score_ppr"))]
    md = to_markdown(methods)
    (OUT / "evaluation_gnn.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()

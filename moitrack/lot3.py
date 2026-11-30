"""Construction du lot 3 à l'aveugle, EXACTEMENT selon `docs/protocole_lot3.md` (figé avant tout calcul).

Entrées (fichiers d'un passage gelé) : comptes.csv de la signature v3, scores hors pli du GNN, correspondances
de la recherche par l'image ; modèle de données (abonnés, posts) ; listes d'exclusion (étiquetés, lots 1–2,
VIGINUM, graines, experts, cibles).
Sorties : `verite_terrain/verification_lot3_cle.csv` (clé, à NE PAS montrer au vérificateur) et
`docs/prompt_verification_lot3.md` (consignes à coller dans Claude web, parties de 20 comptes).

    python -m moitrack.lot3 --comptes sorties/sortie_v3/comptes.csv --gnn data/graph/scores_gnn.csv \
        --image data/vision/recherche_references.csv --seuil-image 0.75
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .verification import build_lot, write_prompts

GRAINE = 2026
N_FAMILLE = 10
GROS_COMPTE = 20_000
MIN_POSTS = 3


def _handles(path: str | Path, col: str = "handle") -> set[str]:
    p = Path(path)
    if not p.exists():
        return set()
    if p.suffix == ".txt":
        return {l.strip().lstrip("@").lower() for l in p.read_text(encoding="utf-8").splitlines()
                if l.strip() and not l.startswith("#")}
    return set(pd.read_csv(p)[col].dropna().astype(str).str.lstrip("@").str.lower())


def excluded(vt: Path = Path("verite_terrain"), targets: Path = Path("targets")) -> set[str]:
    out = set()
    for f in ["labels_analyste.csv", "graines_x.csv", "viginum_matriochka_comptes_x.csv", *sorted(
            p.name for p in vt.glob("verification_lot*_cle.csv"))]:
        out |= _handles(vt / f)
    for f in ("cibles_x.txt", "experts_x.txt"):
        out |= _handles(targets / f)
    return out


def population(store: Path, comptes: pd.DataFrame, exclude: set[str]) -> pd.DataFrame:
    """Comptes X analysés, hors exclusions, hors gros comptes, avec au moins MIN_POSTS posts collectés."""
    acc = pd.read_parquet(store / "accounts.parquet", columns=["account_id", "handle", "followers", "is_target",
                                                                "label"])
    posts = pd.read_parquet(store / "posts.parquet", columns=["account_id", "platform"])
    n = posts[posts["platform"] == "x"].groupby("account_id").size().rename("n_posts_collectes")
    acc = acc[acc["account_id"].str.startswith("x:")].merge(n, left_on="account_id", right_index=True)
    keep = (~acc["handle"].str.lower().isin(exclude) & acc["label"].isna()
            & ~acc["is_target"].fillna(False).astype(bool)
            & (pd.to_numeric(acc["followers"], errors="coerce").fillna(0) <= GROS_COMPTE)
            & (acc["n_posts_collectes"] >= MIN_POSTS))
    pop = acc[keep]
    return pop[pop["account_id"].isin(set(comptes["did"]))]


def families(pop: pd.DataFrame, comptes: pd.DataFrame, gnn: pd.DataFrame | None, image: pd.DataFrame | None,
             seuil_image: float) -> dict[str, pd.DataFrame]:
    ids = set(pop["account_id"])
    hdl = set(pop["handle"])
    c = comptes[comptes["did"].isin(ids)]
    fam = {"v3_alerte": c[c["alerte"].astype(bool)].sort_values("score", ascending=False)}
    if gnn is not None:
        fam["gnn_top"] = gnn[gnn["handle"].isin(hdl)].sort_values("score_gnn", ascending=False)
    if image is not None and len(image):
        im = image[(image["cos"] >= seuil_image) & image["handle"].isin(hdl)]
        fam["image"] = im.sort_values("cos", ascending=False).drop_duplicates("handle")
    fam = {k: v[["handle"] + [x for x in ("score", "score_gnn", "cos") if x in v]].head(N_FAMILLE)
           for k, v in fam.items()}
    fam["controle"] = pop.sample(n=min(N_FAMILLE, len(pop)), random_state=GRAINE)[["handle"]]
    return fam


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--comptes", required=True)
    ap.add_argument("--gnn")
    ap.add_argument("--image")
    ap.add_argument("--seuil-image", type=float, required=True)
    ap.add_argument("--store", default="data/store")
    ap.add_argument("--cle", default="verite_terrain/verification_lot3_cle.csv")
    ap.add_argument("--prompt", default="docs/prompt_verification_lot3.md")
    a = ap.parse_args()
    comptes = pd.read_csv(a.comptes)
    pop = population(Path(a.store), comptes, excluded())
    fam = families(pop, comptes, pd.read_csv(a.gnn) if a.gnn else None,
                   pd.read_csv(a.image) if a.image else None, a.seuil_image)
    # chevauchements (protocole : un compte n'est vérifié qu'une fois, mais compté pour chaque famille)
    membres = {k: sorted(v["handle"]) for k, v in fam.items()}
    lot = build_lot(fam, set(), GRAINE)
    lot.to_csv(a.cle, index=False)
    Path(a.cle).with_suffix(".familles.json").write_text(json.dumps(membres, ensure_ascii=False, indent=1),
                                                         encoding="utf-8")
    write_prompts(lot[["n", "handle"]], a.prompt, "Vérification à l'aveugle — lot 3", taille=20)
    print(json.dumps({"population": len(pop), "lot": len(lot),
                      "par_famille": {k: len(v) for k, v in fam.items()},
                      "groupe_retenu": lot["groupe"].value_counts().to_dict()}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

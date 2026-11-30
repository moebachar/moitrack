"""Vérification humaine « à l'aveugle » des comptes : transforme les verdicts en étiquettes et mesure.

Le lot mélange des comptes EN ALERTE et des comptes TÉMOINS tirés au hasard (clé gardée à part) :
le vérificateur ne sait pas lesquels l'outil soupçonne. On compare ensuite :
  - parmi les alertes : quelle part est vraiment un bot du MOI (précision) ;
  - parmi les témoins : quelle part en est un quand même (ce que l'outil rate).

    python -m moitrack.verification --cle verite_terrain/verification_lot1_cle.csv \
        --reponses verite_terrain/verification_lot1_reponses.csv --out verite_terrain/labels_analyste.csv

Étiquettes produites (handle,label,source) : bot_moi → 1, humain → 0 ; suspect_autre / inconnu / introuvable
ne deviennent PAS des étiquettes MOI (ils sont seulement comptés). Ces verdicts viennent d'une vérification
assistée (Claude web) : à relire par l'analyste avant de les présenter comme vérité terrain.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

VERDICTS = ["bot_moi", "suspect_autre", "humain", "inconnu", "introuvable"]

CONSIGNE = """Je travaille sur un projet de détection de la campagne de désinformation russe « Matriochka »
(hackathon VIGINUM, décembre 2026). Je dois faire vérifier une liste de comptes X par un regard humain.
Tu as accès à mon navigateur, où mon compte X est connecté.

RÈGLES IMPORTANTES
- Observe seulement : ne suis personne, ne like rien, ne réponds à rien, ne signale rien.
- Ne devine jamais. Si tu n'es pas sûr, réponds « inconnu ». Si le compte n'existe plus ou est suspendu,
  réponds « introuvable ».
- La liste mélange des comptes ordinaires et des comptes peut-être suspects. Juge chaque compte pour lui-même.

POUR CHAQUE COMPTE (ouvre https://x.com/<pseudo>, puis l'onglet « Réponses ») :
regarde la date de création, la bio, les abonnés, les ~30 derniers posts et réponses, les langues utilisées.

Signes typiques de Matriochka (sources : VIGINUM 2024, Antibot4Navalny 2026) :
- vidéos ou fausses « unes » aux couleurs de vrais médias (BFM, Le Monde, France 24, 20 Minutes…) avec de
  fausses accusations, par exemple contre des membres de l'équipe de campagne de Raphaël Glucksmann ;
- réponses sous les posts de médias, de fact-checkers ou de personnalités qui citent ce genre de vidéo, souvent
  avec un texte très court, ou qui demandent « c'est vrai ? » ou « @Grok, peux-tu vérifier ? » ;
- compte ancien qui se réveille après un long silence, dans une autre langue et sur un autre sujet
  (compte piraté ou revendu) ;
- compte très récent, sans bio, sans abonnés, qui ne fait que ça.
Attention : un militant ou un internaute très engagé, même virulent ou partisan, n'est PAS un bot.

VERDICTS POSSIBLES :
  bot_moi       = compte qui semble faire partie de Matriochka (ou d'une campagne coordonnée du même type)
  suspect_autre = compte inauthentique ou automatisé, mais sans lien visible avec Matriochka
  humain        = compte qui paraît tenu par une vraie personne
  inconnu       = impossible de trancher
  introuvable   = compte suspendu, supprimé ou protégé

RÉPONSE : uniquement un bloc CSV, une ligne par compte, avec cet en-tête exact :
n,handle,verdict,confiance,preuve,lien
- confiance : 1 (faible), 2 (moyenne) ou 3 (forte)
- preuve : une phrase courte, entre guillemets, avec ce que tu as vu
- lien : l'URL du post le plus parlant (ou vide)

COMPTES À VÉRIFIER :
"""


def build_lot(families: dict, exclude: set, seed: int) -> "pd.DataFrame":
    """Lot à l'aveugle : {nom_de_famille: DataFrame de comptes (colonnes handle, …)} → lot mélangé.
    Un compte déjà étiqueté (exclude) ou présent dans deux familles n'apparaît qu'une fois (1re famille)."""
    rows, seen = [], set(exclude)
    for name, df in families.items():
        for r in df.to_dict("records"):
            if r["handle"] not in seen:
                seen.add(r["handle"])
                rows.append({**r, "groupe": name})
    lot = pd.DataFrame(rows).sample(frac=1, random_state=seed).reset_index(drop=True)
    lot.insert(0, "n", range(1, len(lot) + 1))
    return lot


def write_prompts(lot: "pd.DataFrame", path: str | Path, titre: str, taille: int = 21) -> None:
    parts = []
    for i in range(0, len(lot), taille):
        chunk = lot.iloc[i:i + taille]
        lines = "\n".join(f"{r.n}. {r.handle}" for r in chunk.itertuples())
        parts.append(f"## Partie {i // taille + 1} (comptes {chunk.n.min()} à {chunk.n.max()})\n\n"
                     f"```\n{CONSIGNE}{lines}\n```\n")
    Path(path).write_text(f"# {titre}\n\nColler chaque partie dans une NOUVELLE conversation Claude web, puis "
                          "renvoyer les réponses CSV. Ne pas montrer la clé à Claude web.\n\n" + "\n".join(parts),
                          encoding="utf-8")


def merge(cle: pd.DataFrame, rep: pd.DataFrame) -> pd.DataFrame:
    rep = rep.copy()
    rep["handle"] = rep["handle"].astype(str).str.strip().str.lstrip("@")
    rep["verdict"] = rep["verdict"].astype(str).str.strip().str.lower()
    bad = rep[~rep["verdict"].isin(VERDICTS)]
    if len(bad):
        raise ValueError(f"verdicts inconnus : {sorted(set(bad['verdict']))} (attendus : {VERDICTS})")
    m = cle.merge(rep[["handle", "verdict", "confiance", "preuve", "lien"]], on="handle", how="left")
    m["verdict"] = m["verdict"].fillna("non_verifie")
    return m


def labels(m: pd.DataFrame, source: str) -> pd.DataFrame:
    keep = m[m["verdict"].isin(["bot_moi", "humain"])]
    return pd.DataFrame({
        "handle": keep["handle"],
        "label": (keep["verdict"] == "bot_moi").astype(int),
        "source": [f"{source} ; confiance {c} ; {p}" for c, p in zip(keep["confiance"], keep["preuve"])],
    })


def summary(m: pd.DataFrame) -> dict:
    out = {}
    for g, sub in m.groupby("groupe"):
        counts = sub["verdict"].value_counts().to_dict()
        decided = counts.get("bot_moi", 0) + counts.get("humain", 0)
        out[g] = {"n": len(sub), **counts,
                  "part_bot_moi_parmi_tranches": round(counts.get("bot_moi", 0) / decided, 3) if decided else None}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cle", required=True)
    ap.add_argument("--reponses", required=True)
    ap.add_argument("--out", default="verite_terrain/labels_analyste.csv")
    ap.add_argument("--source", default="vérification assistée (Claude web), lot 1, 27 nov. 2026")
    a = ap.parse_args()
    m = merge(pd.read_csv(a.cle), pd.read_csv(a.reponses))
    m.to_csv(Path(a.out).with_name("verification_lot1_resultats.csv"), index=False)
    lab = labels(m, a.source)
    lab.to_csv(a.out, index=False)
    print(f"{len(lab)} étiquettes écrites → {a.out}")
    for g, s in summary(m).items():
        print(f"  {g:<9} {s}")


if __name__ == "__main__":
    main()

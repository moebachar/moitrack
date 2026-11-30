"""Évaluation du LLM local sur des données réelles étiquetées (phase 8).

Question : la lecture structurée des récits (moitrack/llm.py: lire_recit) repère-t-elle la STRUCTURE de la
campagne — un contenu qui accuse une personne nommée d'un acte grave en se présentant comme venant d'un
média — chez les comptes confirmés, sans la trouver chez les humains vérifiés à l'aveugle ?

Protocole : pour chaque compte étiqueté (bots confirmés, humains vérifiés), on lit ses posts collectés
(texte + texte à l'écran + voix) ; un compte est « repéré » si au moins un post a
accusation_contre_une_personne = vrai ET un média présenté comme source ET cette attribution vient du
contenu du média (texte à l'écran ou voix : habillage usurpé), pas d'une citation dans le texte ET le post ne
dénonce pas le contenu. (Critère v2, après la 1re évaluation : 6 humains relayant de VRAIES accusations de
vrais médias, ou dénonçant les faux, étaient repérés à tort ; à valider sur le lot 3.) Résultats bruts gardés
(`data/llm/lectures.jsonl`, reprenable) pour relecture par l'analyste.

    python -m moitrack.llm_eval --max-posts 15
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from . import llm
from .evaluate import wilson

OUT = Path("data/llm")


def run(max_posts: int = 15, labels_path: str = "verite_terrain/labels_analyste.csv") -> dict:
    from .media.features import attach, load_features
    OUT.mkdir(parents=True, exist_ok=True)
    st = Path("data/store")
    posts, media, acc = (pd.read_parquet(st / f"{t}.parquet") for t in ("posts", "media", "accounts"))
    pp = attach(posts.rename(columns={"post_id": "uri"}), media, load_features()).rename(columns={"uri": "post_id"})
    lab = pd.read_csv(labels_path)
    coll = acc.loc[pd.to_numeric(acc["label"], errors="coerce") == 1, ["handle"]].assign(label=1)
    lab = pd.concat([coll, lab[["handle", "label"]]]).drop_duplicates("handle", keep="last")
    h2id = acc.set_index("handle")["account_id"]
    lab["account_id"] = lab["handle"].map(h2id)
    lab = lab.dropna(subset=["account_id"])
    done_p = OUT / "lectures.jsonl"
    done = {json.loads(l)["post_id"] for l in done_p.open(encoding="utf-8")} if done_p.exists() else set()
    with done_p.open("a", encoding="utf-8") as f:
        for r in lab.itertuples():
            sub = pp[pp["account_id"] == r.account_id].copy()
            sub["n"] = sub["text"].fillna("").str.len() + sub["media_text"].fillna("").str.len()
            sub = sub[sub["n"] >= 40].sort_values("n", ascending=False).head(max_posts)
            for p in sub.itertuples():
                if p.post_id in done:
                    continue
                try:
                    out = llm.lire_recit(p.text, p.media_ocr_text or "", p.media_transcript or "")
                except Exception as ex:
                    out = {"erreur": f"{type(ex).__name__}: {ex}"[:200]}
                f.write(json.dumps({"post_id": p.post_id, "handle": r.handle, "label": int(r.label), **out},
                                   ensure_ascii=False) + "\n")
                f.flush()
    rows = [json.loads(l) for l in done_p.open(encoding="utf-8")]
    d = pd.DataFrame(rows)
    col = lambda c, default: d[c] if c in d else pd.Series(default, index=d.index)
    d["structure"] = (col("accusation_contre_une_personne", False).fillna(False).astype(bool)
                      & col("media_presente_comme_source", None).notna()
                      & col("source_dans_le_media", False).fillna(False).astype(bool)
                      & ~col("denonce_ou_refute", False).fillna(False).astype(bool))
    per = d.groupby("handle").agg(label=("label", "first"), repere=("structure", "any"), posts=("post_id", "size"))
    tp = int(((per.label == 1) & per.repere).sum()); fn = int(((per.label == 1) & ~per.repere).sum())
    fp = int(((per.label == 0) & per.repere).sum()); tn = int(((per.label == 0) & ~per.repere).sum())
    res = {"comptes_bots": tp + fn, "comptes_humains": fp + tn, "posts_lus": int(len(d)),
           "bots_reperes": tp, "rappel": round(tp / (tp + fn), 3) if tp + fn else None, "rappel_ic95": wilson(tp, tp + fn),
           "humains_reperes": fp, "taux_fausses_alertes": round(fp / (fp + tn), 3) if fp + tn else None,
           "fausses_alertes_ic95": wilson(fp, fp + tn),
           "humains_reperes_detail": per[(per.label == 0) & per.repere].index.tolist()}
    (OUT / "evaluation.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max-posts", type=int, default=15)
    a = ap.parse_args()
    if not llm.available():
        raise SystemExit("Serveur Ollama absent ou modèle qwen3:8b non téléchargé.")
    print(json.dumps(run(a.max_posts), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

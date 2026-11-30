"""« Même texte » publié par des comptes différents : reproduction de la méthode D3lta de VIGINUM.

Source : VIGINUM, D3lta (github.com/VIGINUM-FR/D3lta, licence MIT, v1.0.2) — détection de copier-coller,
reformulations et traductions coordonnés. La bibliothèque ne s'installe pas sous Windows (elle charge
TensorFlow Text, sans version Windows) : on reproduit FIDÈLEMENT son algorithme :
  1. nettoyage identique (minuscules, sans accents, sans URL, sans mentions, sans emojis) ;
     textes de moins de 30 caractères ignorés (valeur par défaut de D3lta) ;
  2. paires candidates par similarité sémantique (FAISS, k plus proches voisins) ;
  3. classement des paires, seuils de D3lta :
       - « copier-coller »  : similarité de Levenshtein > 0,693 (seuil D3lta, indépendant du modèle) ;
       - « traduction »     : langues différentes et similarité sémantique > seuil_traduction ;
       - « reformulation »  : similarité sémantique > seuil_reformulation ;
  4. groupes = composantes connexes des paires retenues.
Différence assumée : D3lta utilise le Universal Sentence Encoder (TensorFlow) ; ici multilingual-e5-small.
Les seuils « reformulation » / « traduction » de D3lta (0,85 / 0,715) ont été calibrés pour USE : avec e5
(dont les similarités sont plus élevées), on les relève par défaut à 0,95 / 0,93 et on les signale comme
PROVISOIRES tant qu'ils ne sont pas calibrés sur des paires vérifiées. Le copier-coller, lui, est sûr.

Textes analysés : texte du post ET texte de ses médias (OCR, voix) — la campagne réutilise ses scripts.

    python -m moitrack.textdup --store data/store
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

MODEL = "intfloat/multilingual-e5-small"
SEUIL_GRAPHEME = 0.693          # D3lta
MIN_CHARS = 30                  # D3lta
URL = re.compile(r"(https?:\/\/(?:www\.|(?!www))[a-zA-Z0-9][a-zA-Z0-9-]+[a-zA-Z0-9]\.[^\s]{2,}|www\.[a-zA-Z0-9][a-zA-Z0-9-]+"
                 r"[a-zA-Z0-9]\.[^\s]{2,}|https?:\/\/(?:www\.|(?!www))[a-zA-Z0-9]+\.[^\s]{2,}|www\.[a-zA-Z0-9]+\.[^\s]{2,})")
MENTION = re.compile(r"(@[a-zA-Z0-9_]+)")
EMOJI = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF‍️]")


def preprocess(s: str) -> str:
    """Nettoyage de D3lta (preprocess_text, options par défaut)."""
    s = s.lower() if isinstance(s, str) else ""
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    s = URL.sub("", s).strip()
    s = MENTION.sub("", s).strip()
    s = EMOJI.sub("", s).strip()
    return re.sub(r"[\r\n]+", ". ", s).strip()


def grapheme_similarity(a: str, b: str) -> float:
    """1 − Levenshtein / longueur max : la formule de D3lta (similarity_levenshtein)."""
    from rapidfuzz.distance import Levenshtein
    return float(Levenshtein.normalized_similarity(a, b))


class E5:
    def __init__(self, device: str | None = None):
        from .media.gpu import setup_cuda
        setup_cuda()
        import torch
        from transformers import AutoModel, AutoTokenizer
        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tok = AutoTokenizer.from_pretrained(MODEL)
        self.model = AutoModel.from_pretrained(MODEL).to(self.device).eval()

    def __call__(self, texts: list[str], batch: int = 64) -> np.ndarray:
        out = []
        with self.torch.no_grad():
            for i in range(0, len(texts), batch):
                enc = self.tok(["query: " + t for t in texts[i:i + batch]], padding=True, truncation=True,
                               max_length=256, return_tensors="pt").to(self.device)
                h = self.model(**enc).last_hidden_state
                m = enc["attention_mask"].unsqueeze(-1).float()
                v = (h * m).sum(1) / m.sum(1).clamp(min=1e-9)
                out.append(self.torch.nn.functional.normalize(v, dim=1).cpu().numpy())
        return np.vstack(out) if out else np.zeros((0, 384), np.float32)


def classify(pairs: pd.DataFrame, texts: pd.Series, langs: pd.Series, seuil_reformulation: float,
             seuil_traduction: float) -> pd.DataFrame:
    """pairs : i, j, score (cosinus). Ajoute score_lev et le type (règle de D3lta)."""
    p = pairs.copy()
    p["score_lev"] = [grapheme_similarity(texts.iloc[i], texts.iloc[j]) for i, j in zip(p["i"], p["j"])]
    li, lj = langs.iloc[p["i"]].to_numpy(), langs.iloc[p["j"]].to_numpy()
    p["type"] = np.where(li != lj, "traduction", "reformulation")
    p.loc[p["score_lev"] > SEUIL_GRAPHEME, "type"] = "copier-coller"
    keep = (p["type"] == "copier-coller") | ((p["type"] == "reformulation") & (p["score"] > seuil_reformulation)) \
        | ((p["type"] == "traduction") & (p["score"] > seuil_traduction))
    return p[keep].reset_index(drop=True)


def components(n: int, pairs: pd.DataFrame) -> np.ndarray:
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for i, j in zip(pairs["i"], pairs["j"]):
        parent[find(i)] = find(j)
    return np.array([find(i) for i in range(n)])


def run(posts: pd.DataFrame, k: int = 10, candidat: float = 0.85, seuil_reformulation: float = 0.95,
        seuil_traduction: float = 0.93, embedder: E5 | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """posts : colonnes post_id, account_id, text, lang (+ media_text facultatif).
    Renvoie (paires retenues entre comptes différents, groupe de chaque texte)."""
    import faiss
    d = posts.copy()
    full = (d["text"].fillna("") + " " + d.get("media_text", pd.Series("", index=d.index)).fillna("")).str.strip()
    d["texte"] = full.map(preprocess)
    d = d[d["texte"].str.len() >= MIN_CHARS].reset_index(drop=True)
    if len(d) < 2:
        return pd.DataFrame(columns=["post_a", "post_b", "type", "score", "score_lev"]), d.assign(groupe_texte=-1)
    emb = (embedder or E5())(d["texte"].tolist()).astype(np.float32)
    index = faiss.IndexFlatIP(emb.shape[1])
    index.add(emb)
    sims, ids = index.search(emb, min(k + 1, len(d)))
    rows = [(q, int(ids[q, r]), float(sims[q, r])) for q in range(len(d)) for r in range(ids.shape[1])
            if ids[q, r] > q and sims[q, r] >= candidat]
    pairs = pd.DataFrame(rows, columns=["i", "j", "score"])
    acc = d["account_id"].to_numpy()
    pairs = pairs[acc[pairs["i"]] != acc[pairs["j"]]] if len(pairs) else pairs  # seulement entre comptes différents
    kept = classify(pairs, d["texte"], d["lang"].fillna(""), seuil_reformulation, seuil_traduction) if len(pairs) else pairs
    comp = components(len(d), kept) if len(kept) else np.arange(len(d))
    sizes = pd.Series(comp).value_counts()
    d["groupe_texte"] = np.where(pd.Series(comp).map(sizes).to_numpy() >= 2, comp, -1)
    out = pd.DataFrame({"post_a": d["post_id"].to_numpy()[kept["i"]] if len(kept) else [],
                        "post_b": d["post_id"].to_numpy()[kept["j"]] if len(kept) else [],
                        "compte_a": acc[kept["i"]] if len(kept) else [], "compte_b": acc[kept["j"]] if len(kept) else [],
                        "type": kept.get("type", []), "score": kept.get("score", []), "score_lev": kept.get("score_lev", [])})
    return out, d[["post_id", "account_id", "texte", "groupe_texte"]]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", default="data/store")
    ap.add_argument("--out", default="data/textdup")
    ap.add_argument("--ocr", default="data/media_ocr.jsonl")
    ap.add_argument("--audio", default="data/media_audio.jsonl")
    a = ap.parse_args()
    from .media.features import store_posts_with_media_text
    posts = pd.read_parquet(Path(a.store) / "posts.parquet")[["post_id", "account_id", "text", "lang"]]
    media = pd.read_parquet(Path(a.store) / "media.parquet")
    posts = store_posts_with_media_text(posts, media, a.ocr, a.audio)   # texte du post ET de ses médias
    print(f"posts : {len(posts)} ; avec texte lu dans un média : {int(posts['media_text'].notna().sum())}")
    pairs, groups = run(posts)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pairs.to_parquet(out / "paires.parquet", index=False)
    groups.to_parquet(out / "groupes.parquet", index=False)
    print(json.dumps({"textes_analyses": int(len(groups)), "paires_entre_comptes": int(len(pairs)),
                      "par_type": pairs["type"].value_counts().to_dict() if len(pairs) else {},
                      "groupes": int((groups["groupe_texte"] >= 0).sum())}, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Rattache le contenu extrait des médias (texte lu à l'écran, voix transcrite) aux posts.

Entrées : `data/media_ocr.jsonl` et `data/media_audio.jsonl` (moitrack.media.extract) + la table `media`
(moitrack.schema). Sorties :
  - table `media_features` (une ligne par média : texte lu, transcription, langue, piste, images clés) ;
  - colonnes ajoutées aux posts : `media_ocr_text`, `media_transcript`, `media_text` (les deux, pour les
    règles de contenu : phrase-type, média imité…), et `video_text` (= media_text, nom historique lu par
    detect.py).
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def _read_jsonl(path: str | Path) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        return pd.DataFrame()
    rows = []
    for line in p.open(encoding="utf-8"):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return pd.DataFrame(rows).drop_duplicates("media_id", keep="last") if rows else pd.DataFrame()


def load_features(ocr_path: str | Path = "data/media_ocr.jsonl",
                  audio_path: str | Path = "data/media_audio.jsonl") -> pd.DataFrame:
    ocr, aud = _read_jsonl(ocr_path), _read_jsonl(audio_path)
    cols_o = [c for c in ("media_id", "kind", "ocr_text", "piste", "keyframes", "images_relues", "erreur") if c in ocr]
    cols_a = [c for c in ("media_id", "audio", "transcript", "segments", "langue", "duree_audio_s", "erreur") if c in aud]
    o = ocr[cols_o].rename(columns={"erreur": "erreur_ocr"}) if len(ocr) else pd.DataFrame(columns=["media_id"])
    a = aud[cols_a].rename(columns={"erreur": "erreur_audio"}) if len(aud) else pd.DataFrame(columns=["media_id"])
    f = o.merge(a, on="media_id", how="outer")
    for c in ("ocr_text", "transcript"):
        if c not in f:
            f[c] = None
    return f


def attach(posts: pd.DataFrame, media: pd.DataFrame, feats: pd.DataFrame) -> pd.DataFrame:
    """Ajoute aux posts le texte de leurs médias (plusieurs médias : textes mis bout à bout)."""
    posts = posts.drop(columns=[c for c in ("media_ocr_text", "media_transcript", "media_text") if c in posts])
    if feats is None or not len(feats) or not len(media):
        return posts.assign(media_ocr_text=None, media_transcript=None, media_text=posts.get("video_text"))
    m = media[["post_id", "media_id", "position"]].merge(feats[["media_id", "ocr_text", "transcript"]],
                                                          on="media_id", how="inner").sort_values(["post_id", "position"])
    join = lambda s: " ".join(x for x in s.dropna().astype(str) if x.strip()) or None
    per_post = m.groupby("post_id").agg(media_ocr_text=("ocr_text", join), media_transcript=("transcript", join))
    out = posts.merge(per_post, left_on="uri", right_index=True, how="left")
    both = (out["media_ocr_text"].fillna("") + " " + out["media_transcript"].fillna("")).str.strip()
    out["media_text"] = both.where(both != "", None)
    # le texte vidéo historique (ancien OCR) reste utilisé si le nouveau n'existe pas encore
    if "video_text" in out:
        out["media_text"] = out["media_text"].fillna(out["video_text"])
    out["video_text"] = out["media_text"]
    return out


def store_posts_with_media_text(posts: pd.DataFrame, media: pd.DataFrame,
                                 ocr: str | Path = "data/media_ocr.jsonl",
                                 audio: str | Path = "data/media_audio.jsonl") -> pd.DataFrame:
    """Posts du MODÈLE UNIFIÉ (colonne post_id) + texte lu dans leurs médias (écran, voix), même ordre.
    À utiliser partout où l'on lit data/store/posts.parquet : cette table n'a pas de media_text (bug du
    30 nov. : le GNN et « même texte » ne voyaient pas le contenu des vidéos)."""
    out = attach(posts.assign(uri=posts["post_id"]), media, load_features(ocr, audio))
    return out.drop(columns=["uri"])


def coverage(media: pd.DataFrame, feats: pd.DataFrame, manifest: dict | None = None) -> dict:
    """KPI : part des médias téléchargés, lus, avec texte ; voix transcrites ; médias disparus."""
    u = media.drop_duplicates("media_id")
    f = feats.set_index("media_id") if len(feats) else pd.DataFrame()
    out = {"medias_uniques": int(len(u))}
    if manifest is not None:
        etat = u["media_id"].map(lambda m: (manifest.get(m) or {}).get("etat"))
        out.update(telecharges=int((etat == "ok").sum()), disparus_ou_bloques=int((etat == "echec").sum()),
                   pas_encore_telecharges=int(etat.isna().sum()))
    for kind in ("photo", "video", "gif"):
        ids = u.loc[u["kind"] == kind, "media_id"]
        if not len(ids):
            continue
        sub = f.reindex(ids) if len(f) else pd.DataFrame(index=ids)
        has_ocr = sub["ocr_text"].notna() if "ocr_text" in sub else pd.Series(False, index=ids)
        txt = sub["ocr_text"].fillna("").str.len() > 0 if "ocr_text" in sub else pd.Series(False, index=ids)
        d = {"total": int(len(ids)), "lus_ocr": int(has_ocr.sum()), "avec_texte_affiche": int(txt.sum()),
             "couverture_ocr": round(float(has_ocr.mean()), 3)}
        if kind == "video" and "transcript" in sub:
            tr = sub["transcript"].fillna("").str.len() > 0
            d.update(ecoutees=int(sub["transcript"].notna().sum()), avec_voix=int(tr.sum()),
                     couverture_audio=round(float(sub["transcript"].notna().mean()), 3))
        out[kind] = d
    return out


def attach_evidence(posts: pd.DataFrame, media: pd.DataFrame, vision_dir: str | Path = "data/vision",
                    textdup_dir: str | Path = "data/textdup") -> tuple[pd.DataFrame, dict]:
    """Ajoute aux posts les preuves calculées à part :
      - `video_cluster` : groupe de médias identiques (PDQ + DINOv2, moitrack/vision/dedup.py) ;
      - `logo_media`    : média dont le logo est reconnu dans un média du post (moitrack/vision/logos.py) ;
      - `groupe_texte`  : groupe de textes identiques entre comptes (moitrack/textdup.py, méthode D3lta).
    Renvoie aussi les compteurs (pour le tableau de bord)."""
    v, t = Path(vision_dir), Path(textdup_dir)
    m = media[["post_id", "media_id"]].drop_duplicates()
    stats = {}
    if (v / "groupes_medias.parquet").exists():
        g = pd.read_parquet(v / "groupes_medias.parquet")
        per_post = m.merge(g, on="media_id").groupby("post_id")["groupe_media"].min()
        posts = posts.drop(columns=["video_cluster"], errors="ignore")
        posts["video_cluster"] = posts["uri"].map(per_post)
        stats["posts_avec_media_partage"] = int(posts["video_cluster"].notna().sum())
    if (v / "logos_detectes.parquet").exists():
        lg = pd.read_parquet(v / "logos_detectes.parquet")
        lg = lg.sort_values("deux_preuves", ascending=False).drop_duplicates("media_id")
        per_post = m.merge(lg[["media_id", "media"]], on="media_id").groupby("post_id")["media"].first()
        posts["logo_media"] = posts["uri"].map(per_post)
        stats["posts_avec_logo_reconnu"] = int(posts["logo_media"].notna().sum())
    if (t / "groupes.parquet").exists():
        gt = pd.read_parquet(t / "groupes.parquet")
        gt = gt[gt["groupe_texte"] >= 0].set_index("post_id")["groupe_texte"]
        posts["groupe_texte"] = posts["uri"].map(gt)
        stats["posts_avec_texte_partage"] = int(posts["groupe_texte"].notna().sum())
    return posts, stats

"""Extraction du contenu des médias téléchargés : texte affiché (OCR) et voix (transcription).

Deux passes indépendantes, reprenables, qui peuvent tourner en même temps :
  --passe ocr    (processeur) photos, vidéos, gifs → `data/media_ocr.jsonl`
  --passe audio  (carte graphique) vidéos → `data/media_audio.jsonl`

OCR : PP-OCRv5 « latin » (RapidOCR / ONNX), qui garde les accents et sépare les mots (comparé à l'ancien
modèle sur une vraie capture : « électorale de Raphaël » au lieu de « electoraledeRaphael »).
Vidéos : on parcourt ~2 images/s, mais on ne relit une image que si elle a VRAIMENT changé (texte
nouveau, changement de plan) ; les lignes lues sont fusionnées en une « piste de sous-titres » (une ligne
répétée sur plusieurs images n'apparaît qu'une fois, avec son début et sa fin). Les images relues sont
gardées (`data/keyframes/`) pour la vision (phase 4 : logos, gabarits, doublons).
Voix : faster-whisper large-v3 (int8, GPU), filtre de silence ; l'audio est décodé par PyAV.

    python -m moitrack.media.extract --passe ocr
    python -m moitrack.media.extract --passe audio
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import time
import unicodedata
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

from .store import read_manifest, safe_name

OCR_OUT, AUDIO_OUT = "data/media_ocr.jsonl", "data/media_audio.jsonl"
MIN_CONF = 0.6


# ---------------------------------------------------------------- OCR
class Ocr:
    """PP-OCRv5 latin. Sur la GTX 1080 : 0,14 s par image contre 0,84 s sur le processeur, résultats
    identiques (mesuré sur 18 vignettes réelles). Il faut onnxruntime-gpu 1.19.2 + cuDNN 9.1 (les versions
    plus récentes ne gèrent plus l'architecture Pascal) et la recherche d'algorithme « HEURISTIC »
    (la recherche « EXHAUSTIVE » par défaut recommence à chaque taille d'image : 3,4 s par image)."""

    def __init__(self, gpu: bool | None = None):
        logging.disable(logging.WARNING)
        from .gpu import setup_cuda
        setup_cuda()
        import onnxruntime as ort
        from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
        if gpu is None:
            gpu = "CUDAExecutionProvider" in ort.get_available_providers()
        params = {"Rec.lang_type": LangRec.LATIN, "Rec.ocr_version": OCRVersion.PPOCRV5,
                  "Rec.model_type": ModelType.MOBILE, "Det.ocr_version": OCRVersion.PPOCRV5,
                  "Det.model_type": ModelType.MOBILE}
        if gpu:
            params.update({"EngineConfig.onnxruntime.use_cuda": True,
                           "EngineConfig.onnxruntime.cuda_ep_cfg.cudnn_conv_algo_search": "HEURISTIC"})
        self.gpu = gpu
        self.eng = RapidOCR(params=params)

    def lines(self, img) -> list[dict]:
        """Lignes lues, dans l'ordre de lecture (haut → bas, gauche → droite)."""
        out = self.eng(img)
        if out.txts is None:
            return []
        rows = []
        for box, txt, sc in zip(out.boxes, out.txts, out.scores):
            if sc >= MIN_CONF and len(txt.strip()) > 1:
                b = np.asarray(box)
                rows.append({"text": txt.strip(), "conf": round(float(sc), 3),
                             "box": [int(b[:, 0].min()), int(b[:, 1].min()), int(b[:, 0].max()), int(b[:, 1].max())]})
        return reading_order(rows)


def reading_order(rows: list[dict]) -> list[dict]:
    """Regroupe les boîtes en lignes visuelles (centres verticaux proches, à une demi-hauteur près),
    puis lit chaque ligne de gauche à droite et les lignes de haut en bas."""
    rows = sorted(rows, key=lambda r: (r["box"][1] + r["box"][3]) / 2)
    lines: list[list[dict]] = []
    for r in rows:
        cy, h = (r["box"][1] + r["box"][3]) / 2, max(r["box"][3] - r["box"][1], 1)
        if lines:
            last = lines[-1]
            lcy = sum((x["box"][1] + x["box"][3]) / 2 for x in last) / len(last)
            if abs(cy - lcy) <= 0.5 * h:
                last.append(r)
                continue
        lines.append([r])
    return [r for line in lines for r in sorted(line, key=lambda r: r["box"][0])]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return re.sub(r"[^a-z0-9а-я]+", "", "".join(c for c in s if not unicodedata.combining(c)))


def dedup_words(text: str) -> str:
    """Supprime les répétitions dues à deux boîtes qui se chevauchent : « la a vente » → « la vente »,
    « d d'après » → « d'après », « de de » → « de »."""
    out: list[str] = []
    for w in text.split():
        if out:
            prev = out[-1]
            if w.lower() == prev.lower():
                continue
            if len(prev) <= 2 and w.lower().startswith(prev.lower()) and w.lower() != prev.lower():
                out[-1] = w  # « d » suivi de « d'après »
                continue
            if len(w) <= 2 and prev.lower().endswith(w.lower()) and len(prev) > len(w):
                continue  # « la » suivi de « a »
        out.append(w)
    return " ".join(out)


def _join_lines(lines: list[dict]) -> str:
    """Texte d'une image, dans l'ordre de lecture, sans les répétitions dues aux boîtes qui se chevauchent."""
    return dedup_words(" ".join(r["text"] for r in lines))


def merge_track(events: list[tuple[float, str, float]], window_s: float = 6.0, sim: float = 0.8) -> list[dict]:
    """events : (instant, texte d'une image, confiance moyenne). Fusionne les textes identiques ou presque
    (même sous-titre lu sur plusieurs images) en un seul élément avec début / fin."""
    track: list[dict] = []
    for t, text, conf in events:
        key = _norm(text)
        if not key:
            continue
        merged = False
        for item in reversed(track):
            if t - item["t1"] > window_s:  # trop ancien : on arrête de chercher (et on crée une ligne)
                break
            if SequenceMatcher(None, key, item["_k"]).ratio() >= sim:
                item["t1"] = round(t, 1)
                if conf > item["conf"]:
                    item.update(text=text, conf=conf, _k=key)
                merged = True
                break
        if not merged:
            track.append({"t0": round(t, 1), "t1": round(t, 1), "text": text, "conf": conf, "_k": key})
    return [{k: v for k, v in it.items() if k != "_k"} for it in track]


def _small(img) -> np.ndarray:
    import cv2
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return cv2.resize(g, (128, 128), interpolation=cv2.INTER_AREA).astype(np.float32)


def changed(a: np.ndarray, b: np.ndarray, cell: int = 16, threshold: float = 12.0) -> bool:
    """Vrai si une CASE de l'image (grille 8 × 8) a nettement changé : un sous-titre qui change n'occupe
    qu'une petite zone, une moyenne sur toute l'image le noierait."""
    d = np.abs(a - b).reshape(a.shape[0] // cell, cell, a.shape[1] // cell, cell).mean(axis=(1, 3))
    return bool(d.max() > threshold)


def video_ocr(path: str, ocr: Ocr, keyframe_dir: Path | None, fps: float = 2.0, safety_s: float = 3.0,
              max_frames: int = 1200) -> dict:
    """Lit les vidéos en ne relisant que les images qui ont changé (une case de l'image au moins), avec
    une relecture de sécurité toutes les `safety_s` secondes."""
    import cv2
    cap = cv2.VideoCapture(path)
    vfps = cap.get(cv2.CAP_PROP_FPS) or 25
    step = max(int(round(vfps / fps)), 1)
    i = n_seen = n_ocr = cuts = 0
    last = prev = None
    last_t = -1e9
    events, keyframes = [], []
    while n_seen < max_frames:
        ok = cap.grab()
        if not ok:
            break
        if i % step == 0:
            ok, img = cap.retrieve()
            if not ok:
                break
            n_seen += 1
            sm = _small(img)
            if prev is not None and float(np.abs(sm - prev).mean()) > 30:
                cuts += 1  # changement de plan franc
            prev = sm
            t = i / vfps
            if last is None or changed(sm, last) or t - last_t >= safety_s:
                last, last_t = sm, t
                lines = ocr.lines(img)
                n_ocr += 1
                if lines:
                    events.append((t, _join_lines(lines), float(np.mean([l["conf"] for l in lines]))))
                if keyframe_dir is not None:
                    keyframe_dir.mkdir(parents=True, exist_ok=True)
                    kp = keyframe_dir / f"{t:07.1f}.jpg"
                    cv2.imwrite(str(kp), img, [cv2.IMWRITE_JPEG_QUALITY, 85])
                    keyframes.append({"t": round(t, 1), "path": str(kp)})
        i += 1
    cap.release()
    track = merge_track(events)
    return {"images_parcourues": n_seen, "images_relues": n_ocr, "changements_de_plan": cuts,
            "piste": track, "ocr_text": " ".join(x["text"] for x in track), "keyframes": keyframes}


def photo_ocr(path: str, ocr: Ocr, keyframe_dir: Path | None) -> dict:
    import cv2
    img = cv2.imread(path)
    if img is None:
        raise ValueError("image illisible")
    lines = ocr.lines(img)
    kf = []
    if keyframe_dir is not None:  # la photo elle-même sert d'image clé pour la vision
        kf = [{"t": 0.0, "path": path}]
    return {"lignes": lines, "ocr_text": _join_lines(lines), "keyframes": kf,
            "taille": [int(img.shape[1]), int(img.shape[0])]}


# ---------------------------------------------------------------- Voix
def decode_audio(path: str, sr: int = 16000) -> np.ndarray | None:
    import av
    with av.open(path) as c:
        if not c.streams.audio:
            return None
        rs = av.AudioResampler(format="s16", layout="mono", rate=sr)
        chunks = []
        for fr in c.decode(audio=0):
            for o in rs.resample(fr):
                chunks.append(o.to_ndarray().reshape(-1))
        for o in rs.resample(None):
            chunks.append(o.to_ndarray().reshape(-1))
    return (np.concatenate(chunks).astype(np.float32) / 32768.0) if chunks else None


class Transcriber:
    def __init__(self, model: str = "large-v3"):
        from .gpu import cuda_available, setup_cuda
        setup_cuda()
        from faster_whisper import WhisperModel
        dev = "cuda" if cuda_available() else "cpu"
        self.device = dev
        self.model = WhisperModel(model, device=dev, compute_type="int8")

    def __call__(self, path: str) -> dict:
        audio = decode_audio(path)
        if audio is None or len(audio) < 1600:
            return {"audio": False, "transcript": "", "segments": [], "langue": None}
        segs, info = self.model.transcribe(audio, vad_filter=True, beam_size=5)
        segs = [{"t0": round(s.start, 1), "t1": round(s.end, 1), "text": s.text.strip(),
                 "confiance": round(float(np.exp(s.avg_logprob)), 3)} for s in segs]
        return {"audio": True, "duree_audio_s": round(len(audio) / 16000, 1), "langue": info.language,
                "langue_proba": round(float(info.language_probability), 3), "segments": segs,
                "transcript": " ".join(s["text"] for s in segs)}


# ---------------------------------------------------------------- Passes
def _done_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    ids = set()
    for line in path.open(encoding="utf-8"):
        try:
            ids.add(json.loads(line)["media_id"])
        except (json.JSONDecodeError, KeyError):
            continue
    return ids


def priorities(store: str | Path = "data/store", comptes: str | Path = "sorties/sortie_ref_v2/comptes.csv",
               gnn: str | Path = "data/graph/scores_gnn.csv", labels: str | Path = "verite_terrain/labels_analyste.csv",
               top_gnn: int = 500) -> dict[str, int]:
    """Ordre de lecture (0 = d'abord). Ne change PAS ce qui est lu ni comment : seulement l'ordre.
    0 : médias des comptes étiquetés (bots ET humains vérifiés, utiles à l'évaluation) ou des posts signalés
        par un expert ; 1 : photos et gifs (rapides ; les fausses « unes » sont des images) ;
    2 : vidéos des comptes suspects (alerte ou score des règles ≥ 0,3, ou top du GNN) ;
    3 : autres vidéos X (dont les comptes neufs de la boule 3 : population du lot 3) ; 4 : vidéos Telegram
        (utiles au lien entre plateformes, pas au lot 3)."""
    import pandas as pd
    store = Path(store)
    if not (store / "media.parquet").exists():
        return {}
    m = pd.read_parquet(store / "media.parquet", columns=["media_id", "post_id", "account_id", "kind", "platform"])
    acc = pd.read_parquet(store / "accounts.parquet", columns=["account_id", "handle", "label"])
    posts = pd.read_parquet(store / "posts.parquet", columns=["post_id", "role"])
    by_handle = dict(zip(acc["handle"].str.lower(), acc["account_id"]))
    labelled = set(acc.loc[acc["label"].notna(), "account_id"])
    if Path(labels).exists():
        labelled |= {by_handle.get(h) for h in pd.read_csv(labels)["handle"].str.lower()}
    flagged = set(posts.loc[posts["role"] == "signale_par_expert", "post_id"])
    suspects: set = set()
    if Path(comptes).exists():
        c = pd.read_csv(comptes)
        suspects |= set(c.loc[(pd.to_numeric(c["score"], errors="coerce") >= 0.3) | c["alerte"].astype(bool), "did"])
    if Path(gnn).exists():
        g = pd.read_csv(gnn).nlargest(top_gnn, "score_gnn")
        suspects |= {by_handle.get(h) for h in g["handle"].str.lower()}
    prio = pd.Series(3, index=m.index)
    prio[(m["platform"] == "telegram")] = 4
    prio[m["account_id"].isin(suspects)] = 2
    prio[m["kind"].isin(["photo", "gif"])] = 1
    prio[m["account_id"].isin(labelled) | m["post_id"].isin(flagged)] = 0
    return prio.groupby(m["media_id"]).min().astype(int).to_dict()   # média partagé : la priorité la plus forte


def run_pass(passe: str, media_dir: str = "data/media", out: str | None = None, max_n: int | None = None,
             keyframes: str = "data/keyframes", kinds: tuple[str, ...] | None = None,
             prio: dict[str, int] | None = None, platforms: tuple[str, ...] | None = None) -> dict:
    out_p = Path(out or (OCR_OUT if passe == "ocr" else AUDIO_OUT))
    out_p.parent.mkdir(parents=True, exist_ok=True)
    done = _done_ids(out_p)
    manifest = [r for r in read_manifest(Path(media_dir)).values() if r.get("etat") == "ok"]
    kinds = kinds or (("photo", "video", "gif") if passe == "ocr" else ("video",))
    todo = [r for r in manifest if r["kind"] in kinds and r["media_id"] not in done]
    if platforms:   # ex. la voix de Telegram est confiée au cloud : la passe locale ne fait que X
        todo = [r for r in todo if r["media_id"].split(":", 1)[0] in platforms]
    confies = Path("data/cloud/confies.txt")
    if passe == "audio" and confies.exists():   # voix confiée au cloud (media/cloud_kit.py) : on ne la refait pas
        skip = set(confies.read_text(encoding="utf-8").split())
        todo = [r for r in todo if r["media_id"] not in skip]
    if prio:   # ordre seulement : les plus utiles d'abord ; les médias hors du modèle de données passent en dernier
        todo.sort(key=lambda r: (prio.get(r["media_id"], 5), {"photo": 0, "gif": 1, "video": 2}.get(r["kind"], 3)))
    worker = Ocr() if passe == "ocr" else Transcriber()
    stats = {"a_faire": len(todo), "traites": 0, "echecs": 0, "secondes": 0.0}
    with out_p.open("a", encoding="utf-8") as f:
        for r in todo[:max_n] if max_n else todo:
            t0 = time.perf_counter()
            rec = {"media_id": r["media_id"], "kind": r["kind"], "path": r["path"]}
            try:
                kf_dir = Path(keyframes) / safe_name(r["media_id"]) if keyframes else None
                if passe == "ocr":
                    rec.update(photo_ocr(r["path"], worker, kf_dir) if r["kind"] == "photo"
                               else video_ocr(r["path"], worker, kf_dir))
                else:
                    rec.update(worker(r["path"]))
                stats["traites"] += 1
            except Exception as ex:
                rec["erreur"] = f"{type(ex).__name__}: {ex}"[:300]
                stats["echecs"] += 1
            rec["secondes"] = round(time.perf_counter() - t0, 2)
            rec["at"] = datetime.now(timezone.utc).isoformat()
            stats["secondes"] += rec["secondes"]
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--passe", choices=["ocr", "audio"], required=True)
    ap.add_argument("--media-dir", default="data/media")
    ap.add_argument("--out")
    ap.add_argument("--max", type=int)
    ap.add_argument("--types", help="ex. video,gif (par défaut : tout pour l'OCR, vidéos pour l'audio)")
    ap.add_argument("--store", default="data/store", help="modèle de données : sert à l'ordre de priorité")
    ap.add_argument("--sans-priorite", action="store_true")
    ap.add_argument("--plateformes", help="ex. x (par défaut : toutes)")
    a = ap.parse_args()
    kinds = tuple(a.types.split(",")) if a.types else None
    prio = None if a.sans_priorite else priorities(a.store)
    if prio:
        import collections
        print("ordre de lecture (priorité : nombre de médias) :", dict(sorted(collections.Counter(prio.values()).items())))
    print(json.dumps(run_pass(a.passe, a.media_dir, a.out, a.max, kinds=kinds, prio=prio,
                                     platforms=tuple(a.plateformes.split(",")) if a.plateformes else None), ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Lire le message DANS les vidéos (Matriochka met son récit dans la vidéo, pas dans le texte du post).

Pour chaque post X avec vidéo (format brut twscrape) :
  1. télécharge la version la plus légère de la vidéo (CDN public video.twimg.com) ;
  2. extrait une image toutes les `pas_s` secondes (OpenCV, sans ffmpeg) ;
  3. lit le texte affiché (OCR RapidOCR, modèles ONNX, sur CPU) et garde les lignes distinctes ;
  4. calcule une empreinte visuelle (hash perceptuel de quelques images) pour reconnaître
     la même vidéo publiée par plusieurs comptes.
Résultat : un JSONL (uri, video_text, empreintes) relu par `cli --videos` ; detect.py cherche alors
la phrase-type (règle recit_connu) aussi dans le texte des vidéos, et signale les vidéos identiques.

    python -m moitrack.video --raw data/raw_x_boule.jsonl --out data/videos.jsonl --max 40
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import requests


def video_posts(raw_path: str | Path) -> list[dict]:
    """Posts X avec vidéo : uri, auteur, url du fichier mp4 le plus léger."""
    out, seen = [], set()
    for line in Path(raw_path).open(encoding="utf-8"):
        rec = json.loads(line)
        role = rec.get("role", "")
        if "rawContent" in rec:  # ligne = tweet twscrape brut (tw.json())
            tw = rec
        elif rec.get("platform") == "x" and rec.get("kind") == "post":
            tw = rec["data"]
        else:
            continue
        for t in (tw, tw.get("quotedTweet") or {}):
            vids = (t.get("media") or {}).get("videos") or []
            if not vids or t["id_str"] in seen:
                continue
            seen.add(t["id_str"])
            mp4 = [v for v in vids[0].get("variants") or [] if v.get("contentType") == "video/mp4"]
            if mp4:
                out.append({"uri": f"https://x.com/i/status/{t['id_str']}", "author": t["user"]["username"],
                            "mp4": min(mp4, key=lambda v: v.get("bitrate") or 0)["url"],
                            "views": t.get("viewCount"), "role": role,
                            "followers": t["user"].get("followersCount", 0)})
    # d'abord les posts signalés par un expert, puis les vidéos des petits comptes (les gros comptes,
    # médias ou viraux, ne sont pas ceux qu'on cherche), puis le reste
    prio = {"signale_par_expert": 0}
    return sorted(out, key=lambda v: (prio.get(v["role"], 1), v["followers"] >= 10000, v["followers"]))


def frames(path: Path, step_s: float = 1.0, max_frames: int = 40):
    import cv2
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    step = max(int(fps * step_s), 1)
    for i in range(0, n, step)[:max_frames]:
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, img = cap.read()
        if ok:
            yield i / fps, img
    cap.release()


class Reader:
    """Ancienne interface, conservée : passe désormais par l'OCR PP-OCRv5 de moitrack.media.extract."""

    def __init__(self):
        from .media.extract import Ocr
        self.ocr = Ocr()

    def text(self, img, min_conf: float = 0.6) -> list[str]:
        return [r["text"] for r in self.ocr.lines(img) if r["conf"] >= min_conf]


def fingerprint(img) -> str:
    import imagehash
    from PIL import Image
    import cv2
    return str(imagehash.phash(Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))))


def analyse(item: dict, cache_dir: Path, reader: Reader, step_s: float) -> dict:
    cache_dir.mkdir(parents=True, exist_ok=True)
    f = cache_dir / (item["uri"].rsplit("/", 1)[-1] + ".mp4")
    if not f.exists():
        r = requests.get(item["mp4"], timeout=60)
        r.raise_for_status()
        f.write_bytes(r.content)
    lines, hashes = [], []
    for t, img in frames(f, step_s):
        if len(hashes) < 5 and t >= 1:
            hashes.append(fingerprint(img))
        for line in reader.text(img):
            if line not in lines:
                lines.append(line)
    return {**item, "video_text": " ".join(lines), "empreintes": hashes, "n_lignes": len(lines)}


def same_video(a: list[str], b: list[str], max_dist: int = 8) -> bool:
    """Deux vidéos sont « la même » si au moins 2 empreintes sont proches (distance de Hamming)."""
    import imagehash
    ha = [imagehash.hex_to_hash(x) for x in a]
    hb = [imagehash.hex_to_hash(x) for x in b]
    return sum(any(x - y <= max_dist for y in hb) for x in ha) >= 2


def attach(posts, videos_path: str | Path):
    """Ajoute aux posts le texte lu dans leur vidéo (video_text) et un numéro de groupe de vidéos
    identiques (video_cluster). Un post qui cite une vidéo n'en reçoit pas le texte : seul l'auteur
    de la vidéo est concerné."""
    import pandas as pd
    rows = [json.loads(l) for l in Path(videos_path).open(encoding="utf-8")]
    if not rows:
        return posts
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            if rows[i]["empreintes"] and rows[j]["empreintes"] and same_video(rows[i]["empreintes"], rows[j]["empreintes"]):
                parent[find(j)] = find(i)
    v = pd.DataFrame({"uri": [r["uri"] for r in rows], "video_text": [r["video_text"] for r in rows],
                      "video_cluster": [find(i) for i in range(len(rows))]})
    posts = posts.drop(columns=[c for c in ("video_text", "video_cluster") if c in posts], errors="ignore")
    return posts.merge(v, on="uri", how="left")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", required=True, help="JSONL brut X (twscrape)")
    ap.add_argument("--out", default="data/videos.jsonl")
    ap.add_argument("--cache", default="data/videos")
    ap.add_argument("--max", type=int, default=40, help="nombre max de vidéos à analyser")
    ap.add_argument("--pas", type=float, default=1.0, help="secondes entre deux images lues")
    a = ap.parse_args()
    done = set()
    out = Path(a.out)
    if out.exists():
        done = {json.loads(l)["uri"] for l in out.open(encoding="utf-8")}
    todo = [v for v in video_posts(a.raw) if v["uri"] not in done][:a.max]
    reader = Reader()
    with out.open("a", encoding="utf-8") as f:
        for i, item in enumerate(todo, 1):
            try:
                r = analyse(item, Path(a.cache), reader, a.pas)
            except Exception as ex:
                print(f"[{i}/{len(todo)}] {item['uri']} : échec {type(ex).__name__} {ex}")
                continue
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            f.flush()
            print(f"[{i}/{len(todo)}] @{item['author']} {r['n_lignes']} lignes : {r['video_text'][:120]}")


if __name__ == "__main__":
    main()

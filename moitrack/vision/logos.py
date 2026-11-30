"""Logos de médias usurpés (notre contribution : aucun outil existant ne détecte l'usurpation d'habillage
de médias d'information ; cf. recherche du 29 nov.).

Deux preuves indépendantes, comme recommandé pour limiter les fausses alertes :
  1. LOCALISATION + APPARENCE : OWLv2 (détection « à vocabulaire ouvert ») propose les zones de logo
     d'une image clé ; chaque zone est comparée (DINOv2) à une GALERIE de vrais logos ;
  2. TEXTE : l'OCR de la zone (ou de l'image) contient le nom du média (motifs de la signature).
Usurpation = un média est reconnu ET le compte qui publie n'est pas ce média (ni un gros compte).

Galerie, construite à partir de données réelles :
  - automatiquement, depuis les vidéos des VRAIS comptes de médias présents dans nos données (le média est
    connu : c'est son propre compte) ; un filtre de cohérence écarte les zones aberrantes ;
  - pour les médias imités absents de nos données : zones dont l'OCR lit le nom du média, et étiquettes
    posées à la main (`verite_terrain/logos_etiquettes.csv` : media_id,t,box,media,source).
Seuil d'identification calibré par validation croisée sur la galerie (moitrack/vision/logos.py: calibrate).

    python -m moitrack.vision.logos galerie
    python -m moitrack.vision.logos detecter --max 5000
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("data/vision")
OWL = "google/owlv2-base-patch16-ensemble"
QUERIES = ["a TV channel logo", "a news logo", "a logo"]

# comptes officiels → nom du média (ceux présents dans nos données)
OFFICIELS = {"BFMTV": "BFM", "franceinfo": "franceinfo", "CNEWS": "CNews", "afpfr": "AFP", "LCI": "LCI",
             "publicsenat": "Public Sénat", "Europe1": "Europe 1", "GG_RMC": "RMC", "lemondefr": "Le Monde",
             "libe": "Libération", "FRANCE24": "France 24", "euronews": "Euronews", "dwnews": "DW",
             "20Minutes": "20 Minutes", "Le_Figaro": "Le Figaro", "le_Parisien": "Le Parisien", "RFI": "RFI",
             "TF1Info": "TF1 Info", "BBCWorld": "BBC", "FT": "Financial Times", "LesEchos": "Les Échos",
             "Mediapart": "Mediapart", "TV5MONDE": "TV5 Monde"}
# nom lu par l'OCR → média (orthographes approximatives de l'OCR comprises)
ALIAS = {r"\bbfm": "BFM", r"franceinfo|france ?info": "franceinfo", r"cnews": "CNews", r"\bafp\b": "AFP",
         r"\blci\b": "LCI", r"le ?monde": "Le Monde", r"lib[eé]ration": "Libération", r"france ?24": "France 24",
         r"euronews": "Euronews", r"\bdw\b": "DW", r"\b20 ?min|\b2min": "20 Minutes", r"le ?figaro": "Le Figaro",
         r"le ?parisien": "Le Parisien", r"\brfi\b": "RFI", r"tf1": "TF1 Info", r"\bbbc\b": "BBC",
         r"les ?[eé]chos": "Les Échos", r"mediapart": "Mediapart", r"tv5": "TV5 Monde", r"europe ?1": "Europe 1",
         r"\brmc\b": "RMC", r"public ?s[eé]nat": "Public Sénat"}


def outlet_from_text(text: str) -> str | None:
    import re
    from ..detect import fold
    t = fold(text or "")
    for pat, name in ALIAS.items():
        if re.search(pat, t):
            return name
    return None


class Owl:
    def __init__(self, device: str | None = None):
        from ..media.gpu import setup_cuda
        setup_cuda()
        import torch
        from transformers import Owlv2ForObjectDetection, Owlv2Processor
        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.proc = Owlv2Processor.from_pretrained(OWL)
        self.model = Owlv2ForObjectDetection.from_pretrained(OWL).to(self.device).eval()

    def propose(self, im, top_k: int = 3, min_score: float = 0.03) -> list[dict]:
        """Zones de logo les plus probables (coordonnées dans l'image d'origine)."""
        with self.torch.no_grad():
            inp = self.proc(text=[QUERIES], images=im, return_tensors="pt").to(self.device)
            out = self.model(**inp)
        s = max(im.size)  # OWLv2 travaille sur une image carrée complétée
        r = self.proc.post_process_grounded_object_detection(
            out, threshold=min_score, target_sizes=self.torch.tensor([[s, s]]), text_labels=[QUERIES])[0]
        boxes = []
        for i in r["scores"].argsort(descending=True).tolist():
            x0, y0, x1, y1 = (int(v) for v in r["boxes"][i].tolist())
            x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, im.width), min(y1, im.height)
            if x1 - x0 < 8 or y1 - y0 < 8 or (x1 - x0) * (y1 - y0) > 0.25 * im.width * im.height:
                continue  # trop petit, ou trop grand pour être un logo
            if any(_iou((x0, y0, x1, y1), b["box"]) > 0.5 for b in boxes):
                continue
            boxes.append({"box": (x0, y0, x1, y1), "score": round(float(r["scores"][i]), 3)})
            if len(boxes) >= top_k:
                break
        return boxes


def _iou(a, b) -> float:
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union else 0.0


def consistent(emb: np.ndarray, min_cos: float = 0.6) -> np.ndarray:
    """Garde les zones proches du « centre » de leur média (médoïde) : écarte les zones aberrantes
    (un visage, un décor) proposées par OWLv2 dans les vidéos d'un vrai média."""
    if len(emb) < 3:
        return np.ones(len(emb), bool)
    sim = emb @ emb.T
    medoid = int(np.argmax(sim.sum(axis=1)))
    return sim[medoid] >= min_cos


def calibrate(gal: pd.DataFrame, emb: np.ndarray, grid=np.arange(0.5, 0.96, 0.05)) -> dict:
    """Validation croisée « en laissant de côté le compte source » : pour chaque zone de la galerie, on
    cherche la plus proche zone d'un AUTRE compte (ou d'une autre vidéo) ; précision / couverture par seuil."""
    sim = emb @ emb.T
    np.fill_diagonal(sim, -1)
    same_src = gal["media_id"].to_numpy()[:, None] == gal["media_id"].to_numpy()[None, :]
    sim[same_src] = -1
    nn = sim.argmax(axis=1)
    best = sim[np.arange(len(sim)), nn]
    ok = gal["media"].to_numpy()[nn] == gal["media"].to_numpy()
    rows = []
    for th in grid:
        keep = best >= th
        rows.append({"seuil": round(float(th), 2), "couverture": round(float(keep.mean()), 3),
                     "precision": round(float(ok[keep].mean()), 3) if keep.any() else None})
    return {"par_seuil": rows, "zones": int(len(gal)), "medias": gal["media"].value_counts().to_dict()}


def identify(crop_emb: np.ndarray, gal: pd.DataFrame, gal_emb: np.ndarray, threshold: float) -> tuple[str | None, float]:
    sims = gal_emb @ crop_emb
    i = int(np.argmax(sims))
    return (gal["media"].iloc[i] if sims[i] >= threshold else None), float(sims[i])


# ------------------------------------------------------------------ galerie et détection
def build_gallery(store: str = "data/store", per_outlet: int = 60, out: Path = OUT) -> dict:
    from PIL import Image
    from .embed import Dino
    kf = pd.read_parquet(out / "keyframes.parquet")
    media, accounts = pd.read_parquet(Path(store) / "media.parquet"), pd.read_parquet(Path(store) / "accounts.parquet")
    owner = media.drop_duplicates("media_id").set_index("media_id")["account_id"]
    handle = accounts.set_index("account_id")["handle"]
    kf = kf.assign(handle=kf["media_id"].map(owner).map(handle))
    off = kf[kf["handle"].isin(OFFICIELS)]
    owl, dino = Owl(), Dino()
    rows, embs = [], []
    for h, sub in off.groupby("handle"):
        sub = sub.drop_duplicates("media_id").head(per_outlet)  # une image clé par vidéo : diversité
        crops, meta = [], []
        for r in sub.itertuples():
            im = Image.open(r.path).convert("RGB")
            props = owl.propose(im, top_k=1, min_score=0.05)
            if props:
                b = props[0]["box"]
                crops.append(im.crop(b))
                meta.append({"media_id": r.media_id, "t": r.t, "box": list(b), "media": OFFICIELS[h],
                             "source": f"vidéo du compte officiel @{h}", "score_owl": props[0]["score"]})
        if not crops:
            continue
        e = dino(crops)
        keep = consistent(e)
        rows += [m for m, k in zip(meta, keep) if k]
        embs.append(e[keep])
    lab_p = Path("verite_terrain/logos_etiquettes.csv")
    if lab_p.exists():  # étiquettes posées à la main (médias imités absents de nos données)
        lab = pd.read_csv(lab_p)
        crops = []
        for r in lab.itertuples():
            p = kf.loc[(kf["media_id"] == r.media_id) & (kf["t"] == r.t), "path"]
            if len(p):
                b = tuple(int(x) for x in str(r.box).split(","))
                crops.append(Image.open(p.iloc[0]).convert("RGB").crop(b))
                rows.append({"media_id": r.media_id, "t": r.t, "box": list(b), "media": r.media, "source": r.source,
                             "score_owl": None})
        if crops:
            embs.append(dino(crops))
    gal = pd.DataFrame(rows)
    gemb = np.vstack(embs) if embs else np.zeros((0, 384), np.float32)
    gal.to_parquet(out / "galerie_logos.parquet", index=False)
    np.save(out / "galerie_logos.npy", gemb)
    cal = calibrate(gal, gemb) if len(gal) > 5 else {}
    (out / "galerie_calibration.json").write_text(json.dumps(cal, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"zones": int(len(gal)), "medias": gal["media"].value_counts().to_dict() if len(gal) else {}, "calibration": cal}


def detect_logos(store: str = "data/store", threshold: float = 0.75, max_media: int | None = None,
                 big_account: int = 10000, out: Path = OUT) -> dict:
    """Cherche les logos dans 1–2 images clés par média de petits comptes ; écrit `logos_detectes.parquet`."""
    from PIL import Image
    from .embed import Dino
    from ..media.extract import Ocr
    kf = pd.read_parquet(out / "keyframes.parquet")
    gal, gemb = pd.read_parquet(out / "galerie_logos.parquet"), np.load(out / "galerie_logos.npy")
    media, accounts = pd.read_parquet(Path(store) / "media.parquet"), pd.read_parquet(Path(store) / "accounts.parquet")
    owner = media.drop_duplicates("media_id").set_index("media_id")["account_id"]
    acc = accounts.set_index("account_id")
    kf = kf.assign(account_id=kf["media_id"].map(owner))
    kf = kf.assign(handle=kf["account_id"].map(acc["handle"]),
                   followers=pd.to_numeric(kf["account_id"].map(acc["followers"]), errors="coerce").fillna(0))
    cand = kf[(kf["followers"] < big_account) & ~kf["handle"].isin(OFFICIELS)]
    # 2 images par média : la première après 1 s et celle du milieu (le logo reste en général affiché)
    pick = cand.sort_values("t").groupby("media_id", group_keys=False).apply(
        lambda s: s.iloc[[min(1, len(s) - 1), len(s) // 2]].drop_duplicates())
    done_p = out / "logos_detectes.parquet"
    done = pd.read_parquet(done_p) if done_p.exists() else pd.DataFrame()
    if len(done):
        pick = pick[~pick.set_index(["media_id", "t"]).index.isin(done.set_index(["media_id", "t"]).index)]
    if max_media:
        pick = pick[pick["media_id"].isin(pick["media_id"].drop_duplicates().head(max_media))]
    owl, dino, ocr = Owl(), Dino(), Ocr()
    rows = []
    for r in pick.itertuples():
        im = Image.open(r.path).convert("RGB")
        props = owl.propose(im)
        crops = [im.crop(p["box"]) for p in props]
        embs = dino(crops) if crops else np.zeros((0, 384))
        for p, c, e in zip(props, crops, embs):
            visual, sim = identify(e, gal, gemb, threshold)
            text = " ".join(x["text"] for x in ocr.lines(np.asarray(c)[:, :, ::-1]))
            by_text = outlet_from_text(text)
            outlet = visual or by_text
            if outlet:
                rows.append({"media_id": r.media_id, "t": r.t, "account_id": r.account_id, "handle": r.handle,
                             "box": list(p["box"]), "score_owl": p["score"], "media_visuel": visual,
                             "similarite": round(sim, 3), "texte_zone": text, "media_texte": by_text,
                             "media": outlet, "deux_preuves": bool(visual and by_text and visual == by_text)})
    new = pd.DataFrame(rows)
    allx = pd.concat([done, new], ignore_index=True) if len(done) else new
    allx.to_parquet(done_p, index=False)
    return {"images_analysees": int(len(pick)), "logos_reconnus": int(len(new)),
            "deux_preuves": int(new["deux_preuves"].sum()) if len(new) else 0,
            "par_media": new["media"].value_counts().to_dict() if len(new) else {}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["galerie", "detecter"])
    ap.add_argument("--seuil", type=float, default=0.75)
    ap.add_argument("--max", type=int)
    a = ap.parse_args()
    r = build_gallery() if a.action == "galerie" else detect_logos(threshold=a.seuil, max_media=a.max)
    print(json.dumps(r, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()

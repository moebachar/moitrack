"""Tests de la vision (logique pure, vecteurs construits à la main : pas de modèle chargé)."""
import numpy as np
import pandas as pd
import pytest

faiss = pytest.importorskip("faiss")

from moitrack.vision.dedup import frame_matches, groups, media_pairs  # noqa: E402
from moitrack.vision.embed import pdq_distance  # noqa: E402


def _unit(v):
    v = np.asarray(v, np.float32)
    return v / np.linalg.norm(v)


def _hex(seed):
    return np.random.default_rng(seed).integers(0, 256, 32, dtype=np.uint8).tobytes().hex()


def test_pdq_distance():
    h = _hex(1)
    flipped = bytes([b ^ 1 for b in bytes.fromhex(h)]).hex()  # 1 bit changé par octet → 32 bits
    assert pdq_distance(h, h) == 0 and pdq_distance(h, flipped) == 32


def test_same_video_two_accounts_found_banal_frame_ignored():
    rng = np.random.default_rng(0)
    base = [_unit(rng.normal(size=384)) for _ in range(3)]
    rows, embs = [], []

    def add(media, t, v, h):
        rows.append({"media_id": media, "t": t, "pdq": h, "pdq_qualite": 100})
        embs.append(v)
    # A et B : la même vidéo (2 images clés quasi identiques, une légère variation)
    for t, (v, h) in enumerate(zip(base[:2], (_hex(10), _hex(11)))):
        add("A", t, v, h)
        add("B", t, _unit(v + rng.normal(scale=0.005, size=384)), h)
    add("C", 0, base[2], _hex(12))                       # sans rapport
    banal = _unit(rng.normal(size=384))                   # image banale (générique) présente dans 25 médias
    for i in range(25):
        add(f"N{i}", 0, _unit(banal + rng.normal(scale=0.01, size=384)), _hex(100))
    kf, emb = pd.DataFrame(rows), np.stack(embs)
    fm = frame_matches(kf, emb, cos=0.93, max_df=20)
    mp = media_pairs(kf, fm)
    ident = mp[mp["identiques"]]
    assert set(map(tuple, ident[["media_a", "media_b"]].to_numpy())) == {("A", "B")}
    assert ident.iloc[0]["preuve"] == "DINOv2 + PDQ" and ident.iloc[0]["images_concordantes"] == 2
    g = groups(mp)
    assert g.set_index("media_id").loc["A", "groupe_media"] == g.set_index("media_id").loc["B", "groupe_media"]
    assert not any(m.startswith("N") for m in g["media_id"])   # le générique n'a relié personne


def test_one_matching_frame_is_not_enough_for_videos():
    rng = np.random.default_rng(1)
    v1, v2, v3 = (_unit(rng.normal(size=384)) for _ in range(3))
    kf = pd.DataFrame([{"media_id": "A", "t": 0, "pdq": _hex(1), "pdq_qualite": 100},
                       {"media_id": "A", "t": 1, "pdq": _hex(2), "pdq_qualite": 100},
                       {"media_id": "B", "t": 0, "pdq": _hex(1), "pdq_qualite": 100},
                       {"media_id": "B", "t": 1, "pdq": _hex(3), "pdq_qualite": 100}])
    emb = np.stack([v1, v2, v1, v3])
    mp = media_pairs(kf, frame_matches(kf, emb))
    assert len(mp) == 1 and not mp.iloc[0]["identiques"]     # 1 image commune sur 2 : pas « la même vidéo »


def test_outlet_from_imperfect_ocr_text():
    from moitrack.vision.logos import outlet_from_text
    assert outlet_from_text("2min") == "20 Minutes"            # lu tel quel sur la vidéo de @AbdoPeace9
    assert outlet_from_text("BFMTV") == "BFM" and outlet_from_text("FRANCE 24") == "France 24"
    assert outlet_from_text("Le Monde") == "Le Monde" and outlet_from_text("lemondial") is None
    assert outlet_from_text("Élection présidentielle") is None


def test_gallery_consistency_and_calibration():
    from moitrack.vision.logos import _iou, calibrate, consistent
    rng = np.random.default_rng(0)
    bfm = _unit(rng.normal(size=384))
    good = np.stack([_unit(bfm + rng.normal(scale=0.01, size=384)) for _ in range(5)])
    face = _unit(rng.normal(size=384))                        # zone aberrante proposée par OWLv2
    keep = consistent(np.vstack([good, face[None]]))
    assert keep[:5].all() and not keep[5]
    lci = _unit(rng.normal(size=384))
    emb = np.vstack([good, np.stack([_unit(lci + rng.normal(scale=0.01, size=384)) for _ in range(4)])])
    gal = pd.DataFrame({"media_id": [f"b{i}" for i in range(5)] + [f"l{i}" for i in range(4)],
                        "media": ["BFM"] * 5 + ["LCI"] * 4})
    cal = calibrate(gal, emb)
    best = max(cal["par_seuil"], key=lambda r: r["seuil"] if r["precision"] == 1.0 and r["couverture"] == 1.0 else -1)
    assert best["precision"] == 1.0 and best["couverture"] == 1.0
    assert _iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0 and _iou((0, 0, 10, 10), (20, 20, 30, 30)) == 0.0


def test_mosaic_tiles_and_search():
    """Mosaïque d'expert (vignettes séparées par des bandes grises) → vignettes ; recherche = plus proches voisins."""
    import numpy as np
    from moitrack.vision.recherche import search, tiles
    img = np.full((300, 200, 3), 200, np.uint8)
    rng = np.random.default_rng(0)
    for r0 in (5, 155):
        for c0 in (5, 105):
            img[r0:r0 + 140, c0:c0 + 90] = rng.integers(0, 255, (140, 90, 3))
    t = tiles(img)
    assert len(t) == 4 and all(x.shape[:2] == (140, 90) for x in t)
    assert len(tiles(rng.integers(0, 255, (50, 50, 3)).astype(np.uint8))) == 1      # image simple : elle-même
    emb = np.eye(4, dtype=np.float32)
    hits = search(emb[[2]], emb, top=2)
    assert hits[0][0] == (2, 1.0)


def test_search_media_distinct():
    """Les images clés d'une même vidéo ne monopolisent pas le classement : un résultat par média."""
    import numpy as np
    from moitrack.vision.recherche import search_media
    emb = np.array([[1, 0], [0.99, 0.14], [0.98, 0.2], [0, 1]], np.float32)
    emb /= np.linalg.norm(emb, axis=1, keepdims=True)
    hits = search_media(np.array([[1, 0]], np.float32), emb, np.array(["v1", "v1", "v2", "v3"]), top=2)
    assert [j for j, _ in hits[0]] == [0, 2]


def test_embed_resumable_in_pieces(tmp_path):
    """Index visuel : sauvegarde par morceaux ; une reprise fusionne et ne refait rien ; index et vecteurs alignés."""
    import json
    import numpy as np
    import pandas as pd
    from PIL import Image
    from moitrack.vision.embed import run

    class FakeDino:
        device = "test"
        calls = 0

        def __call__(self, imgs):
            FakeDino.calls += len(imgs)
            return np.ones((len(imgs), 384), np.float32)
    ocr = tmp_path / "ocr.jsonl"
    rng = np.random.default_rng(1)
    with ocr.open("w", encoding="utf-8") as f:
        for m in range(3):
            kfs = []
            for t in range(4):
                p = tmp_path / f"m{m}_{t}.jpg"
                Image.fromarray(rng.integers(0, 255, (64, 64, 3)).astype(np.uint8)).save(p)
                kfs.append({"t": float(t), "path": str(p)})
            f.write(json.dumps({"media_id": f"x:media:{m}", "kind": "video", "keyframes": kfs}) + "\n")
    out = tmp_path / "vision"
    r = run(str(ocr), out, batch=2, save_every=3, dino=FakeDino())
    assert r["images_cles"] == 12 and r["nouvelles"] == 12 and FakeDino.calls == 12
    assert len(pd.read_parquet(out / "keyframes.parquet")) == len(np.load(out / "dinov2.npy")) == 12
    assert not list((out / "morceaux").glob("*"))                       # morceaux fusionnés puis supprimés
    r2 = run(str(ocr), out, batch=2, save_every=3, dino=FakeDino())
    assert r2["nouvelles"] == 0 and FakeDino.calls == 12               # reprise : rien n'est refait

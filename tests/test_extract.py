"""Tests de l'extraction de contenu (moitrack/media/extract.py), sans modèle : logique pure."""
import numpy as np

from moitrack.media.extract import changed, dedup_words, merge_track, reading_order


def test_merge_track_keeps_late_captions():
    """Bug trouvé sur la vraie vidéo de @AbdoPeace9 : après un sous-titre ancien, les suivants étaient perdus."""
    ev = [(0.0, "Jérôme X, membre de l'équipe", 0.9), (1.0, "Jérôme X, membre de l'équipe", 0.95),
          (20.0, "Cette affaire nuit à la réputation", 0.9), (21.0, "Cette affaire nuit a la reputation", 0.8)]
    tr = merge_track(ev)
    assert [x["text"] for x in tr] == ["Jérôme X, membre de l'équipe", "Cette affaire nuit à la réputation"]
    assert tr[0]["t1"] == 1.0 and tr[1]["t0"] == 20.0


def test_reading_order_groups_words_into_lines():
    # « 25 » détecté un peu plus haut que « millions » : même ligne visuelle, lu à sa place
    rows = [{"text": "millions", "box": [50, 102, 120, 122]}, {"text": "environ", "box": [0, 100, 45, 120]},
            {"text": "25", "box": [46, 98, 49, 118]}, {"text": "ligne2", "box": [0, 140, 50, 160]}]
    assert [r["text"] for r in reading_order(rows)] == ["environ", "25", "millions", "ligne2"]


def test_dedup_words():
    assert dedup_words("a organisé la a vente") == "a organisé la vente"
    assert dedup_words("qui, d d'après les résultats") == "qui, d'après les résultats"
    assert dedup_words("de de e l'élection") == "de l'élection"


def test_change_detector_sees_small_caption_change():
    a = np.zeros((128, 128), np.float32)
    b = a.copy()
    b[100:112, 16:40] = 200          # un sous-titre apparaît dans un petit coin : la moyenne globale bouge à peine
    assert float(np.abs(a - b).mean()) < 6 and changed(a, b)
    assert not changed(a, a + 3)      # bruit de compression léger : pas de relecture


def test_features_attach_to_posts_and_coverage(tmp_path):
    import json
    import pandas as pd
    from moitrack.media.features import attach, coverage, load_features
    (tmp_path / "o.jsonl").write_text("\n".join(json.dumps(r) for r in [
        {"media_id": "m1", "kind": "video", "ocr_text": "Cette affaire nuit à la réputation"},
        {"media_id": "m2", "kind": "photo", "ocr_text": ""}]), encoding="utf-8")
    (tmp_path / "a.jsonl").write_text(json.dumps({"media_id": "m1", "transcript": "car X fait partie de son équipe"}),
                                      encoding="utf-8")
    feats = load_features(tmp_path / "o.jsonl", tmp_path / "a.jsonl")
    media = pd.DataFrame({"post_id": ["p1", "p2", "p3"], "media_id": ["m1", "m2", "m3"], "position": [0, 0, 0],
                          "kind": ["video", "photo", "photo"]})
    posts = pd.DataFrame({"uri": ["p1", "p2", "p4"], "embed_type": ["video", "images", "none"]})
    out = attach(posts, media, feats).set_index("uri")
    assert out.loc["p1", "media_text"] == "Cette affaire nuit à la réputation car X fait partie de son équipe"
    assert out.loc["p1", "video_text"] == out.loc["p1", "media_text"]
    assert pd.isna(out.loc["p2", "media_text"]) and pd.isna(out.loc["p4", "media_text"])
    cov = coverage(media, feats, {"m1": {"etat": "ok"}, "m2": {"etat": "ok"}, "m3": {"etat": "echec"}})
    assert cov["disparus_ou_bloques"] == 1 and cov["video"]["avec_voix"] == 1
    assert cov["photo"]["lus_ocr"] == 1 and cov["photo"]["avec_texte_affiche"] == 0


def test_priorities_order(tmp_path):
    """Ordre de lecture : étiquetés / signalés d'abord, puis photos, puis vidéos suspectes, Telegram, le reste."""
    import pandas as pd
    from moitrack.media.extract import priorities
    st = tmp_path / "store"
    st.mkdir()
    pd.DataFrame({"media_id": ["m_lab", "m_photo", "m_susp", "m_tg", "m_rest", "m_flag"],
                  "post_id": ["p1", "p2", "p3", "p4", "p5", "p6"],
                  "account_id": ["a_lab", "a_x", "a_susp", "tg_c", "a_x", "a_x"],
                  "kind": ["video", "photo", "video", "video", "video", "video"],
                  "platform": ["x", "x", "x", "telegram", "x", "x"]}).to_parquet(st / "media.parquet")
    pd.DataFrame({"account_id": ["a_lab", "a_x", "a_susp", "tg_c"], "handle": ["Lab", "X", "Susp", "chaine"],
                  "label": [1.0, None, None, None]}).to_parquet(st / "accounts.parquet")
    pd.DataFrame({"post_id": ["p1", "p2", "p3", "p4", "p5", "p6"],
                  "role": ["x", "x", "x", "chaine", "x", "signale_par_expert"]}).to_parquet(st / "posts.parquet")
    pd.DataFrame({"did": ["a_susp"], "score": [0.5], "alerte": [False]}).to_csv(tmp_path / "c.csv", index=False)
    p = priorities(st, tmp_path / "c.csv", gnn=tmp_path / "absent.csv", labels=tmp_path / "absent.csv")
    assert p == {"m_lab": 0, "m_flag": 0, "m_photo": 1, "m_susp": 2, "m_rest": 3, "m_tg": 4}

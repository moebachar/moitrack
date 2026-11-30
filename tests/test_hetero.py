"""Tests du graphe hétérogène (moitrack/hetero.py) : coordination temporelle (méthode CooRTweet)."""
import pandas as pd

from moitrack.hetero import coordination


def _p(acc, t, reply=None, quote=None, doms=()):
    return {"account_id": acc, "created_at": pd.Timestamp("2026-11-25 10:00", tz="UTC") + pd.Timedelta(seconds=t),
            "reply_to_post": reply, "quote_post": quote, "link_domains": list(doms)}


def test_coordination_needs_repetition_within_window():
    posts = pd.DataFrame([
        _p("a", 0, reply="P1"), _p("b", 60, reply="P1"),          # même post, 1 min d'écart
        _p("a", 1000, reply="P2"), _p("b", 1100, reply="P2"),     # encore : 2 fois → coordination
        _p("c", 0, reply="P1"), _p("c", 5000, reply="P2"),        # c : même posts mais loin dans le temps (P2)
    ])
    co = coordination(posts, tau_s=600, r=2)
    pairs = {tuple(x) for x in co[["compte_a", "compte_b"]].to_numpy()}
    assert ("a", "b") in pairs
    assert ("a", "c") not in pairs and ("b", "c") not in pairs     # une seule co-action rapide : pas assez


def test_viral_objects_are_ignored():
    posts = pd.DataFrame([_p(f"u{i}", i, reply="VIRAL") for i in range(60)] +
                         [_p(f"u{i}", 2000 + i, reply="VIRAL2") for i in range(60)])
    assert coordination(posts, max_actors=50).empty               # répondre au même post viral : banal


def test_post_embedding_cache_follows_content(tmp_path, monkeypatch):
    """Le cache est recalculé si un TEXTE change, même à nombre de posts égal (bug : seul le nombre comptait)."""
    import numpy as np
    import pandas as pd
    import moitrack.textdup as td
    from moitrack.hetero import post_embeddings
    calls = []

    class FakeE5:
        def __call__(self, texts):
            calls.append(list(texts))
            return np.ones((len(texts), 4), np.float32)
    monkeypatch.setattr(td, "E5", FakeE5)
    p = pd.DataFrame({"post_id": ["a", "b"], "text": ["un", "deux"]})
    post_embeddings(p, tmp_path / "e.npy")
    post_embeddings(p, tmp_path / "e.npy")
    assert len(calls) == 1                                           # même contenu : cache utilisé
    post_embeddings(p.assign(media_text=[None, "texte lu dans la vidéo"]), tmp_path / "e.npy")
    assert len(calls) == 2                                           # contenu différent : recalcul

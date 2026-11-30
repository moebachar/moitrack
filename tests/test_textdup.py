"""Tests de la reproduction de D3lta (moitrack/textdup.py), logique pure."""
import numpy as np
import pandas as pd

from moitrack.textdup import SEUIL_GRAPHEME, classify, components, grapheme_similarity, preprocess


def test_preprocess_like_d3lta():
    assert preprocess("Le Gouvernement allemand @AFP https://t.co/abc 🎥 ÉTÉ") == "le gouvernement allemand  ete" \
        or preprocess("Le Gouvernement allemand @AFP https://t.co/abc 🎥 ÉTÉ").split() == ["le", "gouvernement", "allemand", "ete"]


def test_grapheme_formula():
    assert grapheme_similarity("abc", "abc") == 1.0
    assert abs(grapheme_similarity("abcd", "abce") - 0.75) < 1e-9      # 1 − 1/4


def test_classify_rules_of_d3lta():
    texts = pd.Series(["le gouvernement allemand en collaboration avec wikipedia supprime",
                       "le gouvernement allemand en collaboration avec wikipedia supprime !",   # copier-coller
                       "berlin et wikipedia effacent ensemble des pages genantes",             # reformulation
                       "the german government together with wikipedia deletes"])               # traduction
    langs = pd.Series(["fr", "fr", "fr", "en"])
    pairs = pd.DataFrame({"i": [0, 0, 0], "j": [1, 2, 3], "score": [0.99, 0.96, 0.94]})
    out = classify(pairs, texts, langs, seuil_reformulation=0.95, seuil_traduction=0.93).set_index("j")
    assert out.loc[1, "type"] == "copier-coller" and out.loc[1, "score_lev"] > SEUIL_GRAPHEME
    assert out.loc[2, "type"] == "reformulation" and out.loc[3, "type"] == "traduction"
    strict = classify(pairs, texts, langs, seuil_reformulation=0.97, seuil_traduction=0.97)
    assert list(strict["j"]) == [1]                                     # seuls les copier-coller survivent


def test_components():
    comp = components(5, pd.DataFrame({"i": [0, 1], "j": [1, 2]}))
    assert comp[0] == comp[1] == comp[2] and comp[3] != comp[0] and comp[4] != comp[3]

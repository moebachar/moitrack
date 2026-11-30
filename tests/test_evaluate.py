"""Tests du banc d'évaluation figé (moitrack/evaluate.py)."""
import pandas as pd
import pytest

from moitrack.evaluate import alert_metrics, labels_by_handle, rank_metrics, wilson


def test_wilson_interval():
    lo, hi = wilson(3, 10)
    assert 0.10 < lo < 0.11 and 0.60 < hi < 0.61           # valeurs de référence pour 3/10
    assert wilson(0, 0) == (None, None)
    assert wilson(0, 15)[0] == 0.0 and wilson(0, 15)[1] > 0.15  # 0/15 n'est pas « 0 % certain »


def test_rank_metrics_pessimistic_ties():
    # 3 comptes à égalité en tête : le bot étiqueté reçoit le rang 3, pas 1
    s = pd.Series({"a": 1.0, "b": 1.0, "bot": 1.0, "h": 0.1, "c": 0.0})
    lab = pd.Series({"bot": 1, "h": 0})
    m = rank_metrics(s, lab)
    assert m["rangs_des_bots"] == {"bot": 3}
    assert m["rappel@50"] == 1.0 and m["humains_dans_top50"] == 1
    assert m["pr_auc_etiquetes"] == 1.0 and m["pr_auc_hasard"] == 0.5


def test_alert_metrics_and_label_merge():
    lab = labels_by_handle(pd.DataFrame({"handle": ["a", "b"], "label": [1, 1]}),
                           pd.DataFrame({"handle": ["b", "c", "d"], "label": [0, 0, 1]}))
    assert lab.to_dict() == {"a": 1, "b": 0, "c": 0, "d": 1}       # la dernière source l'emporte
    alerts = pd.Series({"a": True, "b": True, "c": False, "d": False, "x": True})
    m = alert_metrics(alerts, lab)
    assert (m["vrais_positifs"], m["faux_positifs"], m["oublies"]) == (1, 1, 1)
    assert m["precision"] == 0.5 and m["taux_fausses_alertes_humains"] == 0.5

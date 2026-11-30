"""Tests du GNN (moitrack/gnn.py) : étiquettes, plis, absence de fuite dans la validation croisée."""
import numpy as np
import pandas as pd

from moitrack.gnn import cross_validated, folds, labels_vector


def test_labels_vector_last_source_wins():
    h = pd.Series(["a", "b", "c", "d"])
    y = labels_vector(h, [pd.DataFrame({"handle": ["a", "b"], "label": [1, 1]}),
                          pd.DataFrame({"handle": ["b", "c"], "label": [0, 0]})])
    assert list(y) == [1, 0, 0, -1]


def test_no_labelled_account_is_scored_by_a_model_that_saw_it():
    y = np.array([1] * 10 + [0] * 30 + [-1] * 20)
    seen_when_scored = []

    def scorer(train, seed):
        # « modèle » factice : note = 1 si le compte était dans l'entraînement, sinon 0
        return train.astype(float)
    out = cross_validated(y, scorer, seeds=(0, 1))
    assert (out[y >= 0] == 0).all()            # chaque étiqueté noté par un modèle qui ne l'avait pas vu
    assert (out[y < 0] == 1).all()             # les non étiquetés : moyenne des 5 modèles (tous les ont « vus »)
    fs = folds(y)
    assert sorted(np.concatenate(fs).tolist()) == list(range(40)) and len(fs) == 5

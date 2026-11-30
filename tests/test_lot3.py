import pandas as pd

from moitrack.lot3 import families, population


def _store(tmp_path):
    st = tmp_path / "store"
    st.mkdir()
    acc = pd.DataFrame({
        "account_id": ["x:1", "x:2", "x:3", "x:4", "x:5", "x:6", "telegram:7"],
        "handle": ["Bot", "Vu", "Gros", "Peu", "Cible", "Ok", "chaine"],
        "followers": [10, 10, 50_000, 10, 10, 10, 10],
        "is_target": [False, False, False, False, True, False, False],
        "label": [None, None, None, None, None, None, None]})
    acc.to_parquet(st / "accounts.parquet")
    posts = pd.DataFrame({"account_id": ["x:1"] * 3 + ["x:2"] * 3 + ["x:3"] * 3 + ["x:4"] * 2 + ["x:5"] * 3
                          + ["x:6"] * 5 + ["telegram:7"] * 5})
    posts["platform"] = posts["account_id"].str.split(":").str[0]
    posts.to_parquet(st / "posts.parquet")
    return st


def test_population_follows_protocol(tmp_path):
    """Exclus : déjà vu, gros compte (> 20 000), < 3 posts, cible, autre plateforme."""
    comptes = pd.DataFrame({"did": ["x:1", "x:2", "x:3", "x:4", "x:5", "x:6"], "handle": list("abcdef")})
    pop = population(_store(tmp_path), comptes, exclude={"vu"})
    assert sorted(pop["handle"]) == ["Bot", "Ok"]


def test_families_ranked_and_thresholded(tmp_path):
    pop = pd.DataFrame({"account_id": ["x:1", "x:6"], "handle": ["Bot", "Ok"]})
    comptes = pd.DataFrame({"did": ["x:1", "x:6", "x:9"], "handle": ["Bot", "Ok", "Hors"],
                            "alerte": [True, True, True], "score": [0.5, 0.9, 1.0]})
    gnn = pd.DataFrame({"handle": ["Bot", "Ok", "Hors"], "score_gnn": [0.9, 0.1, 1.0]})
    image = pd.DataFrame({"handle": ["Bot", "Ok"], "cos": [0.8, 0.7]})
    f = families(pop, comptes, gnn, image, seuil_image=0.75)
    assert list(f["v3_alerte"]["handle"]) == ["Ok", "Bot"]        # par score, « Hors » exclu (hors population)
    assert list(f["gnn_top"]["handle"]) == ["Bot", "Ok"]
    assert list(f["image"]["handle"]) == ["Bot"]                  # sous le seuil : pas de complément
    assert set(f["controle"]["handle"]) == {"Bot", "Ok"}

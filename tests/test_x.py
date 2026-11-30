"""Tests de l'adaptateur X (twscrape → format interne), sur le jeu fictif de make_fixture_x.py."""
from dataclasses import fields
from pathlib import Path

import pytest

from moitrack.detect import Signature, detect
from moitrack.ioc import load_iocs, match
from moitrack.normalize import load
from tests.make_fixture_x import build

ROOT = Path(__file__).resolve().parents[1]
SIG = ROOT / "signatures" / "matriochka.yaml"


def _data(tmp_path):
    return load(build(tmp_path / "raw_x.jsonl"))


def test_x_normalize(tmp_path):
    posts, accounts = _data(tmp_path)
    assert accounts["is_target"].sum() == 2
    p = posts.set_index("uri")
    r = p.loc["https://x.com/i/status/9201"]
    assert r["text"] == "C'est vrai ?"  # « @media_test » ajouté par X et lien t.co retirés
    assert r["reply_parent_author"] == "x:1001" and r["reply_root_author"] == "x:1001"
    assert r["quote_author"] == "x:2001" and r["embed_type"] == "quote"
    assert r["mentions"] == []  # la mention automatique de X ne compte pas
    assert p.loc["https://x.com/i/status/9100", "embed_type"] == "video"
    assert p.loc["https://x.com/i/status/9500", "link_domains"] == ["infosindependants.fr"]
    assert str(posts["created_at"].dt.tz) == "UTC"
    a = accounts.set_index("handle")
    assert not a.loc["seed_test", "has_avatar"] and a.loc["media_test", "has_avatar"]
    assert a.loc["seed_test", "created_at"].year == 2026


def test_x_detection(tmp_path):
    posts, accounts = _data(tmp_path)
    res = detect(posts, accounts, Signature.load(SIG))
    assert len(res.operations) == 1
    op = res.operations.iloc[0]
    assert op["n_quoters"] == 3 and op["n_targets"] == 2 and op["seed_media"] == "video"
    a = res.accounts.set_index("handle")
    for h in ("q1_test", "q2_test", "q3_test"):
        assert a.loc[h, "alerte"], h
        assert "cite_un_semeur" in a.loc[h, "regles"]
    assert "tague_des_cibles" in a.loc["q1_test", "regles"]  # mention écrite par l'auteur
    for h in ("n1_test", "n2_test"):
        assert not a.loc[h, "alerte"], h
        assert "tague_des_cibles" not in a.loc[h, "regles"], h
    assert a.loc["seed_test", "role"] == "semeur"


def test_x_ioc(tmp_path):
    posts, accounts = _data(tmp_path)
    hits = match(posts, accounts, load_iocs(ROOT / "signatures" / "storm1516_iocs.yaml"))
    assert list(hits["author_handle"]) == ["relais1_test"]


def test_x_fixture_matches_twscrape():
    """Le jeu fictif n'utilise que des champs qui existent vraiment dans twscrape."""
    models = pytest.importorskip("twscrape.models")
    from tests.make_fixture_x import T0, tweet, user
    u = user(1, "a", T0, 0, 0)
    assert set(u) <= {f.name for f in fields(models.User)}
    assert set(tweet(1, u, T0, "x")) <= {f.name for f in fields(models.Tweet)}
    assert set(tweet(1, u, T0, "x")["media"]) <= {f.name for f in fields(models.Media)}


# --- Schéma 2026 (vieux compte piraté qui tague ses cibles, amplificateur qui interroge Grok) ---

def _data_2026(tmp_path):
    from tests.make_fixture_x import build_2026
    return load(build_2026(tmp_path / "raw_2026.jsonl"))


def test_2026_targets_from_target_records(tmp_path):
    posts, accounts = _data_2026(tmp_path)
    a = accounts.set_index("handle")
    assert a.loc["perso_test", "is_target"] and a.loc["media_test", "is_target"]
    assert a.loc["perso_test", "description"] == "Député"  # l'enregistrement « cible » n'efface pas le profil
    assert not a.loc["vieux_test", "is_target"]


def test_2026_seeder_signals(tmp_path):
    posts, accounts = _data_2026(tmp_path)
    res = detect(posts, accounts, Signature.load(SIG))
    a = res.accounts.set_index("handle")
    regles = a.loc["vieux_test", "regles"]
    for r in ("reveil_brutal", "tague_en_masse", "vues_anormales", "recit_connu", "tague_des_cibles"):
        assert r in regles, r
    assert "compte_recent" not in regles  # vieux compte : la règle 2024 ne voit rien
    assert a.loc["vieux_test", "role"] == "semeur" and a.loc["vieux_test", "alerte"]
    ev = dict((r, e) for r, _, e, _ in res.evidence[a.loc["vieux_test", "did"]])
    assert "« ar » avant, « en » après" in ev["reveil_brutal"]


def test_2026_amplifier_and_ordinary_reader(tmp_path):
    posts, accounts = _data_2026(tmp_path)
    res = detect(posts, accounts, Signature.load(SIG))
    a = res.accounts.set_index("handle")
    for r in ("compte_recent", "demande_verification", "amplifie_un_signale"):
        assert r in a.loc["alerte_test", "regles"], r
    assert a.loc["alerte_test", "role"] == "amplificateur" and a.loc["alerte_test", "alerte"]
    # le lecteur qui dément répond aussi sous le post : un seul signe, pas d'alerte (l'analyste décide)
    assert not a.loc["lecteur_test", "alerte"]
    assert "tague_des_cibles" not in a.loc["lecteur_test", "regles"]  # @ ajoutés par X ignorés
    # la réponse de l'expert n'est pas une amplification
    assert "amplifie_un_signale" not in a.loc["expert_test", "regles"]
    assert not a.loc["expert_test", "alerte"]


def test_score_never_decreases_when_a_sign_is_added():
    from moitrack.detect import score_of
    sig = Signature.load(SIG)
    base = ["sans_bio", "sans_abonnes"]
    assert score_of(base + ["reveil_brutal"], sig) > score_of(base, sig)
    assert 0 <= score_of(list(sig.rules), sig) < 1


def test_2026_graph_groups_seeder_with_amplifier(tmp_path):
    from moitrack import graph
    posts, accounts = _data_2026(tmp_path)
    res = detect(posts, accounts, Signature.load(SIG))
    g = graph.build(posts, accounts, res)
    stats = graph.write(g, tmp_path / "out", "Matriochka")
    did = accounts.set_index("handle")["did"]
    assert g.has_edge(did["alerte_test"], did["vieux_test"])          # l'amplificateur répond au semeur
    groups = stats["groupes"]
    assert len(groups) == 1 and set(groups.iloc[0]["comptes"].split(", ")) == {"alerte_test", "vieux_test"}
    assert "groupe_suspect" not in g.nodes[did["lecteur_test"]]       # le lecteur qui dément reste dehors
    for f in ("graphe.html", "graphe.gexf", "groupes.csv"):
        assert (tmp_path / "out" / f).stat().st_size > 100, f


def test_2026_video_text_and_same_video(tmp_path):
    """Le récit est seulement DANS la vidéo (texte OCR sans accents, mots collés) ; deux comptes
    publient la même vidéo (mêmes empreintes)."""
    import json as _json
    from moitrack.video import attach
    posts, accounts = _data_2026(tmp_path)
    seed_uri = "https://x.com/i/status/8100"
    posts.loc[posts["uri"] == seed_uri, "text"] = "Breaking news"      # plus rien dans le texte du post
    fp = ["e40dc1dca91f3a9a", "e40dc1fea1173a9a", "e505c1fea1173a9a"]
    vids = tmp_path / "videos.jsonl"
    vids.write_text("\n".join(_json.dumps(r) for r in [
        {"uri": seed_uri, "video_text": "2min Jean Test,membre del'equipe decampagne. Cette affairenuit a "
                                        "lareputation deRaphael Glucksmann", "empreintes": fp},
        {"uri": "https://x.com/i/status/8000", "video_text": "", "empreintes": fp},   # même vidéo, autre compte ?
    ]), encoding="utf-8")
    # le post 8000 appartient aussi à vieux_test : on le réattribue à alerte_test pour simuler un 2e compte
    did = accounts.set_index("handle")["did"]
    m = posts["uri"] == "https://x.com/i/status/8000"
    posts.loc[m, ["author_did", "author_handle"]] = [did["alerte_test"], "alerte_test"]
    posts.loc[m, "created_at"] = posts.loc[posts["uri"] == seed_uri, "created_at"].iloc[0]
    posts = attach(posts, vids)
    res = detect(posts, accounts, Signature.load(SIG))
    a = res.accounts.set_index("handle")
    assert "recit_connu" in a.loc["vieux_test", "regles"]
    assert "video_aux_couleurs_d_un_media" in a.loc["vieux_test", "regles"]
    assert "meme_video" in a.loc["vieux_test", "regles"] and "meme_video" in a.loc["alerte_test", "regles"]


def test_truncated_last_line_is_ignored(tmp_path):
    f = build(tmp_path / "raw_x.jsonl")
    f.write_text(f.read_text(encoding="utf-8") + '{"platform": "x", "kind": "post", "data": {"id_s', encoding="utf-8")
    posts, accounts = load(f)
    assert len(posts) > 0 and accounts["is_target"].sum() == 2


def test_expert_quoting_the_narrative_is_not_flagged(tmp_path):
    """Un expert qui CITE la phrase-type entre guillemets pour la dénoncer, avec un vieux post épinglé
    dans une autre langue, ne déclenche ni recit_connu ni reveil_brutal."""
    import pandas as pd
    from moitrack.detect import reveil_brutal
    posts, accounts = _data_2026(tmp_path)
    did = accounts.set_index("handle")["did"]
    m = posts["author_did"] == did["expert_test"]
    posts.loc[m, "text"] = ('19 of 22 fake videos say: "This scandal is having a negative impact on '
                            "Raphaël Glucksmann's reputation\"")
    res = detect(posts, accounts, Signature.load(SIG))
    assert "recit_connu" not in res.accounts.set_index("handle").loc["expert_test", "regles"]
    pinned = pd.DataFrame({"created_at": pd.to_datetime(["2022-01-01", "2026-11-20", "2026-11-21", "2026-11-22"], utc=True),
                           "langs": ["ru", "en", "en", "en"]})
    assert reveil_brutal(pinned, 90) is None


def test_snowball_priority_explores_suspicious_first():
    from moitrack.snowball import priority
    fresh = {"followersCount": 0, "friendsCount": 5, "rawDescription": "", "created": "2026-11-25 10:00:00+00:00"}
    media = {"followersCount": 900000, "friendsCount": 500, "rawDescription": "Agence", "created": "2009-01-01"}
    assert priority(fresh, True, "2026-11-19") > priority(fresh, False, "2026-11-19") > priority(media, False, "2026-11-19")


def test_neighbour_mean_matches_definition(tmp_path):
    """La moyenne des voisins calculée par matrice = la moyenne faite à la main."""
    from moitrack import graph, learn
    posts, accounts = _data_2026(tmp_path)
    sig = Signature.load(SIG)
    res = detect(posts, accounts, sig)
    g = graph.build(posts, accounts, res)
    X = learn.features(res, accounts, g, list(sig.rules))
    did = accounts.set_index("handle")["did"]
    v = did["vieux_test"]
    nb = [m for m in set(g.predecessors(v)) | set(g.successors(v))
          if m in X.index and not g.nodes[m].get("is_target")]
    expected = res.accounts.set_index("did").loc[nb, "score"].mean()
    assert abs(X.loc[v, "voisins_score_regles"] - expected) < 1e-9


def test_suspect_groups_need_same_post_not_same_person():
    import networkx as nx
    import pandas as pd
    from moitrack.graph import suspect_groups
    g = nx.DiGraph()
    for n, al in (("a", True), ("b", True), ("star", False)):
        g.add_node(n, alerte=al, is_target=False, kind="compte", label=-1, score=0.6 if al else 0, handle=n)
    g.add_edge("a", "star"), g.add_edge("b", "star")
    def posts(parent_b):
        return pd.DataFrame({"author_did": ["a", "b"], "quote_uri": [None, None], "quote_author": [None, None],
                             "reply_parent_uri": ["P1", parent_b], "reply_parent_author": ["star", "star"]})
    assert suspect_groups(g, posts("P2")).empty                 # même personne, posts différents : rien
    grp = suspect_groups(g, posts("P1"))                         # même post : groupe
    assert len(grp) == 1 and "même post P1" in grp.iloc[0]["pourquoi"]


def test_v2_general_signs_alone_do_not_alert(tmp_path):
    """v2 : un compte vide et récent qui cite UNE vidéo sous une cible (militant ordinaire) n'est plus en
    alerte ; avec la v1 il l'était. Les citeurs d'une vraie opération (≥ 2 comptes, même post) le restent."""
    import pandas as pd
    posts, accounts = _data(tmp_path)
    # q1 reste seul à citer le post semeur : plus d'opération ; son profil vide et ses citations restent
    posts = posts[~posts["author_did"].isin(["x:3002", "x:3003"])]   # on retire q2 et q3
    v1 = Signature.load(ROOT / "signatures" / "matriochka_v1.yaml")
    a1 = detect(posts, accounts, v1).accounts.set_index("handle")
    a2 = detect(posts, accounts, Signature.load(SIG)).accounts.set_index("handle")
    assert a1.loc["q1_test", "alerte"] and not a2.loc["q1_test", "alerte"]
    full_posts, _ = _data(tmp_path)
    a2_full = detect(full_posts, accounts, Signature.load(SIG)).accounts.set_index("handle")
    assert a2_full.loc["q1_test", "alerte"]                       # citeur d'une vraie opération : alerte


SIG_V3 = ROOT / "signatures" / "matriochka_v3.yaml"


def test_v3_tags_of_media_vs_tags_of_politicians(tmp_path):
    """Le semeur de 2026 tague des MÉDIAS (« Agence de presse », « Média ») : tague_des_medias se déclenche.
    Un militant qui tague 6 ÉLUS dans un post avec image : non (cas réel du lot 2)."""
    from tests.make_fixture_x import T0, tweet, user
    import json as _json
    posts, accounts = _data_2026(tmp_path)
    res = detect(posts, accounts, Signature.load(SIG_V3)).accounts.set_index("handle")
    assert "tague_des_medias" in res.loc["vieux_test", "regles"]
    elus = [user(9500 + i, f"elu{i}_test", T0, 50000, 100, "Député de la circonscription") for i in range(6)]
    mil = user(9600, "militant_test", T0, 300, 400, "Citoyen engagé")
    tw = tweet(9700, mil, T0, "Honte à vous " + " ".join(f"@{u['username']}" for u in elus), video=True, mentions=elus)
    f = tmp_path / "m.jsonl"
    f.write_text("\n".join(_json.dumps({"platform": "x", **r}) for r in (
        [{"kind": "profile", "data": u} for u in [*elus, mil]] + [{"kind": "post", "data": tw, "role": "historique"}])),
        encoding="utf-8")
    p2, a2 = load(f)
    r2 = detect(p2, a2, Signature.load(SIG_V3)).accounts.set_index("handle")
    assert "tague_en_masse" in r2.loc["militant_test", "regles"]          # l'ancien signe le touchait
    assert "tague_des_medias" not in r2.loc["militant_test", "regles"]     # le nouveau non
    assert not r2.loc["militant_test", "alerte"]


def test_v3_visual_logo_and_same_text_evidence(tmp_path):
    posts, accounts = _data_2026(tmp_path)
    did = accounts.set_index("handle")["did"]
    posts.loc[posts["uri"] == "https://x.com/i/status/8100", "text"] = "Breaking news"   # aucun nom de média écrit
    posts["logo_media"] = None
    posts.loc[posts["uri"] == "https://x.com/i/status/8100", "logo_media"] = "20 Minutes"   # logo vu par la vision
    posts["groupe_texte"] = None
    posts.loc[posts["uri"].isin(["https://x.com/i/status/8200", "https://x.com/i/status/8300"]), "groupe_texte"] = 7
    res = detect(posts, accounts, Signature.load(SIG_V3)).accounts.set_index("handle")
    assert "video_aux_couleurs_d_un_media" in res.loc["vieux_test", "regles"]
    assert "meme_texte" in res.loc["alerte_test", "regles"] and "meme_texte" in res.loc["lecteur_test", "regles"]
    assert "meme_texte" not in res.loc["vieux_test", "regles"]

from pathlib import Path

import pandas as pd

from moitrack.cli import run
from moitrack.detect import Signature, detect, evaluate
from moitrack.normalize import load
from tests.make_fixture import build

ROOT = Path(__file__).resolve().parents[1]
SIG = ROOT / "signatures" / "matriochka.yaml"


def _data(tmp_path):
    return load(build(tmp_path / "raw.jsonl"))


def test_normalize(tmp_path):
    posts, accounts = _data(tmp_path)
    assert accounts["is_target"].sum() == 2
    q = posts[posts["quote_uri"].notna()]
    assert len(q) == 9 and set(q["quote_author"]) == {"did:plc:seed1"}


def test_operation_detected(tmp_path):
    posts, accounts = _data(tmp_path)
    res = detect(posts, accounts, Signature.load(SIG))
    assert len(res.operations) == 1
    op = res.operations.iloc[0]
    assert op["n_quoters"] == 3 and op["n_targets"] == 2 and op["seed_media"] == "video"


def test_quoters_flagged_normals_not(tmp_path):
    posts, accounts = _data(tmp_path)
    res = detect(posts, accounts, Signature.load(SIG))
    a = res.accounts.set_index("handle")
    for h in ("q1.test", "q2.test", "q3.test"):
        assert a.loc[h, "alerte"], h
        assert "cite_un_semeur" in a.loc[h, "regles"]
    for h in ("n1.test", "n2.test"):
        assert not a.loc[h, "alerte"], h
    assert a.loc["seed1.test", "role"] == "semeur"
    assert "semeur_d_operation" in a.loc["seed1.test", "regles"]


def test_every_alert_is_explained(tmp_path):
    posts, accounts = _data(tmp_path)
    res = detect(posts, accounts, Signature.load(SIG))
    for did in res.accounts.loc[res.accounts["alerte"], "did"]:
        ev = res.evidence[did]
        assert ev and all(src for _, _, _, src in ev)


def test_ioc_match(tmp_path):
    from moitrack.ioc import load_iocs, match
    posts, accounts = _data(tmp_path)
    iocs = load_iocs(ROOT / "signatures" / "storm1516_iocs.yaml")
    assert len(iocs["domains"]) > 300
    hits = match(posts, accounts, iocs)
    assert list(hits["author_handle"]) == ["relais1.test"]
    assert hits["indicateur"].iloc[0] == "infosindependants.fr"


def test_evaluate_and_report(tmp_path):
    labels = pd.DataFrame({"handle": ["q1.test", "q2.test", "n1.test"], "label": [1, 1, 0]})
    labels.to_csv(tmp_path / "labels.csv", index=False)
    build(tmp_path / "raw.jsonl")
    res = run(tmp_path / "raw.jsonl", SIG, tmp_path / "out", tmp_path / "labels.csv",
              ROOT / "signatures" / "storm1516_iocs.yaml", run_root=tmp_path / "runs")
    assert (tmp_path / "out" / "correspondances_indicateurs.csv").exists()
    ev = evaluate(res, labels)
    assert ev["precision"] == 1.0 and ev["recall"] == 1.0
    assert (tmp_path / "out" / "rapport.html").stat().st_size > 1000


def test_export_json(tmp_path):
    import json
    from moitrack.export import build as build_export
    labels = pd.DataFrame({"handle": ["q1.test", "n1.test"], "label": [1, 0]})
    labels.to_csv(tmp_path / "labels.csv", index=False)
    build(tmp_path / "raw.jsonl")
    run(tmp_path / "raw.jsonl", SIG, tmp_path / "out", tmp_path / "labels.csv", run_root=tmp_path / "runs")
    exp = tmp_path / "out" / "export" / "run.json"
    json.loads(exp.read_text(encoding="utf-8"), parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    run_dir = next((tmp_path / "runs").iterdir())
    r, g = build_export(tmp_path / "out", SIG, run_dir, gnn=None, llm=None, top=1)
    c = {x["pseudo"]: x for x in r["comptes"]}
    for h in ("q1.test", "q2.test", "q3.test"):                     # chaque alerte est exportée avec ses preuves sourcées
        assert c[h]["alerte"] and c[h]["preuves"] and all(p["source"] for p in c[h]["preuves"])
    assert c["n1.test"]["etiquette"] == 0 and "étiqueté" in c["n1.test"]["pourquoi_retenu"]
    assert "n2.test" not in c                                         # ni alerte, ni étiquette, ni top 1
    assert "detection" in r["kpi_etapes"] and r["regles"] and all(x["source"] for x in r["regles"])
    assert {n["id"] for n in g["noeuds"]} <= {x["id"] for x in r["comptes"]}


def test_watch_reports_only_new_alerts(tmp_path):
    from moitrack.watch import one_pass
    raw = build(tmp_path / "raw.jsonl")
    kw = dict(targets=[], base=[str(raw)], out=tmp_path / "live_out", live=tmp_path / "live", db="", limit=0,
              refresh_s=300, collect_now=False)
    first = one_pass(**kw)
    assert {r["handle"] for r in first} >= {"q1.test", "q2.test", "q3.test"}
    assert one_pass(**kw) == []                                   # rien de nouveau au 2e passage
    html = (tmp_path / "live_out" / "rapport.html").read_text(encoding="utf-8")
    assert 'http-equiv="refresh" content="300"' in html
    assert (tmp_path / "live_out" / "nouvelles_alertes.csv").read_text(encoding="utf-8").count("q1.test") == 1


def test_quoting_an_operation_seed_is_not_counted_twice(tmp_path):
    """Citer le post semeur d'une opération trouvée par l'outil déclenche cite_un_semeur, mais PAS
    amplifie_un_signale (réservé aux signalements extérieurs : expert, compte étiqueté)."""
    posts, accounts = _data(tmp_path)
    res = detect(posts, accounts, Signature.load(SIG))
    for h in ("q1.test", "q2.test", "q3.test"):
        regles = res.accounts.set_index("handle").loc[h, "regles"]
        assert "cite_un_semeur" in regles and "amplifie_un_signale" not in regles, h


def test_blind_verification_to_labels():
    from moitrack.verification import labels, merge, summary
    cle = pd.DataFrame({"n": [1, 2, 3, 4], "handle": ["a", "b", "c", "d"],
                        "groupe": ["alerte", "alerte", "controle", "controle"]})
    rep = pd.DataFrame({"n": [1, 2, 3], "handle": ["@a", "b", "c"], "verdict": ["bot_moi", "humain", "Inconnu"],
                        "confiance": [3, 2, 1], "preuve": ["vidéo BFM truquée", "prof d'histoire", "?"],
                        "lien": ["", "", ""]})
    m = merge(cle, rep)
    lab = labels(m, "test")
    assert dict(zip(lab["handle"], lab["label"])) == {"a": 1, "b": 0}   # inconnu ≠ étiquette
    s = summary(m)
    assert s["alerte"]["part_bot_moi_parmi_tranches"] == 0.5
    assert s["controle"]["non_verifie"] == 1                            # d n'a pas reçu de verdict
    import pytest
    with pytest.raises(ValueError):
        merge(cle, rep.assign(verdict=["bot", "humain", "inconnu"]))   # verdict mal écrit refusé


def test_build_blind_lot_excludes_known_and_duplicates(tmp_path):
    from moitrack.verification import build_lot, write_prompts
    lot = build_lot({"v2": pd.DataFrame({"handle": ["x", "y"]}), "ia": pd.DataFrame({"handle": ["y", "z", "w"]})},
                    exclude={"z"}, seed=1)
    assert sorted(lot["handle"]) == ["w", "x", "y"] and list(lot["n"]) == [1, 2, 3]
    assert lot.set_index("handle").loc["y", "groupe"] == "v2"          # 1re famille gagne
    write_prompts(lot, tmp_path / "p.md", "Lot test", taille=2)
    txt = (tmp_path / "p.md").read_text(encoding="utf-8")
    assert txt.count("## Partie") == 2 and "COMPTES À VÉRIFIER" in txt and "groupe" not in txt.split("COMPTES")[1]


def test_dashboard_records_every_stage_and_traces(tmp_path):
    """Le tableau de bord écrit un kpi.json par étape, un récapitulatif, et suit les traceurs."""
    import json
    from moitrack.observe import Run
    build(tmp_path / "raw.jsonl")
    (tmp_path / "traceurs.csv").write_text("id,description\nat://did:plc:seed1/app.bsky.feed.post/s1,post semeur\n"
                                          "did:plc:q1,citeur q1\n", encoding="utf-8")
    import moitrack.cli as cli
    orig = cli.Run
    cli.Run = lambda name, root: orig(name, root=root, tracers=tmp_path / "traceurs.csv")
    try:
        run(tmp_path / "raw.jsonl", SIG, tmp_path / "out", run_root=tmp_path / "runs")
    finally:
        cli.Run = orig
    rdir = next((tmp_path / "runs").iterdir())
    stages = sorted(p.name for p in rdir.iterdir() if p.is_dir())
    assert [s.split("_", 1)[1] for s in stages] == ["chargement", "schema", "detection", "graphe", "ia", "groupes",
                                                    "evaluation", "rapport", "export"]
    k = json.loads((rdir / stages[0] / "kpi.json").read_text(encoding="utf-8"))
    assert k["flux"]["entree"] > 0 and k["kpi"]["posts"] > 0 and k["kpi"]["lignes_illisibles"] == 0
    trace = json.loads((rdir / "tracage.json").read_text(encoding="utf-8"))
    assert trace["did:plc:q1"]["detection"]["alerte"] is True          # le citeur est suivi jusqu'à l'alerte
    assert "post semeur" in (tmp_path / "out" / "kpi_pipeline.md").read_text(encoding="utf-8")

"""Garde-fou de la page IA de la plateforme : un renvoi inventé est retiré, une phrase sans source valide aussi."""
from plateforme.api.ia import _dates, _verifier

SOURCES = [{"type": "Fiche compte", "titre": "@a", "lien": "/comptes/x:1", "detail": "d1"},
           {"type": "Opération", "titre": "op", "lien": "/operations/doc_01", "detail": "d2"},
           {"type": "Réseau", "titre": "g", "lien": "/reseau", "detail": "d3"}]


def test_renvois_inventes_retires_et_renumerotes():
    out = {"suffisant": True, "phrases": [
        {"texte": "Phrase appuyée sur la source 3.", "sources": [3, 9]},     # 9 n'existe pas
        {"texte": "Phrase sans aucune source valide.", "sources": [42]},     # retirée
        {"texte": "Phrase appuyée sur la source 2.", "sources": [2]}]}
    r = _verifier(out, SOURCES)
    assert [p["texte"] for p in r["phrases"]] == ["Phrase appuyée sur la source 3.", "Phrase appuyée sur la source 2."]
    assert r["phrases"][0]["sources"] == [2] and r["phrases"][1]["sources"] == [1]     # renumérotées 1..n
    assert [s["lien"] for s in r["sources"]] == ["/operations/doc_01", "/reseau"]


def test_abstention_gardee_sans_source():
    r = _verifier({"suffisant": False, "phrases": [{"texte": "Les extraits ne suffisent pas.", "sources": []}]}, SOURCES)
    assert r["suffisant"] is False and r["phrases"][0]["texte"] == "Les extraits ne suffisent pas."


def test_rien_de_valide():
    r = _verifier({"suffisant": True, "phrases": [{"texte": "x", "sources": [7]}]}, SOURCES)
    assert r["sources"] == [] and "n'a pas pu" in r["phrases"][0]["texte"]


def test_valeurs_manquantes_filtrees():
    from plateforme.api.ia import _v
    assert [_v(x) for x in (None, float("nan"), "nan", " NaN ", "", "None")] == [None] * 6
    assert _v("Raphaël Glucksmann") == "Raphaël Glucksmann"


def test_question_recente_et_cle():
    from plateforme.api.ia import RECENT, _norm, cle_question
    assert RECENT.search(_norm("Résume l'opération la plus récente"))
    assert cle_question("Résume l'opération  la plus RÉCENTE ?") == cle_question("resume l operation la plus recente")


def test_dates_en_francais():
    assert _dates("Résume l'opération du 26 novembre") == ["2026-11-26"]

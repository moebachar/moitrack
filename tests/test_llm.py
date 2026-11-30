"""Tests des garde-fous du LLM (sans serveur : on vérifie la logique de vérification)."""
from moitrack.llm import RECIT_SCHEMA, verifier_citations


def test_invented_citation_is_rejected():
    ok = verifier_citations("Ils diffusent la même vidéo [post:123] et [post:456].", {"123", "456"})
    assert ok["valide"] and ok["citations"] == 2
    bad = verifier_citations("Ils diffusent la même vidéo [post:123] et [post:999].", {"123", "456"})
    assert not bad["valide"] and bad["invalides"] == ["post:999"]
    assert not verifier_citations("Aucune source citée.", {"123"})["valide"]   # sans citation : refusé


def test_recit_schema_is_closed():
    assert set(RECIT_SCHEMA["required"]) == set(RECIT_SCHEMA["properties"])

"""0.10.111 : les tests du pipeline écrits avant la règle AB (½A + ½B en strates 7 et 13) vérifient les bras B et C ;
la règle AB est coupée par défaut dans les tests et rallumée par ceux qui la vérifient (fixture `poster_ab`)."""
import pytest


@pytest.fixture(autouse=True)
def _sans_ab(monkeypatch):
    import alphabet_pipeline as ap
    monkeypatch.setattr(ap, "POSTER_AB", False)


@pytest.fixture
def poster_ab(monkeypatch):
    import alphabet_pipeline as ap
    monkeypatch.setattr(ap, "POSTER_AB", True)


@pytest.fixture(autouse=True)
def _compteur_mistral_temporaire(tmp_path, monkeypatch):
    """2026-12-04 : aucun test n'écrit dans le vrai compteur de dépense Mistral (registre/mistral-depense.jsonl)."""
    import garde_fournisseurs
    monkeypatch.setattr(garde_fournisseurs, "DEPENSE", tmp_path / "mistral-depense.jsonl")


@pytest.fixture(autouse=True)
def _sans_table_chronos3(tmp_path, monkeypatch):
    """2026-12-12 : la vraie table d'agitation Chronos-3 (registre/agitation-chronos3.json, écrite chaque nuit par le
    serveur) ne doit influencer aucun test ; les tests qui la vérifient posent leur propre table."""
    import seuils_prix
    monkeypatch.setattr(seuils_prix, "AGITATION_CHRONOS3", tmp_path / "absente-agitation-chronos3.json")
    seuils_prix._table_chronos3.cache_clear()
    yield
    vider = getattr(seuils_prix._table_chronos3, "cache_clear", None)   # un test peut l'avoir remplacée
    if vider:
        vider()

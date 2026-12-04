"""Garde des fournisseurs (2026-12-04) : Bedrock et OpenRouter coupés par défaut, API Mistral plafonnée au mois."""
from datetime import datetime, timezone

import pytest

import alphabet_modeles as am
import garde_fournisseurs as gf


@pytest.fixture(autouse=True)
def registre_temporaire(tmp_path, monkeypatch):
    monkeypatch.setattr(gf, "DEPENSE", tmp_path / "mistral-depense.jsonl")


def test_bedrock_et_openrouter_coupes_par_defaut():
    assert not gf.autorise("bedrock/global.anthropic.claude-sonnet-4-6", {})[0]
    assert gf.autorise("bedrock/x", {"ALPHABET_BEDROCK": "1"})[0]
    assert not gf.autorise("openrouter/openai/gpt-oss-120b", {})[0]
    assert gf.autorise("openrouter/openai/gpt-oss-120b", {"ALPHABET_OPENROUTER": "1"})[0]
    assert gf.autorise("azure_ai/gpt-5-mini", {})[0]
    assert gf.autorise("openai/mistral-large-4:cloud", {})[0]          # Mistral par une passerelle : non plafonné ici


def test_suite_sans_fournisseur_coupe():
    env = {"ALPHABET_LLM": "bedrock/b,azure_ai/gpt-5-mini,openai/glm-5.3:cloud", "OPENROUTER_API_KEY": "x"}
    assert am.suite_role("principal", env) == ["azure_ai/gpt-5-mini", "openai/glm-5.3:cloud"]


def test_adapter_refuse():
    with pytest.raises(PermissionError):
        am.adapter("bedrock/b", env={})


def test_plafond_mistral_mensuel():
    auj = datetime.now(timezone.utc)
    mois_suivant = datetime(auj.year + (auj.month == 12), auj.month % 12 + 1, 2, 8, tzinfo=timezone.utc)
    gf.noter_mistral(6.5)
    assert gf.autorise("mistral/mistral-small-latest", {})[0]
    gf.noter_mistral(0.6)
    ok, raison = gf.autorise("mistral/mistral-small-latest", {})
    assert not ok and "plafond" in raison
    assert gf.autorise("mistral/mistral-small-latest", {"MISTRAL_PLAFOND_MOIS": "7.5"})[0]
    assert gf.depense_mistral(mois_suivant) == 0.0                       # nouveau mois : compteur à zéro
    gf.noter_mistral(-1)
    gf.noter_mistral(None)
    assert round(gf.depense_mistral(), 2) == 7.1


def test_relais_des_briefs_saute_openrouter(monkeypatch):
    import brief
    monkeypatch.setenv("OPENROUTER_API_KEY", "x")
    monkeypatch.delenv("ALPHABET_OPENROUTER", raising=False)
    vus = []

    def appel(m, _):
        vus.append(m)
        return '{"ok": true}'
    _, modele = brief.appeler([{"role": "user", "content": "x"}],
                              relais=[("openrouter/openai/gpt-oss-120b", "OPENROUTER_API_KEY"), ("gemini/g", None)],
                              appel=appel)
    assert modele == "gemini/g" and vus == ["gemini/g"]


def test_cout_prudent_et_traceur():
    assert gf.cout_prudent(0.5, 10, 10) == 0.5
    assert abs(gf.cout_prudent(None, 1_000_000, 1_000_000) - 9.5) < 1e-9          # modèle inconnu : pas compté à 0
    import asyncio
    import litellm
    am.installer_traceur()

    async def un_appel():
        await litellm.acompletion(model="mistral/mistral-small-latest", mock_response="ok",
                                  messages=[{"role": "user", "content": "x"}])
        for _ in range(30):                               # le rappel de succès arrive un peu après, dans la même boucle
            if gf.depense_mistral() > 0:
                break
            await asyncio.sleep(0.1)
    asyncio.run(un_appel())
    assert gf.depense_mistral() > 0


def test_tenace_reverifie_a_chaque_appel(monkeypatch):
    import asyncio
    import alphabet_bot as ab
    llm = ab.LlmTenace("mistral/mistral-small-latest")
    gf.noter_mistral(7.2)                                 # plafond atteint après la construction
    with pytest.raises(PermissionError):
        asyncio.run(llm.invoke("x"))


def test_compteur_lignes_ajoutees_et_doublons():
    gf.noter_mistral(1.0)
    gf.noter_mistral(2.0)
    lignes = gf.DEPENSE.read_text().splitlines()
    assert len(lignes) == 2
    gf.DEPENSE.write_text("\n".join(lignes + [lignes[0], "illisible", '{"mois": "%s", "cout": NaN, "id": "n"}'
                                             % gf._periode()]) + "\n")   # ligne dupliquée par une fusion
    assert gf.depense_mistral() == 3.0


def test_secours_quand_plafond_atteint():
    import asyncio
    import alphabet_bot as ab
    gf.noter_mistral(7.2)
    llm = ab.LlmTenace("mistral/mistral-small-latest", secours=["azure_ai/x"])   # construction : pas de plantage
    vus = []

    class Faux:
        async def invoke(self, p, s=None):
            vus.append(p)
            return "réponse du secours"
    import alphabet_modeles as am
    orig = am.llm
    am.llm = lambda m, **k: Faux()
    try:
        assert asyncio.run(llm.invoke("x")) == "réponse du secours" and vus == ["x"]
    finally:
        am.llm = orig


def test_synthese_exa_adaptee_azure(monkeypatch):
    """2026-12-04 : le modèle de la synthèse Exa passe par l'adaptation (sinon 404 chez Azure)."""
    from forecasting_tools import SmartSearcher
    monkeypatch.setenv("AZURE_AI_API_BASE", "https://x.services.ai.azure.com/openai/v1")
    monkeypatch.setenv("AZURE_AI_API_KEY", "k")
    monkeypatch.setenv("EXA_API_KEY", "e")
    s = SmartSearcher(model=am.llm("azure_ai/gpt-5-mini", temperature=0), num_searches_to_run=1,
                      num_sites_per_search=6, use_advanced_filters=False)
    assert s.llm.model == "openai/gpt-5-mini"
    assert "x.services.ai.azure.com/openai/v1" in str(s.llm.litellm_kwargs)
    import inspect
    import alphabet_bot as ab
    assert "SmartSearcher(model=am.llm(m" in inspect.getsource(ab)


def test_recherche_generale_adaptee():
    import inspect
    import main
    import alphabet_bot as ab
    import alphabet_recherche as ar
    src = inspect.getsource(main)
    assert "model=_am.llm(model_name, temperature=0)" in src and "model=model_name," not in src
    assert "_ar.erreur_de_cle_exa(e) and ch._passer_seconde_cle()" in inspect.getsource(ab.AlphabetBot._run_research_brut)
    # un 404 du modèle de synthèse n'est pas une erreur de clé Exa : pas de bascule vers la seconde clé
    assert not ar.erreur_de_cle_exa(Exception("litellm.NotFoundError: NotFoundError: Azure_aiException - 404"))


def test_exa_exclut_la_foule_et_filtre_elargi():
    import alphabet_bot  # noqa: F401
    import alphabet_recherche as ar
    from forecasting_tools.ai_models.exa_searcher import ExaSearcher
    assert set(ar.PREVISION_FOULE) <= set(ExaSearcher.string_to_default_search_input("q").exclude_domains)
    for ph in ("Markets are pricing in a 70% probability per CME FedWatch.", "Bookies make him the 2/1 favourite.",
               "Contracts on the outcome trade at 41 cents.", "Le consensus des parieurs donne 60 %.",
               "Prices on the exchange imply a 63% chance."):
        assert ar.sans_foule(ph)[1] == 1, ph
    for ph in ("Polls show 52% support for the bill.", "The odds of a recession have risen, economists say.",
               "La cote de popularité du président est à 35 %."):
        assert ar.sans_foule(ph)[1] == 0, ph
    assert ar.sans_resultat("No search results found for the query: x") and not ar.sans_resultat("Texte réel.")
    assert not ar.erreur_de_cle_exa(Exception("429 Too Many Requests api.exa.ai"))


def test_filtre_foule_troisieme_relecture():
    import alphabet_recherche as ar
    for ph in ("Bettors give him a 70% chance.", "He is 1/5 to win.", "Odds were slashed from 10/1 to 4/1.",
               "He is +150 to win the title.", "Odds: Sinner 1.45.", "He is the odds-on favourite.",
               "Rate futures show a 90% probability of a December cut.", "Investors see a 70% chance of a hike.",
               "Le marché donne 60 % de chances au oui.", "Selon les cotes, il est favori à 1,50.",
               "Shares of 'Yes' were trading at 41 cents."):
        assert ar.sans_foule(ph)[1] == 1, ph
    for ph in ("Brent crude futures contracts traded at $78 a barrel.", "Wheat contracts traded at 540 cents a bushel.",
               "The court ruled 5/4 on the case.", "He won the match 6/4 6/3 on Sunday.", "Exa found 3 results."):
        assert ar.sans_foule(ph)[1] == 0, ph
    assert not ar.erreur_de_cle_exa(RuntimeError("recherche générale : aucun résultat"))
    assert not ar.erreur_de_cle_exa(Exception("400 Bad Request https://api.exa.ai/search"))
    assert ar.erreur_de_cle_exa(Exception("402 Payment Required api.exa.ai"))


def test_filtre_foule_quatrieme_relecture():
    import time
    import alphabet_recherche as ar
    for ph in ("Traders now see an 80% chance of a cut.", "Investors see roughly 70 percent odds of a hike.",
               "Bettors give him a 70% chance.", "Odds were slashed from 10/1 to 4/1."):
        assert ar.sans_foule(ph)[1] == 1, ph
    for ph in ("Selon les cotes de popularité, le président recule.", "Shares of Yes Bank rose 5%.",
               "Sports bettors wagered $1bn in Ohio last year.", "CME data showed open interest rising.",
               "His save rate went from 3/10 to 7/10."):
        assert ar.sans_foule(ph)[1] == 0, ph
    debut = time.monotonic()
    ar.sans_foule("1" * 50_000)
    assert time.monotonic() - debut < 2                    # pas de motif quadratique sur une longue suite de chiffres


def test_plan_keenable_d_abord(monkeypatch):
    import alphabet_bot as ab
    import alphabet_recherche as ar
    monkeypatch.setenv("ALPHABET_RECHERCHE_ORDRE", "exa,keenable,tinyfish,gdelt")   # variable du dépôt éventuelle
    monkeypatch.delenv("ALPHABET_RECHERCHE_ORDRE_PLAN", raising=False)
    b = ab.AlphabetBot.__new__(ab.AlphabetBot)
    b._chaine_ = None
    monkeypatch.setattr(ab.AlphabetBot, "_genre_chercheur", lambda self: ("smart_searcher", "smart-searcher/x"))
    assert b._chaine().ordre()[0] == "keenable" and "exa" in b._chaine().ordre()
    assert ar.ORDRE_PLAN.startswith("keenable,exa")

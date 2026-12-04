"""Garde des fournisseurs (2026-12-04) : Bedrock et OpenRouter coupés par défaut, API Mistral plafonnée à la semaine."""
from datetime import datetime, timezone

import pytest

import alphabet_modeles as am
import garde_fournisseurs as gf


@pytest.fixture(autouse=True)
def registre_temporaire(tmp_path, monkeypatch):
    monkeypatch.setattr(gf, "DEPENSE", tmp_path / "mistral-depense.json")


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


def test_plafond_mistral_hebdomadaire():
    lundi = datetime(2026, 12, 7, 8, tzinfo=timezone.utc)
    gf.noter_mistral(6.5)
    assert gf.autorise("mistral/mistral-small-latest", {})[0]
    gf.noter_mistral(0.6)
    ok, raison = gf.autorise("mistral/mistral-small-latest", {})
    assert not ok and "plafond" in raison
    assert gf.autorise("mistral/mistral-small-latest", {"MISTRAL_PLAFOND_SEMAINE": "7.5"})[0]
    assert gf.depense_mistral(lundi) == 0.0                              # nouvelle semaine : compteur à zéro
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

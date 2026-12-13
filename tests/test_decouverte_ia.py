import json
from datetime import date

import decouverte_ia as dia


def _appel(reponses):
    vus = []

    def appel(modele, messages, env):
        vus.append(modele)
        r = reponses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r, 100, 20
    return appel, vus


def test_ordre_selon_cles():
    env = {"AZURE_AI_API_KEY": "k", "GEMINI_API_KEY": "g", "FANTASY_API_KEY": "f"}
    assert dia.ordre_modeles(env) == ["azure_ai/gpt-5-mini", "passerelle/qwen3.8:27b"]       # OVH sans clé : sauté
    env["OVH_AI_ENDPOINTS_ACCESS_TOKEN"] = "o"
    assert dia.ordre_modeles(env)[1].startswith("ovh/")
    assert dia.ordre_modeles({}) == []
    env["ANTHROPIC_API_KEY"] = "a"                    # 2026-12-13 : Haiku après OVH ; Qwen gratuit en dernier, plus de Gemini
    assert dia.ordre_modeles(env) == ["azure_ai/gpt-5-mini", "ovh/gpt-oss-120b", "anthropic/claude-haiku-5-5",
                                      "passerelle/qwen3.8:27b"]


def test_bascule_sur_le_suivant(monkeypatch):
    monkeypatch.setenv("AZURE_AI_API_KEY", "k")
    monkeypatch.setenv("FANTASY_API_KEY", "f")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OVH_AI_ENDPOINTS_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("DECOUVERTE_MODELES", raising=False)
    appel, vus = _appel([RuntimeError("quota"), '{"ok": 1}'])
    c = dia.Compteur()
    assert dia.demander([], c, appel) == {"ok": 1}
    assert vus == ["azure_ai/gpt-5-mini", "passerelle/qwen3.8:27b"] and c.appels == 2


def test_candidats_question(monkeypatch):
    monkeypatch.setenv("AZURE_AI_API_KEY", "k")
    monkeypatch.delenv("DECOUVERTE_MODELES", raising=False)
    prop = json.dumps({"sources": [{"site": "https://www.knesset.gov.il", "type": "officiel", "pourquoi": "parlement"},
                                   {"site": "polymarket.com", "pourquoi": "cotes"},
                                   {"site": "deja.org"}, {"site": "sansflux.org"}],
                       "recherches": ["Eisenkot party polls"]})
    note = json.dumps({"notes": [{"site": "knesset.gov.il", "note": 3, "pourquoi": "vote de confiance"},
                                 {"site": "timesofisrael.com", "note": 1, "pourquoi": "généraliste"},
                                 {"site": "israelpolls.net", "note": 2, "pourquoi": "sondages"}]})
    appel, _ = _appel([prop, note])
    chercher = lambda r, j: {"resultats": [{"domaine": "timesofisrael.com"}, {"domaine": "israelpolls.net"},   # noqa: E731
                                           {"domaine": "israelpolls.net"}]}
    flux = {"knesset.gov.il": ("https://knesset.gov.il/rss", [{"titre": "Plenum vote", "lien": "https://k/1", "jour": "2026-12-04"}]),
            "timesofisrael.com": ("https://t/rss", [{"titre": "News", "lien": "https://t/1", "jour": "2026-12-04"}]),
            "israelpolls.net": ("https://p/rss", [{"titre": "Poll", "lien": "https://p/1", "jour": "2026-12-03"},
                                                 {"titre": "Vieux", "lien": "https://p/2", "jour": "2026-01-01"}])}
    q = {"titre": "Will Gadi Eisenkot be Prime Minister of Israel on December 31, 2026?", "fin": "2026-12-31"}
    out = dia.candidats_question(None, q, {"deja.org"}, date(2026, 12, 6), dia.Compteur(), appel, chercher,
                                 lambda client, d: flux.get(d))
    assert [x["domaine"] for x in out] == ["knesset.gov.il", "israelpolls.net"]      # note ≥ 2, paris et déjà suivi écartés
    assert out[0]["note_ia"] == 3 and out[0]["pourquoi"].startswith("IA 3/3") and out[0]["origine"] == "IA"
    assert out[1]["origine"] == "Keenable" and out[1]["recents"] == 1                 # titre trop vieux écarté


def test_sans_ia_rien():
    c = dia.Compteur()
    assert dia.demander([], c, lambda *a: ("", 0, 0), env={}) is None and c.appels == 0


def test_principal_rotation(tmp_path, monkeypatch):
    import decouverte_sources as ds
    import recherche_index as ri
    c = ri.ouvrir(tmp_path / "i.sqlite")
    monkeypatch.setattr(ri, "ouvrir", lambda *a: c)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "registre").mkdir()
    qs = [f"Will Country{k} hold an election before 2027?" for k in range(13)]
    (tmp_path / "registre" / "questions-acteurs.jsonl").write_text("".join(json.dumps({"titre": q}) + "\n" for q in qs))
    for nom in ("PROPOSEES", "AJOUTEES", "ROTATION"):
        monkeypatch.setattr(ds, nom, tmp_path / f"{nom}.json")
    monkeypatch.setenv("AZURE_AI_API_KEY", "k")
    monkeypatch.delenv("DECOUVERTE_MODELES", raising=False)
    vues = []

    def faux(client, q, deja, auj, compteur, *a, **k):
        vues.append(q["titre"])
        compteur.modeles["azure_ai/gpt-5-mini"] += 1
        return [{"id": "x.org", "domaine": "x.org", "flux": "f", "note_ia": 2, "questions_couvertes": 1, "parlants": None,
                 "statut": "proposee"}] if not deja - {""} - {"x.org"} and "x.org" not in deja else []
    monkeypatch.setattr(dia, "candidats_question", faux)
    r = ds.principal(client=object(), aujourdhui=date(2026, 12, 6))
    assert r["mode"] == "IA" and r["questions_examinees"] == ds.MAX_QUESTIONS and r["nouvelles_propositions"] == 1
    premiers = set(vues)
    vues.clear()
    ds.principal(client=object(), aujourdhui=date(2026, 12, 7))
    assert set(qs) - premiers <= set(vues)                          # le lendemain : les jamais examinées d'abord


def test_decompte_etapes(monkeypatch):
    monkeypatch.setenv("AZURE_AI_API_KEY", "k")
    monkeypatch.delenv("DECOUVERTE_MODELES", raising=False)
    prop = json.dumps({"sources": [{"site": "a.org"}, {"site": "polymarket.com"}, {"site": "deja.org"}, {"site": "b.org"},
                                   {"site": "c.org"}], "recherches": []})
    note = json.dumps({"notes": [{"site": "a.org", "note": 1}]})
    appel, _ = _appel([prop, note])
    flux = {"a.org": ("f", [{"titre": "x", "lien": "l", "jour": "2026-12-05"}]),
            "c.org": ("f", [{"titre": "x", "lien": "l", "jour": "2025-01-01"}])}
    c = dia.Compteur()
    dia.candidats_question(None, {"titre": "Q"}, {"deja.org"}, date(2026, 12, 6), c, appel, lambda r, j: {},
                           lambda client, d: flux.get(d))
    assert dict(c.etapes) == {"proposes_ia": 5, "paris_ecartes": 1, "deja_suivis_ia": 1, "sans_flux_ia": 1,
                              "sans_titre_recent_ia": 1, "juges": 1, "note_1": 1}

"""Alarme de nuisance (preenregistrements/alarme-nuisance.md) : étapes, sens de la perte, seuil, signalement unique."""
import json

import alarme_nuisance as an


def t(q, pa, pp, pb, pj, brique=None, annulee=False):
    return {"question_id": q, "p_A": pa, "p_pipeline": pp, "p_brique": pb, "p_avant_juge": pj, "brique": brique,
            "brique_annulee": annulee}


def test_etapes_seulement_si_la_probabilite_change():
    assert an.etapes(t("1", .5, .5, .5, .5)) == []
    e = an.etapes(t("1", .5, .6, .8, .7, brique="seuils"))
    assert e == [("pipeline", .5, .6), ("brique:seuils", .6, .8), ("contradicteur_garde_fou", .8, .7)]
    assert an.etapes(t("1", .5, .5, .5, .5, brique="seuils", annulee=True)) == []


def test_brique_nuisible_repetee_declenche_l_alarme():
    traces = [t(str(i), .5, .5, .99, .99, brique="seuils") for i in range(40)]
    out = an.calculer(traces, {str(i): 0 for i in range(40)})          # la brique dit 99 %, c'est non à chaque fois
    s = out["brique:seuils"]
    assert s["questions"] == 40 and s["perte_cumulee_points"] > 0 and s["alarme"]


def test_brique_utile_ne_declenche_rien_et_derniere_ligne_compte():
    traces = [t(str(i), .5, .5, .9, .9, brique="seuils") for i in range(40)] + [t("0", .5, .5, .5, .5)]
    out = an.calculer(traces, {str(i): 1 for i in range(40)})
    assert not out["brique:seuils"]["alarme"] and out["brique:seuils"]["questions"] == 39
    assert out["brique:seuils"]["perte_cumulee_points"] < 0


def test_signalement_une_seule_fois(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    reg = tmp_path / "registre"
    reg.mkdir()
    (reg / "trace-questions.jsonl").write_text("".join(json.dumps(t(str(i), .5, .5, .99, .99, brique="seuils")) + "\n"
                                                       for i in range(40)), encoding="utf-8")
    (reg / "issues.jsonl").write_text("".join(json.dumps({"question_id": str(i), "issue": 0}) + "\n" for i in range(40)),
                                      encoding="utf-8")
    an.principal(reg)
    assert "brique:seuils" in (tmp_path / "alarmes-nouvelles.txt").read_text(encoding="utf-8")
    an.principal(reg)
    assert (tmp_path / "alarmes-nouvelles.txt").read_text(encoding="utf-8") == ""

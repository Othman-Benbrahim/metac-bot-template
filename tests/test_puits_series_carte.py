import asyncio
from datetime import date

import alphabet_puits as P


def test_fossiles_russes_borne_a_la_date(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "registre" / "reserve").mkdir(parents=True)
    (tmp_path / "registre" / "reserve" / "crea.csv").write_text(
        "serie,jour,valeur\neur_total,2023-01-01,10\neur_total,2023-01-05,20\neur_oil,2023-01-01,7000000\n")
    r = asyncio.run(P.fossiles_russes("total", avant=date(2023, 1, 4)))
    assert [p["date"] for p in r["points"]] == ["2023-01-01"]           # publié avec 2 jours de retard
    assert asyncio.run(P.fossiles_russes("oil"))["points"][0]["valeur"] == 7.0      # millions d'euros


def test_acled_absent_hors_serveur(monkeypatch, tmp_path):
    monkeypatch.setitem(P.CATALOGUE["acled_pays"], "fichier", str(tmp_path / "absent.csv"))
    assert "acled_pays" not in P.catalogue_texte({})
    (tmp_path / "absent.csv").write_text("pays,semaine,violence,manifestations,morts\n")
    assert "acled_pays" in P.catalogue_texte({})


def test_conteneurs_retard(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "registre" / "reserve").mkdir(parents=True)
    (tmp_path / "registre" / "reserve" / "conteneurs_sg.csv").write_text(
        "serie,jour,valeur\nteu_SG,2026-09-01,3800\nteu_SG,2026-10-01,3960\n")
    r = asyncio.run(P.conteneurs_singapour(avant=date(2026, 11, 15)))
    assert [p["date"] for p in r["points"]] == ["2026-09-01"]


def test_natures_flux_et_acled_lecture(tmp_path, monkeypatch):
    for s in ("fossiles_russes", "acled_pays", "conteneurs_singapour"):
        assert P.CATALOGUE[s]["nature"] == "flux"
    import adaptateurs_sources_acled as aa
    f = tmp_path / "series.csv"
    f.write_text("pays,semaine,violence,manifestations,morts\nSouth Sudan,2026-01-03,2,1,5\nSudan,2026-01-03,3,0,4\n")
    monkeypatch.setattr(aa, "FICHIER", f)
    r = asyncio.run(P.acled_pays(["Sudan", "South Sudan"], "fatalities"))
    assert r["points"] == [{"date": "2026-01-03", "valeur": 9.0}]
    assert asyncio.run(P.acled_pays("Sudan", "inconnue"))["points"] == []


def test_acled_derniers_fichiers(tmp_path):
    import collecte_acled as ca
    for n in ("Africa_aggregated_data_up_to_week_of-2026-11-21.xlsx", "Africa_aggregated_data_up_to_week_of-2026-11-28.xlsx",
              "Middle-East_aggregated_data_up_to_week_of-2026-11-28_0.xlsx"):
        (tmp_path / n).write_text("x")
    assert [f.name for f in ca.derniers_fichiers(tmp_path)] == [
        "Africa_aggregated_data_up_to_week_of-2026-11-28.xlsx", "Middle-East_aggregated_data_up_to_week_of-2026-11-28_0.xlsx"]

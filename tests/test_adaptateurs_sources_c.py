"""Adaptateurs du lot C (2026-12-03) : séries lues dans un registre fabriqué, sans réseau."""
from pathlib import Path

import adaptateurs as ad
import adaptateurs_sources_c  # noqa: F401  (inscrit ses adaptateurs)


def _reg(tmp_path: Path) -> Path:
    (tmp_path / "justsecurity").mkdir()
    (tmp_path / "cyber-kev.csv").write_text("cve,date_ajout,editeur,rancongiciel\nA,2026-11-01,X,oui\nB,2026-11-01,Y,non\nC,2026-11-03,Z,non\n", encoding="utf-8")
    (tmp_path / "cyber-nvd-mois.csv").write_text("mois,publiees,critiques\n2026-01,10,2\n2026-02,12,\n2999-01,99,9\n", encoding="utf-8")
    (tmp_path / "rougeole-cdc.csv").write_text("jour,total\n2026-11-12,5412\n2026-11-19,5838\n", encoding="utf-8")
    (tmp_path / "era5land-points.csv").write_text("point,jour,tmax,sol_0_7,sol_7_28,pluie_mm\niowa,2026-01-01,1.5,,,0.2\npampa,2026-01-01,30,,,0\n", encoding="utf-8")
    (tmp_path / "justsecurity" / "proces.csv").write_text("affaire,depot,famille\na,2026-01-05,bloque\nb,2026-01-20,clos\nc,2026-03-02,bloque\n", encoding="utf-8")
    return tmp_path


def test_cyber_kev(tmp_path):
    s = dict(ad.lire("cyber_kev", _reg(tmp_path)))
    assert s["2026-11-01"] == 2 and s["2026-11-02"] == 0 and s["2026-11-03"] == 1
    assert dict(ad.lire("cyber_kev:rancongiciel", tmp_path))["2026-11-01"] == 1


def test_cyber_nvd_omet_le_mois_en_cours_et_les_vides(tmp_path):
    _reg(tmp_path)
    assert ad.lire("cyber_nvd", tmp_path) == [("2026-01-01", 10.0), ("2026-02-01", 12.0)]
    assert ad.lire("cyber_nvd:critiques", tmp_path) == [("2026-01-01", 2.0)]


def test_rougeole_et_era5(tmp_path):
    _reg(tmp_path)
    assert ad.lire("rougeole", tmp_path)[-1] == ("2026-11-19", 5838.0)
    assert ad.lire("era5:iowa", tmp_path) == [("2026-01-01", 1.5)]
    assert ad.lire("era5:iowa:pluie_mm", tmp_path) == [("2026-01-01", 0.2)]
    assert ad.lire("era5:iowa:sol_0_7", tmp_path) == []


def test_proces_mois_continus(tmp_path):
    s = ad.lire("proces", _reg(tmp_path))
    assert s[:3] == [("2026-01-01", 2.0), ("2026-02-01", 0.0), ("2026-03-01", 1.0)]
    assert ad.lire("proces:bloque", tmp_path)[:3] == [("2026-01-01", 1.0), ("2026-02-01", 0.0), ("2026-03-01", 1.0)]


def test_ooni_asie_centrale_omet_les_mois_peu_mesures(tmp_path):
    (tmp_path / "zenodo" / "24097295").mkdir(parents=True)
    (tmp_path / "zenodo" / "24097295" / "blocking_country_month.csv").write_text(
        "country,month,tested,confirmed,probable,unverifiable,blocked_share\n"
        "KZ,2026-01,7,0,0,0,0.5\nKZ,2026-02,600,3,0,0,0.05\nUZ,2026-02,600,0,0,0,0.0\n", encoding="utf-8")
    assert ad.lire("ooni_asie_centrale:KZ", tmp_path) == [("2026-02-01", 5.0)]


def test_flotte_fantome_jusqu_a_la_mise_a_jour(tmp_path):
    (tmp_path / "zenodo" / "21068580").mkdir(parents=True)
    (tmp_path / "zenodo" / "21068580" / "jeu.csv").write_text(
        "Actions,\nLast updated on: 22.03.2026.,\nNo.,Date,Name,result,sanctioned by EU\n"
        "1,14.01.2026,A,Still seized,yes\n2,20.01.2026,B,Allowed to continue,no\nLegend: x,\n", encoding="utf-8")
    assert ad.lire("flotte_fantome", tmp_path) == [("2026-01-01", 2.0), ("2026-02-01", 0.0), ("2026-03-01", 0.0)]
    assert ad.lire("flotte_fantome:saisis", tmp_path)[0] == ("2026-01-01", 1.0)


def test_flotte_fantome_reunit_les_deux_releves_sans_double_compte(tmp_path):
    (tmp_path / "zenodo" / "21068580").mkdir(parents=True)
    (tmp_path / "zenodo" / "24800401").mkdir(parents=True)
    (tmp_path / "zenodo" / "21068580" / "b.csv").write_text(
        "Actions,\nLast updated on: 22.02.2026.,\nNo.,Date,Name,result,sanctioned by EU\n"
        "1,14.01.2026,Eagle S,Still seized,yes\n2,20.02.2026,Kiwala,Allowed to continue,no\n", encoding="utf-8")
    (tmp_path / "zenodo" / "24800401" / "t.csv").write_text(
        "Case ID,Date,Vessel,Status,Outcome type (coded),Sanctions at time of event (coded),Outcome (as of 3 Mar 2026)\n"
        "SF-1,2025-12-30,Eagle S,Ongoing,Pending,Listed only after the event,x\n"
        "SF-2,2026-03-02,Sun,Closed,Fine and release,Listed before the event,y\n", encoding="utf-8")
    s = dict(ad.lire("flotte_fantome", tmp_path))
    assert s == {"2025-12-01": 1.0, "2026-01-01": 0.0, "2026-02-01": 1.0, "2026-03-01": 1.0}
    assert dict(ad.lire("flotte_fantome:sanctionnes", tmp_path)) == {"2026-03-01": 1.0}


def test_uscinski(tmp_path):
    d = tmp_path / "osf-kys8z"
    d.mkdir()
    (d / "Conspiracy Thinking.csv").write_text("year,xaxis,mean,lower,upper,n\n2020,7.8,3.0,0,0,1\n2020,8,3.2,0,0,1\n2012,1,3.18,0,0,1\n")
    (d / "Conspirators.csv").write_text("year,estimate,lower,upper,group,n\n2012,0.1244,0,0,Freemasons,1\n2016,0.219,0,0,Freemasons,1\n")
    (d / "Cross-National.csv").write_text("year,estimate,lower,upper,ct,country,group,n\n2016,0.27,0,0,Control World,Poland,1,\n")
    assert ad.lire("uscinski:pensee", tmp_path) == [("2012-07-01", 3.18), ("2020-07-01", 3.1)]
    assert ad.lire("uscinski:groupes:Freemasons", tmp_path)[-1] == ("2016-07-01", 21.9)
    assert ad.lire("uscinski:europe:Control World:Poland", tmp_path) == [("2016-07-01", 27.0)]


def test_meteo_prevue_prend_la_moyenne_era5(tmp_path):
    """2026-12-04 : GHCN ne publie plus ; la référence de meteo_prevue vient d'ERA5-Land (tmoy) s'il y a 2 ans."""
    from datetime import date, timedelta
    import adaptateurs as ad
    d0 = date(2024, 1, 1)
    lignes = ["point,jour,tmax,sol_0_7,sol_7_28,pluie_mm,tmoy"]
    lignes += [f"delhi,{d0 + timedelta(days=i)},,,,,20" for i in range(800)]
    (tmp_path / "era5land-points.csv").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    (tmp_path / "meteo-points.csv").write_text("point,jour,t_moy\n", encoding="utf-8")
    run = str(d0 + timedelta(days=799))
    j = str(d0 + timedelta(days=800))
    (tmp_path / "gfs-previsions.csv").write_text(f"run,point,jour,echeance,t_moy\n{run},delhi,{j},1,23\n", encoding="utf-8")
    s = ad.meteo_prevue(tmp_path, "delhi")
    assert s and abs(s[-1][1] - 3.0) < 1e-6

import adaptateurs as ad


def test_reserve_et_ioda_coupures(tmp_path):
    (tmp_path / "reserve").mkdir()
    (tmp_path / "reserve" / "conteneurs_sg.csv").write_text("serie,jour,valeur\nteu_SG,2019-01-01,3100\nteu_SG,2019-02-01,2900\n")
    assert ad.lire("reserve:conteneurs_sg:teu_SG", tmp_path) == [("2019-01-01", 3100.0), ("2019-02-01", 2900.0)]
    lignes = ["serie,jour,valeur"] + [f"bgp:UA,2022-01-{d:02d},100" for d in range(1, 9)] + ["bgp:UA,2022-01-09,50"]
    lignes += [f"bgp:IR,2022-01-{d:02d},10" for d in range(1, 10)]
    (tmp_path / "reserve" / "ioda.csv").write_text("\n".join(lignes) + "\n")
    s = dict(ad.lire("ioda_coupures", tmp_path))
    assert s["2022-01-09"] == 1.0 and s["2022-01-08"] == 0.0
    assert dict(ad.lire("ioda_coupures:IR", tmp_path))["2022-01-09"] == 0.0

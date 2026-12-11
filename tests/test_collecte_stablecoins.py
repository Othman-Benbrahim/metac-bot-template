import collecte_stablecoins as cs


def test_lecture_defillama():
    d = [{"date": "1733788800", "totalCirculatingUSD": {"peggedUSD": 2.1e11}},
         {"date": "1733875200", "totalCirculating": {"peggedUSD": 2.2e11}},
         {"date": "x"}]
    assert cs.lignes(d) == [{"jour": "2024-12-10", "offre_usd": 2.1e11}, {"jour": "2024-12-11", "offre_usd": 2.2e11}]
    assert cs.lignes({"erreur": 1}) == []

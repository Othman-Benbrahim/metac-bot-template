import json

import numpy as np

import ecosystemes as ec
import micro_hypotheses as mh


def test_bh():
    assert mh.bh([0.001, 0.02, 0.03, 0.5]) == [True, True, True, False]
    assert mh.bh([0.2, 0.3]) == [False, False]


def test_r_retard_periodes():
    rng = np.random.default_rng(1)
    x = rng.normal(size=400)
    y = np.roll(x, 2) + 0.1 * rng.normal(size=400)          # y(t) ≈ x(t − 2)
    an = ["2015"] * 200 + ["2024"] * 200
    r_d, n_d = mh.r_retard(an, x, y, 2, "d")
    r_c, n_c = mh.r_retard(an, x, y, 2, "c")
    assert r_d > 0.9 and r_c > 0.9 and n_d == 198 and n_c == 198
    assert mh.p_de(0.5, 100, True) < 1e-5 and mh.p_de(0.1, 10, False) == 1.0


def test_tester_trouve_le_lien_et_rejette_le_bruit():
    rng = np.random.default_rng(2)
    x = rng.normal(size=300)
    an = ["2016"] * 150 + ["2024"] * 150

    class S:
        def paire(self, a, b):
            y = np.roll(x, 1) * 0.8 + 0.6 * rng.normal(size=300) if b == "lie" else rng.normal(size=300)
            return an, x, y, "mois"
    H = [{"de": "a", "vers": "lie"}] + [{"de": "a", "vers": f"bruit{i}"} for i in range(50)]
    mh.tester(S(), H)
    assert H[0]["tient"] and H[0]["k"] == 1 and H[0]["sens"] == "+"
    assert sum(h["tient"] for h in H[1:]) <= 2


def test_appliquer_automatique(tmp_path):
    out = {"t": {"compartiments": [{"id": "a"}, {"id": "b"}, {"id": "c"}],
                 "relations": [{"de": "a", "vers": "b", "statut": "a_verifier"}, {"de": "b", "vers": "c", "statut": "verifie"}]}}
    f = tmp_path / "auto.json"
    f.write_text(json.dumps({"statuts": {"t:a>b": {"statut": "conteste", "note": "mesure"}, "t:b>c": {"statut": "conteste"}},
                             "ombre": [{"de": "t:c", "vers": "t:a", "effet": "-", "delai": "30 jours"},
                                       {"de": "t:a", "vers": "u:x"}]}))
    ec.appliquer_automatique(out, f)
    R = out["t"]["relations"]
    assert R[0]["statut"] == "conteste" and R[0]["verification"] == "mesure"
    assert R[1]["statut"] == "verifie"                        # statut posé par l'auteur : jamais touché
    assert R[2]["statut"] == "ombre" and R[2]["de"] == "c" and len(R) == 3   # entre fiches : non injecté
    assert ec.valider({"theme": "t", **out["t"]}) is not None


def test_filtres_angles_morts():
    assert mh.meme_nature("fred:DGS10", "fred:DFF") and mh.meme_nature("meteo:delhi", "era5:pendjab")
    assert not mh.meme_nature("fred:DHHNGSP", "meteo:houston")


def test_serie_plus_ancienne_quand_la_premiere_est_trop_recente(monkeypatch):
    import micro_hypotheses as mh
    import calibrer as cb
    rec = [(f"2026-{m:02d}-01", float(m)) for m in range(1, 13)] * 3
    vieille = [(f"{2010 + i // 12}-{i % 12 + 1:02d}-01", float(i)) for i in range(120)]
    series = {"recente": sorted(rec), "vieille": vieille}
    monkeypatch.setattr(mh.ad, "lire", lambda a, reg: series[a])
    monkeypatch.setattr(cb, "premiere_serie", lambda n, reg: ("recente", series["recente"]))
    n = {"x": {"traces": [{"adaptateur": "recente"}, {"adaptateur": "vieille"}]}}
    assert mh.Series(n, mh.Path("registre")).s["x"][0] == "vieille"


def test_filtres_du_14_decembre():
    import micro_hypotheses as m
    assert m.meme_quantite("portwatch_long:ormuz:navires", "portwatch_long:ormuz:petroliers")
    assert m.meme_quantite("gestes:UKR:RUS", "gestes:RUS:UKR")
    assert m.meme_quantite("bis_taux:XM", "fred:ECBDFR")
    assert m.meme_quantite("fred:CPIAUCSL:var12", "fred:CPIAUCSL")
    assert m.meme_quantite("climat:berlin", "meteo:berlin")
    assert not m.meme_quantite("bis_taux:XM", "fred:DFF")
    assert not m.meme_quantite("fred:DCOILBRENTEU", "fred:T10YIE")
    assert not m.meme_quantite("gestes:ISR:IRN", "gestes:IRN:LBN")
    assert not m.meme_quantite("gestes:ISR:IRN", "gestes:ISR:LBN")
    assert not m.meme_quantite("wdi:FRA:CC", "wdi:FRA:VA")
    assert m.meme_quantite("portwatch:taiwan:navires", "portwatch_long:taiwan:navires")
    assert m.meme_quantite("portwatch:panama:porte_conteneurs", "portwatch_long:panama:navires")
    assert m.verifier({"url": "pas une adresse"})["rejetee"] == "pas d'adresse"


def test_chercheur_passe_par_keenable(monkeypatch):
    import micro_hypotheses as m
    import puits_grises as pg
    monkeypatch.setattr(pg, "chercher_puits", lambda *a, **k: {"statut": "propose", "serie": "S", "url": "https://x.org/s",
                                                                "domaine": "x.org", "debut": "2001", "pas": "mois",
                                                                "acces": "libre"})
    r = m.chercheur("a:b", {"nom": "B"}, None)
    assert r["par"] == "keenable" and r["url"] == "https://x.org/s" and r["certitude"] == "moyenne"
    monkeypatch.setattr(pg, "chercher_puits", lambda *a, **k: {"statut": "introuvable", "raison": "aucun résultat"})
    monkeypatch.setattr(m, "memoire", lambda *a, **k: {"serie": "M", "url": "", "certitude": "faible"})
    r = m.chercheur("a:b", {"nom": "B"}, None)
    assert r["par"] == "memoire" and r["recherche"] == "aucun résultat"

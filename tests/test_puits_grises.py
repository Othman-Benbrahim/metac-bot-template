import json

import puits_grises as pg


class FauxS:
    def __init__(self, s):
        self.s = s


ANC = [(f"2015-{m:02d}-01", 1.0) for m in range(1, 13)]
REC = [(f"2026-{m:02d}-01", 1.0) for m in range(1, 13)]
AN = [(f"{y}-01-01", 1.0) for y in range(2000, 2026)]


def test_causes_actualite():
    S = FauxS({"a:x": ("s1", ANC), "a:y": ("s2", REC)})
    lot = {"lignes": [{"couleur": "gris", "raison": "pas encore de gabarit", "de": "a:x"},
                      {"couleur": "gris", "raison": "série plus ancienne cherchée ; testable le 2027-05-14", "de": "a:x", "vers": "a:y"},
                      {"couleur": "gris", "raison": "pas de période commune", "de": "a:x", "vers": "a:z"},
                      {"couleur": "rouge", "de": "a:x", "vers": "a:y"}]}
    E = pg.causes_actualite(lot, S)
    assert [e["cause"] for e in E] == ["gabarit", "recente", "sans_serie"]
    assert pg.ressources(E) == {"a:y": 1, "a:z": 1}


def test_causes_bourse():
    S = FauxS({"a:x": ("s1", ANC), "a:y": ("s2", REC), "a:w": ("s3", AN)})
    lot = {"gris_sources": {"s1": {"n": 2, "compartiment": "a:x"}, "s2": {"n": 3, "compartiment": "a:y"},
                            "s3": {"n": 1, "compartiment": "a:w"}}}
    E = pg.causes_bourse(lot, S)
    assert sorted(e["cause"] for e in E) == ["a_retester"] * 2 + ["annuelle"] + ["recente"] * 3
    assert pg.ressources(E) == {"a:y": 3}


def test_chercher_puits_choisit_dans_la_liste():
    res = {"resultats": [{"titre": "Série", "url": "https://ex.org/data", "domaine": "ex.org"},
                         {"titre": "Pari", "url": "https://polymarket.com/x", "domaine": "polymarket.com"}]}
    ok = pg.chercher_puits("a:y", {"nom": "Y"}, None, "2026-12-14", chercher=lambda q, j: res,
                           demander=lambda m, c: {"choix": 1, "serie": "S", "debut": "2010", "pas": "mois", "acces": "libre"},
                           verifier=lambda u: None)
    assert ok["statut"] == "propose" and ok["url"] == "https://ex.org/data"
    # la foule est retirée avant le modèle : le numéro 2 n'existe plus
    hors = pg.chercher_puits("a:y", {"nom": "Y"}, None, "2026-12-14", chercher=lambda q, j: res,
                             demander=lambda m, c: {"choix": 2}, verifier=lambda u: None)
    assert hors["statut"] == "introuvable"
    pay = pg.chercher_puits("a:y", {"nom": "Y"}, None, "2026-12-14", chercher=lambda q, j: res,
                            demander=lambda m, c: {"choix": 1, "debut": "2010", "acces": "payant"}, verifier=lambda u: None)
    assert pay["statut"] == "ecarte"
    rob = pg.chercher_puits("a:y", {"nom": "Y"}, None, "2026-12-14", chercher=lambda q, j: res,
                            demander=lambda m, c: {"choix": 1, "debut": "2010", "acces": "libre"},
                            verifier=lambda u: "refus robots.txt")
    assert rob["statut"] == "ecarte" and rob["raison"] == "refus robots.txt"


def test_principal_une_seule_fois(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "registre/hypotheses-actualite").mkdir(parents=True)
    (tmp_path / "registre/micro-boursieres").mkdir(parents=True)
    (tmp_path / "registre/hypotheses-actualite/lot-2026-12-11.json").write_text(json.dumps(
        {"date": "2026-12-11", "lignes": [{"couleur": "gris", "raison": "série trop récente", "de": "a:x", "vers": "a:y"}]}))
    monkeypatch.setattr(pg.ec, "assembler", lambda x: {"noeuds": [{"id": "a:x", "nom": "X"}, {"id": "a:y", "nom": "Y"}]})
    monkeypatch.setattr(pg.ec, "charger", lambda *a, **k: None)
    monkeypatch.setattr(pg.mh, "Series", lambda n, r: FauxS({"a:x": ("s1", ANC), "a:y": ("s2", REC)}))
    import decouverte_ia as dia
    monkeypatch.setattr(dia, "Compteur", lambda: None)
    appels = []
    kw = dict(chercher=lambda q, j: appels.append(q) or {"resultats": [{"titre": "T", "url": "https://ex.org", "domaine": "ex.org"}]},
              demander=lambda m, c: {"choix": 1, "serie": "S", "debut": "2010", "pas": "mois", "acces": "libre"},
              verifier=lambda u: None)
    from datetime import date
    R = pg.principal(auj=date(2026, 12, 13), **kw)
    assert R["proposees"] == {"actualite": 1}
    f = tmp_path / "registre/hypotheses-actualite/ressources-2026-12-13.txt"
    assert "Y (a:y)" in f.read_text() and "ton accord suffit" in f.read_text()
    n = len(appels)
    R2 = pg.principal(auj=date(2026, 12, 20), **kw)
    assert R2["cherchees"] == 0 and len(appels) == n          # pas de doublon


def test_verifier_adresse_jamais_d_exception(monkeypatch):
    import politesse
    monkeypatch.setattr(politesse, "autorise", lambda c, u: (_ for _ in ()).throw(RuntimeError("x")))
    assert pg.verifier_adresse("https://ex.org").startswith("injoignable")
    import httpx
    httpx.Client(headers={"User-Agent": "alphabet-situationnel-bot (public data series search)"}).close()  # ASCII

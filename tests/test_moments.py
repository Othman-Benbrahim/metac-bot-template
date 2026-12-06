from datetime import date

import calendrier_echeances as ce
import moments as mo


def test_correspond_regle_inchangee():
    el = {"type": "élection", "mots": ["2027 Kenyan general election"]}
    assert ce.correspond("Will Ruto win the Kenyan election?", el)
    assert not ce.correspond("Will the general election be held?", el)      # mots génériques ignorés
    fed = {"type": "banque centrale", "mots": ["Federal Reserve", "Fed"]}
    assert ce.correspond("Will the Fed cut rates in March?", fed)
    assert not ce.correspond("Will Bitcoin reach 100k?", fed)


def test_construire_sources_et_familles():
    M = mo.construire(date(2027, 1, 1), date(2027, 7, 31))
    bce = [m for m in M if "BCE" in m["evenement"]]
    assert [m["date"] for m in bce][:2] == ["2027-02-04", "2027-03-18"]
    assert all(m["famille"] == "Banque centrale" and m["certitude"] == "fixe" and m["page"].startswith("https://") for m in bce)
    assert any(m["famille"] == "Justice" and m["certitude"] == "estimée" and m["date"] == "2027-06-30" for m in M)
    assert all(m["source_resolution"] for m in M if m["famille"] in ("Banque centrale", "Élection", "Justice"))
    assert M == sorted(M, key=lambda m: (m["date"], m["famille"], m["evenement"]))


def test_au_registre_fenetre_et_temoin():
    m = {"date": "2025-03-19", "_type": "banque centrale", "mots": "Federal Reserve/Fed", "famille": "Banque centrale"}
    idx = mo._index([m])
    q = {"titre": "Will the Fed cut rates?", "jeu": "2025-03-01", "resolue_le": "2025-03-31"}
    assert mo.au_registre(q, idx) == [m]
    assert mo.au_registre(q, idx, 183) == []                                   # témoin : date décalée hors fenêtre
    assert mo.au_registre({**q, "jeu": "2025-03-20"}, idx) == []


def test_mesurer_exclut_rien_et_calcule():
    m = {"date": "2025-03-19", "_type": "banque centrale", "mots": "Fed", "famille": "Banque centrale"}
    Q = [{"source": "polymarket", "id": str(i), "titre": "Fed cut?" if i < 5 else "Rain in Paris?",
          "jeu": "2025-03-01", "resolue_le": "2025-03-31"} for i in range(10)]
    r = mo.mesurer(Q, [m], tirages=200)
    assert r["questions"] == 10 and r["part_au_registre"] == 0.5 and r["part_temoin"] == 0
    assert r["reussite"] and r["intervalle_95"][0] > 0


def test_questions_fb_sans_metaculus():
    assert {q["source"] for q in mo.questions_fb()} <= {"polymarket", "manifold", "infer"}


def test_propre_fiches_wikidata():
    assert not mo.propre({"type": "élection", "nom": "Q141803291", "date": "2026-11-29"})
    assert not mo.propre({"type": "élection", "nom": "elections to the Congress of Deputies in 2023", "date": "2026-11-29"})
    assert mo.propre({"type": "élection", "nom": "2027 Kenyan general election", "date": "2027-08-10"})
    assert mo.propre({"type": "élection", "nom": "Slovenian referendum", "date": "2026-12-06"})

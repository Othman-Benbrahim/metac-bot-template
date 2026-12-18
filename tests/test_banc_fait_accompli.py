"""Banc du fait accompli et des jalons datés : vérifications du code, scellement, mesure."""
import json
from datetime import date

import banc_fait_accompli as bf

Q = {"id": "m1", "titre": "Will Congress pass the Farm Bill before March 1, 2027?", "cree": "2026-12-10",
     "cloture": "2027-03-01", "plateforme": "manifold", "categorie": "BINARY"}
T = [{"j": "2026-12-09", "t": "Congress passed the Farm Bill on Tuesday after months of talks"},
     {"j": "2026-12-08", "t": "Farm Bill expected to pass Congress next week"},
     {"j": "2026-12-12", "t": "Farm Bill signed into law"}]
J = date(2026, 12, 11)


def test_fait_accompli_verifie():
    r = bf.verifier_fait({"deja_arrive": True, "citation": "Congress passed the Farm Bill"}, Q, T, J)
    assert r["declenche"] and r["date_titre"] == "2026-12-09"
    assert not bf.verifier_fait({"deja_arrive": True, "citation": "Farm Bill expected to pass"}, Q, T, J)["declenche"]
    assert not bf.verifier_fait({"deja_arrive": True, "citation": "Farm Bill signed into law"}, Q, T, J)["declenche"]
    assert not bf.verifier_fait({"deja_arrive": True, "citation": "invented headline"}, Q, T, J)["declenche"]
    assert not bf.verifier_fait({"deja_arrive": False}, Q, T, J)["declenche"]
    T3 = [{"j": "2026-12-09", "t": "Trump won't sign the Farm Bill passed by Congress"},
          {"j": "2026-12-09", "t": "Senate has not passed the Farm Bill"},
          {"j": "2026-12-09", "t": "Russia strikes Kyiv, 2027 budget passed in Congress"}]
    for c in ("Trump won't sign", "Senate has not passed", "Russia strikes Kyiv"):
        assert not bf.verifier_fait({"deja_arrive": True, "citation": c}, Q, T3, J)["declenche"], c


def test_jalons_verifies():
    tab = bf.table()
    q = {**Q, "titre": "Will Spain hold a general election before January 15, 2027?"}
    rep = {"etapes": [{"etape": "election after convocation", "cle": "espagne_elections_apres_convocation"}] * 3}
    r = bf.verifier_jalons(rep, q, T, tab, J)
    assert r["declenche"] and r["somme_jours"] == 54 and r["jours_restants"] == 35        # clé comptée une fois
    autre = {**q, "titre": "Will Apple release a foldable iPhone before January 15, 2027?"}
    assert not bf.verifier_jalons(rep, autre, T, tab, J)["declenche"]                       # pays non nommé
    rep = {"etapes": [{"etape": "invented", "cle": "", "jours": 90, "citation": "not in headlines"}]}
    assert not bf.verifier_jalons(rep, q, T, tab, J)["declenche"]
    T2 = T + [{"j": "2026-12-09", "t": "Election set for 2027 after a 60-day campaign"}]
    rep = {"etapes": [{"etape": "x", "jours": 2027, "citation": "Election set for 2027"},
                      {"etape": "campaign", "jours": 60, "citation": "after a 60-day campaign"}]}
    r = bf.verifier_jalons(rep, q, T2, tab, J)
    assert r["somme_jours"] == 60 and r["declenche"]                                        # l'année est refusée
    assert bf.verifier_jalons(rep, {**q, "titre": "Will X happen eventually?"}, T, tab, J)["motif"]


def test_echeance_et_forme():
    assert bf.est_avant(Q["titre"]) and not bf.est_avant("Who will win the election?")
    assert not bf.est_avant("Will Trump be impeached by the House?")
    assert bf.echeance({"titre": "Will X happen by 12/20/26?"}) == date(2026, 12, 20)
    assert bf.echeance({"titre": "Will X happen by the end of 2027?"}) == date(2027, 12, 31)
    assert bf.echeance({"titre": "Will X happen before 2029?"}) == date(2028, 12, 31)
    assert bf.echeance({"titre": "Will X happen before January 15, 2027?"}) == date(2027, 1, 15)
    assert bf.echeance({"titre": "Will X happen by end of Q1 2027?"}) == date(2027, 3, 31)
    assert bf.echeance({"titre": "Will X happen by 9/11/2001?"}) is None
    assert bf.echeance({"titre": "Will X happen eventually?", "cloture": "2027-01-01"}) is None   # jamais la clôture
    assert bf.echeance({"titre": "Will X happen before the end of 2027?"}) == date(2027, 12, 31)
    assert bf.echeance({"titre": "Will X happen before end of March 2027?"}) == date(2027, 3, 31)
    assert bf.echeance({"titre": "Will X happen before March 2027?"}) == date(2027, 2, 28)
    assert bf.echeance({"titre": "Will X happen before Q2 2027?"}) == date(2027, 3, 31)
    assert bf.echeance({"titre": "Will X happen by Dec 31, 2026?"}) == date(2026, 12, 31)
    assert bf.echeance({"titre": "Will X happen by 31 January 2027?"}) == date(2027, 1, 31)
    assert not bf.est_avant("Will Bitcoin fall by 10% this year?")
    assert bf.est_avant("Will X happen by Dec 31, 2026?")


def test_prevoir_scelle_et_controle_table(tmp_path, monkeypatch):
    monkeypatch.setattr(bf, "DOSSIER", tmp_path)
    monkeypatch.setattr(bf, "PREV", tmp_path / "p.jsonl")
    monkeypatch.setattr(bf, "EMPREINTE_TABLE", tmp_path / "t.sha256")
    monkeypatch.setattr(bf.qe, "lire", lambda: [Q])
    rep = iter([{"deja_arrive": True, "citation": "Congress passed the Farm Bill"}, {"etapes": []}])

    class C:
        appels = 0
    r = bf.prevoir(date(2026, 12, 18), demander=lambda m, c: next(rep), compteur=C(),
                   relire=lambda m, c: {"confirme": True}, chercher=lambda t, jusqu, jours, limite: T[:2])
    assert r["scellees"] == 1
    x = json.loads((tmp_path / "p.jsonl").read_text().splitlines()[0])
    assert x["fait_accompli"]["declenche"] and x["jour_prevision"] == "2026-12-11"
    (tmp_path / "t.sha256").write_text("autre\n")
    assert "erreur" in bf.prevoir(date(2026, 12, 18), demander=lambda m, c: None, compteur=C(),
                                  chercher=lambda *a, **k: [])


def test_controle_1_titre_futur(tmp_path, monkeypatch):
    monkeypatch.setattr(bf, "DOSSIER", tmp_path)
    monkeypatch.setattr(bf, "PREV", tmp_path / "p.jsonl")
    monkeypatch.setattr(bf, "EMPREINTE_TABLE", tmp_path / "t.sha256")
    monkeypatch.setattr(bf.qe, "lire", lambda: [Q])

    class C:
        appels = 0
    r = bf.prevoir(date(2026, 12, 18), demander=lambda m, c: None, compteur=C(),
                   chercher=lambda t, jusqu, jours, limite: T)       # T[2] est daté après le jour de prévision
    assert r["violations_controle_1"] == 1 and r["scellees"] == 0


def test_mesure():
    prev = [{"id": str(i), "titre": "Will X happen by December 1, 2026?", "fait_accompli": {"declenche": True},
             "jalons": {"declenche": i < 30}} for i in range(40)]
    res = [{"id": str(i), "issue": 1} for i in range(40)]      # 40 OUI sur 40 : borne basse de Wilson 0,912
    m = bf.mesurer(prev, res, date(2027, 1, 1))
    assert m["regle_1"]["verdict"] == "critère atteint" and m["passe_unique"]
    assert m["regle_2"]["verdict"] == "critère non atteint"
    # passe unique : rien avant que LES DEUX règles aient 30 déclenchements
    p2 = [{**x, "jalons": {"declenche": False}} for x in prev]
    assert bf.mesurer(p2, res, date(2027, 1, 1)) == {"resolues": 40, "declenchements_resolus":
                                                    {"fait_accompli": 40, "jalons": 0}, "pret": False}
    assert bf.mesurer(prev[:5], res, date(2027, 7, 1))["regle_1"]["verdict"].startswith("non conclue")
    futur = [{**x, "titre": "Will X happen by December 1, 2027?"} for x in prev]      # échéance pas passée : ne compte pas
    assert bf.mesurer(futur, res, date(2027, 1, 1))["resolues"] == 0


def test_reponse_vide_pas_scellee(tmp_path, monkeypatch):
    monkeypatch.setattr(bf, "DOSSIER", tmp_path)
    monkeypatch.setattr(bf, "PREV", tmp_path / "p.jsonl")
    monkeypatch.setattr(bf, "EMPREINTE_TABLE", tmp_path / "t.sha256")
    monkeypatch.setattr(bf.qe, "lire", lambda: [Q])

    class C:
        appels = 0
    r = bf.prevoir(date(2026, 12, 18), demander=lambda m, c: None, compteur=C(),
                   chercher=lambda t, jusqu, jours, limite: T[:2])
    assert r["scellees"] == 0 and r["sans_reponse"] == 1 and not (tmp_path / "p.jsonl").read_text()

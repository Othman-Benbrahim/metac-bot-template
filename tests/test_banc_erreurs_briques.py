"""Banc des erreurs des briques hors Metaculus (2026-12-18)."""
import json

import banc_erreurs_briques as be


def _dossier(tmp_path, monkeypatch):
    monkeypatch.setattr(be, "DOSSIER", tmp_path)
    for n, f in (("SCELLES", "scelles.jsonl"), ("ISSUES", "issues.jsonl"), ("DOMAINE", "domaine.jsonl"),
                 ("LECTURES", "lectures.json")):
        monkeypatch.setattr(be, n, tmp_path / f)


def _sc(x):
    x = {"scelle_le": "2026-12-20", **x}
    x["sceau"] = be.sceau(x)
    return x


def test_issues():
    assert be.issue_manifold({"isResolved": True, "resolution": "YES", "resolutionTime": 1766102400000}) == \
        {"oui": 1, "resolue_le": "2025-12-19"}
    assert be.issue_manifold({"isResolved": True, "resolution": "MKT"})["non_admissible"]
    assert be.issue_manifold({"isResolved": False}) is None
    e = {"event": {"markets": [{"status": "settled", "result": "no", "expiration_value": "6,812.5",
                                "settlement_ts": "2026-12-19T21:00:00Z"}]}}
    assert be.issue_kalshi(e) == {"oui": 0, "valeur": 6812.5, "resolue_le": "2026-12-19"}
    assert be.issue_kalshi({"markets": [{"status": "active"}]}) is None
    deux = {"markets": [{"status": "finalized", "result": "yes", "expiration_value": "4.1"},
                        {"status": "finalized", "result": "no", "expiration_value": "4.1"}]}
    assert be.issue_kalshi(deux) == {"valeur": 4.1, "resolue_le": None}             # plusieurs tranches : pas d'issue oui/non
    p = {"markets": [{"closed": True, "umaResolutionStatus": "resolved", "outcomes": '["Yes", "No"]',
                      "outcomePrices": '["0", "1"]'}]}
    assert be.issue_polymarket(p) == {"oui": 0, "resolue_le": None}
    p["markets"][0]["outcomePrices"] = '["0.97", "0.03"]'      # une cote, pas un règlement
    assert be.issue_polymarket(p)["non_admissible"]
    assert be.issue_polymarket({"markets": [{"closed": True}, {"closed": True}]})["non_admissible"]
    assert be.issue_polymarket({"markets": [{"closed": False}]}) is None


def test_questions_doublons(tmp_path, monkeypatch):
    monkeypatch.setattr(be, "EXTERNES", tmp_path)
    (tmp_path / "2026-12-17.jsonl").write_text(json.dumps({"plateforme": "manifold", "id": "a", "titre": "Old"}) + "\n")
    (tmp_path / "2026-12-18.jsonl").write_text("\n".join(json.dumps(x) for x in [
        {"plateforme": "manifold", "id": "b", "titre": "Will X happen?"},
        {"plateforme": "polymarket", "id": "c", "titre": "Will  X happen ?"}]) + "\n")
    assert [q["id"] for q in be.questions_du_jour("2026-12-18")] == ["b"]   # avant DEBUT exclu, doublon exclu


def test_lecture_numerique_et_binaire(tmp_path, monkeypatch):
    _dossier(tmp_path, monkeypatch)
    pct = [[0.1, 90], [0.2, 95], [0.4, 99], [0.6, 101], [0.8, 105], [0.9, 110]]
    S, I, D = [], [], []
    for i in range(30):
        S.append(_sc({"cle": f"k:{i}", "jour": "2026-12-20", "briques": [
            {"famille": "prix", "type": "numerique", "percentiles": pct, "derniere_donnee": "2026-12-19"},
            {"famille": "escalade", "type": "binaire", "p": 0.9}]}))
        I.append({"cle": f"k:{i}", "valeur": 150.0 if i < 20 else 100.0, "oui": 0, "resolue_le": "2026-12-28"})
        D += [{"cle": f"k:{i}", "famille": "prix", "verdict": {"verdict": "conforme"}},
              {"cle": f"k:{i}", "famille": "escalade", "verdict": {"verdict": "conforme"}}]
    be._ajouter(be.SCELLES, S)
    be._ajouter(be.ISSUES, I)
    be._ajouter(be.DOMAINE, D)
    r = be.lire("2026-12-31")
    L = {l["famille"]: l for l in r["nouvelles_lectures"]}
    assert L["prix"]["couverture_80"][0] == round(10 / 30, 3) and "trop_etroite_80" in L["prix"]["alarmes"]
    assert L["escalade"]["brier"][0] == 0.81 and "pire_que_pile_ou_face" in L["escalade"]["alarmes"]
    assert be.lire("2026-12-31")["nouvelles_lectures"] == []     # une seule lecture par palier


def test_domaine_et_integrite(tmp_path, monkeypatch):
    _dossier(tmp_path, monkeypatch)
    pct = [[0.1, 90], [0.2, 95], [0.4, 99], [0.6, 101], [0.8, 105], [0.9, 110]]
    def L(k, d):
        return _sc({"cle": k, "jour": "2026-12-20", "briques": [{"famille": "prix", "type": "numerique",
                                                                  "percentiles": pct, "derniere_donnee": d}]})
    altere = L("e", "2026-12-19")
    altere["jour"] = "2026-12-21"                                           # modifiée après scellement
    be._ajouter(be.SCELLES, [L("a", "2026-12-20"), L("b", "2026-12-19"), L("c", "2026-12-19"), L("d", "2026-12-19"),
                             altere, L("f", "2026-12-19"), L("g", "2026-12-19")])
    be._ajouter(be.ISSUES, [{"cle": k, "valeur": 100.0, "resolue_le": "2026-12-28"} for k in "abceg"]
                + [{"cle": "d", "valeur": 100.0, "resolue_le": "2026-12-20"},               # réglée le jour du scellement
                   {"cle": "f", "non_admissible": "x", "resolue_le": "2026-12-28"}])
    be._ajouter(be.DOMAINE, [{"cle": k, "famille": "prix", "verdict": {"verdict": v}} for k, v in
                             (("a", "conforme"), ("b", "hors_domaine"), ("d", "conforme"), ("e", "conforme"),
                              ("f", "conforme"), ("g", "illisible"))])
    e = be.etat_par_brique()["prix"]
    assert e["integrite"] == {"donnee_pas_avant_le_jour": 1, "scelle_pas_avant_issue": 1, "sceau_altere": 1,
                              "issue_non_admissible": 1}
    assert [ev["hors"] for ev in e["evenements"]] == [True, False]         # b hors domaine ; g illisible appliquée
    assert be.admises(e) == [{"in80": True, "in60": True}]                 # c pas encore jugée


def test_juger_avec_modele_simule(tmp_path, monkeypatch):
    _dossier(tmp_path, monkeypatch)
    be._ajouter(be.SCELLES, [_sc({"cle": "manifold:x", "plateforme": "manifold", "id": "x",
                                  "titre": "Will Trump and Putin meet?", "jour": "2026-12-20",
                                  "briques": [{"famille": "rencontres", "type": "binaire", "p": 0.1}]})])
    be._ajouter(be.ISSUES, [{"cle": "manifold:x", "oui": 0}])
    monkeypatch.setattr(be, "criteres_plateforme", lambda c, x: "Resolves YES if they meet in person.")
    r = be.juger("2026-12-31", demander=lambda texte: {"verdict": "conforme"}, client=object())
    assert r == {"jugees": 1, "echecs": 0}
    assert be._jsonl(be.DOMAINE)[0]["verdict"]["verdict"] == "conforme"
    assert be.juger("2026-12-31", demander=lambda t: {"verdict": "conforme"}, client=object()) == {"jugees": 0}


def test_juger_echec_repris(tmp_path, monkeypatch):
    _dossier(tmp_path, monkeypatch)
    be._ajouter(be.SCELLES, [_sc({"cle": "manifold:x", "plateforme": "manifold", "id": "x", "titre": "T",
                                  "jour": "2026-12-20", "briques": [{"famille": "escalade", "type": "binaire", "p": .1}]})])
    be._ajouter(be.ISSUES, [{"cle": "manifold:x", "oui": 0}])
    monkeypatch.setattr(be, "criteres_plateforme", lambda c, x: "")
    assert be.juger("2026-12-31", demander=lambda t: None, client=object()) == {"jugees": 0, "echecs": 1}
    assert be._jsonl(be.DOMAINE) == []                                      # repris au passage suivant
    assert json.loads((tmp_path / "compteurs.json").read_text())["juger_echecs"] == {"2026-12-31": 1}
    be.juger("2027-01-01", demander=lambda t: None, client=object())
    r = be.juger("2027-01-02", demander=lambda t: None, client=object())         # 3e essai : illisible écrit
    assert r == {"jugees": 1, "echecs": 0} and be._jsonl(be.DOMAINE)[0]["verdict"]["verdict"] == "illisible"


def test_relever_sans_echeance(tmp_path, monkeypatch):
    _dossier(tmp_path, monkeypatch)
    be._ajouter(be.SCELLES, [_sc({"cle": "kalshi:K", "plateforme": "kalshi", "id": "K", "titre": "T", "jour": "2026-12-20",
                                  "fin": None, "briques": [{"famille": "escalade", "type": "binaire", "p": .1}]})])
    import questions_externes as qe
    monkeypatch.setattr(qe, "obtenir", lambda c, url, p: {"event": {"markets": [
        {"status": "settled", "result": "yes", "settlement_ts": "2026-12-22T00:00:00Z"}]}})
    assert be.relever("2026-12-23", client=object())["relevees"] == 1

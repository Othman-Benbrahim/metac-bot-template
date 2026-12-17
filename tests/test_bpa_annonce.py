"""Banc BPA (preenregistrements/bpa-annonce.md) : extraction vérifiée et calcul sur données fabriquées."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mise_au_point"))
import bpa_annonce as ba  # noqa: E402

TEXTE = ("GAAP diluted earnings per share for the third quarter were $1.23.\n"
         "For the fourth quarter, the company expects GAAP diluted EPS of $1.30 to $1.34 and non-GAAP EPS of $2.10.")


def test_verifier_admet_une_extraction_exacte():
    rep = json.dumps({"bpa_publie": 1.23, "citation_publie": "GAAP diluted earnings per share for the third quarter were $1.23",
                      "annonce": {"bas": 1.30, "haut": 1.34, "periode": "next_quarter",
                                  "citation": "expects GAAP diluted EPS of $1.30 to $1.34"}})
    v = ba.verifier(rep, TEXTE)
    assert v["bpa_publie"] == 1.23 and v["annonce"] == {"bas": 1.30, "haut": 1.34} and v["rejets"] == []


def test_verifier_rejette_citation_inventee_non_gaap_et_annuelle():
    rep = json.dumps({"bpa_publie": 1.25, "citation_publie": "GAAP diluted EPS were $1.25",
                      "annonce": {"bas": 2.10, "haut": 2.10, "periode": "next_quarter", "citation": "non-GAAP EPS of $2.10"}})
    v = ba.verifier(rep, TEXTE)
    assert v["bpa_publie"] is None and v["annonce"] is None
    assert "publie_citation_introuvable" in v["rejets"] and {"annonce_non_gaap", "annonce_sans_gaap"} & set(v["rejets"])
    rep = json.dumps({"bpa_publie": None, "annonce": {"bas": 1.30, "haut": 1.34, "periode": "full_year",
                                                      "citation": "expects GAAP diluted EPS of $1.30 to $1.34"}})
    assert ba.verifier(rep, TEXTE)["rejets"] == ["annonce_full_year"]


def test_perte_et_parentheses():
    assert ba.chiffre_dans(-0.12, "net loss per share of $(0.12)")
    assert not ba.chiffre_dans(1.2, "EPS of $1.23")
    assert ba.texte_du_html("<p>EPS <b>$1.23</b></p><table><tr><td>a</td><td>b</td></tr></table>")[0] == "EPS $1.23"


def test_banc_sur_donnees_fabriquees(tmp_path, monkeypatch):
    import datetime as dt
    fins, lignes_e = [], []
    d = dt.date(2012, 3, 31)
    for i in range(56):
        fins.append(d.isoformat())
        d = (d + dt.timedelta(days=95)).replace(day=1) - dt.timedelta(days=1)
    edgar = tmp_path / "edgar.csv"
    edgar.write_text("entreprise,mesure,debut,fin,valeur\n" + "".join(f"AAA,chiffre_affaires,x,{f},1\n" for f in fins))
    coll = tmp_path / "coll.jsonl"
    L = []
    for i, f in enumerate(fins[:-1]):
        dep = (dt.date.fromisoformat(f) + dt.timedelta(days=30)).isoformat()
        y = 1.0 + 0.01 * i + (0.05 if i % 4 == 0 else 0)
        L.append({"t": "AAA", "depot": dep, "acc": str(i), "fin": f, "suivant": fins[i + 1], "lisible": True,
                  "bpa_publie": round(y, 2), "annonce": {"bas": round(y + 0.0, 2), "haut": round(y + 0.04, 2)}, "rejets": []})
    coll.write_text("".join(json.dumps(x) + "\n" for x in L))
    monkeypatch.setattr(ba, "EDGAR", edgar)
    monkeypatch.setattr(ba, "SORTIE_COLLECTE", coll)
    monkeypatch.setattr(ba, "SORTIE_BANC", tmp_path / "out.json")
    bil = tmp_path / "bilan.json"
    bil.write_text(json.dumps({"termine": True}))
    monkeypatch.setattr(ba, "SORTIE_BILAN", bil)
    r = ba.banc()
    assert isinstance(r["verdict"], dict)
    assert r["E1"]["trimestres"] > 0 and r["E2"]["paires"] > 0 and r["controles"]["3_memes_trimestres"]["passe"]


def test_tiret_insecable_et_signe():
    t = "We expect non\u2011GAAP EPS of $0.90 for the next quarter."
    rep = json.dumps({"bpa_publie": None, "annonce": {"bas": 0.9, "haut": 0.9, "periode": "next_quarter",
                                                      "citation": "We expect non\u2011GAAP EPS of $0.90"}})
    assert ba.verifier(rep, t)["annonce"] is None
    t2 = "GAAP diluted net loss per share was $(0.12) for the quarter."
    rep = json.dumps({"bpa_publie": 0.12, "citation_publie": "GAAP diluted net loss per share was $(0.12)"})
    assert ba.verifier(rep, t2)["rejets"] == ["publie_signe"]
    rep = json.dumps({"bpa_publie": -0.12, "citation_publie": "GAAP diluted net loss per share was $(0.12)"})
    assert ba.verifier(rep, t2)["bpa_publie"] == -0.12
    assert not ba.chiffre_dans(2.0, "EPS of $2.10")


def test_ligne_de_tableau_workiva():
    h = "<table><tr><td><div>Diluted</div></td><td><div>$</div></td><td><div>1.23</div></td></tr></table>"
    assert ba.texte_du_html(h) == ["Diluted | $ | 1.23"]


def test_trimestre_publie_avec_quatrieme_trimestre():
    fins = ["2024-03-31", "2024-06-30", "2024-09-30", "2024-12-31", "2025-03-31"]
    assert ba.trimestre_publie(fins, "2025-02-05") == ("2024-12-31", "2025-03-31")
    assert ba.trimestre_publie(fins, "2025-06-30") is None


def test_lignes_en_echec_rendent_la_passe_non_valide(tmp_path, monkeypatch):
    coll = tmp_path / "c.jsonl"
    coll.write_text(json.dumps({"t": "A", "depot": "2020-01-01", "acc": "1", "fin": "2019-12-31", "suivant": "2020-03-31",
                                "statut": "plafond_cout"}) + "\n")
    edgar = tmp_path / "e.csv"
    edgar.write_text("entreprise,mesure,debut,fin,valeur\n")
    monkeypatch.setattr(ba, "EDGAR", edgar)
    monkeypatch.setattr(ba, "SORTIE_COLLECTE", coll)
    monkeypatch.setattr(ba, "SORTIE_BANC", tmp_path / "o.json")
    monkeypatch.setattr(ba, "SORTIE_BILAN", tmp_path / "absent.json")
    assert str(ba.banc()["verdict"]).startswith("PASSE NON VALIDE")
    monkeypatch.setattr(ba, "SORTIE_COLLECTE", coll)
    assert ba._deja_faits() == set()


def test_collecte_coupee_rend_la_passe_non_valide(tmp_path, monkeypatch):
    coll = tmp_path / "c.jsonl"
    coll.write_text("")
    edgar = tmp_path / "e.csv"
    edgar.write_text("entreprise,mesure,debut,fin,valeur\n")
    bil = tmp_path / "b.json"
    bil.write_text(json.dumps({"termine": False, "communiques_prevus": 10, "communiques_traites": 4}))
    for k, v in (("EDGAR", edgar), ("SORTIE_COLLECTE", coll), ("SORTIE_BANC", tmp_path / "o.json"), ("SORTIE_BILAN", bil)):
        monkeypatch.setattr(ba, k, v)
    assert str(ba.banc()["verdict"]).startswith("PASSE NON VALIDE")


def test_signe_des_annonces_et_tirets_de_fourchette():
    t = "We expect GAAP diluted EPS of $(0.05) to $(0.03) for the next quarter."
    mauvais = json.dumps({"annonce": {"bas": 0.03, "haut": 0.05, "periode": "next_quarter",
                                      "citation": "We expect GAAP diluted EPS of $(0.05) to $(0.03)"}})
    assert ba.verifier(mauvais, t)["annonce"] is None
    bon = json.dumps({"annonce": {"bas": -0.05, "haut": -0.03, "periode": "next_quarter",
                                  "citation": "We expect GAAP diluted EPS of $(0.05) to $(0.03)"}})
    assert ba.verifier(bon, t)["annonce"] == {"bas": -0.05, "haut": -0.03}
    t2 = "GAAP diluted EPS of $0.50 - $0.54 for the next quarter, including a $0.10 loss on sale."
    r = json.dumps({"annonce": {"bas": 0.50, "haut": 0.54, "periode": "next_quarter",
                                "citation": "GAAP diluted EPS of $0.50 - $0.54 for the next quarter"}})
    assert ba.verifier(r, t2)["annonce"] == {"bas": 0.50, "haut": 0.54}
    t3 = "Diluted EPS \u2013 $1.23 compared with a net loss a year ago."
    r = json.dumps({"bpa_publie": 1.23, "citation_publie": "Diluted EPS \u2013 $1.23 compared with a net loss a year ago"})
    assert ba.verifier(r, t3)["bpa_publie"] == 1.23


def test_fourchettes_sans_espaces_et_moins_colle():
    for cit in ("expects GAAP diluted EPS of $1.30-$1.34", "expects GAAP diluted EPS of 1.30-1.34"):
        r = json.dumps({"annonce": {"bas": 1.30, "haut": 1.34, "periode": "next_quarter", "citation": cit}})
        assert ba.verifier(r, cit + " next quarter")["annonce"] == {"bas": 1.30, "haut": 1.34}
    t = "GAAP diluted EPS of -0.12 for the quarter"
    assert ba.verifier(json.dumps({"bpa_publie": -0.12, "citation_publie": t}), t)["bpa_publie"] == -0.12
    t = "Diluted | $ | (0.12 | )"
    assert ba.signe_coherent(-0.12, t)

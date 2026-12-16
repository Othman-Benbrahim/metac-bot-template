import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mise_au_point"))
import parcours_carte as pc  # noqa: E402

FICHE = """theme: t
nom: Test
compartiments:
- {id: prix, nom: Prix de l'énergie, elements: [pétrole brut]}
- {id: infl, nom: Inflation}
- {id: taux, nom: Taux directeurs}
relations:
- {de: prix, vers: infl, effet: '+', delai: mois, force: forte, statut: mesuree, texte: le pétrole passe dans les prix}
- {de: infl, vers: taux, effet: '+', delai: mois, force: forte, statut: a_verifier, texte: la banque centrale monte}
ponts:
- {depuis: taux, vers: 'autre:dette', nature: le coût de la dette}
"""


def carte(tmp_path):
    (tmp_path / "t.yaml").write_text(FICHE, encoding="utf-8")
    return pc.charger_carte(tmp_path)


def test_carte_sans_statut_et_outils(tmp_path):
    C = carte(tmp_path)
    assert set(C["noeuds"]) == {"t:prix", "t:infl", "t:taux"}
    assert all("statut" not in a for a in C["aretes"].values())
    assert pc.trouver(C, "inflation")[0]["id"] == "t:infl"
    assert {x["id"] for x in pc.developper(C, "t:infl")} == {"t#r0", "t#r1"}
    ch = pc.relier(C, "t:prix", "t:taux")
    assert [[x["id"] for x in c] for c in ch] == [["t#r0", "t#r1"]]
    assert pc.relier(C, "t:prix", "inconnu") == []


def test_porte_et_lectures():
    assert pc.porte(["t#r0"], {"t#r0", "t#r1"})
    assert not pc.porte([], {"t#r0"}) and not pc.porte(["t#r9"], {"t#r0"})
    assert pc.proba("bla\nPROBABILITE: 0.35") == 0.35 and pc.proba("PROBABILITE: 1.7") is None
    assert pc.chaine("PROBABILITE: 0.2\nCHAINE: t#r0, t#r1") == ["t#r0", "t#r1"]


def test_entree_liste_fermee():
    q = {"question": "Will X?", "resolution_criteria": "c", "background": "b", "freeze_datetime": "2026-07-01",
         "resolution_date": "2026-09-01", "_y": 1, "freeze_datetime_value": 0.83}
    e = pc.entree(q)
    assert "0.83" not in e and "_y" not in e
    assert pc.controle_entrees([q])["passe"]


def test_bras_a1_boucle_et_porte(tmp_path):
    C = carte(tmp_path)
    reponses = iter(['OUTIL: trouver("inflation")', 'OUTIL: developper("t:infl")', "PROBABILITE: 0.3\nCHAINE: t#r1"])
    r = pc.bras_a1(lambda msg: next(reponses), C, {"question": "Will inflation rise?"})
    assert r["p"] == 0.3 and r["porte"] and r["appels"] == 2 and not r["relance"]
    reponses = iter(["PROBABILITE: 0.4\nCHAINE: t#r0", "PROBABILITE: 0.45\nCHAINE: t#r0"])
    r = pc.bras_a1(lambda msg: next(reponses), C, {"question": "Will inflation rise?"})
    assert r["p"] == 0.45 and not r["porte"] and r["relance"]


def test_second_essai_parcours_obligatoire(tmp_path):
    import parcours_carte_2 as pc2
    C = carte(tmp_path)
    reponses = iter(["PROBABILITE: 0.5\nCHAINE: x", 'OUTIL: trouver("inflation")', 'OUTIL: developper("t:infl")',
                     "PROBABILITE: 0.3\nCHAINE: t#r1"])
    r = pc2.bras_a1(lambda msg: next(reponses), C, {"question": "Will inflation rise?"})
    assert r["rappels"] == 1 and r["parcouru"] and r["porte"] and r["p"] == 0.3


def test_second_essai_tirage_proportionnel():
    import parcours_carte_2 as pc2
    Q = [{"type": "marche", "question": "q" * 2000} for _ in range(3000)] + \
        [{"type": "serie", "question": "q" * 2000} for _ in range(3000)]
    ch, cout = pc2.tirage(Q)
    assert cout <= 3.0 and abs(sum(q["type"] == "marche" for q in ch) - sum(q["type"] == "serie" for q in ch)) <= 1


def test_troisieme_essai_trouver_bilingue_jamais_vide(tmp_path):
    import parcours_carte_3 as pc3
    C = pc3.preparer(carte(tmp_path), {"t:infl": {"nom": "Inflation", "elements": []},
                                       "t:prix": {"nom": "Energy prices", "elements": ["crude oil"]},
                                       "t:taux": {"nom": "Policy rates", "elements": []}})
    assert pc3.trouver(C, "crude oil price")[0]["id"] == "t:prix"
    assert len(pc3.trouver(C, "zzzz qqqq")) == 3                     # jamais vide
    reponses = iter(['OUTIL: developper("t:infl")', "PROBABILITE: 0.3\nCHAINE: t#r1"])
    vus = []

    def M(msg):
        vus.append(msg[0]["content"])
        return next(reponses)
    r = pc3.bras_a1(M, C, {"question": "Will inflation rise?"})
    assert "t:infl" in vus[0] and r["parcouru"] and r["porte"] and r["appels"] == 1


def test_troisieme_essai_traduction_lecture():
    import parcours_carte_3 as pc3

    class Faux:
        def __call__(self, msg):
            import json as j
            lot = j.loads(msg[0]["content"].split("\n", 1)[1])
            return j.dumps({x["id"]: {"nom": "EN " + x["nom"], "elements": []} for x in lot})
    out = pc3.traduire(Faux())
    assert out and all(v["nom"].startswith("EN ") for v in out.values())

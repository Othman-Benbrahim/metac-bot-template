from datetime import date

import recherche_index as ri
import recherche_question as rq


def test_decoupage_et_filtres(tmp_path):
    d = rq.decouper("Will Russian Foreign Minister Sergey Lavrov visit Florida in December 2026?", tmp_path / "x.jsonl",
                    date(2026, 12, 5))
    assert d["objets"] == ["Russian", "Sergey", "Lavrov", "Florida"]
    assert "rencontre" in d["familles"] and "visit" in d["mots_famille"] and d["echeance"] == "2026-12-31"
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [
        {"lien": "https://a/1", "titre": "Lavrov to visit Florida for talks with Rubio", "date": "2026-12-03", "genre": "flux", "source": "A"},
        {"lien": "https://a/2", "titre": "Lavrov criticises NATO", "date": "2026-12-04", "genre": "flux", "source": "A"},
        {"lien": "https://a/3", "titre": "Florida hurricane season ends", "date": "2026-12-01", "genre": "flux", "source": "B"},
        {"lien": "https://a/4", "titre": "Lavrov visit Florida rumours", "date": "2026-08-01", "genre": "flux", "source": "B"},   # trop vieux
        {"lien": "https://a/5", "titre": "Sun rises", "date": "2026-12-04", "genre": "flux", "source": "B"},                  # aucun objet
        {"lien": "https://a/6", "titre": "Lavrov Florida toolkit", "date": "2026-12-04", "genre": "veille", "source": "Z"}])  # veille exclue
    r = rq.chercher_question(c, "Will Russian Foreign Minister Sergey Lavrov visit Florida in December 2026?",
                             aujourdhui=date(2026, 12, 5), registre=tmp_path / "x.jsonl")
    liens = [x["lien"] for x in r["resultats"]]
    assert liens[0] == "https://a/1" and set(liens) == {"https://a/1", "https://a/2", "https://a/3"}
    assert r["resultats"][0]["mots_famille_trouves"] == ["talks", "visit"]


def test_sens_facultatif(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": "https://a/1", "titre": "Moderna melanoma vaccine filing", "date": "2026-12-03", "genre": "flux"},
                   {"lien": "https://a/2", "titre": "Moderna earnings", "date": "2026-12-03", "genre": "flux"}])
    plong = lambda ts: [[1.0, 0.0] if ("melanoma" in t.lower() or "fda" in t.lower()) else [0.0, 1.0] for t in ts]  # noqa: E731
    r = rq.chercher_question(c, "Will Moderna's FDA application for melanoma be approved?", plongeur=plong,
                             aujourdhui=date(2026, 12, 5), registre=tmp_path / "x.jsonl")
    assert r["sens"] and r["resultats"][0]["lien"] == "https://a/1"


def test_liste_des_questions(tmp_path):
    import json
    r = tmp_path / "qa.jsonl"
    r.write_text("\n".join(json.dumps(x) for x in [
        {"titre": "Will Lavrov visit Florida?", "fin": "2026-12-31", "url": "https://m/1"},
        {"titre": "Will the 10-year Treasury yield close above 5%?", "fin": "2026-12-11"},
        {"titre": "Will Lavrov  visit Florida?", "fin": "2026-12-31"}]) + "\n", encoding="utf-8")
    L = rq.liste_questions(r, {"will lavrov visit florida": 3})
    assert [x["fin"] for x in L] == ["2026-12-11", "2026-12-31"]
    assert L[1]["notes"] == 3 and L[1]["famille"] == "Rencontre" and L[0]["famille"] == "Marché, prix"

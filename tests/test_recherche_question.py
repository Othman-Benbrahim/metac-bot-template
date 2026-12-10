from datetime import date

import recherche_index as ri
import recherche_question as rq


def test_decoupage_et_filtres(tmp_path):
    d = rq.decouper("Will Russian Foreign Minister Sergey Lavrov visit Florida in December 2026?", tmp_path / "x.jsonl",
                    date(2026, 12, 5))
    assert d["objets"] == ["Sergey", "Lavrov", "Florida"] and d["groupes"] == [["Sergey", "Lavrov"], ["Florida"]]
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
    liens = [x["lien"] for x in r["resultats"] if not x.get("exploration")]
    assert liens == ["https://a/1"]                     # Lavrov ET Florida ; « Lavrov » seul ou « Florida » seul : écartés
    explo = [x for x in r["resultats"] if x.get("exploration")]                    # liste courte : un exploratoire
    assert len(explo) == 1 and explo[0]["motif_exclusion"] in ("hors de la fenêtre de dates", "pas assez de noms de la question")
    assert r["resultats"][0]["mots_famille_trouves"] == ["talks", "visit"]


def test_sens_facultatif(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": "https://a/1", "titre": "Moderna FDA melanoma vaccine filing", "date": "2026-12-03", "genre": "flux"},
                   {"lien": "https://a/2", "titre": "Moderna FDA earnings call", "date": "2026-12-03", "genre": "flux"}])
    plong = lambda ts: [[1.0, 0.0] if "melanoma" in t.lower() else [0.0, 1.0] for t in ts]  # noqa: E731
    # 2026-12-10 : les candidats arrivent classés BM25 (puits en service) ; l'ancien plongeur donnait le même vecteur aux
    # deux titres (« FDA »), et l'égalité se tranchait par l'ordre d'insertion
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


def test_pastilles_et_exploration(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    docs = [{"lien": f"https://a/{i}", "titre": f"Lavrov Florida talks {i}", "date": "2026-12-03", "genre": "flux", "source": "A"}
            for i in range(12)]
    docs += [{"lien": "https://r/1", "titre": "Russian economy slows in Florida", "date": "2026-12-04", "genre": "flux", "source": "B"},
             {"lien": "https://v/1", "titre": "Lavrov Florida visit rumours", "date": "2026-06-01", "genre": "flux", "source": "B"}]
    ri.ajouter(c, docs)
    q = "Will Russian Foreign Minister Lavrov visit Florida in December 2026?"
    r = rq.chercher_question(c, q, aujourdhui=date(2026, 12, 5), registre=tmp_path / "x.jsonl")
    assert "https://r/1" not in [x["lien"] for x in r["resultats"] if not x.get("exploration")]  # « Russian » n'est plus un nom
    explo = [x for x in r["resultats"] if x.get("exploration")]
    assert explo and explo[0]["lien"] == "https://r/1" and explo[0]["motif_exclusion"] == "pas assez de noms de la question"
    assert [i for i, x in enumerate(r["resultats"]) if x.get("exploration")][0] == 9          # dixième place
    r2 = rq.chercher_question(c, q, aujourdhui=date(2026, 12, 5), registre=tmp_path / "x.jsonl", objets=["Lavrov"])
    assert r2["decoupage"]["corrige"] and r2["decoupage"]["objets_lus"] == ["Lavrov", "Florida"]
    assert len([x for x in r2["resultats"] if not x.get("exploration")]) == 12                  # un seul nom : il suffit


def test_deux_entites_exigees(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": "https://a/1", "titre": "Trump says he will call Putin next week", "date": "2026-12-04", "genre": "flux"},
                   {"lien": "https://a/2", "titre": "Trump signs tax bill", "date": "2026-12-04", "genre": "flux"},
                   {"lien": "https://a/3", "titre": "Putin visits Delhi", "date": "2026-12-04", "genre": "flux"},
                   {"lien": "https://a/4", "titre": "Moderna FDA filing for melanoma vaccine", "date": "2026-12-04", "genre": "flux"},
                   {"lien": "https://a/5", "titre": "Moderna earnings beat", "date": "2026-12-04", "genre": "flux"}])
    q = "Will Donald Trump and Vladimir Putin meet in person or talk on the phone before January 1, 2027?"
    r = rq.chercher_question(c, q, aujourdhui=date(2026, 12, 5), registre=tmp_path / "x.jsonl")
    assert [x["lien"] for x in r["resultats"] if not x.get("exploration")] == ["https://a/1"]
    assert {x["motif_exclusion"] for x in r["resultats"] if x.get("exploration")} == {"pas assez de noms de la question"}
    d = rq.decouper("Will Moderna's FDA application for melanoma be approved?", tmp_path / "x.jsonl")
    assert d["groupes"] == [["Moderna"], ["FDA"]]
    r = rq.chercher_question(c, "Will Moderna's FDA application for melanoma be approved?", aujourdhui=date(2026, 12, 5),
                             registre=tmp_path / "x.jsonl")
    assert [x["lien"] for x in r["resultats"] if not x.get("exploration")] == ["https://a/4"]


def test_generiques_et_sans_nom(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": "https://a/1", "titre": "New England Patriots beat Vikings", "date": "2026-12-04", "genre": "flux"},
                   {"lien": "https://a/2", "titre": "New Israel government next week", "date": "2026-12-04", "genre": "flux"},
                   {"lien": "https://a/3", "titre": "U.S. stocks rise", "date": "2026-12-04", "genre": "flux"},
                   {"lien": "https://a/4", "titre": "Governor declares presidential run", "date": "2026-12-04", "genre": "flux"}])
    q = "Will the New England Patriots beat the Minnesota Vikings in their Week 14 game?"
    assert rq.decouper(q, tmp_path / "x.jsonl")["groupes"] == [["England", "Patriots"], ["Minnesota", "Vikings"]]
    r = rq.chercher_question(c, q, aujourdhui=date(2026, 12, 5), registre=tmp_path / "x.jsonl")
    assert [x["lien"] for x in r["resultats"] if not x.get("exploration")] == ["https://a/1"]
    q2 = "Will a US governor, congressperson or cabinet member formally declare a 2028 presidential run?"
    r2 = rq.chercher_question(c, q2, aujourdhui=date(2026, 12, 5), registre=tmp_path / "x.jsonl")
    assert [x["lien"] for x in r2["resultats"] if not x.get("exploration")] == ["https://a/4"]


def test_priorite_nom_propre_puis_pays(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    docs = [{"lien": f"https://i/{k}", "titre": f"Israel news {k}", "date": "2026-12-04", "genre": "flux"} for k in range(30)]
    docs += [{"lien": "https://e/1", "titre": "Eisenkot meets Israel coalition partners", "date": "2026-12-04", "genre": "flux"},
             {"lien": "https://e/2", "titre": "Eisenkot and Bennett: Israel Prime Minister race", "date": "2026-12-03", "genre": "flux"}]
    ri.ajouter(c, docs)
    q = "Will Gadi Eisenkot be serving as Prime Minister of Israel on December 31, 2026?"
    r = rq.chercher_question(c, q, aujourdhui=date(2026, 12, 5), registre=tmp_path / "x.jsonl")
    pr = r["decoupage"]["priorites"]
    assert [p["categorie"] for p in pr] == ["nom propre", "pays"] and pr[0]["nom"] == "Gadi Eisenkot"
    assert pr[0]["poids"] > 2 * pr[1]["poids"]                      # rare et nom propre : bien plus fort qu'« Israel »
    ri.ajouter(c, [{"lien": "https://e/3", "titre": "Eisenkot unveils economic plan", "date": "2026-12-04", "genre": "flux"}])
    r = rq.chercher_question(c, q, aujourdhui=date(2026, 12, 5), registre=tmp_path / "x.jsonl")
    vrais = [x["lien"] for x in r["resultats"] if not x.get("exploration")]
    assert "https://e/3" in vrais                                    # le nom fort suffit
    assert not any(l.startswith("https://i/") for l in vrais)       # le pays seul ne suffit pas


def test_institution_generique_faible(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": "https://a/1", "titre": "Legislative assembly illuminates Iqaluit", "date": "2026-12-04", "genre": "flux"},
                   {"lien": "https://a/2", "titre": "Senegal president threatens to dissolve the assembly", "date": "2026-12-04", "genre": "flux"}]
               + [{"lien": f"https://s/{k}", "titre": f"Senegal news {k}", "date": "2026-12-04", "genre": "flux"} for k in range(5)])
    r = rq.chercher_question(c, "Will Senegal's National Assembly be dissolved before January 1, 2027?",
                             aujourdhui=date(2026, 12, 5), registre=tmp_path / "x.jsonl")
    assert r["decoupage"]["priorites"][0]["nom"] == "Senegal"
    assert [x["lien"] for x in r["resultats"] if not x.get("exploration")][0] == "https://a/2"
    assert "https://a/1" not in [x["lien"] for x in r["resultats"] if not x.get("exploration")]

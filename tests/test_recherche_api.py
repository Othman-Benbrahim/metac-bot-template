"""2026-12-05 : index et service de la page de recherche."""
import time

import recherche_index as ri


def test_index_sans_doublon_et_recherche(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    docs = [{"lien": "https://a.org/1", "titre": "Drones ukrainiens en mer Noire", "date": "2026-12-01", "source": "A"},
            {"lien": "https://a.org/1", "titre": "doublon", "source": "A"},
            {"lien": "ftp://x", "titre": "refusé"},
            {"lien": "https://b.org/2", "titre": "Élections au Japon", "date": "2026-12-02", "source": "B"}]
    assert ri.ajouter(c, docs) == 2
    assert [r["lien"] for r in ri.chercher(c, "drones")] == ["https://a.org/1"]
    assert ri.chercher(c, "elections")[0]["lien"] == "https://b.org/2"          # accents ignorés
    assert ri.chercher(c, '" OR 1=1 --') == []                                    # pas de syntaxe FTS injectée
    assert ri.chercher(c, "A") == []                                              # le nom de la source ne compte pas
    ri.ajouter(c, [{"lien": "https://c.org/3", "titre": "Drones au Japon", "date": "2026-12-05", "source": "C"}])
    assert [r["lien"] for r in ri.chercher(c, "drones")] == ["https://c.org/3", "https://a.org/1"]   # récents d'abord


def test_cle_et_limite():
    import importlib, sys
    sys.path.insert(0, "serveur")
    api = importlib.import_module("recherche_api")
    assert api.cle_ok("abc", "abc") and not api.cle_ok("abd", "abc") and not api.cle_ok("", "") and not api.cle_ok("x", None)
    t = time.monotonic()
    assert not any(api.trop("9.9.9.9", t) for _ in range(api.PAR_MINUTE))
    assert api.trop("9.9.9.9", t) and not api.trop("9.9.9.9", t + 61)


def test_mots_cles_et_migration(tmp_path):
    import sqlite3
    f = tmp_path / "vieux.sqlite"
    v = sqlite3.connect(f)                                   # index de l'ancien format (sans mots-clés)
    v.execute("CREATE TABLE docs (lien TEXT PRIMARY KEY, titre TEXT, date TEXT, source TEXT, genre TEXT)")
    v.execute("CREATE VIRTUAL TABLE docs_fts USING fts5(titre, source, content='docs', content_rowid='rowid')")
    v.execute("INSERT INTO docs VALUES ('https://z.org/1', 'Fast-slow topology', '2026-12-05', 'Zenodo', 'veille')")
    v.execute("INSERT INTO docs_fts (rowid, titre, source) VALUES (1, 'Fast-slow topology', 'Zenodo')")
    v.commit(); v.close()
    c = ri.ouvrir(f)
    assert [r["lien"] for r in ri.chercher(c, "topology", espace="veille")] == ["https://z.org/1"]
    assert ri.chercher(c, "slowing", espace="veille") == []
    ri.ajouter(c, [{"lien": "https://z.org/1", "titre": "Fast-slow topology", "mots": "critical slowing down, causal"}])
    r = ri.chercher(c, "critical slowing", espace="veille")
    assert r and r[0]["mots"] == "critical slowing down, causal"
    assert ri.chercher(c, "topology", espace="veille")[0]["lien"] == "https://z.org/1"


def test_veille_et_briefs_portent_leurs_mots(tmp_path):
    (tmp_path / "semaine-2026-12-05.md").write_text(
        "**1. [Titre A](https://z.org/a)** — Zenodo · Working paper · 2026-12-05 · score 12\n"
        "Mots : lookahead bias, causal*\n\n> résumé\n", encoding="utf-8")
    assert ri.depuis_veille(tmp_path)[0]["mots"] == "lookahead bias, causal"
    (tmp_path / "b" / "2026-12-05").mkdir(parents=True)
    (tmp_path / "b" / "2026-12-05" / "x.md").write_text(
        "# Titre B\n\nSource : globalvoices.org (autre) · 2026-12-05 · https://g.org/b\n"
        "Carte : societe-droits:genre_minorites (Genre et minorités)\n", encoding="utf-8")
    assert ri.depuis_briefs(tmp_path / "b")[0]["mots"] == "Genre et minorités"


def test_notes_deja_donnees(tmp_path):
    import importlib, json, sys
    sys.path.insert(0, "serveur")
    api = importlib.import_module("recherche_api")
    j = tmp_path / "j.jsonl"
    j.write_text("\n".join(json.dumps(x) for x in [
        {"q": "Drones  Ukraine", "lien": "https://a/1", "note": 1},
        {"q": "drones ukraine", "lien": "https://a/1", "note": 0},
        {"q": "japon", "lien": "https://a/2", "note": 1}]) + "\n", encoding="utf-8")
    assert api.notes_donnees("DRONES ukraine", j) == {"https://a/1": 0}
    assert api.notes_donnees("autre", j) == {}


def test_themes_des_flux_et_rattrapage(tmp_path):
    (tmp_path / "eco").mkdir()
    (tmp_path / "eco" / "sahel.yaml").write_text(
        "theme: sahel\nnom: Sahel (bande sahélienne)\ncompartiments:\n- id: groupes_armes\n  nom: Groupes armés (JNIM)\n",
        encoding="utf-8")
    (tmp_path / "cat.yaml").write_text(
        "flux:\n  rfi: {titre: \"RFI Afrique\", url: \"https://x\", secours: [{url: \"https://y\", titre: \"RFI secours\"}]}\n"
        "regions:\n  afrique: [rfi]\norganisations:\n  geopolitique: [rfi]\n"
        "fiches:\n  sahel:\n    flux: [rfi]\n    compartiments:\n      groupes_armes: [rfi]\n", encoding="utf-8")
    par_id, par_titre = ri.themes_des_flux(tmp_path / "cat.yaml", tmp_path / "eco")
    assert par_id["rfi"] == "Groupes armés, Sahel, Géopolitique, Afrique"
    assert par_titre["RFI secours"] == par_id["rfi"]
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": "https://r/1", "titre": "Attaque à Djibo", "source": "RFI secours", "genre": "flux"}])
    assert ri.completer_flux(c, par_titre) == 1
    assert ri.chercher(c, "Sahel") == []                                 # thèmes du flux : affichés, pas cherchés
    assert ri.chercher(c, "Djibo")[0]["themes"].startswith("Groupes armés")


def test_traduction_gardee_quota_et_partage(tmp_path):
    import traduction_titres as tt
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": "https://a/1", "titre": "大雨で川が氾濫", "date": "2026-12-06", "mots": "Climat"},
                   {"lien": "https://a/2", "titre": "Inondations à Nîmes", "date": "2026-12-05"},
                   {"lien": "https://a/3", "titre": "Floods hit Valencia", "date": "2026-12-04"},
                   {"lien": "https://a/4", "titre": "Hochwasser in Bayern", "date": "2026-12-03"},
                   {"lien": "https://a/5", "titre": "Ливни в Москве", "date": "2026-12-02"},
                   {"lien": "https://a/6", "titre": "石油価格が急騰", "date": "2026-12-01"}])
    langues = {"大": "ja", "Inon": "fr", "Floo": "en", "Hoch": "de", "Ливн": "ru", "石油": "ja"}
    det = lambda t: next(v for k, v in langues.items() if t.startswith(k))
    envoyes, locaux = [], []

    def trad(titre, src, email):
        envoyes.append((titre, src))
        if titre.startswith("石油"):
            raise tt.QuotaEpuise("statut 429")
        return "Inondations : la rivière déborde"

    def locale(titres, langue):
        locaux.append((tuple(titres), langue))
        return ["Inondations en Bavière" if langue == "de" else "Averses à Moscou" for _ in titres]
    e0 = {"jour": "j", "caracteres": 0, "titres": 0, "arret": ""}
    etat = tt.passage(c, "x@y", dict(e0), trad, det, pause=0, locale=locale)
    assert envoyes == [("大雨で川が氾濫", "ja"), ("石油価格が急騰", "ja")]          # MyMemory : le japonais seulement
    assert sorted(l for _, l in locaux) == ["de", "ru"]                              # allemand et russe : en local
    assert etat["titres"] == 1 and etat["arret"].startswith("MyMemory")
    fr = dict(c.execute("SELECT lien, titre_fr FROM docs").fetchall())
    assert fr["https://a/2"] == "" and fr["https://a/3"] == ""                       # français, anglais : non traduits
    assert fr["https://a/4"] == "Inondations en Bavière" and fr["https://a/5"] == "Averses à Moscou"
    assert fr["https://a/6"] is None                                                 # quota : rien d'enregistré
    assert {x["lien"] for x in ri.chercher(c, "inondations")} == {"https://a/1", "https://a/2", "https://a/4"}
    assert ri.chercher(c, "climat")[0]["lien"] == "https://a/1"
    # traducteur local absent : les titres attendent ; sans adresse MyMemory, le japonais attend aussi
    ri.ajouter(c, [{"lien": "https://a/7", "titre": "Hochwasser in Sachsen", "date": "2026-12-07"}])
    e = tt.passage(c, "", dict(e0), trad, det, pause=0, locale=lambda ts, l: None)
    assert e["local"] == {"de": "pas encore installé"}
    assert c.execute("SELECT titre_fr FROM docs WHERE lien='https://a/7'").fetchone()[0] is None
    # budget du jour
    ri.ajouter(c, [{"lien": "https://a/8", "titre": "大" * 60, "date": "2026-12-08"}])
    e = tt.passage(c, "x@y", {**e0, "caracteres": tt.BUDGET - 10}, trad, det, pause=0, locale=locale)
    assert e["arret"] == "budget du jour atteint"


def test_langue_prudente():
    import pytest
    pytest.importorskip("langdetect")              # installée sur le serveur par la tâche (uv run --with)
    import traduction_titres as tt
    assert tt.langue("Vance gets veeped") == ""                                      # trop court
    assert tt.langue("Trump defends Jensen Huang day after Nvidia CEO's grilling in Congress") == "en"
    assert tt.langue("Hakerzy powiązani z Chinami mieli włamać się do systemów CIA i FBI") == "pl"
    assert tt.langue("Esplosione nel cuore del nucleare di Putin, cinque morti") == "it"


def test_reponses_mymemory():
    import traduction_titres as tt, pytest
    assert tt.lire_reponse({"responseData": {"translatedText": "Bonjour"}, "responseStatus": 200}) == "Bonjour"
    for d in [{"responseData": {"translatedText": "MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE TRANSLATIONS FOR TODAY"},
               "responseStatus": 429},
              {"responseData": {"translatedText": "Bonjour"}, "responseStatus": 200, "quotaFinished": True},
              {"responseData": {"translatedText": "'XX' IS AN INVALID SOURCE LANGUAGE"}, "responseStatus": 403}, {}]:
        with pytest.raises(tt.QuotaEpuise):
            tt.lire_reponse(d)


def test_nuages(tmp_path):
    import json
    import recherche_nuages as rn
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": f"https://d/{i}", "titre": f"Drones et sécheresse {i}", "date": f"2026-12-0{1 + i % 9}"}
                   for i in range(7)] + [{"lien": "https://p/1", "titre": "Pêche artisanale", "date": "2026-12-01"}])
    j = tmp_path / "j.jsonl"
    j.write_text("\n".join(json.dumps({"q": "Drones", "lien": f"https://d/{i}", "note": 1}) for i in range(5))
                 + "\n" + json.dumps({"q": "pêche", "lien": "https://p/1", "note": 0}) + "\n", encoding="utf-8")
    notes = rn.compter_notes(j)
    assert notes == {"drones": 5, "peche": 1} or notes == {"drones": 5, "pêche": 1}
    g = rn.nuage_gauche(c, ["drones", "pêche", "sécheresse", "volcans"], notes, "2026-12-05")
    # drones : 5 notes sur 7 résultats → traité ; pêche : 1 résultat, 1 note → traité ; volcans : aucun résultat
    assert [e["terme"] for e in g] == ["sécheresse"]
    assert rn.nuage_gauche(c, ["a b", "sécheresse"], {}, "x") == rn.nuage_gauche(c, ["a b", "sécheresse"], {}, "x")
    r = tmp_path / "qa.jsonl"
    r.write_text(json.dumps({"titre": "Q1", "fin": "2027-01-01", "termes": ["volcanic eruption", "drones"]}) + "\n",
                 encoding="utf-8")
    r.write_text(json.dumps({"titre": "Will the 10-year Treasury yield close above 5%?", "fin": "2027-01-01",
                             "termes": ["volcanic eruption", "Treasury yield"]}) + "\n"
                 + json.dumps({"titre": "Will Lavrov visit Florida?", "fin": "2026-12-31",
                               "termes": ["Lavrov Florida", "Lavrov travel"]}) + "\n"
                 + json.dumps({"titre": "Will drones and drought hit?", "fin": "2027-02-01",
                               "termes": ["sécheresse", "drones sécheresse", "volcans"]}) + "\n", encoding="utf-8")
    d = rn.nuage_droite(c, r, notes)
    assert [(e["terme"], e["variantes"]) for e in d["termes"]] == [("sécheresse", 2)]        # un terme par question
    assert d["off"] == {"Rencontre": [{"question": "Will Lavrov visit Florida?", "url": None,
                                       "termes": ["Lavrov Florida", "Lavrov travel"]}],
                        "Marché, prix": [{"question": "Will the 10-year Treasury yield close above 5%?", "url": None,
                                          "termes": ["volcanic eruption", "Treasury yield"]}]}


def test_actualite_et_veille_separees(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": "https://f/1", "titre": "Causal link between drought and prices", "genre": "flux"},
                   {"lien": "https://b/1", "titre": "Sécheresse causal", "genre": "brief"},
                   {"lien": "https://z/1", "titre": "Causal inference toolkit", "genre": "veille"}])
    assert {r["lien"] for r in ri.chercher(c, "causal")} == {"https://f/1", "https://b/1"}
    assert [r["lien"] for r in ri.chercher(c, "causal", espace="veille")] == ["https://z/1"]
    assert {r["lien"] for r in ri.chercher(c, "causal", espace="inconnu")} == {"https://f/1", "https://b/1"}


def test_nuage_de_la_veille(tmp_path):
    import json
    import recherche_nuages as rn
    (tmp_path / "semaine-2026-12-05.md").write_text(
        "**1. [Causal toolkit](https://z.org/a)** — Zenodo · 2026-12-05 · score 12\nMots : causal*, Brier score\n\n"
        "**2. [Brier score decomposition](https://z.org/b)** — arXiv · 2026-12-04 · score 9\nMots : Brier score\n",
        encoding="utf-8")
    assert rn.candidats_veille(tmp_path) == ["causal", "Brier score"]
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, ri.depuis_veille(tmp_path) + [{"lien": "https://f/1", "titre": "Brier score news", "genre": "flux"}])
    j = tmp_path / "j.jsonl"
    j.write_text(json.dumps({"q": "causal", "lien": "https://z.org/a", "note": 1, "espace": "veille"}) + "\n",
                 encoding="utf-8")
    g = rn.nuage_gauche(c, rn.candidats_veille(tmp_path), rn.compter_notes(j, "veille"), "j", espace="veille")
    assert [(e["terme"], e["resultats"]) for e in g] == [("Brier score", 2)]       # causal traité ; flux ignoré
    assert rn.compter_notes(j) == {}                                                 # rien compté pour l'actualité


def test_signaux(tmp_path):
    import importlib, json, sys
    sys.path.insert(0, "serveur")
    api = importlib.import_module("recherche_api")
    j = tmp_path / "j.jsonl"
    j.write_text("\n".join(json.dumps(x) for x in [
        {"q": "a", "lien": "https://a/1", "signal": "bruit", "annule": False},
        {"q": "b", "lien": "https://a/1", "signal": "doublon", "annule": False},
        {"q": "b", "lien": "https://a/1", "signal": "doublon", "annule": True},
        {"q": "c", "lien": "https://a/2", "signal": "mots_faux", "annule": False},
        {"q": "c", "lien": "https://a/2", "note": 1}]) + "\n", encoding="utf-8")
    assert api.signaux_donnes({"https://a/1", "https://a/2", "https://a/3"}, j) == {
        "https://a/1": ["bruit"], "https://a/2": ["mots_faux"]}
    assert api.notes_donnees("c", j) == {"https://a/2": 1}          # un signal n'est pas une note


def test_bilan_et_termes_de_l_actualite(tmp_path):
    import json
    import recherche_nuages as rn
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": f"https://a/{i}", "titre": t, "date": "2026-12-04", "source": s, "genre": "flux"}
                   for i, (t, s) in enumerate([
                       ("Talks between Trump and Putin stall", "A"), ("Oil rises as Trump threatens Iran", "A"),
                       ("Allies doubt Trump on Ukraine", "B"), ("Status: Opinion, Revision", "C"),
                       ("Human medicines report: Foo, Status: Authorised", "C"), ("Markets fall after Putin speech", "B"),
                       ("Kremlin says Putin will travel", "A")])])
    t = rn.candidats_titres(c, min_docs=2, aujourdhui="2026-12-05")
    assert t[:2] == ["Trump", "Putin"] and "Status" not in t and "Opinion" not in t
    j = tmp_path / "j.jsonl"
    j.write_text("\n".join(json.dumps(x) for x in [
        {"q": "trump", "lien": "https://a/0", "note": 1, "origine": "nuage"},
        {"q": "trump", "lien": "https://a/1", "note": 1, "origine": "nuage"},
        {"q": "trump", "lien": "https://a/2", "note": 0},
        {"q": "putin", "lien": "https://a/5", "note": 0}, {"q": "putin", "lien": "https://a/6", "note": 0},
        {"q": "putin", "lien": "https://a/0", "note": 0},
        {"q": "x", "lien": "https://a/3", "signal": "bruit", "annule": False}]) + "\n", encoding="utf-8")
    b = rn.bilan(c, j, min_notes=2)
    assert b["notes"] == 6 and b["oui"] == 2 and b["par_origine"] == {"nuage": 2, "libre": 4}
    assert b["sources_utiles"][0]["nom"] == "A" and b["sources_decevantes"][0]["nom"] == "B"
    assert b["recherches_sans_oui"] == ["putin"] and b["sources_bruit"] == [{"nom": "C", "n": 1}]


def test_boucle_des_notes(tmp_path):
    import json
    import recherche_boucle as rb
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": f"https://a/{i}", "titre": f"Drones {i}", "date": f"2026-12-0{i + 1}", "source": s, "genre": "flux"}
                   for i, s in enumerate(["Bonne", "Mauvaise", "Bonne", "Mauvaise", "Neutre", "Mauvaise"])])
    j = tmp_path / "j.jsonl"
    lignes = [{"q": "drones", "lien": "https://a/0", "note": 1}, {"q": "drones", "lien": "https://a/2", "note": 1}]
    lignes += [{"q": f"r{k}", "lien": l, "note": 0} for k in range(2) for l in ("https://a/1", "https://a/3", "https://a/5")]
    lignes += [{"q": "x", "lien": "https://a/4", "signal": "bruit", "annule": False}]
    j.write_text("\n".join(json.dumps(x) for x in lignes) + "\n", encoding="utf-8")
    notes, sig = rb.lire(j)
    st = rb.stats_sources(c, notes)
    assert st["Bonne"] == [2, 2] and st["Mauvaise"] == [0, 6]
    res = ri.chercher(c, "drones")
    recents = [r["lien"] for r in rb.ordonner([dict(r) for r in res], st, sig, "recents")]
    assert recents[-1] == "https://a/4" and recents[0] == "https://a/5"           # bruit à la fin, sinon par date
    utiles = [r["lien"] for r in rb.ordonner([dict(r) for r in res], st, sig, "utiles")]
    assert utiles[:2] == ["https://a/2", "https://a/0"] and utiles[-1] == "https://a/4"
    assert abs(rb.utilite("Inconnue", st) - 0.35) < 1e-9                         # source jamais notée : neutre
    h = rb.hebdo(c, j, tmp_path / "prive")
    assert h["trous"] == 2 and h["sources_a_revoir"] == 1 and h["etiquettes"] == 6 and not h["pret_pour_entrainement"]
    revoir = json.loads((tmp_path / "prive" / "sources-a-revoir.json").read_text())["sources"]
    assert revoir[0]["source"] == "Mauvaise"


def test_contexte_incertain_et_champ(tmp_path):
    import importlib, json, sys
    import recherche_nuages as rn
    sys.path.insert(0, "serveur")
    api = importlib.import_module("recherche_api")
    assert api.contexte({"rang": "3", "page": 1, "score": "2.71828", "tri": "utiles", "champ": "traduction",
                         "autre": "x"}) == {"rang": 3, "page": 1, "score": 2.718, "tri": "utiles", "champ": "traduction"}
    assert api.contexte({"rang": "a", "tri": "n'importe"}) == {}
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": "https://a/1", "titre": "Floods in Spain", "genre": "flux", "mots": "climat"}])
    ri.poser_titre_fr(c, 1, "Floods in Spain", "climat", "Inondations en Espagne")
    assert ri.chercher(c, "floods")[0]["champ"] == "titre"
    assert ri.chercher(c, "inondations")[0]["champ"] == "traduction"
    assert ri.chercher(c, "climat")[0]["champ"] == "mots"
    j = tmp_path / "j.jsonl"
    j.write_text(json.dumps({"q": "floods", "lien": "https://a/1", "note": -1}) + "\n", encoding="utf-8")
    assert api.notes_donnees("floods", j) == {"https://a/1": -1}
    assert rn.compter_notes(j) == {"floods": 1}                       # « je ne sais pas » : terme traité
    b = rn.bilan(c, j)
    assert b["notes"] == 0 and b["incertains"] == 1


def test_traductions_qui_begaient(tmp_path):
    import traduction_locale as tl
    import traduction_titres as tt
    mauvais = ("G Vert Vert Vert Vert Vert Vert-d Vert Verten-Ftag parti parti parti parti fédéral fédéral: Brantner, "
               "co-président co-président, réélu à nouveau réélu réélu élu réélu élu élu")
    assert tl.degeneree(mauvais, "Grünen-Bundesparteitag: Brantner als Co-Vorsitzende wiedergewählt")
    assert not tl.degeneree("Congrès fédéral des Verts : Brantner réélue coprésidente",
                            "Grünen-Bundesparteitag: Brantner als Co-Vorsitzende wiedergewählt")
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": "https://a/1", "titre": "Grünen-Bundesparteitag: Brantner als Co-Vorsitzende wiedergewählt",
                    "genre": "flux"}, {"lien": "https://a/2", "titre": "Hochwasser in Bayern", "genre": "flux"}])
    ri.poser_titre_fr(c, 1, "x", "", mauvais)
    ri.poser_titre_fr(c, 2, "x", "", "Inondations en Bavière")
    assert tt.reparer(c) == 1
    fr = dict(c.execute("SELECT lien, titre_fr FROM docs").fetchall())
    assert fr["https://a/1"] is None and fr["https://a/2"] == "Inondations en Bavière"
    assert ri.chercher(c, "parti") == []                          # l'index plein texte a suivi

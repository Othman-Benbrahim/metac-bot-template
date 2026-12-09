"""2026-11-25 : briefs standardisés (brief.py) — contrôles par le code, relais, rendu."""
import json
import re

import brief as b

TEXTE = ("Selon le SIPRI, les stocks d'ogives nucléaires atteignent 9 745 en 2026. La Chine a ajouté une centaine d'ogives "
         "en un an, d'après le rapport annuel publié lundi à Stockholm par l'institut.")
ROUTAGE = [(re.compile(r"nucl[ée]aire", re.I), {"militaire:arsenaux_nucleaires"})]
NOMS = {"militaire:arsenaux_nucleaires": "Arsenaux nucléaires"}


def test_chiffre_present():
    assert b.chiffre_present("9 745", TEXTE) and b.chiffre_present("9745", TEXTE)
    assert not b.chiffre_present("12 241", TEXTE)
    assert b.chiffre_present("", TEXTE)


def test_recopie_retiree():
    copie = "les stocks d'ogives nucléaires atteignent 9 745 en 2026 La Chine a ajouté une centaine"
    assert b.recopie(copie, TEXTE) and not b.recopie("Le SIPRI compte 9 745 ogives en stock.", TEXTE)


def test_controler():
    d = {"titre": "Ogives", "faits": [
        {"fait": "Le SIPRI estime le stock mondial à 9 745 ogives.", "chiffre": "9 745", "origine": "SIPRI"},
        {"fait": "Un chiffre inventé.", "chiffre": "12 241", "origine": "SIPRI"},
        {"fait": "les stocks d'ogives nucléaires atteignent 9 745 en 2026 La Chine a ajouté une centaine", "chiffre": "", "origine": ""}],
        "ce_que_ca_change": " ".join(["mot"] * 80), "compartiments": ["militaire:arsenaux_nucleaires", "inventé:x"], "limites": ["a", "b", "c"]}
    r = b.controler(d, TEXTE, "exemple.com", ["militaire:arsenaux_nucleaires"])
    assert [f["statut"] for f in r["faits"]] == ["relayé (attribué à SIPRI)", "chiffre non retrouvé dans la source"]
    assert r["compartiments"] == ["militaire:arsenaux_nucleaires"] and len(r["ce_que_ca_change"].split()) == b.MOTS_MAX_CHANGE
    assert len(r["limites"]) == 2


def test_relais_saute_et_bascule(monkeypatch):
    monkeypatch.setenv("CLE_B", "x")
    monkeypatch.setenv("CLE_C", "x")
    vus = []

    def appel(m, msgs):
        vus.append(m)
        if m == "b":
            raise TimeoutError("quota")
        return '{"titre": "t", "faits": []}'
    t, m = b.appeler([], relais=[("a", "CLE_ABSENTE"), ("b", "CLE_B"), ("c", "CLE_C")], appel=appel)
    assert m == "c" and vus == ["b", "c"]


def test_traiter_bout_en_bout(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "DOSSIER", tmp_path)
    rep = json.dumps({"titre": "Arsenaux nucléaires en hausse", "faits": [
        {"fait": "Le SIPRI estime le stock mondial à 9 745 ogives.", "chiffre": "9 745", "origine": "SIPRI"}],
        "ce_que_ca_change": "Confirme la hausse des arsenaux.", "compartiments": ["militaire:arsenaux_nucleaires"], "limites": ["Estimation."]})
    item = {"url": "https://exemple.com/a", "titre": "Le nucléaire militaire progresse", "resume": ""}
    r = b.traiter(item, ROUTAGE, NOMS, "2026-11-25", appel=lambda m, msgs: rep, lecteur=lambda u: f"<p>{TEXTE}</p>",
                  relais=[("modele-test", None)])
    assert r["statut"] == "ok" and r["compartiments"] == ["militaire:arsenaux_nucleaires"]
    md = (tmp_path / r["fichier"]).read_text(encoding="utf-8")
    assert "relayé (attribué à SIPRI)" in md and "Arsenaux nucléaires" in md and r["mots"] < 200
    assert b.traiter({"url": "https://fr.news-pravda.com/x", "titre": "nucléaire", "resume": ""}, ROUTAGE, NOMS, "2026-11-25")["statut"] == "domaine_de_manipulation"
    assert b.traiter({"url": "https://exemple.com/b", "titre": "météo", "resume": ""}, ROUTAGE, NOMS, "2026-11-25")["statut"] == "filtre_aucun_terme"


def test_meme_media():
    assert b._meme_media("Le Grand Continent", "legrandcontinent.eu") and b._meme_media("Atlantic Council", "atlanticcouncil.org")
    assert b._meme_media("le média", "x.com") and not b._meme_media("Reuters", "atlanticcouncil.org")


def test_croiser_questions():
    import briefs_questions as bq
    qs = {"1": {"question_id": "1", "titre": "Will nuclear stockpiles rise?", "url": "u", "echeance": "2027-01-01"},
          "2": {"question_id": "2", "titre": "Will it rain?", "url": "v", "echeance": "2027-01-01"}}
    briefs = [{"jour": "2026-11-25", "url": "https://x", "fichier": "f.md", "compartiments": ["militaire:arsenaux_nucleaires"],
               "brief": {"titre": "Ogives"}}]
    r = bq.croiser(qs, briefs, lambda t: ({"militaire:arsenaux_nucleaires"} if "nuclear" in t else set(), []))
    assert [x["question_id"] for x in r] == ["1"] and r[0]["briefs"][0]["titre"] == "Ogives"


def test_media_etat():
    d = {"faits": [{"fait": "La Russie annonce un accord.", "chiffre": "", "origine": "TASS"}]}
    assert b.controler(d, "texte", "tass.com", [])["faits"][0]["statut"].startswith("affirmé par un média d'État")


def test_score_et_choix():
    P = {"dec": [(b._motifs(["coup", "coup d'État"]), False), (b._motifs(["ban"]), True)],
         "ent": [b._motifs(["Nvidia"])], "pays": [re.compile(r"Mali")], "ouvertes": {"x:y"}}
    assert b.score("Coup in Mali", [], P) == 5 and b.score("Coup rumours", [], P) == 2
    assert b.score("Nvidia ban", [], P) == 5 and b.score("Total ban", [], P) == 0 and b.score("Nvidia earnings", [], P) == 0
    assert b.score("rien", ["x:y"], P) == 3
    files = {"a": [{"t": 1, "score": 0}, {"t": 2, "score": 5}], "b": [{"t": 3, "score": 0}], "c": [{"t": 4, "score": 8}, {"t": 5, "score": 7}]}
    assert [x["t"] for x in b.choisir(files, 4)] == [4, 2, 3, 5]


def test_entites_cia():
    import collecte_entites as ce
    l = json.dumps({"schema": "Person", "properties": {"name": ["Emmanuel MACRON"], "country": ["fr"],
                    "positionOccupancies": [{"schema": "Occupancy", "properties": {"post": [{"schema": "Position", "properties": {"name": ["President"], "topics": ["gov.national", "gov.head"]}}]}}]}})
    l2 = json.dumps({"schema": "Person", "properties": {"name": ["Jean Dupont"], "positionOccupancies": [{"properties": {"post": [{"schema": "Position", "properties": {"name": ["Vice President"]}}]}}]}})
    l3 = json.dumps({"schema": "Person", "properties": {"name": ["Leonardo VILLAR Gomez"], "positionOccupancies": [{"properties": {"post": [{"schema": "Position", "properties": {"name": ["President, Bank of the Republic"], "topics": ["gov.national"]}}]}}]}})
    p = ce.personnes_cia(l + "\n" + l2 + "\n" + l3)
    assert p[0]["chef"] and p[0]["nom"] == "Emmanuel Macron" and p[0]["famille"] == "Macron" and not p[1]["chef"] and not p[2]["chef"]
    assert ce.variantes("Emmanuel Macron", True) == ["Emmanuel Macron", "Macron"] and ce.variantes("Philip Pierre", True, "Pierre") == ["Philip Pierre"] and ce.variantes("Jean Dupont", False) == ["Jean Dupont"]


def test_cabinet_maison_blanche():
    import collecte_entites as ce
    html = """<div><h3>Scott Bessent</h3><p>Secretary of the Treasury</p></div><div><h3>Todd Blanche</h3><p>Attorney General</p></div>
    <div><h3>John Ratcliffe</h3><span>Director of the Central Intelligence Agency</span></div><p>Learn more</p><p>Read Bio</p>"""
    r = ce.cabinet_maison_blanche(html)
    assert [(x["nom"], x["poste"]) for x in r] == [("Scott Bessent", "Secretary of the Treasury"), ("Todd Blanche", "Attorney General"),
                                                   ("John Ratcliffe", "Director of the Central Intelligence Agency")]


def test_date_iso_du_flux():
    import brief
    assert brief.date_iso("Thu, 13 Nov 2026 10:00:00 +0000") == "2026-11-13"
    assert brief.date_iso("2026-11-13T22:30:00Z") == "2026-11-13"
    assert brief.date_iso("") is None and brief.date_iso("hier") is None


def test_trop_ancien():
    import brief
    assert brief.trop_ancien("Thu, 13 Nov 2026 10:00:00 +0000", "2026-11-29")
    assert not brief.trop_ancien("2026-11-26T08:00:00Z", "2026-11-29")      # 3 jours : gardé
    assert not brief.trop_ancien("", "2026-11-29") and not brief.trop_ancien("hier", "2026-11-29")


def test_trop_ancien_date_impossible():
    import brief
    assert brief.trop_ancien("2026-11-31T08:00:00Z", "2026-11-29") is False


def test_secours_zai_au_format_openai(monkeypatch):
    import types, litellm
    import brief
    vus = {}

    def faux(**k):
        vus.update(k)
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(content='{"faits": []}'))])
    monkeypatch.setattr(litellm, "completion", faux)
    monkeypatch.setenv("ZAI_API_KEY", "cle-de-test")
    t, m = brief.appeler([{"role": "user", "content": "x"}], relais=[("zai/glm-4.7-flash", "ZAI_API_KEY")])
    assert m == "zai/glm-4.7-flash" and vus["model"] == "openai/glm-4.7-flash"
    assert vus["api_base"] == "https://api.z.ai/api/paas/v4" and vus["api_key"] == "cle-de-test"
    assert ("zai/glm-4.7-flash", "ZAI_API_KEY") in brief.RELAIS


def test_file_telephone(tmp_path, monkeypatch):
    """2026-12-09 : file du téléphone (articles au-delà du plafond du serveur), sans texte d'article."""
    monkeypatch.setattr(b, "DOSSIER", tmp_path)
    monkeypatch.setattr(b, "FILE_TELEPHONE", tmp_path / "file-telephone.json")
    items = [{"url": "https://exemple.com/a", "titre": "Le nucléaire militaire en Chine", "resume": "", "date": "",
              "famille": "chine", "score": 5},
             {"url": "https://exemple.com/b", "titre": "météo", "resume": ""},
             {"url": "https://fr.news-pravda.com/x", "titre": "nucléaire", "resume": ""}]
    assert b.ecrire_file_telephone(items, ROUTAGE, NOMS, "2026-12-09") == 1
    d = json.loads((tmp_path / "file-telephone.json").read_text(encoding="utf-8"))
    a = d["articles"][0]
    assert d["jour"] == "2026-12-09" and a["permis"] == [["militaire:arsenaux_nucleaires", "Arsenaux nucléaires"]]
    assert a["media"] == "exemple.com" and isinstance(a["pays"], list) and set(a) >= {"classe", "famille", "score", "publie"}

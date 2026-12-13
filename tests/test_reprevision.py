import json

import reprevision as rp


def _ecrire(p, L):
    p.write_text("\n".join(json.dumps(x) for x in L) + "\n", encoding="utf-8")


def test_noms_et_pertinence():
    assert rp.noms_acteurs(["Transportation Security Administration (TSA)", "Holtec International"]) == \
        {"tsa", "transportation", "holtec"}
    q = {"titre": "Will the fuel loading of the Palisades reactor core be completed before December 16, 2026?",
         "acteurs": ["Holtec International", "Nuclear Regulatory Commission (NRC)"]}
    assert rp.pertinent("Palisades reactor now fully loaded", q)
    assert rp.pertinent("NRC approves restart step", q)
    assert not rp.pertinent("International stocks rally", q)


def _monter(tmp_path, monkeypatch, file=()):
    monkeypatch.chdir(tmp_path)
    reg = tmp_path / "registre"
    reg.mkdir()
    for nom in ("ACTEURS", "JOURNAL", "FILE", "VUS", "BILAN"):
        monkeypatch.setattr(rp, nom, reg / getattr(rp, nom).name)
    _ecrire(reg / "questions-acteurs.jsonl", [
        {"question_id": "1", "titre": "Will the fuel loading of the Palisades reactor core be completed before December 16, 2026?", "fin": "2026-12-16",
         "url": "https://www.metaculus.com/questions/46753", "acteurs": ["Holtec International"], "termes": ["Palisades fuel"]}])
    _ecrire(reg / "journal-bot.jsonl", [{"question_id": "1", "date_information": "2026-11-26", "p_poste": 0.08,
                                         "mode": "tournament", "url": "https://www.metaculus.com/questions/46753"}])
    if file:
        _ecrire(reg / "a-reprevoir.jsonl", list(file))
    return reg


RES = {"resultats": [
    {"titre": "Palisades reactor now fully loaded", "url": "https://wsjm.com/a", "domaine": "wsjm.com", "publie": "2026-11-30"},
    {"titre": "Palisades fuel loading odds", "url": "https://polymarket.com/x", "domaine": "polymarket.com", "publie": "2026-11-30"},
    {"titre": "Palisades plant history", "url": "https://ex.org/old", "domaine": "ex.org", "publie": "2026-11-20"}]}


def test_un_fait_nouveau_entre_dans_la_file_puis_le_bot_le_lit(tmp_path, monkeypatch):
    reg = _monter(tmp_path, monkeypatch)
    vus = []
    B = rp.principal("2026-12-01", ouverts=None, chercher=lambda q, j: RES, demander=lambda m: vus.append(m) or {"change": "oui", "phrase": "chargement fini"})
    assert B["en_file"] == 1 and len(vus) == 1                     # la foule et le fait ancien sont écartés avant le modèle
    L = json.loads((reg / "a-reprevoir.jsonl").read_text().splitlines()[0])
    assert L["source"] == "https://wsjm.com/a" and L["derniere_prevision"] == "2026-11-26"
    F = rp.a_reprevoir("2026-12-01", reg)
    assert set(F) == {"1"}                                         # jamais le numéro de page
    # le même lien n'est jamais rejugé
    B2 = rp.principal("2026-12-02", ouverts=None, chercher=lambda q, j: RES, demander=lambda m: {"change": "oui"})
    assert B2["juges"] == 0
    # reprévision faite : la question sort de la file
    _ecrire(reg / "journal-bot.jsonl", [{"question_id": "1", "date_information": "2026-12-01", "p_poste": 0.9}])
    rp._CACHE.clear()
    assert rp.a_reprevoir("2026-12-02", reg) == {}


def test_garde_fous(tmp_path, monkeypatch):
    reg = _monter(tmp_path, monkeypatch)
    # « non » du modèle : rien
    assert rp.principal("2026-12-01", ouverts=None, chercher=lambda q, j: RES, demander=lambda m: {"change": "non"})["en_file"] == 0
    # moins de 3 jours depuis la dernière prévision : refus
    (reg / "reprevision-vus.json").unlink()
    _ecrire(reg / "journal-bot.jsonl", [{"question_id": "1", "date_information": "2026-11-29", "p_poste": 0.08}])
    B = rp.principal("2026-12-01", ouverts=None, chercher=lambda q, j: RES, demander=lambda m: {"change": "oui"})
    assert B["en_file"] == 0 and "moins de 3 jours" in " ".join(B["refus"])
    # entrée trop ancienne : hors de la file
    _ecrire(reg / "a-reprevoir.jsonl", [{"date": "2026-11-20", "question_id": "1", "url_question": ""}])
    rp._CACHE.clear()
    assert rp.a_reprevoir("2026-12-01", reg) == {}
    # question fermée aux prévisions : ignorée
    _ecrire(reg / "journal-bot.jsonl", [{"question_id": "1", "date_information": "2026-11-26", "p_poste": 0.08}])
    (reg / "reprevision-vus.json").unlink()
    assert rp.principal("2026-12-01", ouverts=set(), chercher=lambda q, j: RES, demander=lambda m: {"change": "oui"})["questions"] == 0
    # panne du modèle : le lien n'est pas marqué vu
    B = rp.principal("2026-12-01", ouverts=None, chercher=lambda q, j: RES, demander=lambda m: None)
    assert B["en_file"] == 0 and not json.loads((reg / "reprevision-vus.json").read_text()).get("1")
    # « yes » compte
    assert rp.principal("2026-12-01", ouverts=None, chercher=lambda q, j: RES, demander=lambda m: {"change": "yes"})["en_file"] == 1


def test_plafond_par_jour(tmp_path, monkeypatch):
    reg = _monter(tmp_path, monkeypatch, file=[{"date": "2026-12-01", "question_id": str(i)} for i in range(10, 15)])
    B = rp.principal("2026-12-01", ouverts=None, chercher=lambda q, j: RES, demander=lambda m: {"change": "oui"})
    assert B["en_file"] == 0 and "plafond de 5 par jour" in B["refus"]


def test_relais_compte_les_reprevisions():
    from types import SimpleNamespace
    import relais_bot as rb
    deja = SimpleNamespace(already_forecasted=True, open_time=None)
    assert rb.en_attente([deja]) == 0
    assert rb.en_attente([deja], a_reprevoir=lambda q: True) == 1
    assert rb.en_attente([deja], a_reprevoir=lambda q: True, ecartee=lambda q: True) == 0      # mise à l'écart respectée


def test_fait_nouveau_en_tete_de_la_recherche(monkeypatch):
    from types import SimpleNamespace
    import alphabet_bot as ab
    monkeypatch.delenv("ALPHABET_REPREVOIR", raising=False)
    monkeypatch.setattr(rp, "a_reprevoir", lambda *a, **k: {"47010": {"derniere_prevision": "2026-11-26", "publie": "2026-11-30",
                                                                    "fait": "Palisades fully loaded", "domaine": "wsjm.com", "source": "https://wsjm.com/a"}})
    q = SimpleNamespace(id_of_question=47010, id_of_post=46753, page_url="https://www.metaculus.com/questions/46753")
    t = ab._fait_nouveau(q)
    assert "NEW FACT SINCE OUR LAST FORECAST (2026-11-26)" in t and "Palisades fully loaded" in t
    assert ab._a_reprevoir(q) and not ab._a_reprevoir(q, manuel_seul=True)


def test_numero_de_page_jamais_confondu(monkeypatch):
    """Cas réel : la question 46884 (page 46624) et la question 47142, dont la PAGE porte le numéro 46884."""
    from types import SimpleNamespace
    import alphabet_bot as ab
    monkeypatch.delenv("ALPHABET_REPREVOIR", raising=False)
    monkeypatch.setattr(rp, "a_reprevoir", lambda *a, **k: {"46884": {"fait": "Engie", "derniere_prevision": "x"}})
    vraie = SimpleNamespace(id_of_question=46884, id_of_post=46624, page_url="https://www.metaculus.com/questions/46624")
    autre = SimpleNamespace(id_of_question=47142, id_of_post=46884, page_url="https://www.metaculus.com/questions/46884")
    assert ab._a_reprevoir(vraie) and not ab._a_reprevoir(autre)
    assert ab._fait_nouveau(autre) == ""
    # deux questions d'un même groupe (même page) : seule celle de la file
    s1 = SimpleNamespace(id_of_question=43329, id_of_post=43325, page_url="https://www.metaculus.com/questions/43325")
    s2 = SimpleNamespace(id_of_question=43330, id_of_post=43325, page_url="https://www.metaculus.com/questions/43325")
    monkeypatch.setattr(rp, "a_reprevoir", lambda *a, **k: {"43329": {}})
    assert ab._a_reprevoir(s1) and not ab._a_reprevoir(s2)


def test_interrupteur(monkeypatch):
    import alphabet_bot as ab
    monkeypatch.setattr(rp, "a_reprevoir", lambda *a, **k: {"1": {}})
    monkeypatch.setenv("ALPHABET_REPREVISION_ANNONCE", "0")
    assert ab._file_annonces() == {}

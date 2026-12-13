import couches as c


def r(j, u, t, d="ex.org", n=(), p=(), m=()):
    return {"j": j, "u": u, "t": t, "d": d, "n": list(n), "p": list(p), "m": list(m)}


def test_nuage_exclut_les_articles_traites():
    rows = [r("2026-12-01", "https://a/1", "Titre un", d="a.org", n=["Pezeshkian"]),
            r("2026-12-01", "https://a/2", "Titre deux", d="b.org", n=["Pezeshkian"]),
            r("2026-12-01", "https://a/3", "Titre trois", d="c.org", n=["Pezeshkian"]),
            r("2026-12-01", "https://a/4", "Titre quatre", d="a.org", n=["Fauxnom"]),
            r("2026-12-01", "https://a/5", "Titre cinq", d="a.org", n=["Fauxnom"])]
    nu = c.nuage(rows, {"https://a/3"})
    assert nu[0]["terme"] == "Pezeshkian" and nu[0]["n"] == 2
    assert {x["lien"] for x in nu[0]["articles"]} == {"https://a/1", "https://a/2"}
    assert all(x["terme"] != "Fauxnom" for x in nu)      # une seule source : pas dans le nuage


def test_montee_respecte_la_chauffe_et_les_seuils():
    jour = [r("2026-12-15", f"https://a/{i}", f"Titre {i}", n=["Mamdani"]) for i in range(4)]
    histo_court = [r(f"2026-12-0{k}", f"https://h/{k}", "x") for k in range(1, 6)]   # 5 jours < 7
    assert c.montee(jour, histo_court, "2026-12-15") == []
    histo = [r(f"2026-12-{k:02d}", f"https://h/{k}", "x") for k in range(1, 15)]
    a = c.montee(jour, histo, "2026-12-15")
    assert a and a[0]["terme"] == "Mamdani" and a[0]["n_jour"] == 4
    habituel = histo + [r(f"2026-12-{k:02d}", f"https://m/{k}", "y", n=["Mamdani"]) for k in range(1, 15)]
    assert c.montee(jour, habituel, "2026-12-15")            # 1 par jour d'habitude : 4 >= 4 x 1, seuil inclusif
    habituel2 = habituel + [r(f"2026-12-{k:02d}", f"https://m2/{k}", "z", n=["Mamdani"]) for k in range(1, 15)]
    assert c.montee(jour, habituel2, "2026-12-15") == []


def test_inattendue():
    histo = [r("2026-12-01", f"https://n/{i}", "NASA launches Artemis mission", d="nasa.gov") for i in range(25)]
    jour = [r("2026-12-02", "https://n/x", "Will Israel and Hamas agree to a ceasefire?", d="nasa.gov")]
    fam_h, fam_j = c._famille(histo[0]["t"]), c._famille(jour[0]["t"])
    a = c.inattendue(jour, histo)
    if fam_j and fam_j != fam_h:
        assert a and a[0]["source"] == "nasa.gov"


def test_classement_une_histoire_une_fois_et_source_primaire():
    et = {"fda.gov": {"type": "primaire_officielle", "proprietaire_ou_financeur": "FDA"},
          "cnn.com": {"type": "presse_generaliste", "proprietaire_ou_financeur": "WBD"}}
    rows = [r("2026-12-01", "https://cnn.com/x", "FDA approves Leqembi Iqlik", d="cnn.com", n=["FDA", "Leqembi Iqlik"]),
            r("2026-12-01", "https://fda.gov/y", "FDA approves Leqembi Iqlik injection", d="fda.gov",
              n=["FDA", "Leqembi Iqlik"])]
    out = c.classement(rows, set(), set(), et, 5)
    assert len(out) == 1 and out[0]["source"] == "fda.gov" and out[0]["sources_independantes"] == 2


def test_historique_valide_exclut_le_rattrapage():
    histo = [r("2026-11-20", f"https://o/{i}", "x") for i in range(10)] + \
            [r("2026-11-28", f"https://p/{i}", "y") for i in range(900)] + \
            [r("2026-11-29", f"https://q/{i}", "z") for i in range(100)]
    ok = c.historique_valide(histo, 1000)
    assert {x["j"] for x in ok} == {"2026-11-28"}


def test_isole_une_alerte_par_article(monkeypatch):
    """2026-11-29 : un article seul sur trois compartiments ouverts sort une fois, compartiments réunis."""
    monkeypatch.setattr(c, "_rattacher", lambda t: {"a:x", "b:y", "c:z"} if "Fed" in t else set())
    rows = [r("2026-12-01", "https://a/1", "Fed holds rates")]
    out = c.isole(rows, {"a:x", "b:y", "c:z"})
    assert len(out) == 1 and out[0]["compartiments"] == ["a:x", "b:y", "c:z"] and out[0]["terme"] == "a:x, b:y, c:z"


def test_essai_briefs_classement_en_tete_de_file(tmp_path, monkeypatch):
    import json as _json
    import brief
    import couches
    import lecture_mecanique as lm
    f = tmp_path / "file-telephone.json"
    f.write_text(_json.dumps({"jour": "2026-12-14", "articles": [{"url": f"u{i}", "famille": "monde"} for i in range(30)]}),
                 encoding="utf-8")
    monkeypatch.setattr(lm, "routage", lambda: ([], []))
    monkeypatch.setattr(brief, "noms_compartiments", lambda: {})
    monkeypatch.setattr(brief, "entrees_telephone",
                        lambda items, routage, noms: [dict(x, permis=[["c", ""]]) for x in items if x["url"] != "sans"])
    monkeypatch.setattr(couches, "traites", lambda jour: {"deja"} if jour == "2026-12-13" else set())
    ombre = [{"lien": "deja", "titre": "t"}, {"lien": "u3", "titre": "t"}, {"lien": "sans", "titre": "t"}] + \
            [{"lien": f"c{i}", "titre": "t", "score": 9} for i in range(20)]
    assert couches.prefixer_file_telephone(ombre, f) == 15          # 16 pris (déjà rédigé et déjà en file exclus), 1 sans compartiment
    d = _json.loads(f.read_text(encoding="utf-8"))
    assert len(d["articles"]) == 30 and [a["famille"] for a in d["articles"][:15]] == ["classement"] * 15
    assert d["articles"][0]["url"] == "c0" and d["articles"][15]["url"] == "u0"
    assert couches.prefixer_file_telephone(ombre, f) == 0           # une seule fois par file
    f.write_text(_json.dumps({"jour": "2026-12-27", "articles": []}), encoding="utf-8")
    assert couches.prefixer_file_telephone(ombre, f) == 0           # hors des nuits de l'essai


def test_rapprocher_briefs_jours_suivants(tmp_path, monkeypatch):
    import json
    import couches
    j = tmp_path / "classement.jsonl"
    j.write_text("".join(json.dumps(x) + "\n" for x in [
        {"jour": "2026-12-11", "cle": "a", "lien": "u1", "dans_les_briefs": False},
        {"jour": "2026-12-11", "cle": "b", "lien": "u2", "dans_les_briefs": False},
        {"jour": "2026-12-01", "cle": "c", "lien": "u3", "dans_les_briefs": False}]))
    briefs = {"2026-12-12": {"u1"}, "2026-12-01": {"u3"}}
    monkeypatch.setattr(couches, "traites", lambda d: briefs.get(d, set()))
    assert couches.rapprocher_briefs("2026-12-12", j) == 1
    L = [json.loads(l) for l in j.read_text().splitlines()]
    assert [x["dans_les_briefs"] for x in L] == [True, False, False]       # le vieux jour n'est pas touché

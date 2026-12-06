import json
from datetime import date

import recherche_briques as rbq
import recherche_index as ri


def _index(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    docs = [{"lien": f"https://k/{k}", "titre": f"Ukraine front news {k}", "date": "2026-12-0{}".format(k % 5 + 1),
             "source": "Kyiv Post", "genre": "flux", "themes": "Ukraine, Europe"} for k in range(4)]
    docs += [{"lien": f"https://b/{k}", "titre": f"Ukraine talks {k}", "date": "2026-12-05", "source": "Big Wire",
              "genre": "flux", "themes": "Monde"} for k in range(4)]
    docs += [{"lien": f"https://n/{k}", "titre": f"Ukraine gossip {k}", "date": "2026-12-05", "source": "Bruit Mag",
              "genre": "flux", "themes": "Ukraine"} for k in range(3)]
    ri.ajouter(c, docs)
    return c


def test_calculer_themes_notes_exclusions(tmp_path):
    c = _index(tmp_path)
    notes = {("ukraine", f"https://b/{k}"): {"q": "Ukraine", "note": 1} for k in range(3)}
    notes |= {("ukraine", f"https://n/{k}"): {"q": "Ukraine", "note": 0} for k in range(3)}
    carnet = rbq.calculer(c, notes, [{"domaine": "x.org", "question": "Will Volodymyr Zelensky meet Putin in 2026?"}])
    t = carnet["termes"]
    sources = {x["source"] for x in t["ukraine"]}
    assert "Kyiv Post" in sources                       # thème du flux
    assert "Big Wire" in sources                        # trois « oui » sur « Ukraine »
    assert "Bruit Mag" not in sources                   # thème Ukraine, mais jugée inutile 3 fois sur 3 : exclue
    assert any(x["source"] == "x.org" for x in t.get("zelensky", []))   # source ajoutée pour une question


def test_theme_trop_large_ignore(tmp_path):
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": f"https://s{k}/1", "titre": "x", "date": "2026-12-05", "source": f"S{k}", "genre": "flux",
                    "themes": "Monde"} for k in range(rbq.MAX_THEME + 1)])
    assert "monde" not in rbq.calculer(c, {})["termes"]


def test_cibler_ordre_et_bruit():
    carnet = {"ukraine": [{"source": "A", "score": 0.5, "raisons": []}]}
    res = [{"lien": "1", "source": "B", "date": "2026-12-06"}, {"lien": "2", "source": "A", "date": "2026-12-05"},
           {"lien": "3", "source": "A", "date": "2026-12-04", "signaux": ["bruit"]},
           {"lien": "4", "source": "C", "date": "2026-12-03"}]
    out = rbq.cibler(res, carnet, rbq.cles_texte("Ukraine"))
    assert [r["lien"] for r in out] == ["2", "1", "4", "3"]
    assert out[0]["ciblee"] and out[0]["brique"] == ["ukraine"] and not out[1]["ciblee"]
    assert [r["lien"] for r in rbq.cibler([dict(r) for r in res], {}, ["ukraine"])] == ["1", "2", "4", "3"]   # pas de brique


def test_mode_question_ciblee_en_tete(tmp_path, monkeypatch):
    import recherche_question as rq
    monkeypatch.setattr(rq, "decouper", lambda q, registre=None, auj=None, _d=rq.decouper: _d(q, tmp_path / "x.jsonl", date(2026, 12, 5)))
    c = ri.ouvrir(tmp_path / "i.sqlite")
    ri.ajouter(c, [{"lien": f"https://e/{k}", "titre": f"Eisenkot Israel coalition talks {k}", "date": "2026-12-04",
                    "source": "Grand", "genre": "flux"} for k in range(5)]
               + [{"lien": "https://t/1", "titre": "Eisenkot Israel old note", "date": "2026-11-20", "source": "Times IL", "genre": "flux"}])
    q = "Will Gadi Eisenkot be Prime Minister of Israel on December 31, 2026?"
    carnet = {"eisenkot": [{"source": "Times IL", "score": 0.6, "raisons": []}]}
    r = rq.chercher_question(c, q, 50, carnet=carnet, aujourdhui=date(2026, 12, 5))
    vrais = [x for x in r["resultats"] if not x.get("exploration")]
    assert vrais[0]["lien"] == "https://t/1" and vrais[0]["ciblee"]
    assert not rq.chercher_question(c, q, 50, aujourdhui=date(2026, 12, 5))["resultats"][0]["ciblee"]


def test_charger(tmp_path):
    f = tmp_path / "b.json"
    assert rbq.charger(f) == {}
    f.write_text(json.dumps({"termes": {"iran": [{"source": "A", "score": 0.5}]}}))
    assert "iran" in rbq.charger(f)


def test_tiret_long():
    assert rbq.cles_texte("Guerre Russie–Ukraine") == ["guerre", "russie", "ukraine"]

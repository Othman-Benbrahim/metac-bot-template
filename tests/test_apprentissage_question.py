import json

import pytest


def _notes(tmp_path, n_q, bon):
    """n_q questions ; dans chacune, des articles utiles (oui) et inutiles (non) qui diffèrent par l'indice `bon`."""
    import random
    rnd = random.Random(1)
    L = []
    for q in range(n_q):
        for k in range(6):
            utile = k % 2 == 0
            r = {"objets": rnd.random(), "famille": rnd.random(), "sens": rnd.random(), "source": 0.35,
                 "fraicheur": rnd.random()}
            r[bon] = 0.8 + 0.2 * rnd.random() if utile else 0.2 * rnd.random()
            L.append({"q": f"question {q}", "lien": f"https://x/{q}/{k}", "note": int(utile), "mode": "question",
                      "date": f"2026-12-{1 + q // 10:02d}T{q % 10:02d}:00:00Z", "raisons": r})
    j = tmp_path / "j.jsonl"
    j.write_text("\n".join(json.dumps(x) for x in L) + "\n", encoding="utf-8")
    return j


def test_le_challenger_gagne_quand_un_indice_compte(tmp_path):
    pytest.importorskip("sklearn")
    import apprentissage_question as aq
    j = _notes(tmp_path, 60, "fraicheur")                 # les poids de départ comptent peu la fraîcheur
    poids, etat = tmp_path / "poids.json", tmp_path / "etat.json"
    r = aq.cycle(j, poids, etat)
    assert r["test_mesurables"] == 18 and r["decision"].startswith("CHALLENGER RETENU")
    assert json.loads(poids.read_text())["poids"]["fraicheur"] > 1
    r2 = aq.cycle(j, poids, etat)                         # rien de nouveau : on attend
    assert r2["decision"].startswith("attente : moins de 20")
    assert "question 0" not in json.dumps(r) and "https://" not in json.dumps(r)           # aucune question ni lien


def test_trop_peu_de_questions(tmp_path):
    pytest.importorskip("sklearn")
    import apprentissage_question as aq
    r = aq.cycle(_notes(tmp_path, 10, "sens"), tmp_path / "p.json", tmp_path / "e.json")
    assert r["decision"].startswith("attente : 3 questions de test")
    assert not (tmp_path / "p.json").exists()

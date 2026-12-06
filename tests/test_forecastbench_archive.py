import json
from datetime import date

import forecastbench_archive as fa


def test_jeux():
    assert fa.jeux(date(2026, 12, 6), 3) == ["2026-12-06", "2026-11-22", "2026-11-08"]
    assert fa.jeux(date(2026, 12, 5), 1) == ["2026-11-22"]


def test_nettoyage_sans_cotes_ni_metaculus():
    marche = {"source": "polymarket", "id": "1", "question": "Q?", "freeze_datetime_value": "0.29",
              "freeze_datetime_value_explanation": "The market price.", "source_intro": "x"}
    x = fa.nettoyer_question(marche)
    assert "freeze_datetime_value" not in x and "source_intro" not in x and x["question"] == "Q?"
    serie = {"source": "fred", "id": "A", "freeze_datetime_value": "2723.7"}
    assert fa.nettoyer_question(serie)["freeze_datetime_value"] == "2723.7"
    assert fa.nettoyer_question({"source": "metaculus", "id": "9"}) is None
    assert fa.nettoyer_resolution({"source": "polymarket", "id": "1", "resolved": False, "resolved_to": 0.31}) is None
    assert fa.nettoyer_resolution({"source": "polymarket", "id": "1", "resolved": True, "resolved_to": 0.31}) is None
    assert fa.nettoyer_resolution({"source": "fred", "id": "A", "resolved": True, "resolved_to": 1.0})["resolved_to"] == 1
    assert fa.nettoyer_resolution({"source": "metaculus", "id": "9", "resolved": True, "resolved_to": 1}) is None


class Rep:
    def __init__(self, d):
        self.d, self.status_code = d, (404 if d is None else 200)
    def raise_for_status(self):
        pass
    def json(self):
        return self.d


class Client:
    def __init__(self, donnees):
        self.donnees, self.appels = donnees, []
    def get(self, url):
        self.appels.append(url)
        return Rep(self.donnees.get(url.rsplit("/", 1)[1]))


def test_archiver(tmp_path, monkeypatch):
    monkeypatch.setattr(fa, "DOSSIER", tmp_path)
    q = {"questions": [{"source": "kalshi", "id": "K", "question": "Q?", "freeze_datetime_value": "0.2"},
                       {"source": "metaculus", "id": "M", "question": "M?"}]}
    r = {"resolutions": [{"source": "kalshi", "id": "K", "resolved": True, "resolved_to": 0.0},
                         {"source": "kalshi", "id": "K2", "resolved": False, "resolved_to": 0.4}]}
    c = Client({"2026-12-06-llm.json": q, "2026-11-22-llm.json": q, "2026-11-22_resolution_set.json": r})
    res = fa.archiver(date(2026, 12, 6), c)
    assert res["nouveaux"] == ["2026-12-06", "2026-11-22"] and res["resolutions_rafraichies"] == ["2026-11-22"]
    Q = fa.lire(tmp_path / "questions-2026-11-22.jsonl.gz")
    assert Q == [{"source": "kalshi", "id": "K", "question": "Q?"}]
    assert fa.lire(tmp_path / "resolutions-2026-11-22.jsonl.gz") == [{"source": "kalshi", "id": "K", "resolved": True, "resolved_to": 0}]
    idx = json.loads((tmp_path / "index.json").read_text())
    assert set(idx["jeux"]) == {"2026-12-06", "2026-11-22"} and idx["licence"].endswith("CC BY-SA 4.0")
    c2 = Client({"2026-12-06-llm.json": q, "2026-11-22_resolution_set.json": r})
    res2 = fa.archiver(date(2026, 12, 7), c2)
    assert res2["nouveaux"] == [] and res2["resolutions_rafraichies"] == []          # rien de neuf : aucun réécrit
    assert not any(u.endswith(("2026-12-06-llm.json", "2026-11-22-llm.json")) for u in c2.appels)   # pas retéléchargées

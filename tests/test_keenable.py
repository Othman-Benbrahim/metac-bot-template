"""Keenable en ombre : requête sans regard vers l'avant, aucun texte gardé, jamais d'exception."""
import json

import httpx

import keenable as kn


def test_requete_publique_sans_cle_et_veille(monkeypatch):
    monkeypatch.delenv("KEENABLE_API_KEY", raising=False)
    url, h, c = kn.requete("Will X happen?", "2026-11-30")
    assert url.endswith("/v1/search/public") and h["X-Keenable-Title"] == "alphabet-bot"
    assert c["published_before"] == "2026-11-29" and c["max_results"] == 10
    monkeypatch.setenv("KEENABLE_API_KEY", "keen_test")
    url, h, _ = kn.requete("Will X happen?", "2026-11-30")
    assert url.endswith("/v1/search") and h["X-API-Key"] == "keen_test"


def test_resultats_sans_extrait():
    r = kn.resultats({"results": [{"title": "T", "url": "https://www.reuters.com/a", "snippet": "TEXTE",
                                   "published_at": "2026-11-28T10:00:00Z", "acquired_at": "2026-11-28T11:00:00Z"}]})
    assert r == [{"titre": "T", "url": "https://www.reuters.com/a", "domaine": "reuters.com", "publie": "2026-11-28",
                  "indexe": "2026-11-28"}]
    assert "TEXTE" not in json.dumps(r)


def test_consigner_note_les_pannes_reseau(tmp_path):
    def panne(request):
        raise httpx.ConnectError("hors ligne")
    c = httpx.Client(transport=httpx.MockTransport(panne))
    ligne = kn.consigner(tmp_path, "1", "u", "Will X?", c)
    assert ligne["erreur"] == "ConnectError"
    ok = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"results": []})))
    assert kn.consigner(tmp_path, "2", "u", "Will Y?", ok)["resultats"] == []
    assert len((tmp_path / "keenable-ombre.jsonl").read_text().splitlines()) == 2

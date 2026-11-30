"""EPSS en ombre : consigné seulement si la question cite un CVE, jamais d'effet ni d'exception."""
import asyncio
import json
from types import SimpleNamespace

import alphabet_bot as ab
import alphabet_pipeline as ap
import alphabet_puits as apu


def test_epss_ombre(tmp_path, monkeypatch):
    monkeypatch.setattr(ap, "sous_test", lambda: False)
    monkeypatch.setattr(ab, "EPSS_OMBRE_ACTIF", True)
    monkeypatch.setattr(ap, "registre_ecrivable", lambda: tmp_path)
    vus = []

    async def faux_epss(cve, avant=None):
        vus.append((cve, avant))
        return {"points": [{"date": "2026-11-29", "valeur": 0.93}]}
    monkeypatch.setattr(apu, "epss", faux_epss)
    bot = ab.AlphabetBot.__new__(ab.AlphabetBot)
    q = SimpleNamespace(id=1, titre="Will CVE-2024-3400 be added to CISA KEV by 2027?", question_text="", resolution="")
    asyncio.run(bot._epss_ombre(q, 0.4))
    ligne = json.loads((tmp_path / "epss-ombre.jsonl").read_text())
    assert ligne["epss"] == [{"cve": "CVE-2024-3400", "epss": 0.93, "date": "2026-11-29"}] and ligne["p_poste"] == 0.4
    assert vus[0][1].isoformat() < ligne["jour"]                    # publié avant aujourd'hui
    asyncio.run(bot._epss_ombre(SimpleNamespace(id=2, titre="Will it rain?"), 0.5))
    assert len((tmp_path / "epss-ombre.jsonl").read_text().splitlines()) == 1


def test_epss_absent_du_catalogue():
    assert "- epss" not in apu.catalogue_texte()

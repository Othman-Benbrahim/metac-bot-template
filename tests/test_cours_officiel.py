"""Cours officiels (Banque de Russie, Banque nationale d'Ukraine), formats vus par la sonde du 2026-11-30."""
import asyncio
from datetime import date

import alphabet_puits as ap

XML_DYN = ('<?xml version="1.0" encoding="windows-1251"?><ValCurs ID="R01235" name="Foreign Currency Market Dynamic">'
           '<Record Date="03.11.2026" Id="R01235"><Nominal>1</Nominal><Value>80,9734</Value></Record>'
           '<Record Date="04.11.2026" Id="R01235"><Nominal>10</Nominal><Value>810,5</Value></Record></ValCurs>')
XML_JOUR = ('<ValCurs Date="28.11.2026"><Valute ID="R01010"><CharCode>AUD</CharCode></Valute>'
            '<Valute ID="R01235"><NumCode>840</NumCode><CharCode>USD</CharCode><Nominal>1</Nominal></Valute></ValCurs>')
NBU = [{"exchangedate": "03.11.2026", "rate": 45.5348, "rate_per_unit": 45.5348, "calcdate": "02.11.2026"},
       {"exchangedate": "04.11.2026", "rate": 45.666, "calcdate": "03.11.2026"}]


def test_lire_cbr_et_nbu():
    assert ap.lire_cbr(XML_DYN) == [{"date": "2026-11-03", "valeur": 80.9734}, {"date": "2026-11-04", "valeur": 81.05}]
    n = ap.lire_nbu(NBU)
    assert n[0] == {"date": "2026-11-03", "valeur": 45.5348, "publie_le": "2026-11-02"} and n[1]["valeur"] == 45.666


def test_cours_officiel_cbr_choisit_la_devise_et_borne(monkeypatch):
    appels = []

    async def faux(url, params=None, headers=None, json_=True):
        appels.append((url, params))
        return XML_JOUR if "XML_daily" in url else XML_DYN
    monkeypatch.setattr(ap, "_get", faux)
    r = asyncio.run(ap.cours_officiel("cbr", "USD", "2026-11-01", avant=date(2026, 11, 3)))
    assert appels[1][1]["VAL_NM_RQ"] == "R01235"
    assert [p["date"] for p in r["points"]] == ["2026-11-03"]          # rien après la date limite


def test_cours_officiel_nbu_publication(monkeypatch):
    async def faux(url, params=None, headers=None, json_=True):
        return NBU
    monkeypatch.setattr(ap, "_get", faux)
    r = asyncio.run(ap.cours_officiel("nbu", "USD", "2026-11-01", avant=date(2026, 11, 3)))
    assert [p["date"] for p in r["points"]] == ["2026-11-03", "2026-11-04"]   # le 4 publié le 3 : connu le 3
    assert "cours_officiel" in ap.catalogue_texte()


def test_cyrillique_et_banque_inconnue():
    xml = ('<?xml version="1.0" encoding="windows-1251"?><ValCurs name="Индийская рупия">'
           '<Record Date="03.11.2026"><Nominal>100</Nominal><Value>95,5</Value></Record></ValCurs>')
    assert ap.lire_cbr(xml) == [{"date": "2026-11-03", "valeur": 0.955}]
    import pytest
    with pytest.raises(ap.ErreurSource):
        asyncio.run(ap.cours_officiel("ecb", "USD"))
    with pytest.raises(ap.ErreurSource):
        asyncio.run(ap.cours_officiel("nbu", "USD", "hier"))

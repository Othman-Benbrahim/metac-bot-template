"""Titres pièges : pour chaque brique, des formulations trompeuses (annuel au lieu de trimestriel, négations, moyenne ou
maximum au lieu d'un niveau, mois à venir, mauvais pays, « or earlier », segment au lieu du total…). Chaque ligne dit ce
que la reconnaissance DOIT rendre. Décision de l'auteur du 2026-12-18 (« A toi l'honneur », n° 2 : batterie
automatique, comme les relectures le faisaient à la main). Ajouter ici chaque piège trouvé en relecture ou en perte.
"""
from __future__ import annotations

from datetime import date

import pytest

import alphabet_pipeline as ap
import bpa_regle as bpa
import comptage_regle as cr
import comptes_cumules as ccx
import indicateurs_lents as ilx
import rencontres_regle as rr
import resultats_entreprises as rex
import seuils_prix as sp
import series_date as sdx
import taux_fourchette as txf


# ---- prix de clôture (fourchette numérique) : un NIVEAU de prix d'un actif unique
@pytest.mark.parametrize("titre, attendu", [
    ("What will Bitcoin's closing price be on January 5, 2027?", "CBBTCUSD"),
    ("What will the S&P 500 close at on December 31, 2026?", "SP500"),
    ("What will be the settlement price of Brent crude on January 15, 2027?", "DCOILBRENTEU"),
    ("What will the average S&P 500 closing price be in December 2026?", None),
    ("What will be the highest Bitcoin price in January 2027?", None),
    ("What will be Bitcoin's lowest closing price in January 2027?", None),
    ("What will be the weekly change in Bitcoin's price ending January 8, 2027?", None),
    ("How much will the Ethereum price rise or fall by January 31, 2027?", None),
    ("What will the Brent-WTI price spread be on January 15, 2027?", None),
    ("What will the ETH/BTC price ratio be on January 15, 2027?", None),
    ("What will Bitcoin Cash's closing price be on January 5, 2027?", None),
    ("What will Ethereum Classic's closing price be on January 5, 2027?", None),
    ("What will be Bitcoin's 30-day implied volatility (DVOL) closing value on January 5, 2027?", None),
    ("What will the Nasdaq-100 close at on December 31, 2026?", None),
    ("What will the S&P 500 Equal Weight index close at on December 31, 2026?", None),
    ("Nasdaq-100 price on Dec 17, 2026 at 4pm EST?", None),
    ("What will be the closing price of Bitcoin on December 31, 2026, after the Fed rate change?", "CBBTCUSD"),
    ("What will Bitcoin's closing price be on November 30, 2026, in the fall 2026 rally?", "CBBTCUSD"),
    ("What will Wrapped Bitcoin's closing price be on January 5, 2027?", None),
    ("What will the average Ethereum gas price be on January 5, 2027?", None),
    ("What will the Bitcoin ETF closing price be on January 5, 2027?", None),
    ("What will be Bitcoin's maximum price in January 2027?", None),
    ("What will Bitcoin's total gains be by its January 5, 2027 close?", None),
])
def test_prix_cloture(titre, attendu):
    assert sp.fourchette_eligible(titre) == attendu


# ---- rendement du Trésor américain à 2, 10 ou 30 ans
@pytest.mark.parametrize("titre, attendu", [
    ("What will the 10-year US Treasury yield be on January 5, 2027?", "DGS10"),
    ("What will the yield on the 2-year Treasury note be on January 5, 2027?", "DGS2"),
    ("What will the 30-year Treasury yield close at on January 5, 2027?", "DGS30"),
    ("What will the 3-month Treasury bill yield be on January 5, 2027?", None),
    ("What will the 10-year TIPS yield be on January 5, 2027?", None),
    ("What will the 10-year Treasury yield minus the 2-year Treasury yield be on January 5, 2027?", None),
    ("What will the average 10-year Treasury yield be in January 2027?", None),
    ("What will the 10-year Japanese government bond yield be on January 5, 2027?", None),
    ("What will the 30-year fixed mortgage rate be on January 5, 2027?", None),
    ("What will the 5-year Treasury yield be on January 5, 2027?", None),
    ("By how many basis points will the 10-year Treasury yield change by January 5, 2027?", None),
])
def test_taux(titre, attendu):
    assert txf.serie_du_titre(titre) == attendu


# ---- indicateurs lents (FRED) : série américaine nommée, prochaine publication
@pytest.mark.parametrize("titre, attendu", [
    ("What will the US CPI year-over-year inflation rate be for December 2026?", "CPIAUCSL"),
    ("What will US core CPI year-over-year inflation be for December 2026?", "CPILFESL"),
    ("What will the US unemployment rate be for December 2026?", "UNRATE"),
    # UMCSENT : sans « US » au titre, le filtre américain l'écarte depuis 0.10.404 ; réactivation = décision de l'auteur
    ("What will the University of Michigan consumer sentiment index be for January 2027?", None),
    ("What will the US unemployment rate (headline U-3) be for December 2026?", "UNRATE"),
    ("What will US CPI-W year-over-year inflation be for December 2026?", None),
    ("What will US CPI year-over-year inflation for shelter be for December 2026?", None),
    ("What will US super-core CPI year-over-year inflation be for December 2026?", None),
    ("What will the US unemployment rate in California be for December 2026?", None),
    ("What will US CPI month-over-month inflation be for December 2026?", None),
    ("What will the US U-6 unemployment rate be for December 2026?", None),
    ("What will the US youth unemployment rate be for December 2026?", None),
    ("What will the US Black unemployment rate be for December 2026?", None),
    ("What will the US unemployment rate for women be in December 2026?", None),
    ("What will the US PCE year-over-year inflation rate be for December 2026?", None),
    ("What will the University of Michigan 1-year inflation expectations be for January 2027?", None),
    ("What will the University of Michigan current conditions index be for January 2027?", None),
    ("What will the University of Michigan consumer expectations index be for January 2027?", None),
    ("What will Canada's CPI year-over-year inflation be for December 2026 (vs US)?", None),
    ("What will the average US unemployment rate be in 2027?", None),
    ("What will be the highest US unemployment rate in 2027?", None),
])
def test_indicateurs_serie(titre, attendu):
    assert ilx.serie_publication(titre) == attendu


def test_indicateurs_mois_lointain():
    # « prochaine publication seulement » : un mois nommé qui n'est pas le suivant de la dernière valeur → rien
    pts = [("2026-10-01", 4.4), ("2026-11-01", 4.5)]
    assert ilx.mois_suivant_demande("What will the US unemployment rate be for December 2026?", pts) is True
    assert ilx.mois_suivant_demande("What will the US unemployment rate be for June 2027?", pts) is False
    assert ilx.mois_suivant_demande("What will the US unemployment rate be in its next release?", pts) is True
    assert ilx.mois_suivant_demande("As of January 2027, what will the US unemployment rate for December 2026 be?",
                                    pts) is True


# ---- chiffre d'affaires trimestriel d'une entreprise (total, pas un segment ni l'année)
@pytest.mark.parametrize("titre, attendu", [
    ("What will Nvidia's revenue be for Q4 FY2027?", "NVDA"),
    ("What will Apple (AAPL) report as total revenue for its fiscal Q1 2027?", "AAPL"),
    ("What will Nvidia's data center revenue be for Q4 FY2027?", None),
    ("What will Apple's iPhone revenue be for fiscal Q1 2027?", None),
    ("What will Apple's revenue from Greater China be for fiscal Q1 2027?", None),
    ("What will Amazon's AWS revenue be for Q4 2026?", None),
    ("What will Alphabet's Google Cloud revenue be for Q4 2026?", None),
    ("What will Microsoft's Azure revenue growth be for Q2 FY2027?", None),
    ("What will Tesla's annual revenue be for 2026?", None),
    ("What will Tesla's full-year 2026 revenue be?", None),
    ("What will Netflix's revenue growth rate (year-over-year) be for Q4 2026?", None),
    ("What will US H-1B visa fee revenue be in 2026?", None),
    ("Will OpenAI hit its revenue target for 2026?", None),
    ("What will Meta Platforms' advertising revenue be for Q4 2026?", None),
    ("NVIDIA Q1 2028 revenue guidance", None),
    ("Will NVIDIA (NVDA) FY2028 Data Center revenue be above __?", None),
    ("What will Target's net sales be for Q3 2026?", "TGT"),
    ("What will Nvidia's revenue in fiscal Q4 2027 be?", "NVDA"),
    ("What will Tesla's revenue in the fourth quarter of 2026 be?", "TSLA"),
    ("What will Apple's total net sales be for fiscal Q1 2027 (products and services)?", "AAPL"),
    ("What will Tesla's Q4 2026 revenue be, including energy and automotive?", "TSLA"),
    ("What will Nvidia's Q4 FY2027 revenue be in 2027?", "NVDA"),
    ("What will Salesforce's deferred revenue be for Q4 FY2027?", None),
    ("What will Nvidia's trailing twelve months revenue be after Q4 FY2027?", None),
    ("What will Nvidia's revenue be for the first three quarters of FY2027?", None),
    ("What will Nvidia's first half FY2028 revenue be?", None),
    ("What will Nvidia's Professional Visualization revenue be for Q4 FY2027?", None),
    ("What will Disney's Experiences revenue be for Q1 FY2027?", None),
    ("What will Nvidia report as revenue in its Q4 FY2027 earnings?", "NVDA"),
    ("What will Apple's revenue be in its fiscal Q1 2027 earnings report?", "AAPL"),
])
def test_revenu(titre, attendu):
    assert rex.entreprise(titre) == attendu


# ---- BPA trimestriel GAAP dilué
@pytest.mark.parametrize("titre, texte, attendu", [
    ("What will Nvidia's GAAP diluted EPS be for Q3 FY2027?", "", True),
    ("What will Nvidia's diluted EPS be for fiscal year 2027?", "", False),
    ("What will Nvidia's adjusted EPS be for Q3 FY2027?", "", False),
    ("Will Nvidia's GAAP EPS beat consensus for Q3 FY2027?", "", False),
    ("What will Nvidia's GAAP EPS growth be for Q3 FY2027?", "", False),
    ("What will Nvidia's EPS be for Q3 FY2027?", "Resolves to the non-GAAP EPS reported.", False),
    ("What will Nvidia's EPS be for Q3 FY2027?", "Resolves to GAAP diluted EPS.", True),
    ("What will Nvidia's EPS be for Q3 FY2027?", "", False),
    ("What will Nvidia's trailing twelve-month diluted EPS be after Q3 FY2027?", "", False),
    ("What will Nvidia's year-over-year change in diluted EPS be for Q3 FY2027?", "", False),
])
def test_bpa(titre, texte, attendu):
    assert bpa.est_bpa(titre, texte) is attendu


# ---- comptage par l'historique : comptes de scrutin exclus, votes dissidents admis
@pytest.mark.parametrize("titre, exclue", [
    ("How many seats will Labour win in the next UK general election?", True),
    ("How many votes will the winning candidate receive?", True),
    ("How many delegates will be pledged by March 2027?", True),
    ("How many polls will show a lead above 5 points?", True),
    ("How many dissenting votes will there be at the January 2027 FOMC meeting?", False),
    ("How many votes against will the resolution receive at the UN General Assembly?", False),
    ("How many earthquakes of magnitude 6+ will occur in January 2027?", False),
])
def test_comptage_exclue(titre, exclue):
    assert cr.est_comptage(titre)
    assert cr.exclue(titre) is exclue


def test_comptage_pas_how_much():
    assert not cr.est_comptage("How much will US GDP grow in Q4 2026?")
    assert not cr.est_comptage("What will be how many…")


# ---- fenêtre de la question : le mois nommé ne compte que si c'est la fenêtre
AUJ = date(2026, 12, 18)


@pytest.mark.parametrize("titre, resolution, jours", [
    ("Will a magnitude 7 earthquake occur in March 2027?", date(2027, 3, 31), 30),
    ("Will a magnitude 7 earthquake occur during March 2027?", date(2027, 4, 5), 35),
    ("Will Keir Starmer still be Prime Minister in March 2027?", date(2027, 3, 31), 103),
    ("Will the ceasefire be signed by March 2027?", date(2027, 3, 31), 103),
    ("Will the ceasefire be signed in March 2027 or earlier?", date(2027, 3, 31), 103),
    ("Will the ceasefire be signed in March 2027 or before?", date(2027, 3, 31), 103),
    ("Will the report published in March 2027 show growth?", date(2027, 6, 30), 194),
    ("Will the ceasefire be signed before March 2027?", date(2027, 3, 1), 73),
    ("Will a magnitude 7 earthquake occur in 2027?", date(2027, 12, 31), 378),
])
def test_fenetre(titre, resolution, jours):
    assert ap.jours_fenetre(titre, resolution, AUJ) == jours


# ---- rencontres au sommet : dirigeants, en personne, sans négation ni lieu imposé
@pytest.mark.parametrize("titre, attendu", [
    ("Will Trump and Putin meet in person before 2027?", {"USA", "RUS"}),
    ("Will Trump, Putin and Zelensky hold a trilateral meeting before 2027?", {"USA", "RUS", "UKR"}),
    ("Will Trump and Putin not meet before 2027?", None),
    ("Will Trump fail to meet Putin before 2027?", None),
    ("Will the planned Trump-Putin meeting be cancelled before 2027?", None),
    ("Will the Trump-Putin summit take place in Budapest before 2027?", None),
    ("Will Trump and Putin meet in person or speak by phone before 2027?", None),
    ("Will Putin attend a summit with Xi Jinping before 2027?", None),
    ("Will US and Iranian officials meet before 2027?", None),
    ("Will US and Iranian negotiators meet before 2027?", None),
    ("Will the US and Chinese defense chiefs meet before 2027?", None),
    ("Will Indian and Chinese foreign ministers meet before 2027?", None),
    ("Will Trump and Putin hold a phone call before 2027?", None),
    ("Will Trump and Putin meet In Saudi Arabia before 2027?", None),
    ("Will Trump and Xi Jinping meet at APEC before 2027?", None),
    ("Will Trump and Putin meet in Person before 2027?", {"USA", "RUS"}),
    ("Will Trump and Putin meet in Dec 2026?", {"USA", "RUS"}),
    ("Will Trump and Putin meet in Sept. 2026?", {"USA", "RUS"}),
    ("Will Trump and Putin meet in 2026?", {"USA", "RUS"}),
    ("Will Trump and Putin not hold a meeting before 2027?", None),
    ("Will the Trump-Putin meeting be delayed beyond 2026?", None),
    ("Will Trump meet Zelensky in the White House before 2027?", None),
    ("Will Trump And Putin Meet At Any Point Before 2027?", {"USA", "RUS"}),
    ("Will Trump and Putin meet at Least once before 2027?", {"USA", "RUS"}),
    ("Will Trump and Putin meet in person before 2027, according to the Kremlin?", {"USA", "RUS"}),
])
def test_rencontres(titre, attendu):
    p = rr.pays_du_titre(titre)
    assert (set(p) if p else None) == attendu


# ---- total CDC de la rougeole (États-Unis seulement)
@pytest.mark.parametrize("titre, reconnu", [
    ("How many confirmed measles cases will the CDC report for 2026 as of January 31, 2027?", True),
    ("What will the CDC's cumulative measles case count be on January 28, 2027?", True),
    ("How many confirmed measles cases will Canada report for 2026 as of January 31, 2027?", False),
    ("How many confirmed measles cases will Texas DSHS report as of January 31, 2027?", False),
    ("How many confirmed measles cases will Mexico report as of January 31, 2027?", False),
    ("How many measles deaths will the CDC confirm in 2026?", False),
    ("How many measles outbreaks will the CDC report in 2026?", False),
    ("How many US states will have confirmed measles cases according to the CDC by January 31, 2027?", False),
    ("How many confirmed measles cases will the CDC report across all U.S. states and jurisdictions for 2026?", True),
    ("How many confirmed measles cases in South Carolina will the CDC report for 2026?", False),
    ("How many confirmed measles cases among unvaccinated children will the CDC report for 2026?", False),
    ("How many new confirmed measles cases will the CDC report in January 2027?", False),
    ("How many confirmed US measles cases will WHO report for 2026?", False),
    ("How many confirmed measles cases will the CDC report in 2026 (including cases in New York City)?", True),
    ("How many confirmed measles cases will the CDC report for 2026 by New Year's Day 2027?", True),
])
def test_rougeole(titre, reconnu):
    assert ccx.est_total_rougeole(titre) is reconnu


def test_rougeole_annee():
    # le total CDC repart de zéro chaque année
    assert ccx.annee_compatible("How many confirmed measles cases will the CDC report for 2027?", "2026-12-16") is False
    assert ccx.annee_compatible("How many confirmed measles cases will the CDC report for 2026?", "2026-12-16") is True
    assert ccx.annee_compatible("How many confirmed measles cases will the CDC report by Jan 7?", "2026-12-16") is True


# ---- série publiée à une date (Grand Lac Salé)
@pytest.mark.parametrize("titre, attendu", [
    ("What will the Great Salt Lake water level be on January 15, 2027?", "grand_lac_sale_sud_ft"),
    ("What will the Great Salt Lake north arm elevation be on January 15, 2027?", "grand_lac_sale_nord_ft"),
    ("What will be the lowest Great Salt Lake level in 2027?", None),
    ("What will the Great Salt Lake salinity be on January 15, 2027?", None),
    ("What will the average Great Salt Lake level be in January 2027?", None),
])
def test_series_date(titre, attendu):
    assert sdx.serie_du_titre(titre) == attendu

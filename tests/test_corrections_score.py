"""Préenregistrement corrections-score-2026-12-17.md : reconnaissance (A1), valeur réellement postée (A2), contrôle (B)."""
import json

import controle_valeur_postee as cvp
import indicateurs_lents as il
import seuils_prix as sp
import valeur_postee as vp


def _ecrire(d, nom, lignes):
    (d / nom).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lignes), encoding="utf-8")


# ---- A1 : reconnaissance des actifs et de Tokyo
def test_actif_souligne_compte_comme_separateur():
    t = "What will the Deribit BTC_USD index settlement price be at the 25DEC26 expiry (08:00 UTC on 25 December 2026)?"
    assert sp.actif(t) == "CBBTCUSD"


def test_actif_ecarte_celui_qui_n_est_que_dans_une_parenthese():
    t = "Will the S&P 500 close above 7,000 on 24 December 2026 (NYSE/Nasdaq early-close session)?"
    assert sp.actif(t) == "SP500"


def test_actif_glose_de_ticker_jamais_ecartee():
    assert sp.actif("What will Strategy (MSTR) stock close at on January 29, 2027, as bitcoin swings?") is None
    assert sp.actif("What will be the price of ETH (in BTC) on 1 January 2027?") is None
    assert sp.actif("Will the following companies be added to the S&P 500 before 2026? (MSTR)") is None


def test_actif_deux_actifs_dans_la_phrase_principale_reste_sans_actif():
    assert sp.actif("What will the ETH/BTC ratio be at Deribit's 25 December 2026 quarterly settlement?") is None
    assert sp.actif("Will bitcoin or ether (crypto) close higher on Friday?") is None


def test_actif_cas_deja_reconnus_inchanges():
    assert sp.actif("What will Bitcoin's USD price be at the close of December 11, 2026 (UTC)?") == "CBBTCUSD"
    assert sp.actif("What will Deribit's ETH-USD delivery price be on 25 December 2026?") == "CBETHUSD"
    assert sp.actif("Will the NASDAQ close below 22,000 during December 2026?") == "NASDAQCOM"


def test_tokyo_dans_tous_les_ordres_mais_pas_core_core():
    assert il._TOKYO.search('What will be the December 2026 year-on-year change in the Tokyo 23-ward CPI excluding '
                            'fresh food ("core"), as first published on 25 December 2026?')
    assert il._TOKYO.search("What will the Tokyo (Ku-area) core CPI year-on-year inflation rate be for November 2026?")
    assert not il._TOKYO.search("What will the Tokyo CPI excluding fresh food and energy be for December 2026?")
    assert not il._TOKYO.search("What will Tokyo core-core CPI be for December 2026?")
    assert not il._TOKYO.search("What will Japan's nationwide core CPI be for December 2026?")
    assert not il._TOKYO.search("Tokyo core CPI (excluding fresh food & energy) for December 2026?")
    assert not il._TOKYO.search("Tokyo core–core CPI for December 2026?")
    assert not il._TOKYO.search("Tokyo new core CPI for December 2026?")


# ---- A2 : valeur réellement postée
def test_valeur_finale_priorite_trace_puis_juge_accords_ignores(tmp_path):
    _ecrire(tmp_path, "journal-accords.jsonl", [{"question_id": "1", "date_information": "2026-11-25", "p_poste": 0.75}])
    _ecrire(tmp_path, "journal-juge.jsonl", [{"question_id": "1", "date_information": "2026-11-25", "p_poste": 0.049},
                                             {"question_id": "2", "date_information": "2026-12-01", "p_poste": 0.3}])
    _ecrire(tmp_path, "trace-questions.jsonl", [{"question_id": "2", "jour": "2026-12-01", "p_poste": 0.33, "publie": True},
                                                {"question_id": "2", "jour": "2026-12-01", "p_poste": 0.9, "publie": False}])
    t = vp.finales(tmp_path)
    assert vp.p_finale({"question_id": "1", "date_information": "2026-11-25", "p_poste": 0.9}, t) == 0.049
    assert vp.p_finale({"question_id": "2", "date_information": "2026-12-01", "p_poste": 0.5}, t) == 0.33
    assert vp.p_finale({"question_id": "3", "date_information": "2026-12-01", "p_poste": 0.2}, t) == 0.2
    assert vp.p_finale({"question_id": "1", "date_information": "2026-11-26", "p_poste": 0.6}, t) == 0.6
    # accords seuls (mélange avant juge) : jamais lus
    _ecrire(tmp_path, "journal-juge.jsonl", [])
    assert vp.p_finale({"question_id": "1", "date_information": "2026-11-25", "p_poste": 0.9}, vp.finales(tmp_path)) == 0.9


def test_valeur_finale_passage_de_minuit(tmp_path):
    _ecrire(tmp_path, "journal-juge.jsonl", [{"question_id": "5", "date_information": "2026-12-02", "p_poste": 0.1}])
    t = vp.finales(tmp_path)
    x = {"question_id": "5", "date_information": "2026-12-01", "p_poste": 0.6}
    assert vp.p_finale(x, t, vp.cles_journal([x])) == 0.1                     # passe commencée la veille au soir
    y = {"question_id": "5", "date_information": "2026-12-02", "p_poste": 0.2}
    assert vp.p_finale(x, t, vp.cles_journal([x, y])) == 0.6                  # le lendemain a sa propre passe
    assert vp.p_finale(x, t) == 0.6                                           # sans les clés : pas de lendemain


def test_autopsie_refaite_si_la_valeur_postee_differe(tmp_path):
    import autopsie
    _ecrire(tmp_path, "issues.jsonl", [{"question_id": "1", "issue": 1}, {"question_id": "2", "issue": 0}])
    _ecrire(tmp_path, "journal-bot.jsonl", [
        {"question_id": "1", "date_information": "2026-11-25", "p_poste": 0.9, "titre": "a"},
        {"question_id": "2", "date_information": "2026-11-25", "p_poste": 0.2, "titre": "b"}])
    _ecrire(tmp_path, "journal-juge.jsonl", [{"question_id": "1", "date_information": "2026-11-25", "p_poste": 0.049}])
    _ecrire(tmp_path, "autopsies.jsonl", [{"question_id": "1", "p_poste": 0.9}, {"question_id": "2", "p_poste": 0.2}])
    a = autopsie.a_autopsier(tmp_path)
    assert [x["question_id"] for x in a] == ["1"]
    assert a[0]["p_poste"] == 0.049 and a[0]["p_poste_journal"] == 0.9


# ---- B : contrôle hebdomadaire
def test_controle_signale_un_ecart_et_rien_quand_les_valeurs_concordent(tmp_path):
    _ecrire(tmp_path, "journal-bot.jsonl", [
        {"question_id": "1", "date_information": "2026-11-25", "p_poste": 0.9, "publie": True},
        {"question_id": "2", "date_information": "2026-12-01", "p_poste": 0.4, "publie": True}])
    revue = {"questions": [
        {"question_id": 1, "question_type": "binary", "forecast": {"probability_yes": 0.049},
         "forecast_time": "2026-11-25T18:20:00Z", "title": "a"},
        {"question_id": 2, "question_type": "binary", "forecast": {"probability_yes": 0.4},
         "forecast_time": "2026-12-01T10:00:00Z", "title": "b"},
        {"question_id": 3, "question_type": "numeric", "forecast": {"median": 3}, "forecast_time": "2026-12-01T10:00:00Z"}]}
    n, E = cvp.ecarts(revue, tmp_path)
    assert n == 2 and [e["question_id"] for e in E] == ["1"]
    _ecrire(tmp_path, "journal-juge.jsonl", [{"question_id": "1", "date_information": "2026-11-25", "p_poste": 0.049}])
    n, E = cvp.ecarts(revue, tmp_path)
    assert n == 2 and E == []


# ---- points ouverts du 17/12, point 1 : la brique « rencontres » se tait si la question compte aussi un appel
def test_rencontres_se_tait_quand_un_appel_compte():
    import familles_situation as fsit
    ok, fs = fsit.compatible("rencontres", "Will Donald Trump and Vladimir Putin meet in person or talk on the phone "
                                           "before January 1, 2027?")
    assert not ok and "rencontre" in fs
    assert fsit.compatible("rencontres", "Will Xi Jinping and Joe Biden hold a video call before March 2027?")[0] is False
    assert fsit.compatible("rencontres", "Will Donald Trump meet Vladimir Putin in person before 2027?")[0] is True
    assert fsit.compatible("rencontres", "Will Modi and Xi hold a teleconference before 2027?")[0] is False


def test_rencontres_regle_et_porte_partagent_la_meme_liste():
    import familles_situation as fsit
    import rencontres_regle as rr
    t = "Will Donald Trump and Vladimir Putin meet in person or talk on the phone before January 1, 2027?"
    assert rr.pays_du_titre(t) is None
    assert rr.pays_du_titre("Will Donald Trump and Vladimir Putin meet by videoconference before 2027?") is None
    assert fsit.A_DISTANCE.search("Will they hold a Zoom call?")


# ---- point 7 : audit des briques en production ; garde « niveau de prix » des fourchettes
def test_fourchette_refuse_un_ecart_de_rendements():
    assert sp.fourchette_eligible("How much will Gold Futures total price returns exceed S&P 500 Futures in these "
                                  "biweekly periods of Q4 2026? (Dec 7 - Dec 18)") is None
    assert sp.fourchette_eligible("What will the ETH/BTC ratio be at Deribit's 25 December 2026 settlement?") is None
    assert sp.fourchette_eligible("What will Bitcoin's USD price be at the close of December 11, 2026 (UTC)?") == "CBBTCUSD"
    assert sp.fourchette_eligible("What will the S&P 500 close at on 31 December 2026 (rounded to 0.1 percent)?") == "SP500"
    assert sp.fourchette_eligible("What will Bitcoin's price be at the close of 31 December 2026 (vs. the CME rate)?") == "CBBTCUSD"
    assert sp.fourchette("How much will Nasdaq-100 Futures total price returns exceed S&P 500 Futures by 2026-12-18?",
                         "2026-12-04", "2026-12-18") is None


def test_audit_signale_une_lecture_absente_et_garde_l_historique(tmp_path):
    import datetime as dt
    import audit_briques as ab
    _ecrire(tmp_path, "journal-bot.jsonl", [
        {"question_id": "1", "date_information": "2026-12-20", "publie": True,
         "titre": "Will the S&P 500 close above 7,000 on 24 December 2026?"},
        {"question_id": "2", "date_information": "2026-12-14", "publie": True,
         "titre": "Will the S&P 500 close above 7,000 on 24 December 2026 (NYSE/Nasdaq early-close session)?"},
        {"question_id": "3", "date_information": "2026-12-20", "publie": True, "titre": "Will it rain in Paris?"}])
    _ecrire(tmp_path, "journal-autres.jsonl", [
        {"question_id": "4", "date_information": "2026-12-20", "publie": True, "type": "numerique",
         "titre": "What will Bitcoin's USD price be at the close of December 28, 2026 (UTC)?"},
        {"question_id": "5", "date_information": "2026-12-20", "publie": True, "type": "numerique",
         "titre": "What will Deribit's ETH-USD delivery price be on 25 December 2026?", "fourchette_prix": {}}])
    r = ab.auditer(tmp_path, 10, dt.date(2026, 12, 21))
    assert [e["question_id"] for e in r["anomalies"]] == ["1"]
    assert [e["question_id"] for e in r["historique"]] == ["2"]
    assert [e["question_id"] for e in r["signales"]] == ["4"]
    assert [e["question_id"] for e in r["servis"]] == ["5"]
    _ecrire(tmp_path, "journal-lecture-prix.jsonl", [{"question_id": "1", "date_information": "2026-12-19"}])
    assert ab.auditer(tmp_path, 10, dt.date(2026, 12, 21))["anomalies"] == []          # lue la veille (minuit)
    _ecrire(tmp_path, "journal-lecture-prix.jsonl", [{"question_id": "9", "date_information": "2026-12-20",
                                                      "titre": "Will the S&P 500 close above 7,000 on 24 December 2026?"}])
    assert ab.auditer(tmp_path, 10, dt.date(2026, 12, 21))["anomalies"] == []          # jumelle de même titre


def test_sommets_exclut_aussi_le_contact_a_distance():
    import familles_situation as fsit
    assert fsit.compatible("sommets", "Will Trump attend the NATO summit in person or virtually?")[0] is False
    assert fsit.compatible("sommets", "Will Trump attend the 2027 NATO summit?")[0] is True


def test_cles_registre_prend_toutes_les_lignes(tmp_path):
    _ecrire(tmp_path, "journal-bot.jsonl", [{"question_id": "5", "date_information": "2026-12-02", "mode": "test_questions"}])
    assert ("5", "2026-12-02") in vp.cles_registre(tmp_path)

"""Comptage par l'historique dans le bot (comptage_regle.py), branché le 2026-12-17."""
import json
import random
import sys
from pathlib import Path

import comptage_regle as cr

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mise_au_point"))
import comptage_historique as banc  # noqa: E402

RECH = ("At the September meeting, two members dissented. In July there were zero dissents. The June meeting had one "
        "dissent. In May, no members dissented. March: 1 dissent. January had zero dissents.")


JOUR = "2026-10-15"
PQ = {"debut": "2026-10-28", "fin": "2026-10-29", "genre": "event"}   # prochaine réunion


def _rep(valeurs, pq=PQ):
    return json.dumps({"periode_question": pq, "valeurs": valeurs})


MOIS = [("January", "2026-01-28", 0, "January had zero dissents"), ("March", "2026-03-18", 1, "March: 1 dissent"),
        ("May", "2026-04-29", 0, "In May, no members dissented"),
        ("June", "2026-06-17", 1, "The June meeting had one dissent"),
        ("July", "2026-07-29", 0, "In July there were zero dissents"),
        ("September", "2026-09-16", 2, "At the September meeting, two members dissented")]


def _v(per, fin, val, cit):
    return {"periode": per, "fin_periode": fin, "valeur": val, "citation": cit}


def test_extraction_verifiee():
    vs = [_v(*m) for m in MOIS] + [_v("October", "2026-10-10", 3, "In October three members dissented"),   # absente
                                   _v("March", "2026-03-31", 1, "March: 1 dissent")]                    # répétée
    lu = cr.lire(_rep(vs), RECH, JOUR)
    assert lu["motif"] is None and lu["valeurs"] == [0, 1, 0, 1, 0, 2] and len(lu["citations"]) == 6


def test_ordre_par_date_de_fin():
    vs = [_v(*m) for m in reversed(MOIS)]
    assert cr.verifier(_rep(vs), RECH, JOUR) == [0, 1, 0, 1, 0, 2]


def test_compte_deja_commence_ou_horizon_different():
    vs = [_v(*m) for m in MOIS]
    assert cr.lire(_rep(vs, {"debut": "2026-10-01", "fin": "2026-10-31"}), RECH, JOUR)["motif"] == "compte déjà commencé"
    assert "horizon" in cr.lire(_rep(vs, {"debut": "2026-10-20", "fin": "2026-10-31"}), RECH, JOUR)["motif"]
    assert cr.lire(_rep(vs, {}), RECH, JOUR)["valeurs"] == []
    reunion = {"debut": "2026-10-28", "fin": "2026-10-29", "genre": "event"}       # une réunion : pas de contrôle de pas
    assert cr.verifier(_rep(vs, reunion), RECH, JOUR) == [0, 1, 0, 1, 0, 2]
    assert "horizon" in cr.lire(_rep(vs, {**reunion, "genre": "window"}), RECH, JOUR)["motif"]
    futur = vs + [_v("December", "2026-12-31", 1, "March: 1 dissent")]
    assert cr.lire(_rep(futur), RECH, JOUR)["valeurs"] == []


def test_nombres_stricts():
    assert not cr._nombre_dans(1, "growth of 1.5 percent")
    assert not cr._nombre_dans(12, "a total of 12,500 people")
    assert cr._nombre_dans(12500, "a total of 12,500 people") and cr._nombre_dans(12500, "a total of 12500 people")
    assert not cr._nombre_dans(1, "one of the 4 members dissented")
    assert not cr._nombre_dans(0, "there was no change, 5 members voted")
    assert cr._nombre_dans(0, "no members dissented") and cr._nombre_dans(1, "only one member dissented")


def test_citation_reprise_et_annee():
    R = "In 2023 there were 5 strikes, in 2024 there were 7 strikes. Totals by year are stable."
    vs = [_v("2023", "2023-12-31", 5, "In 2023 there were 5 strikes"),
          _v("2024", "2024-12-31", 2024, "in 2024 there were 7 strikes"),                     # l'année, pas le compte
          _v("2022", "2022-12-31", 5, "In 2023 there were 5 strikes")]                         # citation reprise
    assert cr.verifier(_rep(vs, {"debut": "2027-01-01", "fin": "2027-12-31"}), R, "2026-12-17") == [5]


def test_scrutin_et_heures():
    assert cr.exclue("How many seats will the CDU win?") and not cr.exclue("How many FOMC members will dissent?")
    assert cr.heures_par_jour("How many hours will air raid alerts last in Kyiv on December 20?")
    pc = cr.percentiles([20, 22, 24, 23, 24, 21], plafond=24.0)
    assert pc[-2][1] <= 24.5


def test_percentiles_continus_a_l_echelle():
    pc = cr.percentiles([0.30, 0.30, 0.30, 0.30, 0.30])
    assert all(b[1] > a[1] for a, b in zip(pc, pc[1:])) and pc[-1][1] - pc[0][1] < 0.5


def test_meme_distribution_que_le_banc():
    vals = [3.0, 5.0, 4.0, 4.0, 7.0, 2.0]
    F, Fg, _, _, _ = cr.cdf(vals)
    Fb, Fgb = banc.cdf(vals, True)
    for x in range(-2, 15):
        assert abs(F(x) - Fb(x)) < 1e-12 and abs(Fg(x) - Fgb(x)) < 1e-12


def test_percentiles_strictement_croissants():
    pc = cr.percentiles([0, 0, 0, 1, 0, 0])
    assert all(b[1] > a[1] for a, b in zip(pc, pc[1:]))


def test_options_de_comptage():
    assert cr.intervalle("Zero") == (0, 0) and cr.intervalle("4 or more") == (4, float("inf"))
    assert cr.intervalle("145-148") == (145, 148) and cr.intervalle("140 or fewer") == (-float("inf"), 140)
    assert cr.intervalle("Less than 4") == (-float("inf"), 3) and cr.intervalle("Chuck Schumer") is None
    r = cr.repartition([0, 1, 0, 1, 0, 2], ["Zero", "One", "Two", "Three", "Four or more"])
    assert r and abs(sum(r.values()) - 1) < 1e-9 and r["Zero"] > r["Three"]
    assert cr.options_lisibles(["Zero", "One", "Three"]) is None
    assert cr.repartition([0, 1, 0, 1, 0, 2], ["Zero", "One", "Three"]) is None          # trou : se tait
    assert cr.repartition([0, 1, 0, 1, 0, 2], ["Zero", "Boston Celtics"]) is None


def test_seulement_les_questions_how_many():
    assert cr.est_comptage("How many FOMC members will vote against the action?")
    assert not cr.est_comptage("Who will win the 2026 NBA Cup?")


def test_relecture_2():
    # une seule phrase ne justifie qu'une valeur
    R = "FOMC dissents in 2025 averaged 2 per meeting."
    vs = [_v(f"FOMC {m} 2025", f"2025-{i:02d}-28", 2, "FOMC dissents in 2025 averaged 2 per meeting")
          for i, m in enumerate(["Jan", "Mar", "May", "Jul", "Sep", "Oct"], start=1)]
    assert cr.verifier(_rep(vs, {"debut": "2025-12-09", "fin": "2025-12-10", "genre": "event"}), R, "2025-11-01") == [2]
    # la question doit être le pas suivant la dernière valeur
    R2 = " ".join(f"In {a} there were {n} launches." for a, n in zip(range(2015, 2020), (3, 4, 5, 6, 7)))
    vs2 = [_v(str(a), f"{a}-12-30", n, f"In {a} there were {n} launches") for a, n in zip(range(2015, 2020), (3, 4, 5, 6, 7))]
    assert "pas suivant" in cr.lire(_rep(vs2, {"debut": "2027-01-01", "fin": "2027-12-31"}), R2, "2026-12-17")["motif"]
    assert cr.verifier(_rep(vs2, {"debut": "2020-01-01", "fin": "2020-12-31"}), R2, "2019-12-31") == [3, 4, 5, 6, 7]
    # nombres : ordinal, date, pourcentage, fraction, NaN, libellé numérique
    assert not cr._nombre_dans(12, "the 12th meeting") and not cr._nombre_dans(15, "on march 15 the board met")
    assert not cr._nombre_dans(3, "up 3% on the year") and not cr._nombre_dans(1, "one-third of members")
    assert cr.verifier(_rep([_v(2019, "2019-12-31", float("nan"), "financial information")]), "financial information",
                       JOUR) == []


def test_heures_continues_et_plafond():
    pc = cr.percentiles([24, 24, 24, 24, 24], plafond=24.0, continu=True)
    assert all(b[1] > a[1] for a, b in zip(pc, pc[1:])) and pc[-1][1] <= 24.0
    F, _, entier, _, _ = cr.cdf([20, 12, 24, 18, 22], 24.0, continu=True)
    Fb, _ = banc.cdf([20, 12, 24, 18, 22], False, 24.0)
    assert not entier and all(abs(F(x / 2) - Fb(x / 2)) < 1e-12 for x in range(0, 60))
    assert cr.exclue("How many votes will Smith receive?") and not cr.exclue("How many FOMC members will vote against?")


def test_relecture_3():
    # citations qui se chevauchent sur le même passage : une seule valeur
    R = "This year the panel recorded 3 dissents in total."
    cits = ["recorded 3 dissents", "panel recorded 3 dissents", "the panel recorded 3", "recorded 3 dissents in total",
            "panel recorded 3"]
    vs = [_v(f"m{i}", f"2026-0{i + 1}-28", 3, c) for i, c in enumerate(cits)]
    assert cr.verifier(_rep(vs, {"debut": "2026-07-01", "fin": "2026-07-31"}), R, "2026-06-30") == [3]
    # semaine sautée : silence
    R2 = " ".join(f"Week {i}: {n} strikes." for i, n in enumerate((4, 5, 6, 5, 4), start=1))
    from datetime import date, timedelta
    vs2 = [_v(f"week {i}", (date(2026, 10, 29) + timedelta(days=7 * (i - 1))).isoformat(), n, f"Week {i}: {n} strikes")
           for i, n in enumerate((4, 5, 6, 5, 4), start=1)]
    assert cr.verifier(_rep(vs2, {"debut": "2026-11-28", "fin": "2026-12-04"}), R2, "2026-11-27") == [4, 5, 6, 5, 4]
    assert "pas suivant" in cr.lire(_rep(vs2, {"debut": "2026-12-12", "fin": "2026-12-18"}), R2, "2026-11-27")["motif"]
    # trous, booléen, même date de fin, période après la résolution
    trous = [vs2[0], vs2[2], vs2[3], vs2[4]]
    assert "trous" in cr.lire(_rep(trous, {"debut": "2026-11-28", "fin": "2026-12-04"}), R2, "2026-11-27")["motif"]
    assert cr.verifier(_rep([{**vs2[0], "valeur": True}]), "Week 1: 1 strikes", JOUR) == []
    double = vs2 + [_v("week five", "2026-11-26", 4, "Week 5: 4 strikes.")]
    assert cr.verifier(_rep(double, {"debut": "2026-11-28", "fin": "2026-12-04"}), R2, "2026-11-27") == [4, 5, 6, 5, 4]
    assert "résolution" in cr.lire(_rep(vs2, {"debut": "2026-11-28", "fin": "2026-12-04"}), R2, "2026-11-27",
                                   "2026-11-30")["motif"]


def test_masse_postee_egale_au_banc():
    """Ce qui est posté (après NumericDistribution.from_question) garde la masse du banc sur chaque entier."""
    from forecasting_tools import NumericDistribution, NumericQuestion, Percentile
    q = NumericQuestion(question_text="How many x?", lower_bound=-0.5, upper_bound=20.5, open_lower_bound=False,
                        open_upper_bound=False, cdf_size=22, zero_point=None)
    for vals in ([3, 4, 3, 4, 3, 5, 3, 2, 3, 4], [0, 0, 1, 0, 2, 0]):
        d = NumericDistribution.from_question([Percentile(percentile=p, value=x) for p, x in cr.points_cdf(vals)], q)
        cd = d.get_cdf()
        F = {round(z.value, 6): z.percentile for z in cd}
        Fb, _ = banc.cdf(vals, True)
        for k in sorted(set(vals)):
            assert abs((F[round(k + 0.5, 6)] - F.get(round(k - 0.5, 6), 0.0)) - (Fb(k) - Fb(k - 1))) < 0.02


def test_libelle_vide_admis():
    vs = [{**_v(*m), "periode": ""} for m in MOIS]
    assert cr.verifier(_rep(vs), RECH, JOUR) == [0, 1, 0, 1, 0, 2]


def test_fenetre_jusqu_au_deuxieme_pas():
    from datetime import date, timedelta
    R = " ".join(f"Week {i}: {n} strikes." for i, n in enumerate((4, 5, 6, 5, 4), start=1))
    vs = [_v(f"week {i}", (date(2026, 10, 29) + timedelta(days=7 * (i - 1))).isoformat(), n, f"Week {i}: {n} strikes")
          for i, n in enumerate((4, 5, 6, 5, 4), start=1)]
    # semaine en cours (11-27 → 12-03) sautée, question sur la suivante : 2ᵉ pas, admis
    assert cr.verifier(_rep(vs, {"debut": "2026-12-04", "fin": "2026-12-10"}), R, "2026-11-28") == [4, 5, 6, 5, 4]
    # 3ᵉ pas : silence
    assert "pas suivant" in cr.lire(_rep(vs, {"debut": "2026-12-11", "fin": "2026-12-17"}), R, "2026-11-28")["motif"]
    # événement : toujours le pas suivant seulement
    ev = {"debut": "2026-12-04", "fin": "2026-12-04", "genre": "event"}   # 1er pas : admis
    assert cr.verifier(_rep(vs, ev), R, "2026-11-28") == [4, 5, 6, 5, 4]
    ev = {"debut": "2026-12-08", "fin": "2026-12-08", "genre": "event"}   # au-delà de 1,5 pas : silence
    assert "pas suivant" in cr.lire(_rep(vs, ev), R, "2026-11-28")["motif"]


def _q(lb, ub, ol, ou, cs=201, zp=None):
    from forecasting_tools import NumericQuestion
    return NumericQuestion(question_text="How many x?", lower_bound=lb, upper_bound=ub, open_lower_bound=ol,
                           open_upper_bound=ou, cdf_size=cs, zero_point=zp)


def test_distribution_directe_egale_au_banc_sur_la_grille():
    import distribution_directe as dd
    for vals, q, plaf, cont in (([3, 4, 3, 4, 3, 5, 3, 2, 3, 4], _q(-0.5, 20.5, False, False, 22), None, False),
                                ([200, 250, 220, 300, 280], _q(0, 1000, False, True), None, False),
                                ([20, 12, 24, 18, 22], _q(0, 24, False, False), 24.0, True)):
        F, Fg, *_ = cr.cdf(vals, plaf, cont)
        c = dd.construire(q, F, Fg, cr.percentiles(vals, plafond=plaf, continu=cont)).get_cdf()
        assert len(c) == (q.cdf_size or 201)
        assert max(abs(z.percentile - (F(z.value) if i else 0.0)) for i, z in enumerate(c)) < 0.015


def test_distribution_directe_zero_pres_d_une_borne_fermee():
    """La masse du 0 n'est plus écrasée : elle va au plafond de Metaculus par case quand elle le dépasse."""
    import distribution_directe as dd
    vals = [0, 0, 1, 0, 2, 0]
    F, Fg, *_ = cr.cdf(vals)
    for q in (_q(0, 50, False, True), _q(0, 300, False, True), _q(-0.5, 100.5, False, True, 102)):
        c = dd.construire(q, F, Fg, cr.percentiles(vals)).get_cdf()
        from forecasting_tools.data_models.numeric_report import NumericDefaults as ND
        cap = ND.get_max_pmf_value(len(c), include_wiggle_room=False)
        assert c[1].percentile - c[0].percentile >= 0.9 * cap


def test_agregation_laisse_passer_la_distribution_directe():
    import asyncio
    import distribution_directe as dd
    from alphabet_bot import AlphabetBot
    vals = [0, 0, 1, 0, 2, 0]
    F, Fg, *_ = cr.cdf(vals)
    q = _q(0, 50, False, True)
    d = dd.construire(q, F, Fg, cr.percentiles(vals))
    bot = AlphabetBot.__new__(AlphabetBot)
    assert asyncio.run(bot._aggregate_predictions([d], q)) is d


def test_votes_dissidents_admis():
    assert not cr.exclue("How many dissenting votes will there be at the December FOMC meeting?")
    assert not cr.exclue("How many votes against the rate decision will be cast at the FOMC?")
    assert cr.exclue("How many votes will Smith receive?") and cr.exclue("How many seats will the CDU win?")

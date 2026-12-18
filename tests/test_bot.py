"""Tests de configuration du bot (forecasting-tools requis ; aucun appel réseau)."""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import os as _os  # noqa: E402
import tempfile as _tempfile  # noqa: E402
# 0.7.4 : JAMAIS le vrai registre dans les tests (des lignes fictives y avaient été écrites puis publiées).
_os.environ["ALPHABET_REGISTRE"] = _tempfile.mkdtemp(prefix="registre-test-")  # 0.8.0 : forcé, pas setdefault
_os.environ["ALPHABET_TESTS"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import alphabet_bot as ab
except ImportError as e:  # sans forecasting-tools : tests sautés
    ab = None
    RAISON = str(e)

BASE = {"METACULUS_TOKEN": "x", "ANTHROPIC_API_KEY": "x"}


def bot(env):
    with mock.patch.dict(os.environ, env, clear=True):
        b = ab.construire(publier=False)
        return b, ab.problemes(b, env)


@unittest.skipIf(ab is None, "forecasting-tools absent")
class TestsConfiguration(unittest.TestCase):
    def test_anthropic_seul_bloque(self):
        # Sans ALPHABET_CHERCHEUR, la recherche part vers le proxy Metaculus, qui n'existe plus.
        _, (bloquants, _) = bot(BASE)
        self.assertTrue(any("proxy" in x for x in bloquants))

    def test_anthropic_et_exa(self):
        env = dict(BASE, EXA_API_KEY="x", ALPHABET_LLM="anthropic/claude-sonnet-5-5",
                   ALPHABET_PETIT_LLM="anthropic/claude-haiku-5-5",
                   ALPHABET_CHERCHEUR="smart-searcher/anthropic/claude-haiku-5-5")
        b, (bloquants, avertissements) = bot(env)
        self.assertEqual(bloquants, [])
        self.assertEqual(avertissements, [])
        self.assertEqual(ab.GeneralLlm.to_model_name(b.get_llm("parser")), "anthropic/claude-haiku-5-5")
        self.assertEqual(ab.GeneralLlm.to_model_name(b.get_llm("default")), "anthropic/claude-sonnet-5-5")

    def test_exa_sans_cle(self):
        env = dict(BASE, ALPHABET_LLM="anthropic/claude-sonnet-5-5",
                   ALPHABET_CHERCHEUR="smart-searcher/anthropic/claude-sonnet-5-5")
        _, (bloquants, _) = bot(env)
        self.assertTrue(any("EXA_API_KEY" in x for x in bloquants))

    def test_bilan(self):
        ligne = {"bras_poste": "C", "bras": {"C": {"statut": "estime"}}}
        texte, code = ab.bilan([object()], [ligne], True)
        self.assertEqual(code, 0)
        self.assertIn("bras C : 1", texte)
        self.assertIn("bras B : 0", texte)
        _, code = ab.bilan([RuntimeError("clé refusée")], [], True)
        self.assertEqual(code, 1)                      # tout a échoué : passage en rouge
        texte, code = ab.bilan([], [], True)
        self.assertEqual(code, 0)
        self.assertIn("aucune question ouverte", texte)

    def test_journal_autres(self):
        import asyncio, json, tempfile
        from datetime import datetime, timedelta, timezone
        import alphabet_pipeline as ap
        from forecasting_tools import MultipleChoiceQuestion, PredictedOptionList, ReasonedPrediction
        ancien, ap.REGISTRE = ap.REGISTRE, Path(tempfile.mkdtemp(prefix="registre-autres-"))
        try:
            b, _ = bot(dict(BASE, EXA_API_KEY="x", ALPHABET_LLM="anthropic/claude-sonnet-5-5",
                            ALPHABET_CHERCHEUR="smart-searcher/anthropic/claude-sonnet-5-5"))
            q = MultipleChoiceQuestion(question_text="Who?", id_of_question=99, page_url="https://www.metaculus.com/questions/99/",
                                       options=["a", "b"], scheduled_resolution_time=datetime.now(timezone.utc) + timedelta(days=9))
            pred = PredictedOptionList(predicted_options=[{"option_name": "a", "probability": 0.6},
                                                          {"option_name": "b", "probability": 0.4}])
            rp = b._journaliser_autre(q, "choix_multiple", ReasonedPrediction(prediction_value=pred, reasoning="r"))
            self.assertIs(rp.prediction_value, pred)            # la prévision postée est inchangée
            x = json.loads((ap.REGISTRE / "journal-autres.jsonl").read_text(encoding="utf-8").splitlines()[0])
            s = x.pop("sceau")
            self.assertEqual(s, ap.sceau(x))
            self.assertEqual(x["type"], "choix_multiple")
            self.assertEqual(x["prediction"]["predicted_options"][0]["option_name"], "a")
            texte, _ = ab.bilan([object()], [], True, [x])
            self.assertIn("autres questions journalisées (bras A seul) : 1", texte)
        finally:
            ap.REGISTRE = ancien

    def test_numerique_seconde_tentative(self):
        import asyncio, tempfile
        from datetime import datetime, timedelta, timezone
        import alphabet_pipeline as ap
        import main
        from forecasting_tools import NumericQuestion, ReasonedPrediction
        q = NumericQuestion(question_text="Share?", id_of_question=7, page_url="https://www.metaculus.com/questions/7/",
                            upper_bound=0.805, lower_bound=0.095, open_upper_bound=False, open_lower_bound=False,
                            unit_of_measure="", scheduled_resolution_time=datetime.now(timezone.utc) + timedelta(days=9))
        vues = []

        async def faux(self, question, research):
            vues.append(question.unit_of_measure)
            if len(vues) == 1:
                raise ValueError("Some declared percentiles are far exceeding the bounds of the question.")
            return ReasonedPrediction(prediction_value=0.5, reasoning="r")

        ancien_reg, ap.REGISTRE = ap.REGISTRE, Path(tempfile.mkdtemp(prefix="registre-num-"))
        with mock.patch.object(main.FallTemplateBot2026, "_run_forecast_on_numeric", faux):
            b, _ = bot(dict(BASE, EXA_API_KEY="x", ALPHABET_LLM="anthropic/claude-sonnet-5-5",
                            ALPHABET_CHERCHEUR="smart-searcher/anthropic/claude-sonnet-5-5"))
            try:
                rp = asyncio.run(b._run_forecast_on_numeric(q, "recherche"))
            finally:
                ap.REGISTRE = ancien_reg
        self.assertEqual(rp.prediction_value, 0.5)
        self.assertEqual(len(vues), 2)
        self.assertIn("NOT percentages", vues[1])
        self.assertEqual(q.unit_of_measure, "")                 # l'unité d'origine est rétablie

    def test_contradicteur_ecarte_une_fourchette(self):       # 2026-12-18 (décision de l'auteur, 16 h 54)
        import asyncio, tempfile
        from datetime import datetime, timedelta, timezone
        import alphabet_pipeline as ap
        import main
        import seuils_prix as spx
        from forecasting_tools import NumericDistribution, NumericQuestion, Percentile, ReasonedPrediction
        q = NumericQuestion(question_text="What will the S&P 500 close at on December 31, 2026?", id_of_question=8,
                            page_url="https://www.metaculus.com/questions/8/", upper_bound=9000, lower_bound=5000,
                            open_upper_bound=True, open_lower_bound=True, unit_of_measure="",
                            scheduled_resolution_time=datetime.now(timezone.utc) + timedelta(days=9))
        bot_dist = NumericDistribution.from_question([Percentile(percentile=0.1, value=6000.0),
                                                      Percentile(percentile=0.9, value=8000.0)], q)

        async def faux(self, question, research):
            return ReasonedPrediction(prediction_value=bot_dist, reasoning="r")
        f = {"actif": "SP500", "dernier_prix": 7000.0, "date_prix": "2026-12-17", "sigma_annuel": 0.15,
             "echeance": "2026-12-31", "percentiles": [(0.1, 6800.0), (0.5, 7000.0), (0.9, 7200.0)]}
        for verdict, attendu_brique in (({"verdict": "hors_domaine", "citation": "close"}, False),
                                        ({"verdict": "conforme"}, True)):
            async def contra(self, *a, **k):
                return verdict
            ancien_reg, ap.REGISTRE = ap.REGISTRE, Path(tempfile.mkdtemp(prefix="registre-contra-"))
            with mock.patch.object(main.FallTemplateBot2026, "_run_forecast_on_numeric", faux), \
                    mock.patch.object(spx, "fourchette", lambda *a, **k: dict(f)), \
                    mock.patch.object(ab.AlphabetBot, "_contradicteur_fourchette", contra):
                b, _ = bot(dict(BASE, EXA_API_KEY="x", ALPHABET_LLM="anthropic/claude-sonnet-5-5",
                                ALPHABET_CHERCHEUR="smart-searcher/anthropic/claude-sonnet-5-5"))
                try:
                    rp = asyncio.run(b._run_forecast_on_numeric(q, "recherche"))
                finally:
                    ap.REGISTRE = ancien_reg
            self.assertEqual("Price-range rule" in (rp.reasoning or ""), attendu_brique, verdict)

    def test_contradicteur_ecarte_les_briques_choix_multiples(self):   # 2026-12-18
        import asyncio, tempfile
        from datetime import datetime, timedelta, timezone
        import alphabet_pipeline as ap
        import main
        import resultats_entreprises as rex
        from forecasting_tools import MultipleChoiceQuestion, PredictedOptionList, ReasonedPrediction
        opts = ["0", "1", "2", "3 or more"]
        bot_pred = PredictedOptionList(predicted_options=[{"option_name": o, "probability": 0.25} for o in opts])

        async def faux(self, question, research):
            return ReasonedPrediction(prediction_value=bot_pred, reasoning="r")
        cas = [("How many FOMC members will dissent at the December meeting?", "comptage"),
               ("What will Salesforce's quarterly revenue be?", "revenu")]
        for titre, fam in cas:
            for verdict, applique in (({"verdict": "hors_domaine", "citation": "x y"}, False), ({"verdict": "conforme"}, True)):
                vus = []

                async def contra(self, question, research, famille, mesure, v=verdict):
                    vus.append(famille)
                    return v

                async def lu(self, question, research):
                    return {"valeurs": [0, 1, 0, 2, 1, 0], "citations": [], "motif": None, "plafond": None,
                            "continu": False}
                q = MultipleChoiceQuestion(question_text=titre, id_of_question=9, options=opts,
                                           page_url="https://www.metaculus.com/questions/9/",
                                           scheduled_resolution_time=datetime.now(timezone.utc) + timedelta(days=9))
                ancien_reg, ap.REGISTRE = ap.REGISTRE, Path(tempfile.mkdtemp(prefix="registre-contra-mc-"))
                rex_rep = {o: p for o, p in zip(opts, (0.7, 0.2, 0.05, 0.05))} if fam == "revenu" else None
                with mock.patch.object(main.FallTemplateBot2026, "_run_forecast_on_multiple_choice", faux), \
                        mock.patch.object(ab.AlphabetBot, "_contradicteur_fourchette", contra), \
                        mock.patch.object(ab.AlphabetBot, "_comptage_valeurs", lu), \
                        mock.patch.object(rex, "entreprise", lambda t: "CRM" if fam == "revenu" else None), \
                        mock.patch.object(rex, "modele", lambda tk, j: {"dernier_trimestre": "2026-10-31"}), \
                        mock.patch.object(rex, "repartition", lambda m, o: rex_rep), \
                        mock.patch.object(rex, "info_publiee", lambda r: False), \
                        mock.patch.object(rex, "ligne_commentaire", lambda m: " revenue rule"):
                    b, _ = bot(dict(BASE, EXA_API_KEY="x", ALPHABET_LLM="anthropic/claude-sonnet-5-5",
                                    ALPHABET_CHERCHEUR="smart-searcher/anthropic/claude-sonnet-5-5"))
                    try:
                        rp = asyncio.run(b._run_forecast_on_multiple_choice(q, "recherche"))
                    finally:
                        ap.REGISTRE = ancien_reg
                self.assertIn(fam, vus, titre)
                p0 = {o.option_name: o.probability for o in rp.prediction_value.predicted_options}["0"]
                # appliquée : la brique place plus de masse sur 0 que le bot (0,25), même après l'ancre 1/N ;
                # écartée : on retrouve le bot (0,25) passé par l'ancre
                self.assertEqual(p0 > 0.3, applique, (titre, verdict, p0))

    def test_contradicteur_ecarte_le_comptage_numerique(self):   # 2026-12-18
        import asyncio, tempfile
        from datetime import datetime, timedelta, timezone
        import alphabet_pipeline as ap
        import main
        from forecasting_tools import NumericDistribution, NumericQuestion, Percentile, ReasonedPrediction
        q = NumericQuestion(question_text="How many earthquakes above M6 will occur in January 2027?", id_of_question=10,
                            page_url="https://www.metaculus.com/questions/10/", upper_bound=50, lower_bound=0,
                            open_upper_bound=True, open_lower_bound=False, unit_of_measure="",
                            scheduled_resolution_time=datetime.now(timezone.utc) + timedelta(days=40))
        bot_dist = NumericDistribution.from_question([Percentile(percentile=0.1, value=5.0),
                                                      Percentile(percentile=0.9, value=30.0)], q)

        async def faux(self, question, research):
            return ReasonedPrediction(prediction_value=bot_dist, reasoning="r")

        async def lu(self, question, research):
            return {"valeurs": [10, 12, 11, 13, 9, 12], "citations": [], "motif": None, "plafond": None, "continu": False}
        for verdict, applique in (({"verdict": "hors_domaine", "citation": "x y"}, False), ({"verdict": "conforme"}, True)):
            async def contra(self, *a, v=verdict, **k):
                return v
            ancien_reg, ap.REGISTRE = ap.REGISTRE, Path(tempfile.mkdtemp(prefix="registre-contra-cpt-"))
            with mock.patch.object(main.FallTemplateBot2026, "_run_forecast_on_numeric", faux), \
                    mock.patch.object(ab.AlphabetBot, "_contradicteur_fourchette", contra), \
                    mock.patch.object(ab.AlphabetBot, "_comptage_valeurs", lu):
                b, _ = bot(dict(BASE, EXA_API_KEY="x", ALPHABET_LLM="anthropic/claude-sonnet-5-5",
                                ALPHABET_CHERCHEUR="smart-searcher/anthropic/claude-sonnet-5-5"))
                try:
                    rp = asyncio.run(b._run_forecast_on_numeric(q, "recherche"))
                finally:
                    ap.REGISTRE = ancien_reg
            self.assertEqual(rp.prediction_value is not bot_dist, applique, verdict)

    def test_plafond_quotidien(self):
        import tempfile
        import alphabet_pipeline as ap
        ancien, ap.REGISTRE = ap.REGISTRE, Path(tempfile.mkdtemp(prefix="registre-budget-"))
        try:
            self.assertEqual(ab.deja_envoyees_aujourdhui(), 0)
            q = type("Q", (), {"page_url": "https://www.metaculus.com/questions/1/"})()
            ab.noter_passage("minibench", "planifie", 5, [q, q])
            ab.noter_passage("minibench", "planifie", 3, [q])
            self.assertEqual(ab.deja_envoyees_aujourdhui(), 3)
            self.assertEqual(ab.deja_envoyees_aujourdhui("2000-01-01"), 0)   # un autre jour ne compte pas
        finally:
            ap.REGISTRE = ancien

    def test_genre_chercheur(self):                                # 0.2.0 (audit, B9)
        cas = {"smart-searcher/anthropic/claude-haiku-5-5": ("smart_searcher", True),
               "asknews/news-summaries": ("asknews", True),
               "perplexity/sonar": ("llm_web", True),
               "anthropic/claude-sonnet-5-5": ("memoire", False)}
        for chercheur, (genre, reelle) in cas.items():
            env = dict(BASE, EXA_API_KEY="x", ALPHABET_LLM="anthropic/claude-sonnet-5-5", ALPHABET_CHERCHEUR=chercheur)
            b, _ = bot(env)
            self.assertEqual(b._genre_chercheur()[0], genre, chercheur)
            self.assertEqual(b._recherche_reelle(), reelle, chercheur)   # classification et exécution alignées

    def test_second_chercheur(self):                               # 0.3.0
        base = dict(BASE, EXA_API_KEY="x", ALPHABET_LLM="anthropic/claude-sonnet-5-5",
                    ALPHABET_CHERCHEUR="smart-searcher/anthropic/claude-haiku-5-5")
        b, (bloquants, _) = bot(base)
        self.assertIsNone(b._second_chercheur())
        with mock.patch.dict(os.environ, dict(base, ALPHABET_CHERCHEUR_2="asknews/news-summaries"), clear=True):
            b = ab.construire(publier=False)
            self.assertEqual(b._second_chercheur()[0], "asknews")
            bloquants, _ = ab.problemes(b, os.environ)
            self.assertTrue(any("ALPHABET_CHERCHEUR_2" in x for x in bloquants))   # clé AskNews absente
        with mock.patch.dict(os.environ, dict(base, ALPHABET_CHERCHEUR_2="anthropic/claude-haiku-5-5"), clear=True):
            b = ab.construire(publier=False)
            self.assertIsNone(b._second_chercheur())                                # pas de web : ignoré
            _, avert = ab.problemes(b, os.environ)
            self.assertTrue(any("ignoré" in x for x in avert))

    def test_historique_issues_seules(self):                       # 0.3.0
        import asyncio
        from datetime import datetime, timezone
        q = mock.Mock(question_text="Will A happen?", resolution_string="no", community_prediction_at_access_time=0.9,
                      actual_resolution_time=datetime(2025, 3, 1, tzinfo=timezone.utc), scheduled_resolution_time=None)
        filtres = []

        async def faux(self, f, *a, **k):
            filtres.append(f)
            return [q]
        b, _ = bot(dict(BASE, EXA_API_KEY="x", ALPHABET_LLM="anthropic/claude-sonnet-5-5",
                        ALPHABET_CHERCHEUR="smart-searcher/anthropic/claude-haiku-5-5"))
        with mock.patch.object(ab.MetaculusClient, "get_questions_matching_filter", faux):
            out = asyncio.run(b._historique(["border clash"], "2026-11-03"))
        self.assertEqual(out, [{"titre": "Will A happen?", "issue": "no", "resolue_le": "2025-03-01"}])  # rien d'autre
        self.assertEqual(filtres[0].other_url_parameters, {"search": "border clash"})
        self.assertEqual(filtres[0].allowed_statuses, ["resolved"])

    def test_sans_publier_reserve_a_la_zone_de_test(self):          # 0.5.1
        import subprocess
        r = subprocess.run([sys.executable, str(Path(ab.__file__)), "--mode", "minibench", "--sans-publier"],
                           capture_output=True, text=True, env=dict(os.environ, METACULUS_TOKEN="", ANTHROPIC_API_KEY=""))
        self.assertEqual(r.returncode, 1)
        self.assertIn("test_questions", r.stdout)

    def test_passage_garde_les_questions_recues(self):              # 0.5.1
        import tempfile
        import alphabet_pipeline as ap
        ancien, ap.REGISTRE = ap.REGISTRE, Path(tempfile.mkdtemp(prefix="registre-recues-"))
        try:
            q1 = type("Q", (), {"page_url": "u1", "id_of_question": 1})()
            q2 = type("Q", (), {"page_url": "u2", "id_of_question": 2})()
            ab.noter_passage("minibench", "planifie", 2, [q1], [q1, q2])
            import json as js
            x = js.loads((ap.REGISTRE / "passages.jsonl").read_text(encoding="utf-8"))
            self.assertEqual(x["trouvees_ids"], ["1", "2"])
            self.assertEqual(x["envoyees"], 1)
        finally:
            ap.REGISTRE = ancien


if __name__ == "__main__":
    unittest.main()

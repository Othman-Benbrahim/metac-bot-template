"""Bot 0.10.33 : coûts par question et budget (registre/couts.jsonl)."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import alphabet_bot as ab  # noqa: E402
import alphabet_pipeline as ap  # noqa: E402
import alphabet_pipeline as _ap_regle_ab
_ap_regle_ab.POSTER_AB = False   # 0.10.122 : tests écrits avant la règle AB ; la CI lance unittest, sans conftest
import score_registre as sr  # noqa: E402


class Tests(unittest.TestCase):
    def test_couts_et_budget(self):
        reg = Path(tempfile.mkdtemp(prefix="registre-couts-"))
        ancien = ap.REGISTRE
        ap.REGISTRE = reg
        os.environ["ALPHABET_MODELES"] = json.dumps({"principal": "bedrock/global.anthropic.claude-sonnet-4-6"})
        try:
            lot = [SimpleNamespace(id_of_question=1, page_url="u1"), SimpleNamespace(id_of_question=2, page_url="u2"),
                   SimpleNamespace(id_of_question=3, page_url="u3")]
            rapports = [SimpleNamespace(price_estimate=0.8, minutes_taken=3.0), RuntimeError("échec"),
                        SimpleNamespace(price_estimate=0.7, minutes_taken=2.0)]
            self.assertAlmostEqual(ab.noter_couts("minibench", rapports, lot), 1.5)
            self.assertAlmostEqual(ab.depense_depuis(None), 1.5)
            self.assertAlmostEqual(ab.depense_depuis("2999-01-01"), 0.0)
            c = sr.couts(reg)
            self.assertEqual(c["par_modele"]["bedrock/global.anthropic.claude-sonnet-4-6"]["questions"], 2)
            self.assertAlmostEqual(c["total_usd"], 1.5)
        finally:
            ap.REGISTRE = ancien
            os.environ.pop("ALPHABET_MODELES", None)

class TestDoubleComptage(unittest.TestCase):
    """2026-12-03 : forecasting_tools 0.3.5 compte deux fois chaque appel asynchrone (general_llm + rappel litellm).
    Avec le traceur du bot installé, le compteur doit valoir le coût d'un seul appel. Hors ligne (réponse simulée)."""

    def test_un_appel_compte_une_fois(self):
        import asyncio
        from unittest import mock
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": os.environ.get("OPENAI_API_KEY") or "sk-faux"}):
            self._essai(asyncio)

    def _essai(self, asyncio):
        from forecasting_tools import GeneralLlm, MonetaryCostManager
        import alphabet_modeles as am
        am.installer_traceur()
        am.etapes_et_vider()

        async def _un():
            llm = GeneralLlm(model="openai/gpt-4o", mock_response="Réponse simulée assez longue pour coûter. " * 40)
            with MonetaryCostManager(10) as cm:
                await llm.invoke("Dis bonjour")
                await asyncio.sleep(0.5)
                return cm.current_usage
        compteur = asyncio.run(_un())
        traces = sum(e["cout_usd"] for e in am.etapes_et_vider() if not e["etape"].startswith("coût direct"))
        self.assertGreater(compteur, 0)
        self.assertAlmostEqual(compteur, traces, delta=max(1e-6, 0.05 * compteur))

if __name__ == "__main__":
    unittest.main()

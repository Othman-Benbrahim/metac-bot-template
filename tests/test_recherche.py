"""Tests hors ligne de la chaîne de recherche (0.6.1)."""
import asyncio
import os
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import os as _os  # noqa: E402
import tempfile as _tempfile  # noqa: E402
# 0.7.4 : JAMAIS le vrai registre dans les tests (des lignes fictives y avaient été écrites puis publiées).
_os.environ["ALPHABET_REGISTRE"] = _tempfile.mkdtemp(prefix="registre-test-")  # 0.8.0 : forcé, pas setdefault
_os.environ["ALPHABET_TESTS"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import alphabet_recherche as ar  # noqa: E402


class TestsChaine(unittest.TestCase):
    def test_bascule_seconde_cle_puis_moteurs(self):
        env = {"EXA_API_KEY": "k1", "EXA_API_KEY_2": "k2", "KEENABLE_API_KEY": "kn"}
        vues = []

        async def exa(q):
            vues.append(env["EXA_API_KEY"])
            if env["EXA_API_KEY"] == "k1":
                raise RuntimeError("402 quota")
            return "résultat exa"
        ch = ar.Chaine(exa, env)
        t = asyncio.run(ch.chercher("q"))
        self.assertTrue(t.startswith("[moteur : exa2]"))
        self.assertEqual(vues, ["k1", "k2"])
        self.assertTrue(ch.seconde_cle)
        asyncio.run(ch.chercher("q2"))
        self.assertEqual(vues[-1], "k2")                          # la bascule vaut pour tout le passage

        async def exa_mort(q):
            raise RuntimeError("402")

        async def keenable(q, avant=None):
            return "[2026-11-01] titre — https://x\nextrait"
        ch = ar.Chaine(exa_mort, dict(env, EXA_API_KEY_2=""))
        with mock.patch.dict(ar.MOTEURS_HTTP, {"keenable": ("KEENABLE_API_KEY", keenable)}):
            t = asyncio.run(ch.chercher("q"))
        self.assertTrue(t.startswith("[moteur : keenable]"))   # 2026-12-01 : Keenable remplace Tavily par défaut
        self.assertEqual(ar.moteur_de(t), "keenable")
        self.assertNotIn("tavily", ar.ORDRE_DEFAUT)
        self.assertNotIn("brave", ar.MOTEURS_HTTP)                 # 0.6.2 : Brave retiré

    def test_sans_cle_saute_et_tout_echoue(self):
        async def vide(q, avant=None):
            return ""
        ch = ar.Chaine(None, {}, ordre="exa,tavily,gdelt")
        with mock.patch.dict(ar.MOTEURS_HTTP, {"gdelt": (None, vide)}):
            with self.assertRaises(RuntimeError) as e:
                asyncio.run(ch.chercher("q"))
        self.assertIn("gdelt : aucun résultat", str(e.exception))     # exa et tavily sautés (pas de clé)

    def test_gdelt_borne_dans_le_temps(self):
        vu = {}

        class Rep:
            text = ""

            def raise_for_status(self):
                pass

            def json(self):
                return {"articles": [{"title": "T", "url": "u", "seendate": "20261001T000000Z", "domain": "d",
                                      "sourcecountry": "France", "language": "French"}]}

        class Client:
            def __init__(self, *a, **k):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                pass

            async def get(self, url, params=None, headers=None):
                vu.update(params)
                return Rep()
        with mock.patch.object(ar.httpx, "AsyncClient", Client):
            t = asyncio.run(ar.gdelt("Escalade, frontière ?", datetime(2026, 10, 15, tzinfo=timezone.utc)))
        self.assertEqual(vu["enddatetime"], "20261015000000")
        self.assertNotIn(",", vu["query"])
        self.assertIn("T — u", t)


    def test_tinyfish_lit_et_borne(self):
        vu = {}

        class Rep:
            def raise_for_status(self):
                pass

            def json(self):
                return {"results": [{"title": "Ancien", "url": "u1", "snippet": "s1", "published_date": "2026-10-01"},
                                    {"title": "Récent", "url": "u2", "snippet": "s2", "published_date": "2026-11-01"},
                                    {"title": "Sans date", "url": "u3", "snippet": "s3"}]}

        class Client:
            def __init__(self, *a, **k):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                pass

            async def get(self, url, params=None, headers=None):
                vu.update(headers)
                return Rep()
        with mock.patch.dict(os.environ, {"TINYFISH_API_KEY": "tf"}), \
                mock.patch.object(ar.httpx, "AsyncClient", Client):
            libre = asyncio.run(ar.tinyfish("q"))
            borne = asyncio.run(ar.tinyfish("q", datetime(2026, 10, 15, tzinfo=timezone.utc)))
        self.assertEqual(vu["X-API-Key"], "tf")
        self.assertIn("Sans date — u3", libre)
        self.assertIn("Ancien — u1", borne)
        self.assertNotIn("Récent", borne)
        self.assertNotIn("Sans date", borne)                       # pas de date : écarté quand on borne
        self.assertEqual(ar.ORDRE_DEFAUT, "exa,keenable,tinyfish,gdelt")

    def test_keenable_lit_et_borne(self):
        vu = {}

        class Rep:
            def raise_for_status(self):
                pass

            def json(self):
                return {"results": [{"title": "Titre", "url": "https://a/b", "snippet": "extrait",
                                     "published_at": "2026-10-01T08:00:00Z"}, "pas un dict",
                                    {"title": "Sans date", "url": "https://c", "snippet": ["liste"]},
                                    {"title": "Récent", "url": "https://d", "published_at": 20261101}]}

        class Client:
            def __init__(self, *a, **k):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                pass

            async def post(self, url, json=None, headers=None):
                vu.update(url=url, corps=json, entetes=headers)
                return Rep()
        with mock.patch.dict(os.environ, {"KEENABLE_API_KEY": "kn"}), \
                mock.patch.object(ar.httpx, "AsyncClient", Client):
            t = asyncio.run(ar.keenable("q", datetime(2026, 10, 15, tzinfo=timezone.utc)))
        self.assertEqual(vu["entetes"]["X-API-Key"], "kn")
        self.assertEqual(vu["corps"]["published_before"], "2026-10-15")
        self.assertIn("[2026-10-01] Titre — https://a/b", t)
        self.assertIn("extrait", t)
        self.assertNotIn("Sans date", t)                           # borné : sans date écarté (anti-fuite)
        self.assertNotIn("Récent", t)
        with mock.patch.dict(os.environ, {"KEENABLE_API_KEY": ""}), \
                mock.patch.object(ar.httpx, "AsyncClient", Client):
            libre = asyncio.run(ar.keenable("q"))
        self.assertTrue(vu["url"].endswith("/public"))              # sans clé : point public
        self.assertIn("Sans date — https://c", libre)



class TestsCleExa(unittest.TestCase):
    def test_saturation_ne_change_pas_de_cle(self):
        self.assertFalse(ar.erreur_de_cle_exa(RuntimeError("litellm.ServiceUnavailableError: at capacity")))
        self.assertTrue(ar.erreur_de_cle_exa(RuntimeError("Exa API error 402: insufficient credits")))
        env = {"EXA_API_KEY": "k1", "EXA_API_KEY_2": "k2"}

        async def exa(q):
            raise RuntimeError("litellm.ServiceUnavailableError: This model is temporarily at capacity")
        ch = ar.Chaine(exa, env, ordre="exa")
        with self.assertRaises(RuntimeError):
            asyncio.run(ch.chercher("q"))
        self.assertEqual(env["EXA_API_KEY"], "k1")                     # clé inchangée
        self.assertIn("at capacity", ch.erreurs["exa"])


class TestsCaptureTavily(unittest.TestCase):
    def test_tavily_jamais_capture(self):
        import tempfile
        import capture_recherche as cr
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(cr, "DOSSIER", __import__("pathlib").Path(d)):
                self.assertIsNone(cr.capturer(object(), "[moteur : tavily]\n[2026-11-01] t — https://x\ne"))
                self.assertEqual(list(__import__("pathlib").Path(d).iterdir()), [])
        self.assertFalse(cr.capture_utilisable({"trace": {"moteur": "tavily"}}))
        self.assertTrue(cr.capture_utilisable({"trace": {"moteur": "keenable"}}))


if __name__ == "__main__":
    unittest.main()

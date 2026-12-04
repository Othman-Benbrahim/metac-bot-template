import unittest
from datetime import datetime, timedelta, timezone

import planificateur as pl

UTC = timezone.utc


class T(unittest.TestCase):
    def test_nuit(self):
        self.assertTrue(pl.de_nuit(datetime(2026, 11, 18, 22, 0, tzinfo=UTC)))
        self.assertTrue(pl.de_nuit(datetime(2026, 11, 18, 3, 0, tzinfo=UTC)))
        self.assertFalse(pl.de_nuit(datetime(2026, 11, 18, 6, 0, tzinfo=UTC)))
        self.assertFalse(pl.de_nuit(datetime(2026, 11, 18, 12, 0, tzinfo=UTC)))

    def test_dues(self):
        # 2026-12-04 : les collectes sont passées sur le serveur Oracle ; restent l'orchestration et quelques travaux
        t = datetime(2026, 11, 18, 1, 0, tzinfo=UTC)          # mercredi, après minuit
        p = {f: [{"cree": t - timedelta(hours=20), "conclusion": "success"}] for f, _ in pl.COLLECTES}
        p["gdelt_bigquery.yaml"] = [{"cree": t - timedelta(hours=3), "conclusion": "success"}]          # fait
        p["collecte_cadrage.yaml"] = []                                                                 # jamais : premier
        d = pl.dues(p, t, bancs_actifs=True)
        self.assertEqual(d[0], "collecte_cadrage.yaml")
        for f in ("gdelt_bigquery.yaml", "veille_articles.yaml", "mecanique.yaml"):
            self.assertNotIn(f, d)                             # fait ; bancs actifs ; pas lundi
        lundi = datetime(2026, 11, 23, 1, 0, tzinfo=UTC)
        self.assertIn("mecanique.yaml", pl.dues({}, lundi, False))
        noms = {f for f, _ in pl.COLLECTES}
        for f in ("collecte_rss.yaml", "collecte_gdelt.yaml", "collecte_avions_etat.yaml", "collecte_telegram.yaml"):
            self.assertNotIn(f, noms)                          # transférées sur le serveur


if __name__ == "__main__":
    unittest.main()

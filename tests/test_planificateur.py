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
        # 2026-12-04 : collectes et orchestration passées sur le serveur Oracle ; reste la veille d'articles
        t = datetime(2026, 11, 18, 1, 0, tzinfo=UTC)          # mercredi, après minuit
        self.assertEqual([f for f, _ in pl.COLLECTES], ["veille_articles.yaml"])
        self.assertNotIn("veille_articles.yaml", pl.dues({}, t, bancs_actifs=True))      # bancs actifs : attend
        self.assertIn("veille_articles.yaml", pl.dues({}, t, bancs_actifs=False))
        from pathlib import Path
        crontab = Path("serveur/crontab").read_text()
        for tache in ("briefs", "gdelt_bigquery", "collecte_cadrage", "mecanique", "lecture_cartes", "sante_modeles",
                      "publier_hugging_face", "collecte_rss", "collecte_gdelt"):
            self.assertIn(f"tache.sh {tache}\n", crontab)

if __name__ == "__main__":
    unittest.main()

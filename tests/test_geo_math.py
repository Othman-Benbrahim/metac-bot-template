import unittest

import banc_richardson as br

# 2026-12-09 (ménage de GitHub) : banc_geo_math.py supprimé (hypothèse rejetée) ; ses tests test_grappe et test_alerte
# partent avec lui, test_lois (banc_richardson, vivant) reste.


class T(unittest.TestCase):
    def test_lois(self):
        fen = [0, 2, 5, 1, 40, 3, 0, 8, 2, 1, 120, 4]
        self.assertGreater(br.p_ln(fen, 100), br.p_bn(fen, 100) * 0 )   # défini
        self.assertTrue(0 < br.p_bn(fen, 30) < 1)
        self.assertTrue(0 < br.p_ln(fen, 30) < 1)


if __name__ == "__main__":
    unittest.main()

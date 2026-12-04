"""2026-12-04 : recherche sans verdict et ancienneté des faits datés (preenregistrements/recherche-sans-verdict.md)."""
from datetime import date

import alphabet_recherche as ar


def test_verdicts_retires_faits_gardes():
    t = ("Holtec retrieved the assembly by October 21, 2026, allowing them to resume.\n\n"
         "Therefore, the question would resolve **No**.")
    s, n = ar.sans_verdict(t)
    assert n == 1 and "resume" in s and "resolve" not in s


def test_pas_de_faux_positifs():
    for x in ["This would help resolve the conflict, no doubt.", "Talks resolved no dispute.",
              "The question resolves YES if loading is completed.", "The board resolved to cut rates."]:
        assert ar.sans_verdict(x)[1] == 0, x
    for x in ["It will likely resolve as Yes.", "The outcome would be **No**.", "Based on this, the question would resolve No."]:
        assert ar.sans_verdict(x)[1] == 1, x


def test_anciennete_des_dates():
    t = ar.dater("Loading began on August 30, 2026 and resumed 21 Oct 2026; deadline 2026-12-16.", date(2026, 11, 26))
    assert "August 30, 2026 [88 days before today]" in t
    assert "21 Oct 2026 [36 days before today]" in t
    assert "2026-12-16 [in 20 days]" in t
    assert t.startswith("[Elapsed time")


def test_dates_des_adresses_intactes_et_pas_de_double_annotation():
    t = "See https://www.ans.org/news/2026-08-31/article [x]."
    assert ar.dater(t, date(2026, 11, 26)) == t
    once = ar.dater("On 2026-11-20 talks failed.", date(2026, 11, 26))
    assert ar.dater(once, date(2026, 11, 26)).count("days before today]") == 1

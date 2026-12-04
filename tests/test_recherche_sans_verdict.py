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


def test_relecture_faits_et_criteres_gardes():
    for x in ["It is resolved no later than June 2026.", "which resolved no earlier than 2025",
              "It resolved as no surprise to analysts.", "The question resolves No on December 31 unless a deal is signed."]:
        assert ar.sans_verdict(x)[1] == 0, x
    for x in ["Resolution: No.", "The answer: No.", "Answer is likely No."]:
        assert ar.sans_verdict(x)[1] == 1, x


def test_entete_apres_la_ligne_moteur_et_recherche_vide_inchangee():
    import bras_m
    t = "[moteur : keenable]\n[2026-11-01] Titre — https://ex.org/a"
    d = ar.dater(t, date(2026, 11, 26))
    assert d.startswith("[moteur : keenable]\n[Elapsed time")
    assert bras_m.recherche_vide(t) == bras_m.recherche_vide(d) is True
    assert ar.sans_anciennete(d) == t


def test_pas_de_double_annotation_future():
    once = ar.dater("Deadline December 31, 2026.", date(2026, 12, 4))
    assert ar.dater(once, date(2026, 12, 4)) == once

from mise_au_point import extraction_regle as er


def test_fed():
    f = er.lire_fed("the Committee decided to lower the target range for the federal funds rate by 1/4 percentage "
                    "point to 4 to 4-1/4 percent. The Committee")
    assert (f["decision"], f["variation_points"], f["taux"]) == ("baisse", 0.25, 4.25)
    f = er.lire_fed("the Committee decided to maintain the target range for the federal funds rate at 4-1/4 to 4-1/2 "
                    "percent.")
    assert (f["decision"], f["variation_points"], f["taux"]) == ("maintien", 0.0, 4.5)
    assert er.lire_fed("the Committee decided to adjust its balance sheet") is None


def test_bce():
    t = ("The Governing Council today decided to lower the three key ECB interest rates by 25 basis points. In "
         "particular … Accordingly, the interest rates on the deposit facility, the main refinancing operations and "
         "the marginal lending facility will be decreased to 2.00%, 2.15% and 2.40% respectively")
    f = er.lire_bce(t)
    assert (f["decision"], f["variation_points"], f["taux"]) == ("baisse", 0.25, 2.0)
    t = ("The Governing Council today decided to keep the three key ECB interest rates unchanged. … The interest "
         "rates on the deposit facility, the main refinancing operations and the marginal lending facility will "
         "remain unchanged at 2.00%, 2.15% and 2.40% respectively.")
    f = er.lire_bce(t)
    assert (f["decision"], f["variation_points"], f["taux"]) == ("maintien", 0.0, 2.0)
    t = ("decided to raise the three key ECB interest rates by 25 basis points. The deposit facility rate will be "
         "raised to 2.25 %.")
    assert er.lire_bce(t)["taux"] == 2.25


def test_boe_boc():
    f = er.lire_boe("At its meeting ending on 6 May 2025, the MPC voted by a majority of 5-4 to reduce Bank Rate by "
                    "0.25 percentage points, to 4.25%.")
    assert (f["decision"], f["variation_points"], f["taux"]) == ("baisse", 0.25, 4.25)
    f = er.lire_boe("the MPC voted unanimously to maintain Bank Rate at 3.75%.")
    assert (f["decision"], f["taux"]) == ("maintien", 3.75)
    f = er.lire_boc("The Bank of Canada today held its target for the overnight rate at 2.25%, with")
    assert (f["decision"], f["variation_points"], f["taux"]) == ("maintien", 0.0, 2.25)
    f = er.lire_boc("The Bank of Canada today reduced its target for the overnight rate by 25 basis points to 2.5%")
    assert (f["decision"], f["variation_points"], f["taux"]) == ("baisse", 0.25, 2.5)


def test_texte():
    assert er.texte("<p>a&nbsp;b</p><script>x</script> 4&#8211;5") == "a b 4-5"


def test_trait_insecable_fed():
    t = er.texte("<p>the Committee decided to maintain the target range for the federal funds rate at 3\u20111/2 to "
                 "3\u20113/4 percent.</p>")
    f = er.lire_fed(t)
    assert (f["decision"], f["taux"]) == ("maintien", 3.75)


def test_serie2_cas():
    pop = [{"banque": "fed", "date": "2025-03-19"}, {"banque": "fed", "date": "2025-05-07"}]
    assert er.serie2_cas(pop, [{"banque": "fed", "date": "2025-03-19"}]) == [{"banque": "fed", "date": "2025-05-07"}]


def test_phrase_decision():
    assert er.phrase_decision("fed", {"decision": "maintien", "variation_points": 0.0, "taux": 4.0}) == \
        "Fed : statu quo, borne haute de la fourchette à 4,00 %"
    assert er.phrase_decision("boe", {"decision": "hausse", "variation_points": 0.25, "taux": 4.0}) == \
        "Banque d'Angleterre : hausse de 0,25 point, Bank Rate à 4,00 %"

"""Branchement de E2 (BPA annoncé) : reconnaissance, annonce en cours, écarts propres ou communs, silences."""
import bpa_regle as b


def _q(xs, p):
    s = sorted(xs)
    k = (len(s) - 1) * p
    i = int(k)
    return s[i] if i + 1 >= len(s) else s[i] + (k - i) * (s[i + 1] - s[i])


def _donnees(n_propres=10, cible="2026-04-30", ann="2026-02-25"):
    P, A = {"CRM": {}}, {"CRM": {}}
    fins = ["2023-04-30", "2023-07-31", "2023-10-31", "2024-01-31", "2024-04-30", "2024-07-31", "2024-10-31",
            "2025-01-31", "2025-04-30", "2025-07-31", "2025-10-31", "2026-01-31"]
    for i, f in enumerate(fins[-n_propres:] if n_propres else []):
        A["CRM"][f] = (f"{f[:4]}-0{1 + i % 9}-01" if False else _avant(f, 60), 1.0, 1.02)
        P["CRM"][f] = (_apres(f, 30), 1.01 + 0.01 * (i % 5), 1.0)
    P["CRM"]["2026-01-31"] = ("2026-02-25", 1.5, 1.0)
    A["CRM"][cible] = (ann, 1.77, 1.79)
    return P, A, _q


def _avant(f, j):
    from datetime import date, timedelta
    return (date.fromisoformat(f) - timedelta(days=j)).isoformat()


def _apres(f, j):
    from datetime import date, timedelta
    return (date.fromisoformat(f) + timedelta(days=j)).isoformat()


def test_reconnaissance():
    assert b.est_bpa("What will Salesforce's GAAP diluted EPS be for the quarter ending April 30, 2026?")
    assert not b.est_bpa("What will Salesforce's adjusted EPS be for Q1 FY2027?")
    assert not b.est_bpa("What will Salesforce's revenue be for Q1 FY2027?")
    assert b.entreprise("Salesforce (CRM) diluted EPS") == "CRM"
    assert b.est_bpa("What will Salesforce's GAAP diluted EPS be for Q3 FY2026?")
    assert b.est_bpa("What will Salesforce's diluted EPS be for the third quarter of fiscal year 2026?")
    assert not b.est_bpa("What will Cisco's GAAP diluted EPS be for fiscal year 2025?")
    assert not b.est_bpa("By what percent will Adobe's diluted EPS grow year over year in Q2?")
    assert not b.est_bpa("What will Qualcomm's trailing twelve-month diluted EPS be?")
    assert not b.est_bpa("By how much will Salesforce's GAAP diluted EPS beat consensus in Q3?")
    assert not b.est_bpa("What will Salesforce's EPS be for Q3 FY2026?", "Resolves to the non-GAAP EPS reported.")
    assert not b.est_bpa("What will Salesforce's EPS be for Q3 FY2026?", "Resolves to the EPS in the press release.")
    assert b.est_bpa("What will Salesforce's EPS be for Q3 FY2026?", "Resolves to GAAP diluted EPS.")


def test_annonce_en_cours_et_ecarts_propres():
    T = "What will Salesforce report as diluted EPS for the quarter ending April 30, 2026?"
    f = b.fourchette(T, "2026-03-10", "2026-05-28", _donnees())
    assert f["ticker"] == "CRM" and f["trimestre"] == "2026-04-30" and f["origine_ecarts"] == "propres"
    assert abs(f["centre"] - 1.78) < 1e-9 and f["ecarts"] >= 8
    pc = [x for _, x in f["percentiles"]]
    assert all(b_ > a for a, b_ in zip(pc, pc[1:]))


def test_silences():
    T = "What will Salesforce report as diluted EPS for the quarter ending April 30, 2026?"
    D = _donnees()
    assert b.fourchette(T, "2026-02-20", "2026-05-28", D) is None        # annonce pas encore publiée
    assert b.fourchette(T, "2026-03-10", "2026-03-15", D) is None        # résolution avant la fin du trimestre visé
    P, A, q = D
    P["CRM"]["2026-04-30"] = ("2026-05-27", 1.8, 1.0)
    assert b.fourchette(T, "2026-05-28", "2026-06-30", (P, A, q)) is None   # trimestre déjà publié
    assert b.fourchette(T.replace("diluted EPS", "adjusted EPS"), "2026-03-10", "2026-05-28", _donnees()) is None
    assert b.fourchette(T, "2026-09-30", "2026-10-30", _donnees()) is None  # annonce trop ancienne
    assert b.fourchette(T, "2026-06-20", "2026-07-10", _donnees()) is None  # plus de 45 j après la fin : résultats sans doute publiés


def test_repli_sur_toutes_les_entreprises():
    P, A, q = _donnees(n_propres=3)
    for k in range(10):                                   # une autre entreprise avec des écarts
        t = f"X{k}"
        P[t] = {"2025-01-31": ("2025-02-10", 2.0, 1.0), "2025-04-30": ("2025-05-20", 2.1, 1.0)}
        A[t] = {"2025-04-30": ("2025-02-20", 2.0, 2.0)}
    f = b.fourchette("Salesforce diluted EPS for the quarter ending April 30, 2026?", "2026-03-10", "2026-05-28", (P, A, q))
    assert f is not None and f["origine_ecarts"] == "toutes les entreprises"


def test_trimestre_nomme():
    assert b.fin_nommee("diluted EPS for the quarter ending April 30, 2026?") == "2026-04-30"
    D = _donnees()
    T = "What will Salesforce report as diluted EPS for the quarter ending January 31, 2026?"
    assert b.fourchette(T, "2026-03-10", "2026-05-28", D) is None      # l'annonce en cours vise avril, pas janvier


def test_bornes_et_base():
    T = "What will Salesforce report as diluted EPS for the quarter ending April 30, 2026?"
    assert b.fourchette(T, "2026-03-10", "2026-05-28", _donnees(), bornes=(5.0, 10.0)) is None
    assert b.fourchette(T, "2026-03-10", "2026-05-28", _donnees(), bornes=(0.0, 4.0)) is not None
    P, A, q = _donnees()
    P["CRM"]["2026-01-31"] = ("2026-02-25", 1.5, None)    # T4 sans base EDGAR : la base d'avant (1.0) sert
    f = b.fourchette(T, "2026-03-10", "2026-05-28", (P, A, q))
    assert f is not None and f["origine_ecarts"] == "propres"


def test_fin_decalee_d_un_jour():
    P, A, q = _donnees()
    A["CRM"]["2026-05-01"] = A["CRM"].pop("2026-04-30")   # fin + 91 j (10-Q pas encore déposé)
    P["CRM"]["2026-04-30"] = ("2026-05-27", 1.8, 1.0)
    T = "What will Salesforce report as diluted EPS for the quarter ending April 30, 2026?"
    assert b.fourchette(T, "2026-05-28", "2026-06-30", (P, A, q)) is None   # reconnue publiée malgré le décalage

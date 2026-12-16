import adaptateurs as ad
import collecte_ilostat as c

ENTETE = "ref_area,source,indicator,sex,classif1,time,obs_value,obs_status,note_classif,note_indicator,note_source\n"


def test_periode_annee_trimestre_mois():
    assert c.periode("2025") == "2025-01-01"
    assert c.periode("2025Q3") == "2025-07-01"
    assert c.periode("2025M03") == "2025-03-01"
    assert c.periode("2025M13") is None and c.periode("x") is None


def test_lire_garde_total_et_jeunes_deux_sexes_premiere_source():
    texte = ENTETE + (
        "FRA,BA:148,UNE,SEX_T,AGE_YTHADULT_YGE15,2025,7.7,,,,\n"
        "FRA,XX:1,UNE,SEX_T,AGE_YTHADULT_YGE15,2025,9.9,,,,\n"          # seconde source même période : ignorée
        "FRA,BA:148,UNE,SEX_M,AGE_YTHADULT_YGE15,2025,7.8,,,,\n"        # un seul sexe : ignoré
        "FRA,BA:148,UNE,SEX_T,AGE_YTHADULT_Y15-24,2025,20.445,,,,\n"
        "FRA,BA:148,UNE,SEX_T,AGE_YTHADULT_Y15-64,2025,7.776,,,,\n"     # autre tranche : ignorée
        "X_AGG,BA:1,UNE,SEX_T,AGE_YTHADULT_YGE15,2025,6.0,,,,\n")       # agrégat : ignoré
    L = c.lire(texte, "UNE_DEAP_SEX_AGE_RT_A", "A")
    assert [(x["pays"], x["age"], x["valeur"]) for x in L] == [("FRA", "total", 7.7), ("FRA", "jeunes", 20.445)]


def test_adaptateur(tmp_path):
    (tmp_path / "ilostat.csv").write_text(
        "indicateur,frequence,age,pays,periode,valeur,statut\n"
        "UNE_DEA1_SEX_AGE_RT_M,M,jeunes,FRA,2025-02-01,19.0,\n"
        "UNE_DEA1_SEX_AGE_RT_M,M,jeunes,FRA,2025-01-01,18.5,\n"
        "UNE_DEA1_SEX_AGE_RT_M,M,total,FRA,2025-01-01,7.5,\n", encoding="utf-8")
    assert ad.lire("ilostat:M:jeunes:FRA", tmp_path) == [("2025-01-01", 18.5), ("2025-02-01", 19.0)]

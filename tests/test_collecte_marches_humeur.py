import collecte_marches_humeur as cm


def test_pluies_ghcn():
    t = ("USW00094728,19891231,PRCP,5,,,W,\nUSW00094728,20040105,PRCP,127,,,W,\nUSW00094728,20040106,PRCP,30,,X,W,\n"
         "USW00094728,20040107,TMAX,50,,,W,\n")
    assert cm.pluies(t) == [("2004-01-05", 12.7)]


def test_fred_et_matchs():
    assert cm.valeurs_fred("observation_date,NASDAQCOM\n2004-01-02,2006.68\n2004-01-05,.\n") == [("2004-01-02", 2006.68)]
    t = ("date,home_team,away_team,home_score,away_score,tournament,city,country,neutral\n"
         "2022-12-05,Japan,Croatia,1,1,FIFA World Cup,Al Wakrah,Qatar,TRUE\n1985-01-01,Japan,Korea,0,1,Friendly,x,y,FALSE\n"
         "2022-12-05,Brazil,Korea,4,1,FIFA World Cup,Doha,Qatar,TRUE\n")
    M = cm.matchs_japon(t)
    assert len(M) == 1 and M[0]["away_team"] == "Croatia"

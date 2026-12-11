import csv
import io

import collecte_pam as cp

CSV = """date,admin1,admin2,market,market_id,latitude,longitude,category,commodity,unit,priceflag,pricetype,currency,price,usdprice,countryiso3
#date,#adm1+name,#adm2+name,#loc+market+name,#loc+market+code,#geo+lat,#geo+lon,#item+type,#item+name,#item+unit,#item+price+flag,#item+price+type,#currency,#value,#value+usd,#country+code
2024-01-15,A,B,M1,1,0,0,cereals and tubers,Maize,KG,actual,Retail,KES,50,0.35,KEN
2024-01-15,A,B,M1,1,0,0,cereals and tubers,Maize,KG,actual,Retail,KES,70,0.45,KEN
2024-01-15,A,B,M2,2,0,0,cereals and tubers,Maize,KG,actual,Retail,KES,90,0.6,KEN
2024-01-15,A,B,M3,3,0,0,cereals and tubers,Maize,KG,actual,Wholesale,KES,10,0.1,KEN
2024-01-15,A,B,M3,3,0,0,non-food,Fuel,L,actual,Retail,KES,100,0.7,KEN
2024-01-15,A,B,M4,4,0,0,cereals and tubers,Maize,KG,actual,Retail,KES,0,0,KEN
"""


def test_resumer_mediane_entre_marches():
    rows = cp.resumer(csv.DictReader(io.StringIO(CSV)))
    assert rows == [("2024-01", "KEN", "Maize", "KG", "KES", 75.0, 0.5, 2)]   # M1 moyenné (60 ; 0,40), M2 (90 ; 0,60)


def test_adaptateur_pression(tmp_path):
    import gzip
    import adaptateurs as ad
    d = tmp_path / "pam" / "annees"
    d.mkdir(parents=True)
    for an, prix in ((2023, 100.0), (2024, 120.0)):
        with gzip.open(d / f"{an}.csv.gz", "wt", encoding="utf-8", newline="") as g:
            w = csv.writer(g)
            w.writerow(cp.CHAMPS)
            for i in range(5):
                w.writerow([f"{an}-03", "KEN", f"D{i}", "KG", "KES", prix * (1 + i / 10), "", 3])
    assert ad.lire("pam:pression", tmp_path) == [("2024-03-15", 20.0)]
    assert ad.lire("pam:pression:KEN", tmp_path) == [("2024-03-15", 20.0)]
    assert ad.lire("pam:pression:ETH", tmp_path) == []


def test_mois_incomplet_ecarte(tmp_path):
    import gzip
    import adaptateurs as ad
    d = tmp_path / "pam" / "annees"
    d.mkdir(parents=True)
    with gzip.open(d / "2024.csv.gz", "wt", encoding="utf-8", newline="") as g:
        w = csv.writer(g)
        w.writerow(cp.CHAMPS)
        for an, mois, n, prix in ((2023, "03", 10, 100.0), (2023, "04", 10, 100.0), (2024, "03", 10, 110.0), (2024, "04", 3, 300.0)):
            for i in range(n):
                w.writerow([f"{an}-{mois}", "KEN", f"D{i}", "KG", "KES", prix, "", 3])
    s = ad.lire("pam:pression", tmp_path)
    assert s == [("2024-03-15", 10.0)]       # avril 2024 : 3 séries seulement, écarté (et sous le minimum de 5)

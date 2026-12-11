import regles_resolution as rr


def test_lecture_des_regles():
    t = ("Will Bitcoin reach $150,000 by March 31? Resolves Yes if any Binance 1-minute candle for BTC/USDT has a "
         "final High at or above $150,000 between now and 11:59 PM ET on March 31.")
    assert rr.lire(t) == {"place": "binance", "coupure": "new_york", "forme": "seance", "produit": "inconnu"}
    t2 = "Will WTI front-month futures settle above $90 on June 30? Source: CME settlement price."
    assert rr.lire(t2) == {"place": "cme", "coupure": "inconnue", "forme": "cloture", "produit": "contrat"}

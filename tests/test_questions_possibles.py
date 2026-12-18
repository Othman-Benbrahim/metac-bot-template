"""Questions possibles et questions posées hors Metaculus (proposition n°1 de l'auteur, 2026-12-13)."""
from datetime import date, timedelta

import questions_externes as qe
import questions_possibles as qp

AUJ = date(2026, 12, 13)


def _serie(saut: float, n: int = 150) -> list:
    debut = AUJ - timedelta(days=AUJ.weekday() + 1 + 7 * (n - 1))      # dernier point : dimanche dernier (semaine close)
    return [((debut + timedelta(days=7 * i)).isoformat(), 100.0 + (i % 3) + (saut if i == n - 1 else 0)) for i in range(n)]


def _carte():
    noeuds = {"t:a": {"nom": "Pétrole", "theme": "t", "elements": ["pétrole brut raffiné"],
                      "traces": [{"adaptateur": "fred:X", "statut": "collecte", "source": "FRED"}]},
              "t:b": {"nom": "Inflation", "theme": "t"}, "t:c": {"nom": "Blé", "theme": "t"},
              "t:d": {"nom": "Gaz", "theme": "t"}}
    series = {"t:a": ("fred:X", _serie(30)), "t:c": ("fred:Y", _serie(0))}
    rel = [{"de": "t:a", "vers": "t:b", "statut": "verifie", "verification": "micro : retard 2 semaine(s), r +0.4"},
           {"de": "t:c", "vers": "t:d", "statut": "verifie", "verification": "retard 0 mois(s)"},
           {"de": "t:a", "vers": "t:d", "statut": "a_verifier"}]
    mots = {"t:a": ["oil", "OPEC"], "t:b": ["inflation", "CPI"], "t:c": ["wheat"], "t:d": ["natural gas"]}
    return noeuds, series, rel, mots


def test_formes():
    assert qp.forme("Who will win the 2027 French presidential election?") == "election"
    assert qp.forme("Will Brent close above $100 in January?") == "seuil"
    assert qp.forme("Will Russia and Ukraine sign a ceasefire by March?") == "accord"
    assert qp.forme("How many strikes in December?") == "compte"
    assert qp.forme("Will it snow in Paris?") == "evenement"


def test_correspondance_mot_entier_et_mots_vides():
    assert qp.correspond("Will OPEC cut output?", ["OPEC"])
    assert qp.correspond("Will oil hit $100?", ["oil"])
    assert not qp.correspond("Will the toilet paper shortage end?", ["oil"])     # mot entier seulement
    assert not qp.correspond("Will the market crash?", ["market"])               # mot vide
    assert not qp.correspond("anything", [])


def test_mouvement_saut_extreme_et_fraicheur():
    m = qp.mouvement(_serie(30), AUJ)
    assert m["pas"] == "semaine" and m["z"] > 2 and m["extreme"] == "haut" and qp.signale(m)
    calme = qp.mouvement(_serie(0), AUJ)
    assert calme and not qp.signale(calme)
    vieille = [(str(date.fromisoformat(j) - timedelta(days=200)), v) for j, v in _serie(30)]
    assert qp.mouvement(vieille, AUJ) is None
    assert qp.mouvement(_serie(30, n=10), AUJ) is None


def test_liens_verifies_delai():
    _, _, rel, _ = _carte()
    L = qp.liens_verifies(rel)
    assert [(x["de"], x["vers"]) for x in L] == [("t:a", "t:b"), ("t:c", "t:d")]
    assert L[0]["jours"] == 21 and L[1]["jours"] == 30


def test_construire_mecanismes_pistes_et_temoins():
    noeuds, series, rel, mots = _carte()
    ext = [{"plateforme": "manifold", "id": "1", "titre": "Will OPEC cut output by 2 million barrels?", "cree": "2026-12-01"},
           {"plateforme": "polymarket", "id": "2", "titre": "Will oil close above $90?", "cree": "2026-12-02"},
           {"plateforme": "kalshi", "id": "3", "titre": "Will oil be above $95 on Dec 31?", "cree": "2026-12-03"}]
    prob = {"sujets": [{"id": "moment:x", "nom": "Fed meeting", "mots": ["FOMC"], "raisons": ["moment le 2026-12-17"],
                        "date": "2026-12-17", "tournures": ["La Fed baissera-t-elle ?"]}]}
    cat = {"fred": {"pour": "pétrole raffiné et brut"}, "autre": {"pour": "élections"}}
    L = qp.construire(AUJ, noeuds, rel, series, mots, prob, ext, cat, lambda m: 4)
    par = {p["mecanisme"]: p for p in L["possibles"]}
    assert set(par) == {"calendrier", "seuil", "induction"}
    s = par["seuil"]
    assert s["compartiment"] == "t:a" and s["serie"]["adaptateur"] == "fred:X" and "saut" in s["pourquoi"]
    assert s["formes_apprises"][0][0] == "seuil" and "seuil" in s["tournures"][0]
    assert s["puits"]["series"][0]["adaptateur"] == "fred:X" and s["puits"]["catalogue"] == ["fred"]
    assert par["induction"]["compartiment"] == "t:b" and par["induction"]["jusquau"] == "2027-01-03"
    assert par["calendrier"]["tournures"] == ["La Fed baissera-t-elle ?"]       # pas de forme apprise : on garde
    assert all(p["articles_17j"] == 4 for p in L["possibles"])
    # témoins : séries récentes au calme seulement (t:c), jamais un signalé ni un compartiment sans série (t:d)
    assert L["temoins"] == [{"compartiment": "t:c", "mots": ["wheat"], "pas": "semaine"}]
    assert s["nouveau"] and s["episode"].startswith("t:a@") and L["comptes"]["nouveaux_episodes"] == 2
    L2 = qp.construire(AUJ, noeuds, rel, series, mots, prob, ext, cat)
    assert L2["temoins"] == L["temoins"]                                          # témoins scellés : graine = jour
    vus = qp.episodes_vus({"2026-12-12": L}, "2026-12-13")
    L3 = qp.construire(AUJ, noeuds, rel, series, mots, prob, ext, cat, vus=vus)
    assert not any(p.get("nouveau") for p in L3["possibles"]) and L3["temoins"] == []   # épisode déjà vu : pas recompté


def test_periode_en_cours_ecartee_et_serie_mal_formee():
    s = _serie(0) + [((AUJ - timedelta(days=AUJ.weekday() - 0)).isoformat(), 500.0)]   # point de la semaine en cours
    m = qp.mouvement(s, AUJ)
    assert m and not qp.signale(m)
    assert qp._mvt([("pas une date", 1.0)] * 40, AUJ) is None


def test_extreme_exige_deux_ans():
    m = qp.mouvement(_serie(30, n=60), AUJ)
    assert m["extreme"] is None and m["z"] > 2


def test_ecrire_jamais_reecrit(tmp_path, monkeypatch):
    monkeypatch.setattr(qp, "DOSSIER", tmp_path)
    assert qp.ecrire({"date": "2026-12-13", "possibles": [1]})[1] is True
    assert qp.ecrire({"date": "2026-12-13", "possibles": [2]})[1] is False
    assert '"possibles": [\n  1' in (tmp_path / "2026-12-13.json").read_text(encoding="utf-8")


def test_mots_compartiments_lots_et_cache():
    noeuds = {f"t:{i}": {"nom": f"c{i}"} for i in range(30)}
    appels = []

    def dem(messages, compteur):
        appels.append(messages)
        return {f"t:{i}": ["kw", "  ", 3] for i in range(30)}
    sauves = []
    cache = qp.mots_compartiments(noeuds, {"t:0": ["deja"]}, dem, sauver=lambda c: sauves.append(len(c)))
    assert len(appels) == 2 and cache["t:0"] == ["deja"] and cache["t:5"] == ["kw", "3"] and len(sauves) == 2
    peu = qp.mots_compartiments({f"u:{i}": {} for i in range(100)}, {}, lambda m, c: {}, lots_max=2)
    assert peu == {}
    assert qp.mots_compartiments(noeuds, cache, dem) is cache and len(appels) == 2


def test_demander_local_seulement(monkeypatch):
    """2026-12-13, 20 h 51 : tout local — jamais Gemini, Azure, OVH ni Anthropic."""
    import decouverte_ia as dia
    vu = {}

    def faux(messages, compteur, appel=None, env=None):
        vu["ordre"] = dia.ordre_modeles(env)
        return {}
    monkeypatch.setattr(dia, "demander", faux)
    for k in ("AZURE_AI_API_KEY", "ANTHROPIC_API_KEY", "OVH_AI_ENDPOINTS_ACCESS_TOKEN", "GEMINI_API_KEY"):
        monkeypatch.setenv(k, "x")
    d, c = qp.demander_local()
    d([], c)
    assert vu["ordre"] == ["local/ecrivain"]


def _listes(n, par_jour=2):
    out = {}
    for i in range(n):
        d = (date(2026, 12, 14) + timedelta(days=i)).isoformat()
        out[d] = {"possibles": [{"id": f"s{k}", "mecanisme": "seuil", "nom": "x", "mots": ["OPEC"], "compartiment": f"t:{k}",
                                 "nouveau": True, "episode": f"t:{k}@{d}"} for k in range(par_jour)],
                  "temoins": [{"compartiment": "t:c", "mots": ["wheat"], "pas": "semaine"}] * par_jour}
    return out


def test_mesure_attend_21_jours_puis_tranche():
    ext = [{"plateforme": "manifold", "id": str(i), "titre": "Will OPEC cut?",
            "cree": (date(2026, 12, 15) + timedelta(days=i)).isoformat()} for i in range(40)]
    assert not qp.mesurer(_listes(20), ext, date(2027, 2, 1))["pret"]
    assert not qp.mesurer(_listes(25, par_jour=1), ext, date(2027, 2, 1))["pret"]   # moins de 30 épisodes
    assert not qp.mesurer(_listes(25), ext, date(2027, 1, 10))["pret"]          # suivi de 14 jours incomplet
    r = qp.mesurer(_listes(25), ext, date(2027, 2, 1))
    assert r["pret"] and r["ecart"] == 1.0 and r["reussite"] and r["episodes_signales"] == 50 and r["semaines"] >= 4


def test_bilan_comparaison():
    ext = [{"plateforme": "manifold", "id": "1", "titre": "Will OPEC cut?", "cree": "2026-12-16"}]
    B = qp.bilan_comparaison(_listes(3), ext, date(2027, 1, 30))
    assert B["listes_completes"] == 3 and B["par_mecanisme"]["seuil"] == {"possibles": 6, "suivis": 4}
    assert B["temoins"] == {"possibles": 6, "suivis": 0}
    R = qp.bilan_comparaison(_listes(3), ext, date(2026, 12, 20))
    assert R["listes_completes"] == 0 and R["deja_vus"][0]["exemples"][0]["titre"] == "Will OPEC cut?"


# ------------------------------------------------------------------ questions externes
def test_bruit_ecarte():
    assert qe.bruit("Bitcoin Up or Down - December 14, 9:05AM-9:10AM ET")
    assert qe.bruit("Manchester United Getting Relegated")
    assert qe.bruit("Can the crowd sink my 3 hidden ships in 20 shots? [Convince the Machine #89]")
    assert not qe.bruit("Will the 2027 French presidential election take place on the originally scheduled dates?")
    assert not qe.bruit("Who will be the next Secretary General of NATO?")


def test_kalshi_premier_passage_puis_nouveaux():
    L = [qe.ligne("kalshi", "A", "Who will be the next Pope?", "", "Elections"),
         qe.ligne("kalshi", "B", "Will the ECB cut rates?", "", "Economics")]
    assert qe.nouveaux_kalshi(L, set(), "2026-12-13", premier=True) == []
    N = qe.nouveaux_kalshi(L, {"A"}, "2026-12-14", premier=False)
    assert [x["id"] for x in N] == ["B"] and N[0]["cree"] == "2026-12-14"


def test_ligne_sans_cote():
    x = qe.ligne("manifold", 1, "  Will   X happen? ", "2026-12-13T10:00:00", "BINARY")
    assert x == {"plateforme": "manifold", "id": "1", "titre": "Will X happen?", "cree": "2026-12-13", "categorie": "BINARY"}
    assert qe.ligne("manifold", 1, "t", "2026-12-13", "BINARY", "2027-01-05T00:00:00")["cloture"] == "2027-01-05"


class _Rep:
    def __init__(self, d):
        self.status_code, self._d, self.headers = 200, d, {}

    def json(self):
        return self._d


class _Client:
    def __init__(self, pages):
        self.pages, self.vus = list(pages), []

    def get(self, url, params=None):
        self.vus.append(params)
        return _Rep(self.pages.pop(0) if self.pages else [])


def test_manifold_et_polymarket_pagination(monkeypatch):
    monkeypatch.setattr(qe.politesse, "pause_api", lambda r=None: None)
    t = lambda j: int(__import__("datetime").datetime(2026, 12, j, 12).timestamp() * 1000)   # noqa: E731
    c = _Client([[{"id": "a", "question": "Will NATO expand?", "createdTime": t(13), "probability": 0.4},
                  {"id": "b", "question": "Up or Down BTC", "createdTime": t(12)},
                  {"id": "c", "question": "Will Iran test?", "createdTime": t(9)}]])
    M = qe.manifold(c, "2026-12-11")
    assert [x["id"] for x in M] == ["a"] and "probability" not in M[0] and len(c.vus) == 1
    c = _Client([[{"id": 1, "title": "Will Japan's PM resign?", "createdAt": "2026-12-12T01:00:00Z",
                   "tags": [{"label": "Politics"}], "volume": 9}], []])
    monkeypatch.setattr(qe, "TAGS_POLYMARKET", ("politics", "world"))
    c = _Client([[{"id": 1, "title": "Will Japan's PM resign?", "createdAt": "2026-12-12T01:00:00Z",
                   "tags": [{"label": "Politics"}], "volume": 9}],
                 [{"id": 1, "title": "Will Japan's PM resign?", "createdAt": "2026-12-12T01:00:00Z"},
                  {"id": 2, "title": "Will the UN vote?", "createdAt": "2026-12-11T01:00:00Z"}]])
    P = qe.polymarket(c, "2026-12-11")
    assert P == [{"plateforme": "polymarket", "id": "1", "titre": "Will Japan's PM resign?", "cree": "2026-12-12",
                  "categorie": "Politics"},
                 {"plateforme": "polymarket", "id": "2", "titre": "Will the UN vote?", "cree": "2026-12-11",
                  "categorie": "world"}]
    assert c.vus[0]["tag_slug"] == "politics" and c.vus[0]["limit"] == 100


def test_erreur_http_et_429(monkeypatch):
    import pytest
    monkeypatch.setattr(qe.politesse, "pause_api", lambda r=None: None)

    class C:
        def __init__(self, codes):
            self.codes = list(codes)

        def get(self, url, params=None):
            if not self.codes:
                return _Rep([])
            r = _Rep([{"id": "a", "question": "Will NATO expand?",
                       "createdTime": int(__import__("datetime").datetime(2026, 12, 13).timestamp() * 1000)}])
            r.status_code = self.codes.pop(0)
            return r
    assert len(qe.manifold(C([429, 200]), "2026-12-11")) == 1               # refait une fois après un 429
    with pytest.raises(qe.ErreurHTTP):
        qe.manifold(C([500]), "2026-12-11")
    with pytest.raises(qe.ErreurHTTP):
        qe.polymarket(_Client([[{"id": 1, "title": "A", "createdAt": "2026-01-01"},
                                 {"id": 2, "title": "B", "createdAt": "2026-12-01"}]]), "2026-12-11")


def test_kalshi_plafond(monkeypatch):
    monkeypatch.setattr(qe.politesse, "pause_api", lambda r=None: None)
    monkeypatch.setattr(qe, "MAX_PAGES", 1)
    pages = [{"events": [{"event_ticker": f"E{i}", "title": "Will X?", "category": "Politics"}], "cursor": "c"}
             for i in range(5)]
    K, complet = qe.kalshi(_Client(pages))
    assert len(K) == 5 and complet is False
    K, complet = qe.kalshi(_Client([{"events": [{"event_ticker": "A", "title": "t", "category": "Sports"}], "cursor": ""}]))
    assert K == [] and complet is True


def test_mecanisme_frequence():
    import re
    from datetime import date
    noeuds = {"competitions-culture:forme": {"nom": "Forme"}, "sciences-techniques:ia": {"nom": "IA"}}
    termes = [("EPL", re.compile(r"(?<![\w-])EPL(?![\w-])"), {"competitions-culture:forme"}),
              ("huggingface", re.compile(r"huggingface", re.I), {"sciences-techniques:ia"})]
    ext = [{"titre": f"EPL: Will Team{i} beat Team{i + 1}?", "cree": "2026-12-1" + str(i), "plateforme": "manifold"}
           for i in range(4)] + [{"titre": "Will a model leave huggingface?", "cree": "2026-12-15", "plateforme": "manifold"},
                                 {"titre": "EPL: Will A beat B?", "cree": "2026-12-18", "plateforme": "manifold"}]
    P = qp.depuis_frequence(ext, date(2026, 12, 18), noeuds, {"competitions-culture:forme": ["match"]}, termes)
    assert [p["id"] for p in P] == ["frequence:competitions-culture:forme"]      # 4 questions avant le jour ; IA : 1 seule
    assert P[0]["mots"] == ["EPL", "match"] and P[0]["mecanisme"] == "frequence"

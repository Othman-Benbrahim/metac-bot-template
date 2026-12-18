"""Seuils de prix : marche au hasard des log-prix sans dérive (référence preenregistrements/seuils-de-prix-reference.md) ;
loi de Student pour les seuils des sept actifs FRED jusqu'à 120 jours depuis le 2026-12-10 (marches-largeur.md) ;
correction de continuité pour les seuils « atteints avant » jugés à la clôture (marches-matriochka.md) ; volatilité de
séance (Parkinson, bougies Coinbase) pour ceux jugés au plus haut ou au plus bas, bitcoin et éther (marches-seance.md).

Aucune cote de marché ni volatilité implicite : seulement l'historique des prix. Brique en service dans le bot.
"""
from __future__ import annotations

import csv
import math
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

FRED = Path("registre") / "fred.csv"
ACTIFS = {  # motif du titre → (série FRED, jours de cotation par an)
    "CBBTCUSD": (re.compile(r"(?<!wrapped )\b(bitcoin|btc)\b(?![\s-]*(cash|sv|gold|dominance|etfs?|gas)\b)", re.I), 365),
    "CBETHUSD": (re.compile(r"(?<!wrapped )\b(ethereum|ether|eth)\b(?![\s-]*(classic|gas|etfs?)\b)", re.I), 365),
    "DCOILBRENTEU": (re.compile(r"\bbrent\b", re.I), 252),
    # 0.10.523 (avenant seuils-de-prix-wti.md) : WTI au comptant (EIA via FRED) ; « Crude Oil (CL) » = contrat NYMEX sur le WTI
    "DCOILWTICO": (re.compile(r"\bwti\b|\bcrude oil \(cl\)", re.I), 252),
    "NASDAQCOM": (re.compile(r"\bnasdaq\b(?!\s*(ticker|:|-?listed|-?\s*100\b))(?!.{0,40}\bper share\b)", re.I), 252),
    "SP500": (re.compile(r"\b(s&p ?500|spx)\b(?!\s*(equal|equal-weight|ew)\b)", re.I), 252),
    "DJIA": (re.compile(r"\bdow jones\b|\bdjia\b", re.I), 252),
}
# 0.10.400 : actions, cours lus à la demande chez Twelve Data (collecte_actions.cours), jamais écrits dans le dépôt.
# Branchées dans le bot seulement après le calibrage sur les questions d'actions (ACTIONS_DANS_LE_BOT).
ACTIONS = {
    "NVDA": r"\b(nvidia|nvda)\b", "AMD": r"\b(amd|advanced micro devices)\b", "AVGO": r"\b(broadcom|avgo)\b",
    "MU": r"\b(micron|\$?mu)\b(?= (stock|share|close|technology))", "MSTR": r"\b(microstrategy|mstr|strategy \(mstr\))\b",
    "TSLA": r"\b(tesla|tsla)\b", "AAPL": r"\b(apple|aapl)\b(?! (watch|vision|tv|music|intelligence))",
    "MSFT": r"\b(microsoft|msft)\b", "GOOGL": r"\b(alphabet|googl?)\b(?= (stock|share|close|class))",
    "AMZN": r"\b(amazon|amzn)\b(?= (stock|share|close))", "META": r"\b(meta platforms|\$meta)\b",
    "NFLX": r"\b(netflix|nflx)\b(?= (stock|share|close))", "COIN": r"\b(coinbase|\$coin)\b(?= (stock|share|close))",
    "PLTR": r"\b(palantir|pltr)\b", "SNOW": r"\b(snowflake|snow)\b(?= (stock|share|close))",
    "CRM": r"\b(salesforce|crm)\b(?= (stock|share|close))", "INTC": r"\b(intel|intc)\b(?= (stock|share|close))",
    "ORCL": r"\b(oracle|orcl)\b(?= (stock|share|close))",
}
for _s, _rx in ACTIONS.items():
    ACTIFS[_s] = (re.compile(_rx, re.I), 252)
ACTIONS_DANS_LE_BOT = False
PETROLE_WTI_DANS_LE_BOT = True    # avenant WTI (seuils-de-prix-wti.md) : critère atteint (−0,298), relecture indépendante « prêt » le 2026-11-29

# 2026-12-10 : essai préenregistré marches-largeur (preenregistrements/marches-largeur.md, une seule passe, résultat
# registre/marches-largeur.json) : V2 « queues épaisses » gagne contre la loi normale (−0,0047 [−0,0065 ; −0,0030],
# 72 784 questions fabriquées de 2023 à 2026). Loi de Student ramenée à une variance 1, degrés de liberté par actif et
# par horizon (7, 30, 90 jours) réglés sur 2015-2022 ; l'horizon le plus proche est pris. Seuils seulement : les
# fourchettes des questions numériques restent normales (« queues épaisses » déjà rejetées sur les fourchettes).
QUEUES_EPAISSES_DANS_LE_BOT = True
HORIZON_MAX_STUDENT = 120     # jours
# 2026-12-10 : essai préenregistré marches-matriochka (preenregistrements/marches-matriochka.md), confirmation A sur
# 9 actifs neufs jamais utilisés (registre/marches-matriochka-a.json) : la correction de continuité C1 gagne
# (−0,0110 [−0,0126 ; −0,0094]) et bat les recalages C2 et C3 ; formule fixe, aucun paramètre réglé.
# Relecture indépendante (même soir) : l'essai jugeait sur les CLÔTURES ; les vraies questions « reach / hit » se
# jugent le plus souvent sur le plus haut ou le plus bas de séance, où la brique est déjà plutôt trop prudente (95 vraies
# questions : 21,6 % annoncé, 27,4 % réalisé). La correction ne s'applique donc qu'aux questions jugées sur la clôture.
CONTINUITE_DANS_LE_BOT = True
JUGE_A_LA_CLOTURE = re.compile(r"\b(close[sd]?|closing|settle[sd]?|settlement)\b", re.I)
BGK = 0.5826
NU_V2 = {"SP500": {7: 5.4, 30: 6.4, 90: 5.4}, "NASDAQCOM": {7: 6.8, 30: 8.0, 90: 12.0}, "DJIA": {7: 5.2, 30: 6.0, 90: 4.2},
         "CBBTCUSD": {7: 4.6, 30: 5.0, 90: 4.4}, "CBETHUSD": {7: 4.4, 30: 5.4, 90: 5.0},
         "DCOILBRENTEU": {7: 7.8, 30: 6.6, 90: 4.4}, "DCOILWTICO": {7: 7.4, 30: 5.8, 90: 4.2}}


def nu_seuil(serie: str, t_ans: float) -> float | None:
    """Degrés de liberté de la loi de Student pour un seuil de prix, ou None (loi normale)."""
    jours = t_ans * 365
    # Relecture indépendante (2026-12-10) : l'essai ne couvre que 7, 30 et 90 jours, et le gain est nul à 90 jours ;
    # au-delà de 120 jours, on garde la loi normale (choix prudent, pas exigé par le préenregistrement).
    if not QUEUES_EPAISSES_DANS_LE_BOT or serie not in NU_V2 or jours > HORIZON_MAX_STUDENT:
        return None
    return NU_V2[serie][min(NU_V2[serie], key=lambda h: abs(h - jours))]


def repartition(z: float, nu: float | None) -> float:
    """Fonction de répartition de la loi normale, ou de Student à variance 1 si nu est donné."""
    if nu is None:
        return phi(z)
    from scipy.special import stdtr
    return float(stdtr(nu, z / math.sqrt((nu - 2) / nu)))


def phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def p_a_la_date(s0: float, k: float, sigma: float, t_ans: float, au_dessus: bool = True, nu: float | None = None) -> float:
    """Probabilité d'être au-dessus (ou au-dessous) de k à la date, marche log-normale sans dérive (Student si nu)."""
    if t_ans <= 0 or sigma <= 0:
        return 1.0 if (s0 > k) == au_dessus else 0.0
    p = repartition(math.log(s0 / k) / (sigma * math.sqrt(t_ans)), nu)
    return p if au_dessus else 1 - p


def p_atteint_avant(s0: float, k: float, sigma: float, t_ans: float, nu: float | None = None,
                    jours_par_an: int | None = None) -> float:
    """Probabilité de toucher k avant la date (principe de réflexion) ; 1 si k est déjà franchi (Student si nu).
    Si jours_par_an est donné : correction de continuité de Broadie, Glasserman et Kou (1997) — la question se juge
    sur les clôtures quotidiennes, pas en continu ; le seuil est éloigné de 0,5826 × σ / √(jours par an)."""
    if s0 == k:
        return 1.0
    if t_ans <= 0 or sigma <= 0:
        return 0.0
    ecart = abs(math.log(k / s0))
    if jours_par_an and CONTINUITE_DANS_LE_BOT:
        ecart += BGK * sigma / math.sqrt(jours_par_an)
    return min(1.0, 2 * repartition(-ecart / (sigma * math.sqrt(t_ans)), nu))


@lru_cache(maxsize=1)
def series() -> dict[str, list[tuple[str, float]]]:
    out: dict[str, list[tuple[str, float]]] = {}
    if FRED.exists():
        for r in csv.DictReader(FRED.open(encoding="utf-8")):
            out.setdefault(r["serie"], []).append((r["jour"], float(r["valeur"])))
    for v in out.values():
        v.sort()
    return out


def points(serie: str) -> list[tuple[str, float]]:
    if serie in ACTIONS:
        import collecte_actions as ca
        return list(ca.cours(serie))
    return series().get(serie, [])


def etat(serie: str, avant: str, fenetre: int = 30) -> tuple[float, float] | None:
    """(dernier prix connu strictement avant la date, volatilité annualisée sur `fenetre` rendements)."""
    pts = [v for j, v in points(serie) if j < avant and v > 0]
    if len(pts) < fenetre + 1:
        return None
    r = [math.log(b / a) for a, b in zip(pts[-fenetre - 1:-1], pts[-fenetre:])]
    m = sum(r) / len(r)
    sd = math.sqrt(sum((x - m) ** 2 for x in r) / (len(r) - 1))
    return pts[-1], sd * math.sqrt(ACTIFS[serie][1])


_PARENTHESES = re.compile(r"\([^()]*\)")
_INDICES_EN_GLOSE = {"NASDAQCOM", "SP500", "DJIA"}


def actif(titre: str) -> str | None:
    """Actif suivi nommé par le titre (motif unique), ou None.
    2026-12-17 (préenregistrement corrections-score-2026-12-17.md, partie A1) : le souligné compte comme un séparateur
    (« Deribit BTC_USD index » n'était pas reconnu) ; si plusieurs actifs sont cités, ceux qui n'apparaissent QUE dans
    une parenthèse sont écartés (« S&P 500 … (NYSE/Nasdaq early-close session) ») ; un titre qui nomme deux actifs dans
    sa phrase principale (« ETH/BTC ratio ») reste sans actif."""
    t = (titre or "").replace("_", " ")
    trouves = [s for s, (rx, _) in ACTIFS.items() if rx.search(t)]
    if len(trouves) > 1:
        # seuls les INDICES boursiers cités uniquement entre parenthèses sont écartés (nom de place ou de séance :
        # « (NYSE/Nasdaq early-close session) ») ; une glose de ticker « Strategy (MSTR) » ou une paire « ETH (in BTC) »
        # n'est jamais écartée (relecture indépendante du 2026-12-17)
        hors = _PARENTHESES.sub(" ", t)
        trouves = [s for s in trouves if s not in _INDICES_EN_GLOSE or ACTIFS[s][0].search(hors)]
    return trouves[0] if len(trouves) == 1 else None


def annees(debut: str, fin: str) -> float:
    return (date.fromisoformat(fin[:10]) - date.fromisoformat(debut[:10])).days / 365.0


# ---- 0.10.399 : lecture d'une question de seuil de prix, mêmes règles que le calibrage (mise_au_point/seuils_prix_essai.py)
NUM = re.compile(r"\$\s?([\d,]+(?:\.\d+)?)\s*([kKmM]?)\b|\b([\d,]+(?:\.\d+)?)\s*([kKmM])\b")
TOUCHE = re.compile(r"\b(reach|hit|touch|dip|drop|fall|trade (above|below|over|under)|at any (point|time)|again)\b", re.I)
A_DATE = re.compile(r"\b(close|closing|settle|be (above|below|over|under)|end (of )?\w+ (above|below))\b", re.I)
HAUT = re.compile(r"\b(above|over|higher|reach|hit)\b", re.I)
BAS = re.compile(r"\b(below|under|lower|dip|drop|fall)\b", re.I)
FRAICHEUR_JOURS = 5          # dernier prix connu au plus 5 jours avant la date d'information, sinon pas de calcul


def montant(t: str) -> float | None:
    m = NUM.search(t or "")
    if not m:
        return None
    v, s = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
    try:
        x = float(v.replace(",", ""))
    except ValueError:
        return None
    return x * (1e3 if s.lower() == "k" else 1e6 if s.lower() == "m" else 1)


# 2026-12-11 (décision de l'auteur, 6 h 39) : dans le bot, la forme d'une question de prix est lue par le modèle
# (lecture_enonce.py). Le bot met LECTURE_PAR_LE_MODELE à True et dépose chaque fiche vérifiée dans LECTURES_MODELE
# (clé : titre) ; lire() ne rend alors QUE ces fiches, jamais une lecture par mots-clés (dossier interne compris).
LECTURE_PAR_LE_MODELE = False
LECTURES_MODELE: dict[str, dict | None] = {}


def lire(titre: str) -> dict | None:
    """Actif, seuil, type (« date » ou « touche ») et sens ; None si la question n'est pas reconnue sans ambiguïté.
    Si LECTURE_PAR_LE_MODELE : la fiche lue par le modèle pour ce titre, ou None."""
    if LECTURE_PAR_LE_MODELE:
        return LECTURES_MODELE.get(titre)
    a, k = actif(titre), montant(titre)
    if not a or not k:
        return None
    typ = "touche" if TOUCHE.search(titre) else "date" if A_DATE.search(titre) else None
    if not typ:
        return None
    bas, haut = bool(BAS.search(titre)), bool(HAUT.search(titre))
    if bas == haut and typ == "date":
        return None
    return {"actif": a, "k": k, "type": typ, "au_dessus": (not bas) if bas != haut else True}


# 2026-12-11 : essai préenregistré marches-seance (preenregistrements/marches-seance.md, une seule passe, résultat
# registre/marches-seance.json) : pour les questions « atteint avant » jugées au plus haut ou au plus bas de séance, la
# volatilité tirée de l'amplitude des 30 dernières journées (Parkinson, 1980) gagne : −0,0086 [−0,0121 ; −0,0055],
# sur les quatre cryptomonnaies et les trois horizons. Bougies Coinbase (registre/coinbase-ohlc.csv) ; bitcoin et éther.
VOL_SEANCE_DANS_LE_BOT = True
PRODUITS_COINBASE = {"CBBTCUSD": "BTC-USD", "CBETHUSD": "ETH-USD"}
OHLC = Path("registre") / "coinbase-ohlc.csv"


@lru_cache(maxsize=1)
def _bougies() -> dict:
    out: dict[str, list] = {}
    if not OHLC.exists():
        return out
    for r in csv.DictReader(OHLC.open(encoding="utf-8")):
        try:
            h, b = float(r["haut"]), float(r["bas"])
        except (TypeError, ValueError):
            continue
        if h > 0 and b > 0 and h >= b:
            out.setdefault(r["produit"], []).append((r["jour"], h, b))
    for v in out.values():
        v.sort()
    return out


def vol_seance(serie: str, avant: str, n: int = 30) -> float | None:
    """Volatilité annuelle de Parkinson sur les n dernières journées STRICTEMENT antérieures à `avant` (comme etat),
    ou None (actif sans bougies, ou bougies trop anciennes)."""
    p = PRODUITS_COINBASE.get(serie)
    if not p or not VOL_SEANCE_DANS_LE_BOT:
        return None
    v = [x for x in _bougies().get(p, []) if x[0] < avant][-n:]
    if len(v) < n or (date.fromisoformat(avant) - date.fromisoformat(v[-1][0])).days > FRAICHEUR_JOURS:
        return None
    return math.sqrt(sum(math.log(h / b) ** 2 for _, h, b in v) / n / (4 * math.log(2))) * math.sqrt(365)


def estimer(titre: str, jour: str, fin: str, lecture: dict | None = None) -> dict | None:
    """Probabilité du modèle pour une question de seuil de prix, à la date d'information `jour`, échéance `fin`
    (AAAA-MM-JJ). None si la question n'est pas reconnue ou si les prix manquent ou sont trop anciens.
    `lecture` (2026-12-11, décision de l'auteur) : fiche lue par le modèle (lecture_enonce.analyser) ; c'est elle qui
    donne l'actif, le seuil, la forme, le sens et la règle de jugement (clôture ou séance) — aucun mot-clé de forme.
    Sans `lecture` (bancs hors ligne), lecture du titre par mots-clés comme avant."""
    q = lecture if lecture is not None else lire(titre)
    if q and q.get("lu_par") == "modele":
        fin = q["echeance"]          # l'échéance lue par le modèle, pas celle devinée dans le titre
    if not q or not fin or fin <= jour or (q["actif"] in ACTIONS and not ACTIONS_DANS_LE_BOT) \
            or (q["actif"] == "DCOILWTICO" and not PETROLE_WTI_DANS_LE_BOT):
        return None
    e = etat(q["actif"], jour, 30)
    pts = [j for j, _ in points(q["actif"]) if j < jour]
    if not e or not pts:
        return None
    s0, sigma = e
    source = "FRED"
    if (date.fromisoformat(jour) - date.fromisoformat(pts[-1])).days > FRAICHEUR_JOURS:
        # 2026-11-24, 22 h 50 (source validée par l'auteur) : dernier règlement frais (API Ninjas), volatilité FRED.
        # Jamais de regard vers l'avant : le cours frais n'est admis que s'il date d'avant `jour`, à 5 jours au plus.
        import cours_frais as cf
        f = cf.dernier(q["actif"])
        if not f or not (0 <= (date.fromisoformat(jour) - date.fromisoformat(f["jour"])).days <= FRAICHEUR_JOURS):
            return None
        s0, pts, source = f["prix"], pts + [f["jour"]], f"API Ninjas ({f.get('bourse') or ''} {f.get('contrat') or ''})".strip()
    if q.get("lu_par") == "modele" and q["type"] == "touche" and (q["k"] < s0) == q["au_dessus"] and q["k"] != s0:
        # relecture indépendante (2026-12-11) : « atteint avant » dont le sens contredit la position du prix (seuil
        # déjà franchi, ou fiche mal lue) : la formule symétrique ne le verrait pas → pas de brique
        return None
    t = max(annees(jour, fin), 1 / 365)
    nu = nu_seuil(q["actif"], t)
    cloture = (q["juge"] == "cloture") if "juge" in q else bool(JUGE_A_LA_CLOTURE.search(titre))
    seance = q["type"] == "touche" and not cloture and t * 365 <= HORIZON_MAX_STUDENT
    vs = vol_seance(q["actif"], jour) if seance else None
    # Garde-fous de la relecture indépendante (2026-12-11) : horizons au-delà de 120 jours non testés (essai : 7, 30,
    # 90 jours) ; une bougie aberrante (le fichier en contient deux, en 2017) ferait exploser la volatilité pendant
    # 30 jours : au-delà de 3 fois la volatilité des clôtures, on garde celle des clôtures.
    if vs and vs > 3 * sigma:
        vs = None
    if vs:
        sigma = vs
    # agitation par Chronos-3 (essai chronos3-agitation, bras « seul », accord de l'auteur 2026-12-11 21 h 58) : seulement
    # pour les formes testées (« à la date », ou « touche » jugée aux clôtures ; jamais la séance), horizon ≤ 90 jours,
    # actifs testés, table calculée sur la même dernière clôture que la brique ; sinon les 30 derniers jours, comme avant
    vc = vol_chronos3(q["actif"], pts[-1], fin, t) if (q["type"] == "date" or cloture) else None
    if vc:
        sigma = vc
    # dérive (NASDAQ, essai marches-familles) : seuil déplacé de −m en log, comme dans l'essai ; si la dérive fait
    # franchir le seuil, on le place au prix (probabilité de toucher = 1, bornée à 0,99), comme dans l'essai
    m = derive_ciblage(q["actif"], jour) if t * 365 <= 90 else 0.0     # relecture : horizons testés jusqu'à 90 jours
    k = q["k"] * math.exp(-m)
    if q["type"] == "touche" and (k - s0) * (q["k"] - s0) < 0:
        k = s0
    p = p_a_la_date(s0, k, sigma, t, q["au_dessus"], nu) if q["type"] == "date" else p_atteint_avant(s0, k, sigma, t, nu, ACTIFS[q["actif"]][1] if cloture else None)
    return {**q, "p": min(0.99, max(0.01, p)), "dernier_prix": s0, "date_prix": pts[-1], "sigma_annuel": round(sigma, 4), "source_prix": source,
            "echeance": fin, "duree_ans": round(t, 4), "loi": (f"Student {nu}" if nu else "normale") + (", continuité (clôtures)" if q["type"] == "touche" and CONTINUITE_DANS_LE_BOT and cloture else "")
            + (", volatilité de séance (Parkinson, Coinbase)" if vs else "") + (", agitation Chronos-3" if vc else "") + (f", dérive des fonds à volatilité cible ({m:+.2e}, négligeable)" if m else "")}


AGITATION_CHRONOS3_DANS_LE_BOT = True
AGITATION_CHRONOS3 = Path("registre") / "agitation-chronos3.json"
ACTIFS_CHRONOS3 = {"NASDAQCOM", "CBBTCUSD", "CBETHUSD"}     # testés dans l'essai et couverts par la brique


@lru_cache(maxsize=1)
def _table_chronos3() -> dict:
    try:
        import json
        d = json.loads(AGITATION_CHRONOS3.read_text(encoding="utf-8"))
        a = d.get("actifs") if isinstance(d, dict) else None
        return a if isinstance(a, dict) else {}
    except Exception:
        return {}


@lru_cache(maxsize=1)
def feries_nasdaq() -> frozenset[str]:
    """Jours ouvrés sans cotation : passés (jours de semaine absents des clôtures du NASDAQ) et à venir (calendrier
    publié du Nasdaq, 2026-2027)."""
    pts = [j for j, _ in points("NASDAQCOM")]
    out = set(FERIES_NASDAQ_A_VENIR)
    if pts:
        from datetime import timedelta
        vus, d = set(pts), date.fromisoformat(pts[0])
        while d.isoformat() <= pts[-1]:
            if d.weekday() < 5 and d.isoformat() not in vus:
                out.add(d.isoformat())
            d += timedelta(days=1)
    return frozenset(out)


FERIES_NASDAQ_A_VENIR = ("2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19",
                         "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25", "2027-01-01", "2027-01-18",
                         "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06",
                         "2027-11-25", "2027-12-24", "2028-01-17", "2028-02-21", "2028-04-14", "2028-05-29",
                         "2028-06-19", "2028-07-04", "2028-09-04", "2028-11-23", "2028-12-25")


def vol_chronos3(actif: str, derniere: str, fin: str, t_ans: float) -> float | None:
    """Volatilité annualisée lue dans la table de Chronos-3 (agitation_chronos3.py), ou None (jamais d'exception : la
    brique retombe alors sur les 30 derniers jours). Pas = jours de cotation entre la dernière clôture et l'échéance
    (jours ouvrés hors fériés pour le NASDAQ, jours civils pour les cryptos), comme le nombre de clôtures de l'essai ;
    volatilité = σ_horizon(pas) / √t, t comme dans la brique."""
    try:
        if not AGITATION_CHRONOS3_DANS_LE_BOT or actif not in ACTIFS_CHRONOS3 or t_ans <= 0 or t_ans * 365 > 90:
            return None
        e = _table_chronos3().get(actif)
        if not isinstance(e, dict) or e.get("derniere_cloture") != derniere:
            return None
        from datetime import timedelta
        d0, d1 = date.fromisoformat(derniere[:10]), date.fromisoformat(fin[:10])
        if actif == "NASDAQCOM":
            import numpy as np
            pas = int(np.busday_count(d0 + timedelta(days=1), d1 + timedelta(days=1), holidays=sorted(feries_nasdaq())))
        else:
            pas = (d1 - d0).days
        s = e.get("sigma_horizon")
        if not isinstance(s, list) or pas < 1 or pas > len(s):
            return None
        v = float(s[pas - 1])
        if not math.isfinite(v) or v <= 1e-4:
            return None
        return v / math.sqrt(t_ans)
    except Exception:
        return None


# 2026-12-11 (décision de l'auteur, 12 h 21) : essai préenregistré marches-familles, critère atteint pour UNE famille :
# NASDAQ, flux du ciblage de volatilité (fenêtre 60 jours) utilisé pour la direction (écart de perte −0,000006
# [−0,000011 ; −0,000002], Holm 0,03 ; registre/marches-familles.json). Paramètres FIGÉS, réglés sur 2004-2011 :
# exposition = min(2 ; 10 % / volatilité annualisée des 60 dernières clôtures) ; flux = variation relative de
# l'exposition d'un jour à l'autre ; z = (flux − moyenne) / écart-type ; dérive du log-prix (appliquée une fois) = B1 × z.
DERIVE_CIBLAGE_NASDAQ = True
CIBLAGE_MOYENNE, CIBLAGE_ECART, CIBLAGE_B1 = 8.639858949337459e-05, 0.021592498408878457, 6.663356163644866e-06


def derive_ciblage(actif: str, jour: str) -> float:
    """Dérive du log-prix tirée du flux des fonds à volatilité cible (NASDAQ seulement) ; 0 sinon ou si les cours
    manquent, sont trop anciens ou trop courts."""
    if not DERIVE_CIBLAGE_NASDAQ or actif != "NASDAQCOM":
        return 0.0
    pts = [(j, v) for j, v in points(actif) if j < jour and v > 0]
    if len(pts) < 62 or (date.fromisoformat(jour) - date.fromisoformat(pts[-1][0])).days > FRAICHEUR_JOURS:
        return 0.0
    lp = [math.log(v) for _, v in pts[-62:]]
    r = [b - a for a, b in zip(lp, lp[1:])]                      # 61 rendements
    def vol(x):
        m = sum(x) / len(x)
        return math.sqrt(sum((y - m) ** 2 for y in x) / (len(x) - 1)) * math.sqrt(252)
    v1, v0 = vol(r[-60:]), vol(r[:60])
    if v1 <= 0 or v0 <= 0:
        return 0.0
    e1, e0 = min(2.0, 0.10 / v1), min(2.0, 0.10 / v0)
    return CIBLAGE_B1 * ((e1 / e0 - 1) - CIBLAGE_MOYENNE) / CIBLAGE_ECART


def sens_texte(e: dict) -> str:
    """Sens écrit dans le commentaire posté (2026-11-29, relecture de l'avenant WTI) : pour « touche », il se déduit du
    prix (seuil au-dessus ou au-dessous du dernier prix), car le titre peut dire « (LOW) », mot que la lecture ignore ;
    la probabilité, symétrique, n'en dépend pas. Pour « à la date », sens lu dans le titre."""
    if e.get("type") == "touche" and e.get("dernier_prix") and e.get("k"):
        return "above" if e["k"] >= e["dernier_prix"] else "below"
    return "above" if e["au_dessus"] else "below"


MOIS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}


def echeance(t: str, jour: str) -> str | None:
    """Échéance écrite dans le titre (date complète, année, fin de mois), mêmes règles que le calibrage."""
    from datetime import timedelta
    import alphabet_pipeline as ap
    ds = [x for x in ap.dates_citees(t) if x >= jour]
    if ds:
        return min(ds)
    m = re.search(r"\bbefore (20\d\d)\b", t, re.I)
    if m:
        return f"{int(m.group(1)) - 1}-12-31"
    m = re.search(r"\b(?:by|in|end(?: of)?|during|close|end)\s+(?:the end of\s+)?(20\d\d)\b|(?<!\$)\b(20\d\d)\s*\??$", t, re.I)
    if m:
        return f"{m.group(1) or m.group(2)}-12-31"
    m = re.search(r"\b(?:by|before)\s+(?:the\s+)?end\s+of\s+([a-z]+)\b|\bby\s+([a-z]+)\s+\d{0,2}\b", t, re.I)
    mo = (m.group(1) or m.group(2) or "").lower() if m else ""
    if mo in MOIS:
        a = int(jour[:4]) + (1 if MOIS[mo] < int(jour[5:7]) else 0)
        return (date(a + (MOIS[mo] == 12), MOIS[mo] % 12 + 1, 1) - timedelta(days=1)).isoformat()
    return None


# ---- 0.10.401 : fourchettes pour les questions numériques de prix (même modèle log-normal sans dérive)
def quantile_normal(p: float) -> float:
    """Inverse de la loi normale (Acklam), précision suffisante pour des percentiles."""
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    if p < 0.02425:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > 1 - 0.02425:
        return -quantile_normal(1 - p)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


def quantiles(s0: float, sigma: float, t_ans: float, ps=(0.1, 0.2, 0.4, 0.6, 0.8, 0.9)) -> list[tuple[float, float]]:
    """Percentiles (p, valeur) du prix à la date, log-normal sans dérive."""
    e = sigma * math.sqrt(max(t_ans, 1 / 365))
    return [(p, s0 * math.exp(e * quantile_normal(p))) for p in ps]


CLOTURE = re.compile(r"\b(close|closing|settle|settlement|price)\b", re.I)
FAMILLE_FOURCHETTES = {"CBBTCUSD", "CBETHUSD", "DCOILBRENTEU", "NASDAQCOM", "SP500", "DJIA"}   # calibrées (0.10.401)
# 0.10.402 : actions calibrées (run 44800324868 : 80 % → 0,754 et 0,756 ; 60 % → 0,580 et 0,581), cours Twelve Data
FAMILLE_FOURCHETTES |= set(ACTIONS)


# 2026-12-17 (audit des briques en production) : une question sur un ÉCART de rendements, un ratio ou une variation en
# pourcentage n'est pas un niveau de prix ; la fourchette du prix de clôture n'y répond pas (« How much will Gold
# Futures total price returns exceed S&P 500 Futures… » était reconnue comme S&P 500 ; seule l'absence de date
# lisible l'avait empêchée de servir).
NON_NIVEAU = re.compile(r"\b(price returns?|total returns?|returns? (exceed|over|versus|vs)|exceed\w*|outperform\w*|"
                        r"underperform\w*|ratio|spread|percent(age)? change|volatility|relative to|"
                        # 2026-12-18 (titres pièges) : moyenne, extrême ou variation sur une période ne sont pas un niveau
                        r"average|mean|highest|lowest|peak|max|maximum|min|minimum|intraday|changes? (in|of)|"
                        r"(price|weekly|daily|monthly|yearly|annual|net) changes?|rises?|falls?(?!\s+20\d\d)|gains?|loss(es)?|"
                        r"drawdowns?)\b|% change",
                        re.I)


def fourchette_eligible(titre: str) -> str | None:
    """Actif de la famille calibrée dont le titre demande un NIVEAU de prix (clôture, règlement, prix), ou None."""
    a = actif(titre)
    hors = _PARENTHESES.sub(" ", titre or "")      # les précisions entre parenthèses ne changent pas la nature
    if a not in FAMILLE_FOURCHETTES or not CLOTURE.search(titre or "") or NON_NIVEAU.search(hors):
        return None
    return a


def fourchette(titre: str, jour: str, fin: str | None) -> dict | None:
    """Percentiles du prix de clôture pour une question numérique « à combien clôturera l'actif à telle date ? ».
    None si l'actif n'est pas dans la famille calibrée, si le titre ne demande pas un niveau de prix, ou si les prix
    manquent."""
    a = fourchette_eligible(titre)
    if a is None or not fin or fin <= jour:
        return None
    e = etat(a, jour, 30)
    pts = [j for j, _ in points(a) if j < jour]
    if not e or not pts or (date.fromisoformat(jour) - date.fromisoformat(pts[-1])).days > FRAICHEUR_JOURS:
        return None
    s0, sigma = e
    t = max(annees(pts[-1], fin), 1 / 365)
    return {"actif": a, "dernier_prix": s0, "date_prix": pts[-1], "sigma_annuel": round(sigma, 4), "source_prix": "FRED", "echeance": fin,
            "percentiles": quantiles(s0, sigma, t)}

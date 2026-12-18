"""BPA trimestriel (bénéfice par action GAAP dilué) : bras E2 du banc preenregistrements/bpa-annonce.md, branché par
décision de l'auteur du 2026-12-18 (« Brancher E2 »).

Quand l'entreprise a annoncé, dans son dernier communiqué de résultats, une prévision de BPA GAAP dilué pour le
trimestre que vise la question : centre = milieu de la fourchette annoncée (ou le point annoncé) ; centiles = centre +
quantiles empiriques des écarts passés (BPA publié − milieu annoncé) de l'entreprise (au moins 8, antérieurs à
l'annonce), sinon ceux de toutes les entreprises, normalisés par la médiane des |BPA| antérieurs (repli du banc).
Sans annonce pour ce trimestre, ou si la question parle de BPA ajusté (non GAAP), la règle se tait : le bot garde sa
réponse. Données : registre/bpa-communiques.jsonl (chiffres extraits des communiqués 8-K, jamais le texte), mises à
jour chaque semaine par le workflow collecte_bpa.yaml. Critère 3 du banc : la distribution du bot reste scellée à côté.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

ICI = Path(__file__).resolve().parent
PS = (0.1, 0.2, 0.4, 0.6, 0.8, 0.9)
MINI = 8

_BPA = re.compile(r"\b(earnings per (?:diluted )?share|diluted eps|\beps\b|net income per (?:diluted )?share)", re.I)
_NON_GAAP = re.compile(r"\b(adjusted|non-gaap|non gaap|pro forma|core eps|street)\b", re.I)
# relecture du 18/12 : la règle est trimestrielle ; ni BPA annuel, ni glissant, ni croissance
_PAS_TRIMESTRE = re.compile(r"\b(trailing|ttm|twelve[- ]month|growth|grow|percent|year[- ]over[- ]year|yoy|change|beat|"
                            r"miss|surprise|difference|consensus|estimates?)\b|%",
                            re.I)
_ANNUEL = re.compile(r"\b(fiscal year|full[- ]year|annual|fy\s?\d{2,4})\b", re.I)
_TRIMESTRE = re.compile(r"\b(q[1-4]|quarter|quarterly)\b", re.I)
_GAAP = re.compile(r"\b(gaap|diluted)\b", re.I)


def est_bpa(titre: str, texte: str = "") -> bool:
    """Question de BPA trimestriel GAAP : « EPS » au titre, rien d'annuel ni de croissance, pas de non-GAAP au titre
    ni dans les critères (texte), et « GAAP » ou « diluted » quelque part."""
    t = titre or ""
    if not _BPA.search(t) or _NON_GAAP.search(t) or _PAS_TRIMESTRE.search(t):
        return False
    if _ANNUEL.search(t) and not _TRIMESTRE.search(t):
        return False                                       # BPA de l'année entière
    if _NON_GAAP.search(texte or "") and not re.search(r"\bgaap diluted\b|\bdiluted gaap\b", texte or "", re.I):
        return False
    return bool(_GAAP.search(t) or _GAAP.search(texte or ""))


def entreprise(titre: str) -> str | None:
    import resultats_entreprises as rex
    m = re.search(r"\(([A-Z]{1,5})\)", titre or "")
    tickers = set(rex.NOMS.values())
    if m and m.group(1) in tickers:
        return m.group(1)
    bas = (titre or "").lower()
    for nom, t in sorted(rex.NOMS.items(), key=lambda x: -len(x[0])):
        if re.search(r"(?<![a-z])" + re.escape(nom) + r"(?![a-z])", bas):
            return t
    return None


_MOIS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"), start=1)}


def fin_nommee(titre: str) -> str | None:
    """« quarter ending April 30, 2026 » / « quarter ended January 31, 2026 » → date ISO, sinon None."""
    m = re.search(r"quarter end(?:ing|ed)\s+(?:on\s+)?([a-z]+)\s+(\d{1,2}),?\s+(\d{4})", (titre or "").lower())
    if not m or m.group(1) not in _MOIS:
        return None
    try:
        return date(int(m.group(3)), _MOIS[m.group(1)], int(m.group(2))).isoformat()
    except ValueError:
        return None


def _series():
    import importlib.util
    spec = importlib.util.spec_from_file_location("bpa_annonce_banc", ICI / "mise_au_point" / "bpa_annonce.py")
    ba = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ba)                            # chargé par son chemin (il n'ajoute que la racine du dépôt)
    P, A, _, _ = ba.series()
    return P, A, ba.quantile


def _proche(d: dict, fin: str, tol: int = 10) -> str | None:
    """Clé de `d` à moins de `tol` jours de `fin` (les fins de la collecte au fil de l'eau peuvent être décalées d'un
    jour ou deux : fin + 91 jours quand le 10-Q n'existe pas encore)."""
    c = [k for k in d if abs(_jours(k, fin)) <= tol]
    return min(c, key=lambda k: abs(_jours(k, fin))) if c else None


def _jours(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def fourchette(titre: str, jour: str, resolution: str | None, donnees=None, texte: str = "",
               bornes: tuple[float | None, float | None] = (None, None)) -> dict | None:
    """Centiles E2 pour la question, ou None (la règle se tait). `texte` : critères de résolution et précisions ;
    `bornes` : bornes de la question (le centre annoncé doit y tomber)."""
    if not est_bpa(titre, texte):
        return None
    t = entreprise(titre)
    if not t:
        return None
    P, A, quantile = donnees or _series()
    # annonces déjà publiées pour un trimestre dont le BPA n'est pas encore publié à ce jour
    def publie(cible):
        k = _proche(P.get(t, {}), cible)
        return k is not None and P[t][k][0] <= jour
    ouvertes = [(cible, a) for cible, a in A.get(t, {}).items()
                if a[0] <= jour and _jours(a[0], jour) <= 150 and _jours(cible, jour) <= 45 and not publie(cible)]
    if len(ouvertes) != 1:
        return None                                        # aucune annonce en cours, ou ambiguïté : silence
    cible, (d_ann, bas, haut) = ouvertes[0]
    if resolution is not None:
        # la question se résout après la fin du trimestre visé, à la date des résultats (3 à 10 semaines après)
        e = _jours(cible, resolution[:10])
        if not (0 <= e <= 75):
            return None
    nommee = fin_nommee(titre)
    if nommee is not None and abs(_jours(nommee, cible)) > 10:
        return None                                        # la question nomme un autre trimestre
    pt = P.get(t, {})
    connus = sorted(f for f in pt if pt[f][0] < d_ann)
    # base (fractionnement d'actions) : la dernière connue non vide, comme au banc (EDGAR n'a pas les T4)
    b_der = next((pt[f][2] for f in reversed(connus) if pt[f][2] is not None), None)
    propres = []
    for f in A.get(t, {}):
        k = _proche(pt, f)
        if k is not None and pt[k][0] < d_ann and (pt[k][2] is None or b_der is None or pt[k][2] == b_der):
            propres.append(pt[k][1] - (A[t][f][1] + A[t][f][2]) / 2)
    if len(propres) >= MINI:
        res, origine = propres, "propres"
    else:
        def med(tt, avant):
            xs = sorted(abs(v[1]) for v in P[tt].values() if v[0] < avant)
            return xs[len(xs) // 2] if xs else None
        ech = med(t, d_ann)
        if not ech:
            return None
        tous = []
        for tt in P:
            for f, (da, b_, h_) in A.get(tt, {}).items():
                if f in P[tt] and P[tt][f][0] < d_ann:
                    s = med(tt, da)
                    if s:
                        tous.append((P[tt][f][1] - (b_ + h_) / 2) / s * ech)
        if len(tous) < MINI:
            return None
        res, origine = tous, "toutes les entreprises"
    centre = (bas + haut) / 2
    lb, ub = bornes
    if (lb is not None and centre < lb) or (ub is not None and centre > ub):
        return None                                        # le centre annoncé hors des bornes : autre grandeur
    pc = [centre + quantile(res, p) for p in PS]
    for i in range(1, len(pc)):                            # suite strictement croissante
        if pc[i] <= pc[i - 1]:
            pc[i] = pc[i - 1] + max(0.001, abs(centre) * 1e-4)
    return {"ticker": t, "trimestre": cible, "annonce_le": d_ann, "bas": bas, "haut": haut, "centre": centre,
            "ecarts": len(res), "origine_ecarts": origine, "percentiles": list(zip(PS, pc))}


def ligne_commentaire(f: dict) -> str:
    ann = f"{f['bas']:.2f}" if f["bas"] == f["haut"] else f"{f['bas']:.2f}–{f['haut']:.2f}"
    return (f"\n\nCompany-guidance rule (coded): {f['ticker']} guided GAAP diluted EPS of {ann} for the quarter ending "
            f"{f['trimestre']} (release of {f['annonce_le']}); spread from {f['ecarts']} past gaps between reported EPS "
            f"and guidance midpoint ({f['origine_ecarts']}).")

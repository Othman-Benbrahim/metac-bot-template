"""Risque géopolitique (GPR) et queues du pétrole : banc sur la série de prix (préenregistrement
preenregistrements/gpr-queues-petrole.md, 2026-11-29). Aucun appel de modèle, aucune cote de marché.

    python mise_au_point/banc_gpr_petrole.py   # écrit registre/mise-au-point/banc-gpr-petrole.json
"""
from __future__ import annotations

import io
import json
import math
import re
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import combinaisons as cb
import seuils_prix as sp

SORTIE = Path("registre") / "mise-au-point" / "banc-gpr-petrole.json"
PAGE = "https://www.matteoiacoviello.com/gpr.htm"
PAS, H, FEN, ECART = 5, 21, 30, 0.10
DECALAGE = 8                       # jours calendaires : fenêtres GPR closes 8 jours avant l'origine
COUPURE = "2021-01-01"
GRILLE = [round(0.1 * i, 1) for i in range(11)]


def borne(p):
    return min(0.99, max(0.01, p))


def perte(p, y):
    p = borne(p)
    return -math.log(p if y else 1 - p)


# ---- GPR
def telecharger_gpr() -> tuple[dict[str, float], str]:
    import httpx
    import pandas as pd
    import politesse
    with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=120, follow_redirects=True) as c:
        if not politesse.autorise(c, PAGE):
            raise SystemExit("robots.txt refuse la page GPR : banc arrêté")
        html = c.get(PAGE).text
        m = re.search(r"""href=["']([^"']*data_gpr_daily_recent[^"']*\.xls)["']""", html, re.I)
        if not m:
            raise SystemExit("lien du fichier quotidien introuvable sur gpr.htm")
        url = urljoin(PAGE, m.group(1))
        if not politesse.autorise(c, url):
            raise SystemExit("robots.txt refuse le fichier GPR : banc arrêté")
        r = c.get(url)
        r.raise_for_status()
    df = pd.read_excel(io.BytesIO(r.content))
    return lire_gpr(df), url.rsplit("/", 1)[-1]


def lire_gpr(df) -> dict[str, float]:
    """{AAAA-MM-JJ: GPRD} ; colonne de date « DAY » (AAAAMMJJ) ou « date »."""
    import pandas as pd
    cols = {str(c).strip().lower(): c for c in df.columns}
    v = cols.get("gprd")
    if v is None:
        raise SystemExit(f"colonne GPRD absente : {list(df.columns)[:12]}")
    if "day" in cols:
        jours = pd.to_datetime(df[cols["day"]].astype("Int64").astype(str), format="%Y%m%d", errors="coerce")
    else:
        jours = pd.to_datetime(df[cols["date"]], errors="coerce")
    out = {}
    for j, x in zip(jours, df[v]):
        if pd.notna(j) and pd.notna(x):
            out[j.date().isoformat()] = float(x)
    return out


def rapport(gpr: dict[str, float], origine: str, longue: int, mediane: bool) -> float | None:
    """moyenne 7 jours / (médiane ou moyenne sur `longue` jours), fenêtres closes DECALAGE jours avant l'origine."""
    fin = date.fromisoformat(origine) - timedelta(days=DECALAGE)
    court = [gpr[k] for k in ((fin - timedelta(days=i)).isoformat() for i in range(7)) if k in gpr]
    long_ = [gpr[k] for k in ((fin - timedelta(days=i)).isoformat() for i in range(longue)) if k in gpr]
    if len(court) < 4 or len(long_) < longue // 2:
        return None
    ref = statistics.median(long_) if mediane else sum(long_) / len(long_)
    return (sum(court) / len(court)) / ref if ref > 0 else None


# ---- questions
def origines(pts: list[tuple[str, float]]) -> list[dict]:
    out = []
    for i in range(FEN, len(pts) - H, PAS):
        r = [math.log(pts[k][1] / pts[k - 1][1]) for k in range(i - FEN + 1, i + 1)]
        m = sum(r) / len(r)
        sig = math.sqrt(sum((x - m) ** 2 for x in r) / (len(r) - 1)) * math.sqrt(252)
        s0 = pts[i][1]
        fen = [v for _, v in pts[i + 1:i + H + 1]]
        kh, kb = s0 * math.exp(ECART), s0 * math.exp(-ECART)
        out.append({"jour": pts[i][0], "s0": s0, "sigma": sig, "kh": kh, "kb": kb,
                    "y": {"date_haut": int(fen[-1] > kh), "date_bas": int(fen[-1] < kb),
                          "touche_haut": int(max(fen) > kh), "touche_bas": int(min(fen) < kb)},
                    "grand_mouvement": max(abs(math.log(v / s0)) for v in fen) > ECART})
    return out


def pertes(o: dict, sigma: float) -> float:
    t = H / 252
    p = {"date_haut": sp.p_a_la_date(o["s0"], o["kh"], sigma, t, True),
         "date_bas": sp.p_a_la_date(o["s0"], o["kb"], sigma, t, False),
         "touche_haut": sp.p_atteint_avant(o["s0"], o["kh"], sigma, t),
         "touche_bas": sp.p_atteint_avant(o["s0"], o["kb"], sigma, t)}
    return sum(perte(p[k], o["y"][k]) for k in p) / 4


def evaluer(os_: list[dict], cle: str) -> dict:
    """β choisi sur l'apprentissage, figé, écart MG − M0 sur le test (bootstrap par mois)."""
    ok = [o for o in os_ if o.get(cle) is not None]
    app = [o for o in ok if o["jour"] < COUPURE]
    test = [o for o in ok if o["jour"] >= COUPURE]
    if not app or not test:
        return {"note": "données insuffisantes", "n_apprentissage": len(app), "n_test": len(test)}
    moy = lambda s, b: sum(pertes(o, o["sigma"] * o[cle] ** b) for o in s) / len(s)
    choix = min(GRILLE, key=lambda b: (round(moy(app, b), 10), b))
    e = [(o["jour"][:7], pertes(o, o["sigma"] * o[cle] ** choix) - pertes(o, o["sigma"])) for o in test]
    bas, haut = cb.bootstrap(e, 0.05) if choix else (0.0, 0.0)
    sous = lambda f: [v for (_, v), o in zip(e, test) if f(o)]
    gm, au = sous(lambda o: o["grand_mouvement"]), sous(lambda o: not o["grand_mouvement"])
    return {"beta": choix, "n_apprentissage": len(app), "n_test": len(test),
            "perte_apprentissage": {"M0": round(moy(app, 0), 4), "MG": round(moy(app, choix), 4)},
            "perte_test": {"M0": round(moy(test, 0), 4), "MG": round(moy(test, choix), 4)},
            "ecart_test_MG_moins_M0": round(sum(v for _, v in e) / len(e), 4), "intervalle_90": [round(bas, 4), round(haut, 4)],
            "atteint": bool(choix) and haut < 0,
            "queues": {"grand_mouvement": {"n": len(gm), "ecart": round(sum(gm) / len(gm), 4) if gm else None},
                       "autres": {"n": len(au), "ecart": round(sum(au) / len(au), 4) if au else None}}}


def banc(serie: str, gpr: dict[str, float]) -> dict:
    pts = [(j, v) for j, v in sp.series().get(serie, []) if v > 0]
    os_ = origines(pts)
    for o in os_:
        o["r"] = rapport(gpr, o["jour"], 365, True)
        o["r2"] = rapport(gpr, o["jour"], 90, False)
    return {"serie": serie, "origines": len(os_), "periode": [pts[0][0], pts[-1][0]] if pts else None,
            "niveau_critere": evaluer(os_, "r"), "montee_rapporte": evaluer(os_, "r2")}


def principal() -> int:
    gpr, fichier = telecharger_gpr()
    brent = banc("DCOILBRENTEU", gpr)
    r = {"preenregistrement": "gpr-queues-petrole.md", "fichier_gpr": fichier, "gpr_jours": len(gpr),
         "gpr_periode": [min(gpr), max(gpr)] if gpr else None,
         "critere_brent": brent["niveau_critere"], "brent": brent, "wti_rapporte": banc("DCOILWTICO", gpr),
         "source": "Caldara et Iacoviello (2022), AER 112(4) ; matteoiacoviello.com/gpr.htm (CC BY)",
         "note": "perte log moyenne sur 4 questions par origine ; MG − M0 < 0 : le GPR aide ; aucune cote de marché"}
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(principal())

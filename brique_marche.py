"""Brique de recherche « Marché, prix », pilote (2026-12-05, accord de l'auteur 20 h 49).

Étape 1 : le DÉTECTEUR. Reconnaît une question « seuil de prix » : l'actif, le seuil, le sens et l'échéance, par
motifs écrits à la main, sans modèle. Il a son propre motif et ne touche pas familles_situation (porte des briques du
bot) : rien ne change dans les prévisions. Les actifs de seuils_prix (brique de prévision validée) sont relus tels
quels ; on y ajoute ceux qui lui manquent (or, argent, taux du Trésor, essence, VIX, euro-dollar), avec la source où
les lire (étape 3).
Étape 2 (2026-12-05, 20 h 52) : la FICHE DE RECHERCHE d'une question, sans modèle : valeur actuelle datée de l'actif
et écart au seuil ; rendez-vous du calendrier avant l'échéance (décisions de la Fed, inflation américaine, relevés
hebdomadaires de l'EIA pour le pétrole et l'essence) ; derniers articles de notre index sur l'actif. La fiche ne donne
AUCUNE probabilité : c'est de la recherche, mesurée contre Keenable avant tout branchement (étape 4).
    uv run python brique_marche.py          # passe le détecteur sur les questions résolues de la famille
    uv run python brique_marche.py --fiche "Will Bitcoin reach $120,000 before August 1, 2026?"
"""
from __future__ import annotations

import calendar
import json
import re
from datetime import date, timedelta
from pathlib import Path

import seuils_prix as spx

# actif absent de la brique des prix → (motif, source des données à l'étape 3)
AJOUTS = {
    "or": (r"\bgold\b(?!\s*cards?)(?!.{0,15}\bolympiad)|\bxau\b|\bgold \(gc\)", "API Ninjas (gold), source déjà validée"),
    "argent": (r"\bsilver\b|\bsilver \(si\)", "API Ninjas (silver)"),
    "taux_10_ans": (r"\b10-?y(ea)?r?\b.{0,20}\b(treasury|yield)|\btreasury (par )?yield", "puits tresor, FRED DGS10"),
    "essence": (r"\bgas(oline)? prices?\b|\baverage gas price", "FRED GASREGW (EIA)"),
    "vix": (r"\bvix\b|volatility index", "FRED VIXCLS"),
    "euro_dollar": (r"\beuro\b.{0,30}\bdollar|\beur/?usd\b", "puits bce, FRED DEXUSEU"),
    "petrole_brut": (r"\bcrude oil\b", "FRED DCOILWTICO (série de la brique des prix) ; API Ninjas pour le dernier cours"),
    "ibex35": (r"\bibex\s?35\b", "à trouver (source publique gratuite)"),
}
_ACTIFS = [(nom, rx) for nom, (rx, _) in spx.ACTIFS.items()] + \
          [(nom, re.compile(m, re.I)) for nom, m in spx.ACTIONS.items()] + \
          [(nom, re.compile(m, re.I)) for nom, (m, _) in AJOUTS.items()]

_NOMBRE = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s?(?:([kmbt])\b|(%))?", re.I)
_DATES = re.compile(r"\b(january|february|march|april|may|june|july|august|september|october|november|december|"
                    r"jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\.?\s+\d{1,2}(st|nd|rd|th)?\b|\b\d{1,2}\s+"
                    r"(january|february|march|april|may|june|july|august|september|october|november|december)\b|"
                    r"\b(19|20)\d\d\b|\bq[1-4]\b|\b\d{4}-\d\d-\d\d\b", re.I)
EXCLUS = re.compile(r"\bin (one|a single) (day|session)\b|\bbreaker\b|\bmarket share\b|\bdominance\b|\b(hold|holds|sell|sells|buy|buys)\b", re.I)
_MOIS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m} | \
        {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}
SENS = [   # (sens, motif) ; le premier qui reconnaît le titre l'emporte
    ("fin_vs_debut", r"(cerrar[aá].*m[aá]s (alt|baj)[oa] de lo que empez|close .* (higher|lower) than .* (start|open))"),
    ("record", r"(all.time high|record high|new high)"),
    ("intervalle", r"(\d\s?[–-]\s?\$?\d|between \$?\d)"),
    ("au_dessous", r"\b(dip|dips|fall|falls|below|under|less than|drop|drops|low\))|\(low\)"),
    ("au_dessus", r"\b(reach|reaches|hit|hits|above|exceed|exceeds|over|more than|at or above|surpass|close at|settle)\b|\(high\)|>"),
    ("au_dessus_implicite", r"\$\s?\d|\d\s?k\b"),   # « Bitcoin $150K in 2025? » (forme Polymarket) : atteindre le seuil
]


def _valeur(n: str, suffixe: str | None) -> float:
    v = float(n.replace(",", ""))
    return v * {"k": 1e3, "m": 1e6, "b": 1e9, "t": 1e12}.get((suffixe or "").lower(), 1)


def echeance(titre: str, aujourdhui: date | None = None) -> str | None:
    """Échéance lisible dans le titre, en date ISO (fin de mois ou d'année si seul le mois ou l'année est donné)."""
    t = titre.lower()
    auj = aujourdhui or date.today()
    an_ref = auj.year
    m = re.search(r"\b(?:by|before|on|until)?\s*(january|february|march|april|may|june|july|august|september|october|"
                  r"november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\.?\s+(\d{1,2})(?!\d)(?:st|nd|rd|th)?,?\s*(\d{4})?", t)
    if m:
        mois, jour, an = _MOIS[m.group(1)[:3] if m.group(1) != "sept" else "sep"], int(m.group(2)), int(m.group(3) or an_ref)
        try:
            d = date(an, mois, jour)
            if not m.group(3) and d < auj:                  # année non écrite : la prochaine occurrence
                d = date(an + 1, mois, jour)
            return d.isoformat()
        except ValueError:
            pass
    m = re.search(r"\b(?:end of |in |by )?(january|february|march|april|may|june|july|august|september|october|november|"
                  r"december)\b,?\s*(\d{4})?", t)
    if m:
        mois, an = _MOIS[m.group(1)], int(m.group(2) or an_ref)
        d = date(an, mois, calendar.monthrange(an, mois)[1])
        if not m.group(2) and d < auj:                      # année non écrite : la prochaine occurrence
            d = date(an + 1, mois, calendar.monthrange(an + 1, mois)[1])
        return d.isoformat()
    m = re.search(r"\b(?:before|by|in|end of|eoy|el|a finales de)\s*(\d{4})\b", t) or re.search(r"\b(20\d\d)\b", t)
    if m:
        an = int(m.group(1))
        return (date(an - 1, 12, 31) if "before" in t[max(0, m.start() - 8):m.start() + 7] else date(an, 12, 31)).isoformat()
    return None


def detecter(titre: str, aujourdhui: date | None = None) -> dict | None:
    """{"actif", "source_ajout", "seuil", "seuil_haut", "unite", "sens", "echeance"} ou None si ce n'est pas une
    question de seuil de prix sur un actif connu (variation sur une séance, part de marché, dominance : exclues)."""
    if EXCLUS.search(titre):
        return None
    trouve = next(((nom, m) for nom, rx in _ACTIFS if (m := rx.search(titre))), None)
    if not trouve:
        return None
    actif, m = trouve
    sens = next((s for s, motif in SENS if re.search(motif, titre, re.I)), None)
    if not sens:
        return None
    reste = _DATES.sub(" ", titre[:m.start()] + " " + titre[m.end():])    # ni le nom de l'actif (« S&P 500 ») ni les dates
    nombres = [(n, (k or pc or "")) for n, k, pc in _NOMBRE.findall(reste)]
    seuil = haut = None
    if nombres:
        seuil = _valeur(nombres[0][0], nombres[0][1] if nombres[0][1] != "%" else None)
        if sens == "intervalle" and len(nombres) > 1:
            haut = _valeur(nombres[1][0], nombres[1][1] if nombres[1][1] != "%" else None)
            if haut < seuil / 10:                           # « $210–215 » : la borne haute reprend l'ordre de grandeur
                haut = _valeur(nombres[1][0], nombres[0][1])
    if seuil is None and sens not in ("record", "fin_vs_debut"):
        return None
    return {"actif": actif, "source_ajout": AJOUTS.get(actif, (None, None))[1], "seuil": seuil, "seuil_haut": haut,
            "unite": "%" if nombres and nombres[0][1] == "%" else None,
            "sens": "au_dessus" if sens == "au_dessus_implicite" else sens, "echeance": echeance(titre, aujourdhui)}


# --------------------------------------------------------------------------- étape 2 : la fiche

# actif → (lecteur, série ou nom), lu à la demande ; jamais écrit dans le dépôt
LECTURE = {"taux_10_ans": ("fred", "DGS10"), "essence": ("fred", "GASREGW"), "vix": ("fred", "VIXCLS"),
           "euro_dollar": ("fred", "DEXUSEU"), "petrole_brut": ("fred", "DCOILWTICO"),
           "or": ("ninjas", "gold"), "argent": ("ninjas", "silver")}
MOTS_INDEX = {   # recherches dans l'index (chaque recherche exige tous ses mots) ; « gold » seul ramenait du bruit
    "CBBTCUSD": ["bitcoin", "crypto market"], "CBETHUSD": ["ethereum", "ether price"],
    "DCOILBRENTEU": ["oil price", "oil prices", "brent crude", "crude oil", "OPEC"],
    "DCOILWTICO": ["oil price", "oil prices", "crude oil", "OPEC"], "petrole_brut": ["oil price", "oil prices", "crude oil", "OPEC"], "NASDAQCOM": ["nasdaq", "tech stocks"],
    "SP500": ["S&P 500", "Wall Street stocks"], "DJIA": ["Dow Jones", "Wall Street stocks"],
    "or": ["gold price", "gold prices", "bullion", "gold ounce"], "argent": ["silver price", "silver prices"],
    "taux_10_ans": ["Treasury yields", "Treasury yield", "bond yields", "rate cut", "interest rates"], "essence": ["gasoline", "gas prices"],
    "vix": ["volatility", "Wall Street stocks"], "euro_dollar": ["euro dollar", "ECB"], "ibex35": ["Ibex"]}
NOMS = {"CBBTCUSD": "Bitcoin (USD)", "CBETHUSD": "Ether (USD)", "DCOILBRENTEU": "Brent crude (USD/bbl)",
        "DCOILWTICO": "WTI crude (USD/bbl)", "petrole_brut": "WTI crude (USD/bbl)", "NASDAQCOM": "Nasdaq Composite",
        "SP500": "S&P 500", "DJIA": "Dow Jones Industrial Average", "or": "Gold (USD/oz)", "argent": "Silver (USD/oz)",
        "taux_10_ans": "US 10-year Treasury yield (%)", "essence": "US regular gasoline, weekly average (USD/gal)",
        "vix": "CBOE VIX", "euro_dollar": "EUR/USD", "ibex35": "IBEX 35"}
CALENDRIER = Path(__file__).resolve().parent / "donnees" / "calendrier-marches.json"
SENSIBLE = {   # rendez-vous qui comptent pour chaque type d'actif
    "fomc": {"taux_10_ans", "SP500", "NASDAQCOM", "DJIA", "CBBTCUSD", "CBETHUSD", "or", "argent", "euro_dollar", "vix"},
    "cpi_usa": {"taux_10_ans", "SP500", "NASDAQCOM", "DJIA", "CBBTCUSD", "CBETHUSD", "or", "argent", "euro_dollar",
                "vix", "essence"},
}


async def _lire(actif: str) -> dict | None:
    """Dernière valeur connue {"valeur", "date", "source"} ; None si rien n'est lisible (pas de clé, pas de source)."""
    genre, nom = LECTURE.get(actif) or (("fred", actif) if actif in spx.ACTIFS else
                                        ("actions", actif) if actif in spx.ACTIONS else (None, None))
    try:
        if genre == "fred":
            import alphabet_puits as ap
            pts = (await ap.fred(nom))["points"]
            return {"valeur": pts[-1]["valeur"], "date": pts[-1]["date"], "source": f"FRED {nom}"} if pts else None
        if genre == "ninjas":
            import os
            import httpx
            import cours_frais
            cle = os.environ.get("API_NINJAS_KEY")
            if not cle:
                return None
            r = httpx.get(cours_frais.URL, params={"name": nom}, headers={"X-Api-Key": cle}, timeout=20)
            r.raise_for_status()
            d = r.json()
            return {"valeur": float(d["price"]), "date": date.fromtimestamp(int(d.get("updated") or 0)).isoformat()
                    if d.get("updated") else None, "source": f"API Ninjas {nom}"}
        if genre == "actions":
            import collecte_actions
            c = collecte_actions.cours(nom, debut=(date.today() - timedelta(days=10)).isoformat())
            return {"valeur": c[-1][1], "date": c[-1][0], "source": f"Twelve Data {nom}"} if c else None
    except Exception:
        return None
    return None


def rendez_vous(actif: str, debut: date, fin: date, chemin: Path = CALENDRIER) -> list[dict]:
    """Rendez-vous du calendrier entre aujourd'hui et l'échéance, qui comptent pour cet actif."""
    try:
        cal = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cal = {}
    out = []
    noms = {"fomc": "Federal Reserve (FOMC) rate decision", "cpi_usa": "US CPI inflation release"}
    for cle, actifs in SENSIBLE.items():
        if actif in actifs or actif in spx.ACTIONS:           # actions : sensibles à la Fed et à l'inflation aussi
            for j in (cal.get(cle) or {}).get("dates", []):
                if debut <= date.fromisoformat(j) <= fin:
                    out.append({"date": j, "quoi": noms[cle], "source": cal[cle]["url"]})
    if actif in {"DCOILWTICO", "DCOILBRENTEU", "petrole_brut", "essence"}:   # relevés hebdomadaires de l'EIA (règle fixe)
        jour, quoi = (2, "EIA Weekly Petroleum Status Report (crude inventories)") if actif != "essence" else \
                     (0, "EIA weekly retail gasoline price update")
        j = debut + timedelta(days=(jour - debut.weekday()) % 7)
        n = 0
        while j <= fin:
            n += 1
            j += timedelta(days=7)
        if n:
            out.append({"date": f"{n} weekly releases", "quoi": quoi,
                        "source": "https://www.eia.gov/petroleum/supply/weekly/" if actif != "essence"
                        else "https://www.eia.gov/petroleum/gasdiesel/"})
    return sorted(out, key=lambda x: x["date"])


def fiche(titre: str, aujourdhui: date | None = None, valeur: dict | None = None, index=None, n_articles: int = 8) -> dict | None:
    """Fiche de recherche d'une question de seuil de prix ; None si le détecteur ne la reconnaît pas.
    valeur : dernière valeur connue (sinon lue à la demande) ; index : connexion à l'index de recherche (facultatif)."""
    auj = aujourdhui or date.today()
    q = detecter(titre, auj)
    if not q:
        return None
    if valeur is None:
        import asyncio
        valeur = asyncio.run(_lire(q["actif"]))
    ecart = None
    if valeur and q["seuil"] and valeur.get("valeur"):
        ecart = round((q["seuil"] - valeur["valeur"]) / valeur["valeur"] * 100, 1)
    fin = date.fromisoformat(q["echeance"]) if q["echeance"] else auj + timedelta(days=31)
    articles = []
    if index is not None:
        import recherche_index as ri
        vus = {}
        for recherche in MOTS_INDEX.get(q["actif"], [NOMS.get(q["actif"], q["actif"])]):
            for a in ri.chercher(index, recherche, n_articles):
                vus.setdefault(a["lien"], {"date": (a["date"] or "")[:10], "titre": a["titre_fr"] or a["titre"],
                                           "source": a["source"], "lien": a["lien"]})
        articles = sorted(vus.values(), key=lambda a: a["date"], reverse=True)[:n_articles]
    return {"question": titre, **q, "nom": NOMS.get(q["actif"], q["actif"]), "valeur": valeur, "ecart_pct": ecart,
            "jours_restants": (fin - auj).days, "rendez_vous": rendez_vous(q["actif"], auj, fin), "articles": articles}


def _n(x: float) -> str:
    return f"{x:,.0f}" if abs(x) >= 100 and float(x).is_integer() else f"{x:,.4g}" if abs(x) < 1000 else f"{x:,.0f}"


def texte(f: dict) -> str:
    """La fiche en texte (anglais, comme le reste de la recherche du bot), sans probabilité ni avis."""
    sens = {"au_dessus": "at or above", "au_dessous": "at or below", "record": "a new all-time high",
            "intervalle": "within the range", "fin_vs_debut": "higher at year end than at year start"}[f["sens"]]
    seuil = "" if f["seuil"] is None else f" {_n(f['seuil'])}" + (f"–{_n(f['seuil_haut'])}" if f["seuil_haut"] else "")
    l = [f"[market brief] {f['nom']}: question asks for {sens}{seuil} by {f['echeance'] or 'the stated deadline'} "
         f"({f['jours_restants']} days left)."]
    v = f.get("valeur")
    if v:
        deja = None
        if f["seuil"] is not None and f["sens"] in ("au_dessus", "au_dessous"):
            deja = v["valeur"] >= f["seuil"] if f["sens"] == "au_dessus" else v["valeur"] <= f["seuil"]
        l.append(f"Latest value: {_n(v['valeur'])} on {v['date']} ({v['source']})"
                 + (f"; the threshold is {f['ecart_pct']:+.1f}% from it" if f["ecart_pct"] is not None else "")
                 + ("; the latest value ALREADY meets the threshold (check how the question counts it)." if deja else "."))
    else:
        l.append("Latest value: not available from our sources.")
    if f["rendez_vous"]:
        l.append("Scheduled events before the deadline: " + "; ".join(f"{r['date']} {r['quoi']}" for r in f["rendez_vous"]) + ".")
    else:
        l.append("No scheduled macro event found before the deadline in our calendar.")
    for a in f["articles"]:
        l.append(f"- {a['date']} {a['source']}: {a['titre']} ({a['lien']})")
    return "\n".join(l)


def principal() -> int:
    import collections
    import json
    from familles_situation import COMBINAISON, familles
    qs = {}
    for l in open("registre/jugement-questions.jsonl", encoding="utf-8"):
        d = json.loads(l)
        if not d["titre"].startswith(COMBINAISON):
            qs[(d["source"], d["titre"].strip())] = d
    fam = [(t, d) for (s, t), d in qs.items() if (familles(t) or [""])[0] == "marche_prix"]
    vus = [(t, detecter(t, date.fromisoformat(d.get("jeu") or "2026-01-01"))) for t, d in fam]
    oui = [(t, r) for t, r in vus if r]
    print(f"famille Marché, prix : {len(fam)} questions ; reconnues comme seuil de prix : {len(oui)}")
    print(collections.Counter(r["actif"] for _, r in oui).most_common())
    print(collections.Counter(r["sens"] for _, r in oui).most_common())
    print("sans échéance lue :", sum(1 for _, r in oui if not r["echeance"]))
    for t, r in oui[:200]:
        print(f"  {r['actif']:>12} {r['sens']:>12} {r['seuil']!s:>10} {r['echeance']!s:>10} | {t[:70]}")
    print("NON reconnues :")
    for t, r in vus:
        if not r:
            print("  -", t[:90])
    return 0


ESSAI = ["Will the 10-year Treasury par yield be at or above 5.00% on December 11, 2026?",     # question ouverte du bot
         "Will Bitcoin reach $120,000 by December 31, 2026?",
         "Will Gold (GC) hit (HIGH) $5,000 by end of January?",
         "Will Silver (SI) hit (LOW) $50 by end of January?",
         "Will WTI Crude Oil (WTI) hit (HIGH) $90 in December?",
         "Will US average gas price reach $3.50 in December 2026?",
         "Will the CBOE Volatility Index (VIX) close above 30 before January 31, 2027?",
         "Will NVIDIA (NVDA) close above $200 on December 31, 2026?"]


def essai(sortie: Path = Path("registre/fiches-marche-essai.md")) -> int:
    """Essai sur le serveur (clés et réseau) : fiches de quelques questions types, écrites pour la relecture de l'auteur."""
    import recherche_index as ri
    c = ri.ouvrir() if ri.INDEX.exists() else None
    blocs = [f"# Fiches « Marché, prix » : essai du {date.today().isoformat()}\n"]
    for t in ESSAI:
        f = fiche(t, index=c)
        blocs.append(f"## {t}\n\n```\n{texte(f) if f else 'non reconnue'}\n```\n")
    sortie.write_text("\n".join(blocs), encoding="utf-8")
    print(f"{len(ESSAI)} fiches écrites dans {sortie}")
    return 0


if __name__ == "__main__":
    import sys
    if "--essai" in sys.argv:
        raise SystemExit(essai())
    if len(sys.argv) > 2 and sys.argv[1] == "--fiche":
        import recherche_index as ri
        f = fiche(sys.argv[2], index=ri.ouvrir() if ri.INDEX.exists() else None)
        print(texte(f) if f else "question non reconnue comme seuil de prix")
        raise SystemExit(0)
    raise SystemExit(principal())

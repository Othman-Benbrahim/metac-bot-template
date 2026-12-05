"""Brique de recherche « Marché, prix », pilote (2026-12-05, accord de l'auteur 20 h 49).

Étape 1 : le DÉTECTEUR. Reconnaît une question « seuil de prix » : l'actif, le seuil, le sens et l'échéance, par
motifs écrits à la main, sans modèle. Il a son propre motif et ne touche pas familles_situation (porte des briques du
bot) : rien ne change dans les prévisions. Les actifs de seuils_prix (brique de prévision validée) sont relus tels
quels ; on y ajoute ceux qui lui manquent (or, argent, taux du Trésor, essence, VIX, euro-dollar), avec la source où
les lire (étape 3).
    uv run python brique_marche.py          # passe le détecteur sur les questions résolues de la famille
"""
from __future__ import annotations

import calendar
import re
from datetime import date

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
    an_ref = (aujourdhui or date.today()).year
    m = re.search(r"\b(?:by|before|on|until)?\s*(january|february|march|april|may|june|july|august|september|october|"
                  r"november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\.?\s+(\d{1,2})(?!\d)(?:st|nd|rd|th)?,?\s*(\d{4})?", t)
    if m:
        mois, jour, an = _MOIS[m.group(1)[:3] if m.group(1) != "sept" else "sep"], int(m.group(2)), int(m.group(3) or an_ref)
        try:
            return date(an, mois, jour).isoformat()
        except ValueError:
            pass
    m = re.search(r"\b(?:end of |in |by )?(january|february|march|april|may|june|july|august|september|october|november|"
                  r"december)\b,?\s*(\d{4})?", t)
    if m:
        mois, an = _MOIS[m.group(1)], int(m.group(2) or an_ref)
        return date(an, mois, calendar.monthrange(an, mois)[1]).isoformat()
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


if __name__ == "__main__":
    raise SystemExit(principal())

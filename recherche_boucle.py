"""Boucle des notes de la page de recherche (2026-12-05, 22 h 00, l'auteur : « tout faire en même temps »).

Les notes et signaux de l'auteur (jugements.jsonl, privés) servent enfin à quelque chose :
1. BRUIT : un article marqué « bruit » descend en fin de liste dans toutes les recherches (il reste visible et la
   marque peut s'annuler).
2. TROUS : chaque semaine, les recherches sans aucun « oui » (au moins 3 notes) → trous.json, pour chercher de
   nouvelles sources (validation de l'auteur).
3. SOURCES À REVOIR : chaque semaine, les sources souvent jugées inutiles (au moins 5 notes, 20 % de oui ou moins)
   ou souvent marquées « bruit » (3 fois ou plus) → sources-a-revoir.json, proposées à l'auteur pour le tri du
   catalogue (sa décision).
4. TRI « UTILES » (au choix sur la page ; « récents d'abord » reste le tri par défaut, décision de l'auteur) : part de
   « oui » de la source, LISSÉE vers la moyenne (A_PRIORI, POIDS) pour qu'une source peu notée ne bouge presque pas.
5. ÉTIQUETTES : chaque semaine, export des articles notés (titre, source, mots, note, signaux) → etiquettes.jsonl,
   réserve pour entraîner plus tard le filtre anti-bruit et l'étiquetage. L'entraînement N'EST PAS lancé ici : il
   attend au moins SEUIL_ENTRAINEMENT notes et un préenregistrement.
Tous les fichiers restent hors du dépôt public (~/alphabet/recherche/, copie dans le dépôt privé Hugging Face).
    uv run python recherche_boucle.py        # le passage hebdomadaire (points 2, 3, 5)
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import recherche_index as ri

DOSSIER = ri.INDEX.parent
JUGEMENTS = DOSSIER / "jugements.jsonl"
A_PRIORI, POIDS = 0.35, 5
SEUIL_ENTRAINEMENT = 300


def incertains(jugements: Path = JUGEMENTS) -> set[str]:
    """Liens notés « je ne sais pas » (titre incompris) au moins une fois."""
    out = set()
    if jugements.exists():
        for l in jugements.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if d.get("note") == -1:
                out.add(d.get("lien"))
    return out


def lire(jugements: Path = JUGEMENTS) -> tuple[dict, dict]:
    """(notes {(requête normée, lien): ligne}, signaux actifs {lien: set}) ; la dernière ligne l'emporte."""
    notes, sig = {}, {}
    if jugements.exists():
        for l in jugements.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if d.get("note") in (0, 1):
                notes[(ri.norme(d.get("q") or ""), d.get("lien"))] = d
            elif d.get("signal"):
                sig[(d.get("lien"), d["signal"])] = not d.get("annule")
    actifs: dict[str, set] = defaultdict(set)
    for (lien, s), a in sig.items():
        if a:
            actifs[lien].add(s)
    return notes, dict(actifs)


def stats_sources(c, notes: dict) -> dict[str, list[int]]:
    """source → [oui, notes]."""
    st: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for (_, lien), d in notes.items():
        r = c.execute("SELECT source FROM docs WHERE lien = ?", (lien,)).fetchone()
        s = (r[0] if r else "") or ""
        st[s][0] += d["note"]
        st[s][1] += 1
    return dict(st)


def utilite(source: str, st: dict) -> float:
    oui, n = st.get(source or "", [0, 0])
    return (oui + A_PRIORI * POIDS) / (n + POIDS)


def ordonner(res: list[dict], st: dict, signaux: dict, tri: str = "recents") -> list[dict]:
    """Tri « recents » (par défaut), « utiles » ou « pertinents » (ordre reçu) ; « bruit » toujours à la fin."""
    for r in res:
        r["utilite"] = round(utilite(r.get("source"), st), 3)
        r["notes_source"] = st.get(r.get("source") or "", [0, 0])[1]
    if tri != "pertinents":                       # 2026-12-07 : « pertinents » garde l'ordre de la recherche hybride
        cle = (lambda r: (r["utilite"], r.get("date") or "")) if tri == "utiles" else (lambda r: r.get("date") or "")
        res = sorted(res, key=cle, reverse=True)
    return [r for r in res if "bruit" not in signaux.get(r["lien"], ())] + \
           [r for r in res if "bruit" in signaux.get(r["lien"], ())]


def hebdo(c, jugements: Path = JUGEMENTS, dossier: Path = DOSSIER) -> dict:
    notes, signaux = lire(jugements)
    st = stats_sources(c, notes)
    par_q: dict[str, list[int]] = defaultdict(list)
    for (q, _), d in notes.items():
        par_q[d.get("q") or q].append(d["note"])
    trous = sorted([{"recherche": q, "notes": len(v)} for q, v in par_q.items() if len(v) >= 3 and not sum(v)],
                   key=lambda x: -x["notes"])
    bruit_par_source: dict[str, int] = defaultdict(int)
    for lien, s in signaux.items():
        if "bruit" in s:
            r = c.execute("SELECT source FROM docs WHERE lien = ?", (lien,)).fetchone()
            bruit_par_source[(r[0] if r else "") or ""] += 1
    revoir = [{"source": s, "oui": o, "notes": n, "bruit": bruit_par_source.get(s, 0)}
              for s, (o, n) in st.items() if n >= 5 and o / n <= 0.2]
    revoir += [{"source": s, "oui": st.get(s, [0, 0])[0], "notes": st.get(s, [0, 0])[1], "bruit": b}
               for s, b in bruit_par_source.items() if b >= 3 and s not in {x["source"] for x in revoir}]
    etiquettes = []
    flous = incertains(jugements)
    liens = {l for _, l in notes} | set(signaux) | flous
    for lien in sorted(liens):
        r = c.execute("SELECT titre, COALESCE(titre_fr, ''), source, genre, COALESCE(mots, ''), COALESCE(themes, '') "
                      "FROM docs WHERE lien = ?", (lien,)).fetchone()
        if not r:
            continue
        etiquettes.append({"lien": lien, "titre": r[0], "titre_fr": r[1], "source": r[2], "genre": r[3], "mots": r[4],
                           "themes": r[5], "notes": [{"q": d.get("q"), "note": d["note"]} for (q, l), d in notes.items()
                                                     if l == lien], "signaux": sorted(signaux.get(lien, ())),
                           "incompris": lien in flous})
    date = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "trous.json").write_text(json.dumps({"date": date, "trous": trous}, ensure_ascii=False, indent=1), encoding="utf-8")
    (dossier / "sources-a-revoir.json").write_text(json.dumps({"date": date, "sources": revoir}, ensure_ascii=False, indent=1),
                                                    encoding="utf-8")
    (dossier / "etiquettes.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in etiquettes),
                                              encoding="utf-8")
    return {"date": date, "notes": len(notes), "trous": len(trous), "sources_a_revoir": len(revoir),
            "etiquettes": len(etiquettes), "incompris": len(flous), "pret_pour_entrainement": len(notes) >= SEUIL_ENTRAINEMENT}


if __name__ == "__main__":
    r = hebdo(ri.ouvrir())
    print(json.dumps(r, ensure_ascii=False))          # chiffres seulement : aucune requête dans le journal
    sys.exit(0)

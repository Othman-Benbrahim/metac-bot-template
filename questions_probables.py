"""Liste quotidienne des « questions probables » (piste 1 des « six pistes » ; lancement validé le 2026-12-06, 20 h 06).
Mesure prospective préenregistrée : preenregistrements/questions-probables.md.

Une question de prévision a besoin d'un sujet d'actualité, d'une issue incertaine, d'une source publique qui tranchera et
d'une échéance courte. On cherche chaque jour les sujets qui remplissent déjà ces conditions :
- un moment du registre dans les 30 jours (issue datée, source qui tranchera connue) ;
- un sujet de la carte ou du calendrier en pic d'attention (attention.py).
Pour chacun : les tournures de question possibles (par famille), et l'angle mort (sujet peu couvert par nos sources :
la brique de recherche n'est pas prête). Sans modèle, sans cote ni prévision de foule.

Écrit registre/questions-probables/<jour>.json (public : noms de sujets, dates, comptes ; aucun titre d'article).
    uv run python questions_probables.py           # liste du jour
    uv run python questions_probables.py mesure    # mesure préenregistrée (quand les conditions sont réunies)
"""
from __future__ import annotations

import json
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import attention as at
import calendrier_echeances as ce

DOSSIER = Path("registre") / "questions-probables"
MESURE = Path("registre") / "questions-probables-mesure.json"
MAXI, HORIZON, PEU_COUVERT = 60, 30, 3
DEBUT_MESURE = "2026-12-07"
TOURNURES = {
    "Banque centrale": ["La banque centrale changera-t-elle son taux directeur le {date} ?",
                        "Quel sera le taux directeur après la réunion du {date} ?"],
    "Statistique publiée": ["Le chiffre publié le {date} dépassera-t-il le précédent ?",
                            "Le chiffre publié le {date} sera-t-il au-dessus d'un seuil donné ?"],
    "Élection": ["Qui arrivera en tête le {date} ?", "Le sortant (ou son parti) gardera-t-il le pouvoir ?",
                 "La participation dépassera-t-elle un seuil ?"],
    "Sommet, rencontre": ["Une déclaration commune sera-t-elle adoptée le {date} ?",
                          "Tel dirigeant sera-t-il présent ?"],
    "Justice": ["La décision attendue sera-t-elle rendue avant le {date} ?", "Dans quel sens tranchera la cour ?"],
    "entite": ["{nom} quittera-t-il (elle) son poste d'ici 30 jours ?", "{nom} rencontrera-t-il (elle) tel dirigeant ?"],
    "theme": ["Un événement marquant sur « {nom} » d'ici 30 jours ?"],
}


def tournures(x: dict) -> list[str]:
    if "referendum" in x["nom"].lower():
        return [f"Le oui l'emportera-t-il le {x.get('date', '')} ?", "La participation dépassera-t-elle le seuil de validité ?"]
    cle = x.get("famille") if x["type"] == "moment" else x["type"]
    return [t.format(date=x.get("date", ""), nom=x["nom"]) for t in TOURNURES.get(cle, TOURNURES["theme"])]


def retenu(s: dict) -> bool:
    """Le Conseil de l'UE se réunit presque chaque jour en formations de ministres : seuls les sommets des dirigeants
    (Conseil européen, sommet de la zone euro) ont l'allure d'une question."""
    if s.get("origine") == "calendrier (Conseil de l'UE)":
        return any(k in s["nom"] for k in ("European Council", "Euro Summit"))
    return True


def construire(c, auj: date, sujets: list[dict] | None = None, attention: dict | None = None) -> dict:
    S = at.sujets(auj) if sujets is None else sujets
    A = at.calculer(c, auj, S) if attention is None else attention
    pics = {p["id"]: p for p in A.get("pics", [])}
    fin = (auj + timedelta(days=HORIZON)).isoformat()
    depuis = (auj - timedelta(days=at.JOURS_RECENTS + at.JOURS_AVANT)).isoformat()
    out = []
    vus = set()
    for s in S:
        if not retenu(s) or (s["type"], s["nom"]) in vus:
            continue
        vus.add((s["type"], s["nom"]))
        proche = s["type"] == "moment" and auj.isoformat() < s["date"] <= fin
        p = pics.get(s["id"])
        if not (proche or p):
            continue
        n = p["recents"] + p["avant"] if p else len(at.dates_articles(c, s["mots"], depuis))
        raisons = ([f"moment le {s['date']}"] if proche else []) + ([f"en hausse ×{p['rapport']:g}"] if p else [])
        out.append({"id": s["id"], "type": s["type"], "nom": s["nom"], "famille": s.get("famille", ""),
                    "date": s.get("date", ""), "mots": at.utiles(s["mots"])[:8], "raisons": raisons,
                    "score": int(proche) + int(bool(p)), "rapport": p["rapport"] if p else None,
                    "articles_17j": n, "angle_mort": n < PEU_COUVERT,
                    "source_resolution": s.get("source_resolution") or "à trouver",
                    "tournures": tournures(s)})
    out.sort(key=lambda x: (-x["score"], -(x["rapport"] or 0), x["date"] or "9999", x["nom"]))
    return {"date": auj.isoformat(), "calcule_le": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "preenregistrement": "preenregistrements/questions-probables.md", "sujets": out[:MAXI]}


def ecrire(liste: dict) -> Path:
    f = DOSSIER / f"{liste['date']}.json"
    if f.exists():                                 # jamais réécrite après son jour (préenregistrement)
        return f
    DOSSIER.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
    return f


# ---------- mesure préenregistrée (prospective) ----------
def _sujets_fenetre(listes: dict[str, dict], jeu: str, de: int, a: int) -> list[dict]:
    j = date.fromisoformat(jeu)
    jours = [(j - timedelta(days=k)).isoformat() for k in range(de, a + 1)]
    return [s for d in jours if d in listes for s in listes[d]["sujets"]]


def _anticipee(titre: str, S: list[dict]) -> bool:
    return any(ce.correspond(titre, {"type": "élection" if s.get("famille") == "Élection" else s["type"], "mots": s["mots"]})
               for s in S)


def mesurer(listes: dict[str, dict], jeux: dict[str, list[dict]], tirages: int = 2000) -> dict:
    """listes : {jour: liste} ; jeux : {date du jeu: questions (source, id, question)}. Applique le préenregistrement."""
    retenus = [j for j in sorted(jeux) if j > DEBUT_MESURE and _sujets_fenetre(listes, j, 1, 7) and _sujets_fenetre(listes, j, 28, 34)]
    if len(retenus) < 4:
        return {"pret": False, "jeux_retenus": retenus, "raison": "il faut au moins 4 jeux postérieurs au 2026-12-07 "
                "avec des listes dans les deux fenêtres"}
    R = []
    for j in retenus:
        F, T = _sujets_fenetre(listes, j, 1, 7), _sujets_fenetre(listes, j, 28, 34)
        for q in jeux[j]:
            if q.get("source") == "metaculus":
                continue
            R.append({"jeu": j, "source": q["source"], "f": _anticipee(q["question"], F), "t": _anticipee(q["question"], T)})
    n = len(R)
    e = [r["f"] - r["t"] for r in R]
    rng = random.Random(20261206)
    b = sorted(sum(e[rng.randrange(n)] for _ in range(n)) / n for _ in range(tirages))
    ecart, bas, haut = sum(e) / n, b[int(0.025 * tirages)], b[int(0.975 * tirages) - 1]
    return {"pret": True, "jeux_retenus": retenus, "questions": n, "part_fraiche": round(sum(r["f"] for r in R) / n, 4),
            "part_temoin": round(sum(r["t"] for r in R) / n, 4), "ecart": round(ecart, 4),
            "intervalle_95": [round(bas, 4), round(haut, 4)], "reussite": ecart >= 0.02 and bas > 0,
            "taille_moyenne_listes": round(sum(len(listes[d]["sujets"]) for d in listes) / max(len(listes), 1), 1)}


def principal(argv: list[str]) -> int:
    if argv[1:2] == ["mesure"]:
        import forecastbench_archive as fa
        listes = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in DOSSIER.glob("*.json")}
        jeux = {f.name[10:20]: fa.lire(f) for f in fa.DOSSIER.glob("questions-*.jsonl.gz")}
        r = mesurer(listes, jeux)
        if r.get("pret"):
            MESURE.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(r, ensure_ascii=False))
        return 0
    import recherche_index as ri
    auj = datetime.now(timezone.utc).date()
    c = ri.ouvrir()
    S = at.sujets(auj)
    A = at.calculer(c, auj, S)
    at.SORTIE.parent.mkdir(parents=True, exist_ok=True)
    at.SORTIE.write_text(json.dumps(A, ensure_ascii=False, indent=1), encoding="utf-8")
    L = construire(c, auj, S, A)
    f = ecrire(L)
    print(json.dumps({"pics": len(A["pics"]), "questions_probables": len(L["sujets"]),
                      "angles_morts": sum(x["angle_mort"] for x in L["sujets"]), "fichier": str(f)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv))

"""Contrôle après coup des prévisions postées : le raisonnement parle-t-il du seuil et de l'échéance de la question ?
(décision de l'auteur, 2026-12-02, 15 h : réutiliser la lecture mécanique là où une erreur est tolérable).

Lecture mécanique (règles figées et petit modèle v3) du TITRE de chaque question du journal ; on vérifie que le
commentaire posté mentionne ce seuil et l'année de l'échéance. Une absence n'est qu'une ALERTE à relire : la lecture
mécanique peut se tromper. Aucun modèle de langue, aucun coût ; rien n'est modifié dans le bot.

    python audit_lecture.py      # écrit registre/audit-lecture.md
"""
from __future__ import annotations

import json
import pickle
import re
from pathlib import Path

import lecture_regles as lr

R = Path("registre")


def formes(v: float) -> set[str]:
    """Écritures possibles d'un nombre dans un texte (100000 → 100,000 / 100k / 100000 / 100 000 …)."""
    out = set()
    entier = abs(v - round(v)) < 1e-9
    if entier:
        n = int(round(v))
        out |= {str(n), f"{n:,}", f"{n:,}".replace(",", " ")}
        for div, suf in ((1e12, "t"), (1e9, "b"), (1e6, "m"), (1e3, "k")):
            if n >= div and (n / div) == int(n / div):
                out |= {f"{int(n / div)}{suf}", f"{int(n / div)} {['trillion', 'billion', 'million', 'thousand'][[1e12, 1e9, 1e6, 1e3].index(div)]}"}
    else:
        out |= {f"{v:g}", f"{v:.2f}".rstrip("0").rstrip("."), f"{v:.3f}", f"{v:.2f}"}
    if entier and int(round(v)) <= 20:                 # multiples : « 4x », « 4×», « 4 times »
        n = int(round(v))
        out |= {f"{n}x", f"{n}×", f"{n} times"}
    return {o.lower() for o in out}


def mentionne(texte: str, v: float) -> bool:
    t = texte.lower().replace(" ", " ")
    return any(re.search(rf"(?<![\d.,]){re.escape(f)}(?![\d])", t) for f in formes(v))


def main() -> int:
    modele = None
    try:
        import lecture_petit_modele as pm
        modele = pickle.loads((R / "lecture-petit-modele-v3.pkl").read_bytes())
    except Exception:
        pm = None
    L = [json.loads(l) for l in (R / "journal-bot.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    alertes, n_seuil, n_date = [], 0, 0
    sans_commentaire = sum(1 for x in L if not x.get("commentaire"))
    L = [x for x in L if x.get("commentaire")]          # anciennes lignes sans commentaire : rien à contrôler
    for x in L:
        q = {"question": x.get("titre") or ""}
        c = x.get("commentaire") or ""
        lu = dict(lr.lire_seuil(q))
        if pm is not None and modele is not None:
            v3 = pm.lire(q, modele)
            if "seuil" in v3 and "seuil" not in lu:
                lu["seuil"] = v3["seuil"]
        d = lr.date_limite(q)
        if re.search(r"\bat least (one|1)\b|\bany\b", q["question"], re.I) and lu.get("seuil") in (1, 1.0):
            lu.pop("seuil")                              # convention : « at least one » n'a pas de seuil
        if "seuil" in lu:
            n_seuil += 1
            if not mentionne(c, lu["seuil"]):
                alertes.append((x, f"seuil lu {lu['seuil']:g} absent du raisonnement"))
        if d:
            n_date += 1
            if d[:4] not in c:
                alertes.append((x, f"échéance lue {d} : année absente du raisonnement"))
    md = ["# Contrôle après coup : seuil et échéance dans le raisonnement posté", "",
          f"{len(L)} prévisions du journal avec commentaire ({sans_commentaire} anciennes sans) ; seuil lu sur {n_seuil}, échéance lue sur {n_date} ; "
          f"{len(alertes)} alerte(s). Une alerte n'est pas une erreur prouvée : la lecture mécanique peut se tromper.", "",
          "| Question | p postée | Alerte |", "|---|---|---|"]
    for x, a in alertes:
        md.append(f"| [{(x.get('titre') or '')[:90].replace('|', '/')}]({x.get('url')}) | {x.get('p_poste')} | {a} |")
    (R / "audit-lecture.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

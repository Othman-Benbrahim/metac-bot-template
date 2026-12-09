"""Diagnostic des tâches en retard (2026-12-09, ménage de GitHub, étape 1).

Pour chaque tâche nommée, résume ses derniers passages d'après son journal (~/alphabet/journaux/<nom>.log) : heure de
début, code de sortie, enregistré ou « rien de nouveau », et la dernière ligne d'erreur. Le journal d'Actions du dépôt
étant PUBLIC, toute valeur de clé est masquée (mêmes règles que la sauvegarde), les adresses sont réduites à leur site
et les paramètres de requête retirés ; aucune ligne de données n'est recopiée.

    uv run python serveur/diagnostic_taches.py collecte_eia collecte_matieres …
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

JOURNAUX = Path.home() / "alphabet" / "journaux"
ERREUR = re.compile(r"(Traceback|Error|Exception|ÉCHEC|échec|erreur|refus|HTTP \d{3}|timed out|Timeout|introuvable)",
                    re.I)


def nettoyer(ligne: str, secrets: list[str]) -> str:
    for v in secrets:
        ligne = ligne.replace(v, "[masqué]")
    ligne = re.sub(r"(https?://[^/\s?]+)[^\s]*", r"\1/…", ligne)          # site seulement
    ligne = re.sub(r"(?i)(key|token|jeton|secret|password|apikey|api_key)\S*", r"\1=[masqué]", ligne)
    return ligne[:220]


def passages(texte: str) -> list[dict]:
    out, cur = [], None
    for l in texte.splitlines():
        m = re.match(r"=== (\S+) début de", l)
        if m:
            cur = {"debut": m.group(1), "code": None, "issue": "", "erreur": ""}
            out.append(cur)
            continue
        if cur is None:
            continue
        m = re.match(r"commande terminée, code (\d+)", l)
        if m:
            cur["code"] = int(m.group(1))
        elif l.startswith(("rien de nouveau", "enregistré", "ÉCHEC de l'envoi")):
            cur["issue"] = l.split(":")[0].strip()
        elif ERREUR.search(l):
            cur["erreur"] = l
    return out


def principal(noms: list[str]) -> int:
    try:
        from sauvegarde_hf import secrets_connus
        secrets = secrets_connus()
    except Exception:
        secrets = []
    for nom in noms:
        f = JOURNAUX / f"{nom}.log"
        if not f.exists():
            print(f"{nom} : aucun journal (jamais lancée sur ce serveur)")
            continue
        p = passages(f.read_text(encoding="utf-8", errors="replace"))
        # une ligne par tâche (le workflow n'affiche que les 25 dernières lignes du journal)
        issue = {"rien de nouveau à enregistrer": "rien", "enregistré": "enreg",
                 "ÉCHEC de l'envoi au dépôt": "ÉCHEC envoi"}
        resume = " ; ".join(f"{x['debut'][5:16].replace('T', ' ')} c{x['code']} "
                            f"{issue.get(x['issue'], x['issue'] or 'sans fin')}" for x in p[-3:])
        err = next((x["erreur"] for x in reversed(p[-3:]) if x["erreur"]), "")
        print(f"{nom} ({len(p)}) : {resume}" + (f" | erreur : {nettoyer(err, secrets)}" if err else ""))
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))

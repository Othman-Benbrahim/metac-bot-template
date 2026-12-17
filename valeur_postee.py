"""Probabilité RÉELLEMENT postée pour une question binaire (préenregistrement corrections-score-2026-12-17.md, partie A2).

journal-bot.jsonl est écrit AVANT les dernières étapes (brique de base, contradicteur, garde-fou, juge). Sa colonne
p_poste n'est donc pas toujours la valeur envoyée à Metaculus : le 2026-11-25, Trump-Poutine (47008) y est à 0,90 alors
que 0,049 a été posté (le juge a retenu la mesure). L'autopsie et le score interne lisaient 0,90.

Valeur finale d'une ligne de journal-bot (même question, même jour), par ordre de priorité :
  1. trace-questions.jsonl (depuis le 2026-11-28 : p_poste après toutes les étapes, lignes publiées) ;
  2. journal-juge.jsonl (p_poste du juge, dernière étape) ;
  3. sinon, p_poste de journal-bot.
Les journaux d'accords et d'escalade ne sont PAS lus : leur p_poste est le mélange avant juge et contradicteur, faux
quand l'un des deux a changé la valeur (relecture indépendante du 2026-12-17).
Passage de minuit : journal-bot date la question au début de la passe, le juge et la trace au moment de leur écriture ;
si rien n'existe le jour D, la valeur du lendemain est prise, SEULEMENT si journal-bot n'a pas de ligne ce lendemain-là
pour la même question (sinon elle appartient à cette autre passe).
Lecture seule ; aucun fichier n'est réécrit.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

SOURCES = (("journal-juge.jsonl", "date_information"), ("trace-questions.jsonl", "jour"))   # priorité croissante


def _jsonl(f: Path) -> list[dict]:
    if not f.is_file():
        return []
    out = []
    for brut in f.read_text(encoding="utf-8").splitlines():
        try:
            x = json.loads(brut)
        except ValueError:
            continue
        if isinstance(x, dict):
            out.append(x)
    return out


def finales(registre: Path) -> dict[tuple[str, str], float]:
    """(question_id, jour) → probabilité finale, d'après les journaux postérieurs à journal-bot."""
    v: dict[tuple[str, str], float] = {}
    for nom, cle_jour in SOURCES:          # une source de priorité plus haute écrase la précédente
        for x in _jsonl(registre / nom):
            if x.get("publie") is False or x.get("p_poste") in (None, ""):
                continue
            q, j = str(x.get("question_id") or ""), str(x.get(cle_jour) or "")[:10]
            if q and j:
                try:
                    v[(q, j)] = float(x["p_poste"])
                except (TypeError, ValueError):
                    continue
    return v


def cles_journal(lignes) -> set[tuple[str, str]]:
    """(question_id, jour) des lignes de journal-bot (pour la règle du passage de minuit)."""
    return {(str(x.get("question_id") or ""), str(x.get("date_information") or "")[:10]) for x in lignes}


def cles_registre(registre: Path) -> set[tuple[str, str]]:
    """Clés de TOUTES les lignes de journal-bot (essais et non publiées comprises) : la même base pour tous les
    appelants (relecture indépendante du 2026-12-17)."""
    return cles_journal(_jsonl(registre / "journal-bot.jsonl"))


def p_finale(x: dict, table: dict[tuple[str, str], float], journal: set[tuple[str, str]] | None = None) -> float | None:
    """Probabilité réellement postée pour une ligne de journal-bot (p_poste du journal si rien de plus tardif).
    journal : les clés de journal-bot (cles_journal) ; sans elles, pas de recherche au lendemain."""
    q, j = str(x.get("question_id") or ""), str(x.get("date_information") or "")[:10]
    if (q, j) in table:
        return table[(q, j)]
    if journal is not None and j:
        try:
            k = (q, (date.fromisoformat(j) + timedelta(days=1)).isoformat())
        except ValueError:
            k = None
        if k is not None and k in table and k not in journal:
            return table[k]
    p = x.get("p_poste")
    return None if p in (None, "") else float(p)

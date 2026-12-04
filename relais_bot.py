"""Harnais du bot (2026-12-04, plan de l'auteur du 3 déc. : « déclenché par GitHub en priorité, le serveur prenant le
relais s'il ne s'enclenche pas »).

GitHub reste le lanceur principal : le veilleur (veilleur.yaml) lance le bot dès qu'une question s'ouvre. Le serveur
Oracle ne prend le relais que si une question reste sans prévision trop longtemps alors qu'aucun passage GitHub du bot
n'est en cours ni en attente (veilleur arrêté, GitHub en panne ou en retard).

Jamais de double prévision :
1. le relais n'agit que si aucun passage GitHub du bot n'est en cours ou en attente (API publique de GitHub) ;
2. avant de lancer le bot, le serveur publie un marqueur dans le dépôt (registre/relais-bot.json), attend, puis revérifie
   GitHub ; un passage GitHub apparu entre-temps → le relais s'efface ;
3. côté GitHub, le veilleur ne lance pas le bot tant que le marqueur est actif, et le workflow du bot s'arrête avant
   « Prévoir » s'il le trouve actif (sauf le mode test_questions, qui ne poste que dans l'espace de test) ;
4. en dernier recours, le bot saute toujours les questions déjà prévues (already_forecasted).
Un marqueur est actif s'il a un début sans fin depuis moins de VALIDITE (un relais planté n'empêche pas GitHub de
reprendre la main ensuite).

Usage (serveur/relais_bot.sh) :
    python relais_bot.py decider          # imprime le mode à lancer (minibench / tournament) ou rien
    python relais_bot.py github           # code 0 si un passage GitHub du bot est en cours ou en attente, 1 sinon, 2 si inconnu
    python relais_bot.py marquer debut <mode> | marquer fin
    python relais_bot.py actif            # code 0 si le marqueur du dépôt local est actif (workflow GitHub)
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEPOT = os.environ.get("GITHUB_REPOSITORY", "Othman-Benbrahim/metac-bot-template")
BOT = "run_alphabet_bot.yaml"
MARQUEUR = Path("registre") / "relais-bot.json"
DELAI = timedelta(minutes=int(os.environ.get("ALPHABET_RELAIS_DELAI_MIN") or 45))   # attente laissée à GitHub
VALIDITE = timedelta(minutes=150)          # durée maximale d'un passage (120 min) + marge
STATUTS_ACTIFS = ("in_progress", "queued", "waiting", "requested", "pending")


def maintenant() -> datetime:
    return datetime.now(timezone.utc)


# ---------- marqueur ----------

def lire_marqueur(texte: str | None) -> dict:
    try:
        return json.loads(texte or "{}") or {}
    except Exception:
        return {}


def marqueur_actif(m: dict, t: datetime | None = None) -> bool:
    t = t or maintenant()
    try:
        debut = datetime.fromisoformat(m["debut"])
    except Exception:
        return False
    return not m.get("fin") and t - debut < VALIDITE


def marquer(etat: str, mode: str = "", t: datetime | None = None) -> dict:
    t = t or maintenant()
    m = lire_marqueur(MARQUEUR.read_text(encoding="utf-8")) if MARQUEUR.exists() else {}
    if etat == "debut":
        m = {"debut": t.isoformat(timespec="seconds"), "mode": mode, "fin": None,
             "note": "relais du bot par le serveur Oracle (relais_bot.py) ; GitHub ne lance pas le bot pendant ce temps"}
    else:
        m["fin"] = t.isoformat(timespec="seconds")
    MARQUEUR.parent.mkdir(parents=True, exist_ok=True)
    MARQUEUR.write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return m


# ---------- GitHub (API publique, sans jeton : dépôt public) ----------

def github_bot_actif(client=None) -> bool | None:
    """True si un passage GitHub du bot est en cours ou en attente ; None si GitHub ne répond pas."""
    import httpx
    c = client or httpx.Client(timeout=30, headers={"Accept": "application/vnd.github+json",
                                                     "User-Agent": "alphabet-relais-serveur"})
    try:
        for s in STATUTS_ACTIFS:
            r = c.get(f"https://api.github.com/repos/{DEPOT}/actions/workflows/{BOT}/runs",
                      params={"status": s, "per_page": 5})
            r.raise_for_status()
            if r.json().get("total_count", 0) or r.json().get("workflow_runs"):
                return True
        return False
    except Exception as e:
        print(f"GitHub injoignable ({type(e).__name__}: {str(e)[:120]})", file=sys.stderr)
        return None


# ---------- questions en attente ----------

def en_attente(questions, t: datetime | None = None, delai: timedelta = DELAI) -> int:
    """Questions ouvertes, pas encore prévues, ouvertes depuis au moins `delai` (le temps laissé à GitHub)."""
    t = t or maintenant()
    n = 0
    for q in questions:
        if getattr(q, "already_forecasted", False):
            continue
        ouv = getattr(q, "open_time", None)
        if ouv is None:
            continue
        if ouv.tzinfo is None:
            ouv = ouv.replace(tzinfo=timezone.utc)
        if t - ouv >= delai:
            n += 1
    return n


def questions_en_attente() -> dict[str, int]:
    from forecasting_tools import MetaculusClient
    c = MetaculusClient()
    out = {}
    for mode, cible in (("minibench", c.CURRENT_MINIBENCH_ID), ("tournament", c.CURRENT_AI_COMPETITION_ID)):
        try:
            out[mode] = en_attente(c.get_all_open_questions_from_tournament(cible))
        except Exception as e:
            print(f"{mode} : liste indisponible ({type(e).__name__}: {str(e)[:120]})", file=sys.stderr)
            out[mode] = 0
    return out


def decider(attente: dict[str, int], github: bool | None) -> str:
    """Mode à lancer par le serveur, ou "" (rien à faire / GitHub s'en charge)."""
    modes = [m for m in ("minibench", "tournament") if attente.get(m)]
    if not modes:
        return ""
    if github is True:
        return ""          # GitHub a un passage en cours ou en attente : il s'en charge
    return modes[0]        # GitHub inactif, ou injoignable (panne possible) : le serveur prend le relais


def principal(argv: list[str]) -> int:
    cmd = argv[0] if argv else ""
    if cmd == "decider":
        attente = questions_en_attente()
        g = github_bot_actif() if any(attente.values()) else False
        mode = decider(attente, g)
        print(f"en attente depuis {int(DELAI.total_seconds() // 60)} min ou plus : {attente} ; GitHub actif : {g} ; "
              f"relais : {mode or 'non'}", file=sys.stderr)
        if mode:
            print(mode)
        return 0
    if cmd == "github":
        g = github_bot_actif()
        return 0 if g else (2 if g is None else 1)
    if cmd == "marquer":
        m = marquer(argv[1], argv[2] if len(argv) > 2 else "")
        print(json.dumps(m, ensure_ascii=False))
        return 0
    if cmd == "actif":
        m = lire_marqueur(MARQUEUR.read_text(encoding="utf-8")) if MARQUEUR.exists() else {}
        actif = marqueur_actif(m)
        print(f"relais du serveur {'ACTIF' if actif else 'inactif'} : {m or 'aucun marqueur'}")
        return 0 if actif else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))

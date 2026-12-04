"""Garde des fournisseurs de modèles (2026-12-04, décisions de l'auteur, 13 h 52).

- Amazon Bedrock : le code reste, l'usage est COUPÉ par défaut (crédits expirés). Rouvert seulement si la variable
  ALPHABET_BEDROCK vaut « 1 » (nouveau compte éventuel).
- OpenRouter : COUPÉ par défaut (solde du compte à 0 $ ; les « 100 $ » affichés sont la limite de la clé, pas un
  crédit). Rouvert seulement si ALPHABET_OPENROUTER vaut « 1 ».
- API Mistral (modèles « mistral/… ») : crédit gratuit de 8 € par MOIS (précision de l'auteur, 14 h 07), à ne jamais
  dépasser. Plafond de garde : 7 € par mois civil (UTC), réglable par MISTRAL_PLAFOND_MOIS. La dépense est relevée après chaque
  appel réussi (coût calculé par litellm, en dollars, compté tel quel en euros : le dollar valant moins que l'euro,
  l'erreur va dans le sens prudent) dans registre/mistral-depense.jsonl : une ligne AJOUTÉE par appel (mois, coût,
  identifiant aléatoire), jamais de ligne modifiée ; le fichier se fusionne par union (.gitattributes), donc deux tâches
  qui envoient en même temps ne s'effacent pas leurs dépenses. Le total du mois est la somme à la lecture. Le fichier est envoyé au
  dépôt par les tâches qui appellent Mistral (bot, briefs, santé des modèles), pour que GitHub et le serveur voient le
  même compte. Le bot revérifie le plafond avant chaque appel (LlmTenace) ; les appels lancés en même temps peuvent
  encore le dépasser de quelques centimes (marge de 1 €). Les bancs lancés à la main ne sont pas comptés. Les modèles Mistral servis par d'autres fournisseurs (Azure, passerelle) ne sont pas concernés.
"""
from __future__ import annotations

import json
import math
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

DEPENSE = Path("registre") / "mistral-depense.jsonl"
_VRAI = DEPENSE
PLAFOND_DEFAUT = 7.0
_VERROU = threading.Lock()


def _periode(maintenant: datetime | None = None) -> str:
    return (maintenant or datetime.now(timezone.utc)).strftime("%Y-%m")


def _lire() -> dict:
    """Total par mois ; les lignes en double (même identifiant, après une fusion) ne comptent qu'une fois."""
    totaux: dict[str, float] = {}
    vus: set[str] = set()
    try:
        lignes = DEPENSE.read_text(encoding="utf-8").splitlines()
    except Exception:
        return {}
    for l in lignes:
        try:
            x = json.loads(l)
            if x.get("id") in vus:
                continue
            vus.add(x.get("id"))
            c = float(x["cout"])
            if not math.isfinite(c) or c <= 0:              # NaN ou infini : ignoré (sinon la garde s'ouvre ou se bloque)
                continue
            totaux[x["mois"]] = totaux.get(x["mois"], 0.0) + c
        except Exception:
            continue
    return totaux


def depense_mistral(maintenant: datetime | None = None) -> float:
    return float(_lire().get(_periode(maintenant), 0.0))


def plafond_mistral(env=os.environ) -> float:
    try:
        return float(env.get("MISTRAL_PLAFOND_MOIS") or PLAFOND_DEFAUT)
    except ValueError:
        return PLAFOND_DEFAUT


def mistral_direct(modele: str) -> bool:
    return str(modele).startswith("mistral/")


def autorise(modele: str, env=os.environ) -> tuple[bool, str]:
    """(autorisé ?, raison du refus)."""
    m = str(modele)
    if m.startswith("bedrock/") and env.get("ALPHABET_BEDROCK") != "1":
        return False, "Bedrock coupé (ALPHABET_BEDROCK≠1)"
    if m.startswith("openrouter/") and env.get("ALPHABET_OPENROUTER") != "1":
        return False, "OpenRouter coupé (ALPHABET_OPENROUTER≠1)"
    if mistral_direct(m):
        d, p = depense_mistral(), plafond_mistral(env)
        if d >= p:
            return False, f"plafond Mistral du mois atteint ({d:.2f} / {p:.2f} €)"
    return True, ""


def verifier(modele: str, env=os.environ) -> None:
    ok, raison = autorise(modele, env)
    if not ok:
        raise PermissionError(f"{modele} : {raison}")


# Prix prudents quand litellm ne connaît pas le modèle et rend un coût nul (un modèle absent de sa table ne doit pas
# passer à 0) : le plus haut de la table de litellm pour Mistral, à l'entrée (Large, 2 $/M) comme à la sortie
# (Medium et Magistral Medium, 7,5 $/M).
PRIX_PRUDENT_ENTREE = 2.0 / 1e6
PRIX_PRUDENT_SORTIE = 7.5 / 1e6


def cout_prudent(cout_usd, entree: int = 0, sortie: int = 0) -> float:
    try:
        c = float(cout_usd or 0)
    except (TypeError, ValueError):
        c = 0.0
    return c if c > 0 else (entree or 0) * PRIX_PRUDENT_ENTREE + (sortie or 0) * PRIX_PRUDENT_SORTIE


def noter_mistral(cout_usd: float, maintenant: datetime | None = None) -> None:
    """Ajoute le coût d'un appel à l'API Mistral au mois en cours. Ne lève jamais d'erreur."""
    try:
        cout = float(cout_usd or 0)
        if cout <= 0:
            return
        if os.environ.get("PYTEST_CURRENT_TEST") and DEPENSE == _VRAI:
            return                                      # un rappel tardif d'un test n'écrit jamais le vrai compteur
        ligne = {"mois": _periode(maintenant), "cout": round(cout, 6), "id": uuid.uuid4().hex[:12],
                 "quand": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        with _VERROU:
            DEPENSE.parent.mkdir(parents=True, exist_ok=True)
            with DEPENSE.open("a", encoding="utf-8") as f:
                f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
    except Exception:
        pass

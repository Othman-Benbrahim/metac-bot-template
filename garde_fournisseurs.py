"""Garde des fournisseurs de modèles (2026-12-04, décisions de l'auteur, 13 h 52).

- Amazon Bedrock : le code reste, l'usage est COUPÉ par défaut (crédits expirés). Rouvert seulement si la variable
  ALPHABET_BEDROCK vaut « 1 » (nouveau compte éventuel).
- OpenRouter : COUPÉ par défaut (solde du compte à 0 $ ; les « 100 $ » affichés sont la limite de la clé, pas un
  crédit). Rouvert seulement si ALPHABET_OPENROUTER vaut « 1 ».
- API Mistral (modèles « mistral/… ») : crédit gratuit de 8 € par semaine, à ne jamais dépasser. Plafond de garde :
  7 € par semaine ISO (lundi–dimanche, UTC), réglable par MISTRAL_PLAFOND_SEMAINE. La dépense est relevée après chaque
  appel réussi (coût calculé par litellm, en dollars, compté tel quel en euros : le dollar valant moins que l'euro,
  l'erreur va dans le sens prudent) dans registre/mistral-depense.json, une ligne par semaine. Le fichier est envoyé au
  dépôt par les tâches qui appellent Mistral (bot, briefs, santé des modèles), pour que GitHub et le serveur voient le
  même compte. Les modèles Mistral servis par d'autres fournisseurs (Azure, passerelle) ne sont pas concernés.
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

DEPENSE = Path("registre") / "mistral-depense.json"
PLAFOND_DEFAUT = 7.0
_VERROU = threading.Lock()


def _semaine(maintenant: datetime | None = None) -> str:
    a, s, _ = (maintenant or datetime.now(timezone.utc)).isocalendar()
    return f"{a}-S{s:02d}"


def _lire() -> dict:
    try:
        return json.loads(DEPENSE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def depense_mistral(maintenant: datetime | None = None) -> float:
    return float(_lire().get(_semaine(maintenant), 0.0))


def plafond_mistral(env=os.environ) -> float:
    try:
        return float(env.get("MISTRAL_PLAFOND_SEMAINE") or PLAFOND_DEFAUT)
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
            return False, f"plafond Mistral de la semaine atteint ({d:.2f} / {p:.2f} €)"
    return True, ""


def verifier(modele: str, env=os.environ) -> None:
    ok, raison = autorise(modele, env)
    if not ok:
        raise PermissionError(f"{modele} : {raison}")


def noter_mistral(cout_usd: float, maintenant: datetime | None = None) -> None:
    """Ajoute le coût d'un appel à l'API Mistral à la semaine en cours. Ne lève jamais d'erreur."""
    try:
        cout = float(cout_usd or 0)
        if cout <= 0:
            return
        with _VERROU:
            d = _lire()
            k = _semaine(maintenant)
            d[k] = round(float(d.get(k, 0.0)) + cout, 6)
            d = dict(sorted(d.items())[-12:])           # douze semaines suffisent
            DEPENSE.parent.mkdir(parents=True, exist_ok=True)
            DEPENSE.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    except Exception:
        pass

"""Brique 1 du plan « reprévoir dès qu'une annonce sort » : qui tranchera chaque question ouverte (2026-12-05).

Décision de l'auteur du 2026-12-05, 13 h 46 (« oui »), plan claude/plan-reprevision-sur-annonce-2026-12-05.md.
Pour chaque question du tournoi déjà prévue (journal du bot, prévision publiée) et encore ouverte, un petit modèle
note UNE fois : les acteurs qui décideront ou annonceront l'issue (ex. Palisades : Holtec, NRC), les sources qui la
publieront, et quelques mots-clés de recherche en anglais. Rien ne touche la prévision : ce registre servira à la
veille quotidienne par question (brique 2). Le modèle ne reçoit que le titre public de la question ; il ne donne
jamais de probabilité. Relais et plafonds des briefs (garde des fournisseurs : Mistral plafonné, OpenRouter fermé).

Écrit registre/questions-acteurs.jsonl (une ligne par question, ajoutée une fois).
    uv run python acteurs_questions.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REG = Path("registre")
SORTIE = REG / "questions-acteurs.jsonl"
MAX_PAR_PASSAGE = 40

CONSIGNE = """You help monitor an open forecasting question. Question title: "{titre}"
Expected resolution date: {fin}.
Return ONLY a JSON object:
{{"faits": [],
  "acteurs": ["2 or 3 organizations or people whose decision or announcement will settle the question"],
  "sources": ["2 or 3 official sources (agencies, companies, courts, statistical offices) that will publish the outcome"],
  "termes": ["3 to 5 short English search keywords for news that would change the outcome"]}}
No probability, no opinion on the outcome."""


def _jsonl(p: Path) -> list[dict]:
    out = []
    if p.exists():
        for l in p.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(l))
            except ValueError:
                pass
    return out


def ouvertes(reg: Path = REG, aujourdhui: str | None = None) -> list[dict]:
    """Questions déjà prévues (prévision publiée), sans issue connue, échéance pas encore passée."""
    auj = aujourdhui or datetime.now(timezone.utc).date().isoformat()
    resolues = {str(x.get("question_id")) for x in _jsonl(reg / "issues.jsonl")}
    der: dict[str, dict] = {}
    for d in _jsonl(reg / "journal-bot.jsonl"):
        if d.get("publie") in (True, "True", "true"):
            der[str(d.get("question_id"))] = d
    out = []
    for q, d in der.items():
        fin = str(d.get("resolution_prevue") or "")[:10]
        if q in resolues or (fin and fin < auj):
            continue
        out.append({"question_id": q, "titre": d.get("titre") or "", "fin": fin or "inconnue", "url": d.get("url")})
    return out


def nettoyer(d: dict) -> dict:
    def liste(k, n):
        return [str(x).strip()[:120] for x in (d.get(k) or []) if isinstance(x, (str, int, float)) and str(x).strip()][:n]
    return {"acteurs": liste("acteurs", 3), "sources": liste("sources", 3), "termes": liste("termes", 5)}


def principal(appel=None, relais=None) -> int:
    import brief
    deja = {str(x.get("question_id")) for x in _jsonl(SORTIE)}
    a_faire = [q for q in ouvertes() if q["question_id"] not in deja][:MAX_PAR_PASSAGE]
    faits, erreurs = 0, 0
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    for q in a_faire:
        msgs = [{"role": "user", "content": CONSIGNE.format(titre=q["titre"], fin=q["fin"])}]
        try:
            t, modele = brief.appeler(msgs, relais=relais, appel=appel)
        except Exception as e:
            erreurs += 1
            print(f"  {q['question_id']} : aucun modèle ({str(e)[:160]})")
            continue
        n = nettoyer(brief.extraire_json(t) or {})
        if not n["acteurs"]:
            erreurs += 1
            continue
        with SORTIE.open("a", encoding="utf-8") as f:
            f.write(json.dumps({**q, **n, "modele": modele,
                                "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}, ensure_ascii=False) + "\n")
        faits += 1
    print(f"acteurs des questions : {faits} nouvelles, {erreurs} échecs, {len(deja)} déjà notées")
    return 1 if erreurs and not faits else 0


if __name__ == "__main__":
    sys.exit(principal())

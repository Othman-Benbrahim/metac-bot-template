"""Traduction des titres de l'index de recherche en français, par MyMemory (2026-12-05).

Décisions de l'auteur du 2026-12-05 :
- 17 h 18 : pas de crédit de modèle pour traduire (« mauvais plan »), une traduction automatique gratuite ;
- 17 h 28 : MyMemory (service gratuit, sans inscription), avec une adresse e-mail (secret MYMEMORY_EMAIL, jamais dans
  le dépôt) qui porte la limite à 50 000 caractères par jour ; une seule adresse (pas de comptes multiples) ;
- 17 h 29 : chaque traduction est GARDÉE dans la base (un titre n'est traduit qu'une fois) et le quota est consommé
  au fur et à mesure : les plus récents d'abord, puis le retard.

Précautions : au plus BUDGET caractères par jour (marge sous 50 000) ; dès que MyMemory signale un quota épuisé ou
répond autrement que par une traduction, on s'arrête jusqu'au lendemain sans rien enregistrer ; les titres déjà en
français ne sont pas envoyés (langue reconnue sur place par langdetect, méthode statistique, sans modèle de langue) ;
le titre d'origine est toujours conservé. Seul le TITRE part chez MyMemory, jamais le texte d'un article.

Colonne docs.titre_fr : NULL = pas encore vu ; '' = rien à traduire (français, ou langue non reconnue) ; sinon la
traduction. État du jour : ~/alphabet/recherche/traduction-etat.json.
    uv run --with langdetect==1.0.9 python traduction_titres.py
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import recherche_index as ri

URL = "https://api.mymemory.translated.net/get"
UA = {"User-Agent": "alphabet-recherche/1.0 (https://github.com/Othman-Benbrahim/metac-bot-template)"}
BUDGET = 45_000            # caractères par jour
PAR_PASSAGE = 400          # titres au plus par passage (toutes les heures)
PAUSE = 0.6
ETAT = ri.INDEX.parent / "traduction-etat.json"
CODES = {"zh-cn": "zh-CN", "zh-tw": "zh-TW"}


class QuotaEpuise(Exception):
    pass


def langue(titre: str) -> str:
    """Code de langue du titre ('' si inconnue). Graine fixe : même titre, même réponse. Moins de 3 mots (nom de
    dépôt GitHub, sigle) : non traduit, la langue y est devinée au hasard."""
    if len(titre.split()) < 3:
        return ""
    try:
        from langdetect import DetectorFactory, detect
        DetectorFactory.seed = 0
        return CODES.get(detect(titre), detect(titre))
    except Exception:
        return ""


def lire_reponse(d: dict) -> str:
    """Traduction rendue par MyMemory, ou QuotaEpuise si la réponse n'en est pas une (quota, erreur, avertissement)."""
    texte = str(((d or {}).get("responseData") or {}).get("translatedText") or "").strip()
    statut = str((d or {}).get("responseStatus") or "")
    if (d or {}).get("quotaFinished") or statut != "200" or not texte or texte.upper().startswith("MYMEMORY WARNING") \
            or "INVALID" in texte.upper()[:60]:
        raise QuotaEpuise(f"statut {statut} : {texte[:120]}")
    return texte


def traduire(titre: str, source: str, email: str, ouvrir=urllib.request.urlopen) -> str:
    q = urllib.parse.urlencode({"q": titre[:450], "langpair": f"{source}|fr", "de": email})
    with ouvrir(urllib.request.Request(f"{URL}?{q}", headers=UA), timeout=30) as r:
        return lire_reponse(json.loads(r.read().decode("utf-8")))


def etat_du_jour(f: Path = ETAT) -> dict:
    jour = datetime.now(timezone.utc).date().isoformat()
    try:
        e = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        e = {}
    return e if e.get("jour") == jour else {"jour": jour, "caracteres": 0, "titres": 0, "arret": ""}


def passage(c, email: str, etat: dict, trad=traduire, det=langue, pause: float = PAUSE) -> dict:
    lignes = c.execute("SELECT rowid, titre, mots, titre_fr FROM docs WHERE titre_fr IS NULL "
                       "ORDER BY date DESC LIMIT ?", (PAR_PASSAGE * 3,)).fetchall()
    envoyes = 0
    for rowid, titre, mots, _ in lignes:
        if etat.get("arret") or envoyes >= PAR_PASSAGE:
            break
        src = det(titre)
        if not src or src == "fr":
            ri.poser_titre_fr(c, rowid, titre, mots, "")
            continue
        if etat["caracteres"] + len(titre) > BUDGET:
            etat["arret"] = "budget du jour atteint"
            break
        try:
            fr = trad(titre, src, email)
        except QuotaEpuise as e:
            etat["arret"] = f"MyMemory : {e}"
            break
        except Exception as e:                    # réseau : on retentera au prochain passage
            etat["arret"] = f"erreur réseau : {str(e)[:120]}"
            break
        etat["caracteres"] += len(titre)
        etat["titres"] += 1
        envoyes += 1
        ri.poser_titre_fr(c, rowid, titre, mots, "" if fr.strip().lower() == titre.strip().lower() else fr)
        time.sleep(pause)
    c.commit()
    return etat


def principal() -> int:
    email = (os.environ.get("MYMEMORY_EMAIL") or "").strip()
    if not email:
        print("MYMEMORY_EMAIL absente : rien à traduire pour l'instant")
        return 0
    etat = etat_du_jour()
    if etat.get("arret") and not etat["arret"].startswith("erreur réseau"):
        print(f"traduction en pause jusqu'à demain : {etat['arret']}")
        return 0
    etat["arret"] = ""
    c = ri.ouvrir()
    etat = passage(c, email, etat)
    ETAT.parent.mkdir(parents=True, exist_ok=True)
    ETAT.write_text(json.dumps(etat, ensure_ascii=False), encoding="utf-8")
    reste = c.execute("SELECT COUNT(*) FROM docs WHERE titre_fr IS NULL").fetchone()[0]
    print(f"traduction : {etat['titres']} titres aujourd'hui ({etat['caracteres']} caractères), {reste} restent"
          + (f" ; arrêt : {etat['arret']}" if etat["arret"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(principal())

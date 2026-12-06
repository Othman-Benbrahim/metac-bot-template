"""Traduction des titres de l'index de recherche en français, par MyMemory (2026-12-05).

Décisions de l'auteur du 2026-12-05 :
- 17 h 18 : pas de crédit de modèle pour traduire (« mauvais plan »), une traduction automatique gratuite ;
- 17 h 28 : MyMemory (service gratuit, sans inscription), avec une adresse e-mail (secret MYMEMORY_EMAIL, jamais dans
  le dépôt) qui porte la limite à 50 000 caractères par jour ; une seule adresse (pas de comptes multiples) ;
- 17 h 29 : chaque traduction est GARDÉE dans la base (un titre n'est traduit qu'une fois) et le quota est consommé
  au fur et à mesure : les plus récents d'abord, puis le retard.

Partage décidé par l'auteur le 2026-12-05 (20 h 13 et 20 h 17) :
- français, anglais, espagnol : SANS traduction (titre_fr = '') ;
- allemand, russe, ukrainien : traducteur INSTALLÉ sur le serveur (traduction_locale.py), sans service extérieur ;
  tant qu'il n'est pas installé, ces titres attendent (NULL) ;
- toutes les autres langues : MyMemory.
La langue n'est retenue que si langdetect en est sûr (au moins 95 %), sur un titre d'au moins 4 mots, et sans mots
anglais courants (« Vance gets veeped » était pris pour du néerlandais) ; sinon le titre n'est pas traduit.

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
SANS_TRADUCTION = {"fr", "en", "es"}
LOCALES = {"de", "ru", "uk"}
SURETE = 0.95
ANGLAIS = set("the of and to in for on with after over says said is are from by at as new how why what who will "
              "amid into its his her their".split())


class QuotaEpuise(Exception):
    pass


def langue(titre: str) -> str:
    """Code de langue du titre, ou '' si incertain. Graine fixe : même titre, même réponse. Moins de 4 mots (nom de
    dépôt, sigle, titre très court) : '' ; la langue y est devinée au hasard."""
    mots = titre.split()
    if len(mots) < 4:
        return ""
    if sum(m.lower().strip(".,:;!?'\"«»") in ANGLAIS for m in mots) >= 1 and not any(ord(ch) > 0x2FF for ch in titre):
        return "en"
    try:
        from langdetect import DetectorFactory, detect_langs
        DetectorFactory.seed = 0
        meilleur = detect_langs(titre)[0]
        return CODES.get(meilleur.lang, meilleur.lang) if meilleur.prob >= SURETE else ""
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


def passage(c, email: str, etat: dict, trad=traduire, det=langue, pause: float = PAUSE, locale=None) -> dict:
    """Un passage : titres pas encore vus, plus récents d'abord. locale(titres, langue) -> traductions, ou None si le
    traducteur local n'est pas installé (les titres allemands, russes, ukrainiens attendent alors)."""
    if locale is None:
        import traduction_locale as tl
        locale = lambda ts, l: tl.traduire(ts, l) if tl.installe(l) else None      # noqa: E731
    lignes = c.execute("SELECT rowid, titre, mots, titre_fr FROM docs WHERE titre_fr IS NULL "
                       "ORDER BY date DESC LIMIT ?", (PAR_PASSAGE * 3,)).fetchall()
    envoyes, par_langue = 0, {}
    for rowid, titre, mots, _ in lignes:
        src = det(titre)
        if not src or src in SANS_TRADUCTION:
            ri.poser_titre_fr(c, rowid, titre, mots, "")
        elif src in LOCALES:
            par_langue.setdefault(src, []).append((rowid, titre, mots))
        elif email and not etat.get("arret") and envoyes < PAR_PASSAGE:
            if etat["caracteres"] + len(titre) > BUDGET:
                etat["arret"] = "budget du jour atteint"
                continue
            try:
                fr = trad(titre, src, email)
            except QuotaEpuise as e:
                etat["arret"] = f"MyMemory : {e}"
                continue
            except Exception as e:                    # réseau : on retentera au prochain passage
                etat["arret"] = f"erreur réseau : {str(e)[:120]}"
                continue
            etat["caracteres"] += len(titre)
            etat["titres"] += 1
            envoyes += 1
            ri.poser_titre_fr(c, rowid, titre, mots, "" if fr.strip().lower() == titre.strip().lower() else fr)
            time.sleep(pause)
    for src, liste in par_langue.items():
        for i in range(0, len(liste), 16):
            paquet = liste[i:i + 16]
            try:
                frs = locale([t for _, t, _ in paquet], src)
            except Exception as e:
                etat.setdefault("local", {})[src] = f"erreur : {str(e)[:120]}"
                break
            if frs is None:
                etat.setdefault("local", {})[src] = "pas encore installé"
                break
            for (rowid, titre, mots), fr in zip(paquet, frs):
                ri.poser_titre_fr(c, rowid, titre, mots, fr if fr and fr.strip().lower() != titre.strip().lower() else "")
            etat.setdefault("local_titres", 0)
            etat["local_titres"] += len(paquet)
    c.commit()
    return etat


def reparer(c) -> int:
    """2026-12-06 : les traductions qui bégaient (marque de fin oubliée dans le traducteur local) sont effacées ; elles
    seront refaites au passage suivant, avec le traducteur corrigé. Le titre d'origine n'a jamais été touché."""
    import traduction_locale as tl
    n = 0
    for rowid, titre, mots, fr in c.execute("SELECT rowid, titre, mots, titre_fr FROM docs WHERE COALESCE(titre_fr, '') != ''").fetchall():
        if tl.degeneree(fr, titre):
            ri.poser_titre_fr(c, rowid, titre, mots, None)
            n += 1
    c.commit()
    return n


def principal() -> int:
    email = (os.environ.get("MYMEMORY_EMAIL") or "").strip()
    if not email:
        print("MYMEMORY_EMAIL absente : MyMemory ne sera pas utilisé (le reste continue)")
    etat = etat_du_jour()
    if etat.get("arret", "").startswith("erreur réseau"):
        etat["arret"] = ""                       # une erreur de réseau se retente ; un quota épuisé attend demain
    c = ri.ouvrir()
    efface = reparer(c)
    if efface:
        print(f"traductions qui bégayaient, effacées pour être refaites : {efface}")
    etat = passage(c, email, etat)
    ETAT.parent.mkdir(parents=True, exist_ok=True)
    ETAT.write_text(json.dumps(etat, ensure_ascii=False), encoding="utf-8")
    reste = c.execute("SELECT COUNT(*) FROM docs WHERE titre_fr IS NULL").fetchone()[0]
    print(f"traduction : MyMemory {etat['titres']} titres aujourd'hui ({etat['caracteres']} caractères), "
          f"traducteur local {etat.get('local_titres', 0)}, {reste} restent"
          + (f" ; MyMemory arrêté : {etat['arret']}" if etat["arret"] else "") + (f" ; local : {etat['local']}" if etat.get("local") else ""))
    return 0


if __name__ == "__main__":
    sys.exit(principal())

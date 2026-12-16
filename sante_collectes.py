"""Contrôle de santé des collectes (2026-12-04, décision de l'auteur).

Pourquoi : plusieurs collectes se terminaient « en succès » sans jamais rien écrire (API vide, quota coupé, site
injoignable), parfois depuis leur création, et personne ne le voyait. Ce contrôle regarde le RÉSULTAT, pas le code de
sortie : pour chaque collecte planifiée, ses fichiers du registre existent-ils, sont-ils non vides, et ont-ils été
modifiés récemment compte tenu de son rythme ?

Liste des collectes construite AUTOMATIQUEMENT, sans liste à tenir à la main :
  - workflows GitHub planifiés (« cron ») ou lancés par le planificateur de nuit (planificateur.COLLECTES) ;
  - tâches planifiées sur le serveur Oracle (serveur/crontab → serveur/taches/<nom>.sh, variable FICHIERS).
Fichiers d'une collecte : chemins registre/… de ses lignes « git add » (workflow) ou de FICHIERS (serveur).
Rythme : déduit du cron ou de la contrainte du planificateur (par défaut : quotidien).
Fraîcheur : date du dernier commit qui a modifié le fichier (une collecte qui ne change rien ne fait pas de commit :
d'où une marge de 2,5 rythmes, au moins 3 jours).

Collectes qui alimentent une brique ou une règle du bot (prévisions postées) : liste ALIMENTE_LE_BOT, signalées en tête.

Sortie : registre/sante-collectes.json ; affichée sur la page Metaculus (lecteur-local).
    python sante_collectes.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

SORTIE = Path("registre") / "sante-collectes.json"
WORKFLOWS = Path(".github") / "workflows"
CRONTAB = Path("serveur") / "crontab"
TACHES = Path("serveur") / "taches"

# Fichiers du registre lus par les briques et règles du bot (vérifié le 2026-12-04 en suivant le code : football_elo,
# tennis_elo, indicateurs_lents, banque_centrale, seuils_prix, comptes_cumules, traduction_regles, series_date,
# maintien_regle, recherche GDELT de nuit).
ALIMENTE_LE_BOT = {
    "registre/football": "Elo des sélections (football_elo_regle)",
    "registre/elo": "Elo du tennis (tennis_elo_regle)",
    "registre/fred.csv": "FRED (indicateurs_lents, banque_centrale_regle, seuils_prix, traduction_regles)",
    "registre/estat-tokyo-cpi.csv": "inflation de Tokyo (indicateurs_lents)",
    "registre/rougeole-cdc.csv": "rougeole (comptes_cumules)",
    "registre/sondages-questions.json": "sondages (traduction_regles, bras M)",
    "registre/series-publiques.csv": "séries publiques (series_date)",
    "registre/elections.csv": "élections (maintien_regle)",
    "registre/gdelt-bq-tournoi.json": "GDELT des questions ouvertes (recherche)",
}


# Fichiers dont les DONNÉES changent plus lentement que la collecte ne passe (une collecte quotidienne d'une série
# mensuelle ne fait de commit qu'une fois par mois) : rythme propre, en jours (premier bilan du serveur, 2026-12-04).
RYTHME_FICHIER = {
    "registre/gscpi.csv": 31,                          # 2026-12-14 : GSCPI mensuel (Fed de New York)
    "registre/fond-structurel.json": 31,               # 2026-12-16 : fond structurel (WGI, CPI), mensuel
    "registre/ilostat.csv": 7,                         # 2026-12-16 : chômage par pays (OIT), hebdomadaire
    "registre/estat-tokyo-cpi.csv": 31, "registre/estat-meta-tokyo.json": 31, "registre/estat-tableaux-tokyo.json": 31,
    "registre/rougeole-cdc.csv": 7, "registre/tennis-wiki": 14,  # 14 : trêve du tennis en fin d'année (13/12)
    "registre/acaps-risques.csv": 31,
    "registre/portwatch-reference.csv": 365, "registre/sanctions-couverture.txt": 31,
    "registre/radar-couverture.txt": 31, "registre/mise-au-point/resultats-entreprises.json": 31,
    "registre/gdelt-manifestations-semaines.csv": 7,
    "registre/radar-coupures.csv": 31,        # annotations de coupures : écrites seulement quand il y en a de nouvelles
    "registre/calendrier-consilium.csv": 7,   # flux RSS des réunions : nouvelles réunions annoncées chaque semaine
    # 2026-12-13 (liste de l'auteur, 22 h 05 : faux retards) : rythme réel des SOURCES, plus lent que celui des collectes
    "registre/calendrier-eurostat.csv": 7,            # calendrier Eurostat : réécrit chaque soir, change peu
    "registre/eia.csv": 7,                            # stocks EIA : publication hebdomadaire (mercredi)
    "registre/matieres": 31,                          # prix mensuels des matières premières
    "registre/prix-alimentaires.csv": 31,             # indices mensuels des prix alimentaires
    "registre/portwatch-detroits.csv": 7, "registre/portwatch-ports.csv": 7,   # FMI : mise à jour hebdomadaire, avec retard
    "registre/cartes": 31,                            # versions UCDP : mensuelles au mieux
    "registre/gdelt-dyades-carte.json": 7,            # gestes de la carte recalculés chaque semaine
    "registre/gdelt-chine-sanctions.csv": 7,          # jours avec sanctions chinoises seulement (tous les 1 à 3 jours)
    "registre/treves-journal.jsonl": 31,              # écrit seulement quand une alerte de trêve sort
}
# Fichiers écrits seulement par un mode lancé à la main (bancs) ou abandonnés : pas suivis.
NON_SUIVIS = {
    "registre/gdelt-bq-bancs.json", "registre/gdelt-bq-comptes.json", "registre/gdelt-bq-comptes-jeu.json",
    "registre/gdelt-bq-comptes-metaculus-2025.json", "registre/gdelt-dyades.json",   # figé pour le banc de réciprocité
    "registre/meteo-pluie.csv",          # remplacé par ERA5-Land (era5_pluie30) le 2026-12-04
    "registre/mecanique-issues.csv",     # vide tant qu'aucune question suivie n'est résolue
    "registre/meteo-points.csv",         # GHCN, simple repli : températures sur ERA5-Land depuis le 2026-12-04
    "registre/gjp-schema.json", "donnees/gjp-revisions/README.md", "donnees/gjp-revisions/data_dictionary.csv",
    "donnees/gjp-revisions/LICENSE.md", "donnees/gjp-revisions/CITATION.cff",   # 2026-12-13 : jeu GJP figé (publié une fois)
    "registre/webamon.csv",              # recherche par date refusée par l'index ; série = webamon-totaux.csv
}


def _rythme_cron(expr: str) -> float:
    """Jours entre deux passages, à peu près, d'après une expression cron à 5 champs."""
    mi, h, jm, mo, js = (expr.split() + ["*"] * 5)[:5]
    if jm not in ("*",) and not jm.startswith("*/"):
        return 30.0
    if js not in ("*",):
        n = len(js.split(","))
        return max(1.0, 7.0 / n) if "-" not in js else 1.0
    if jm.startswith("*/"):
        return float(jm[2:])
    if h.startswith("*/") or h == "*":
        return 1.0 / 24 * (int(h[2:]) if h.startswith("*/") else 1)
    return 1.0


_RYTHME_PLANIF = {None: 1.0, "apres_minuit": 1.0, "jours_ouvres": 1.0, "groupe_bancs": 1.0,
                  "lundi": 7.0, "mardi": 7.0, "premier_lundi": 31.0}


def _fichiers_workflow(texte: str) -> list[str]:
    """Chemins registre/… des lignes qui ajoutent des fichiers au dépôt (git add, boucles « for f in … »)."""
    out = []
    for ligne in texte.splitlines():
        if "git add" in ligne or re.search(r"for f in .*registre/", ligne) or re.search(r"-d registre/", ligne):
            out += re.findall(r"registre/[A-Za-z0-9_./*-]+", ligne)
    return sorted({p.rstrip(";") for p in out if "*" not in p and not p.endswith(".py")})


def collectes() -> list[dict]:
    """Collectes planifiées et leurs fichiers. Le serveur passe avant GitHub pour une même tâche."""
    vues: dict[str, dict] = {}
    if CRONTAB.exists():
        for ligne in CRONTAB.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*((?:\S+\s+){5})bash \S*serveur/tache\.sh (\w+)", ligne)
            if not m:
                continue
            nom, expr = m.group(2), m.group(1).strip()
            if nom == "sante_collectes":          # le contrôle ne se contrôle pas lui-même
                continue
            defn = TACHES / f"{nom}.sh"
            fic = re.search(r'^FICHIERS="([^"]*)"', defn.read_text(encoding="utf-8"), re.M) if defn.exists() else None
            vues[nom] = {"nom": nom, "lieu": "serveur", "rythme_jours": _rythme_cron(expr), "definition": str(defn),
                         "fichiers": sorted((fic.group(1) if fic else "").split())}
    try:
        import planificateur
        planif = {f.rsplit(".", 1)[0]: c for f, c in planificateur.COLLECTES}
    except Exception:
        planif = {}
    for f in sorted(WORKFLOWS.glob("*.y*ml")):
        nom = f.name.rsplit(".", 1)[0]
        if nom in vues:
            continue
        texte = f.read_text(encoding="utf-8")
        crons = re.findall(r'^\s*-\s*cron:\s*["\']([^"\']+)["\']', texte, re.M)
        if not crons and nom not in planif:
            continue
        fichiers = _fichiers_workflow(texte)
        if not fichiers:
            continue
        rythme = min(_rythme_cron(c) for c in crons) if crons else _RYTHME_PLANIF.get(planif.get(nom), 1.0)
        vues[nom] = {"nom": nom, "lieu": "github", "rythme_jours": rythme, "fichiers": fichiers, "definition": str(f)}
    return sorted(vues.values(), key=lambda c: c["nom"])


def dernier_commit(chemin: str) -> datetime | None:
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%cI", "--", chemin], capture_output=True, text=True, timeout=30)
        return datetime.fromisoformat(r.stdout.strip()) if r.stdout.strip() else None
    except Exception:
        return None


def ajoute_le(definition: str, chemin: str) -> datetime | None:
    """Date du commit qui a ajouté ce fichier à la définition de la tâche (premier commit dont le contenu le cite)."""
    try:
        r = subprocess.run(["git", "log", "--reverse", "--format=%cI", "-S", chemin, "--", definition],
                           capture_output=True, text=True, timeout=30)
        l = r.stdout.split()
        return datetime.fromisoformat(l[0]) if l else None
    except Exception:
        return None


def _non_vide(p: Path) -> bool:
    if p.is_dir():
        return any(x.is_file() and x.stat().st_size > 0 for x in p.rglob("*"))
    if not p.exists() or p.stat().st_size == 0:
        return False
    if p.suffix in (".csv", ".txt", ".jsonl"):
        with p.open(encoding="utf-8", errors="ignore") as fo:
            lignes = [l for _, l in zip(range(3), fo) if l.strip() and not l.startswith("#")]
        return len(lignes) >= 2 if p.suffix == ".csv" else len(lignes) >= 1
    return True


def evaluer(maintenant: datetime | None = None) -> dict:
    maintenant = maintenant or datetime.now(timezone.utc)
    resultat = []
    for c in collectes():
        c = {**c, "fichiers": [f for f in c["fichiers"] if f not in NON_SUIVIS]}
        if not c["fichiers"]:
            continue
        marge = max(3.0, 2.5 * c["rythme_jours"])
        details, pire = [], "ok"
        rang = {"ok": 0, "attente": 0, "retard": 1, "vide": 2, "absent": 3}
        releves_frais = any("releves" in f and Path(f).exists()
                            and (dernier_commit(f) or datetime.min.replace(tzinfo=timezone.utc))
                            >= maintenant - timedelta(days=marge) for f in c["fichiers"])
        for chemin in c["fichiers"]:
            p = Path(chemin)
            if not p.exists():
                # 2026-12-04 : un fichier ajouté à la tâche depuis moins d'un rythme (+ 1 jour) n'est pas en panne :
                # son premier passage n'a pas encore eu lieu (nouvelle collecte, ou tâche tout juste transférée).
                a = ajoute_le(c.get("definition", ""), chemin) if c.get("definition") else None
                nouveau = a is not None and maintenant - a <= timedelta(days=c["rythme_jours"] + 1)
                etat, age = ("attente" if nouveau else "absent"), None
            elif not _non_vide(p) and not (releves_frais and p.exists()):
                # un fichier d'événements réduit à son en-tête est normal si le relevé des passages est à jour
                # (ex. : aucun avion en code d'urgence depuis le début)
                etat, age = "vide", None
            else:
                d = dernier_commit(chemin)
                age = round((maintenant - d).total_seconds() / 86400, 1) if d else None
                marge_f = (max(marge, RYTHME_FICHIER[chemin] + max(3, 0.5 * RYTHME_FICHIER[chemin]))   # 2026-12-13 : 2,5 rythmes
                           if chemin in RYTHME_FICHIER else marge)                              # toléraient 77 j pour 31
                etat = "ok" if age is not None and age <= marge_f else "retard"
            details.append({"fichier": chemin, "etat": etat, "age_jours": age})
            if rang[etat] > rang[pire]:
                pire = etat
        # une collecte dont AU MOINS un fichier va bien n'est en panne que si tous ses fichiers vont mal
        # (beaucoup de collectes ont un fichier annexe optionnel : refus, relevés, états)
        if any(d["etat"] == "ok" for d in details) and pire != "ok":
            pire = "partiel"
        elif pire == "ok" and any(d["etat"] == "attente" for d in details) and not any(d["etat"] == "ok" for d in details):
            pire = "attente"                       # aucun fichier encore écrit, tous attendus au premier passage
        bot = sorted({v for k, v in ALIMENTE_LE_BOT.items() for d in details if d["fichier"].startswith(k)})
        resultat.append({**c, "etat": pire, "marge_jours": marge, "alimente_le_bot": bot, "fichiers": details})
    ordre = {"absent": 0, "vide": 1, "retard": 2, "partiel": 3, "attente": 4, "ok": 5}
    resultat.sort(key=lambda r: (not r["alimente_le_bot"], ordre[r["etat"]], r["nom"]))
    compte = {k: sum(r["etat"] == k for r in resultat) for k in ordre}
    alertes_bot = [r["nom"] for r in resultat if r["alimente_le_bot"] and r["etat"] not in ("ok", "partiel", "attente")]
    return {"date": maintenant.strftime("%Y-%m-%dT%H:%MZ"), "compte": compte, "alertes_bot": alertes_bot,
            "collectes": resultat, "serveur": serveur(maintenant)}


def serveur(maintenant: datetime) -> dict:
    """2026-12-04 : place disque du serveur (serveur/disque.py) et dernière sauvegarde Hugging Face
    (serveur/sauvegarde_hf.py), pour la ligne discrète de la page Metaculus."""
    out = {}
    for cle, f in (("disque", Path("registre") / "serveur-disque.json"), ("sauvegarde", Path("registre") / "sauvegarde-hf.json")):
        try:
            out[cle] = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            out[cle] = None
    s = out.get("sauvegarde") or {}
    try:
        age = (maintenant - datetime.strptime(s["date"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)).total_seconds() / 86400
    except Exception:
        age = None
    out["sauvegarde_age_jours"] = None if age is None else round(age, 1)
    d = out.get("disque") or {}
    out["alerte"] = bool(d.get("alerte")) or (s.get("etat") not in (None, "ok")) \
        or (s.get("etat") == "ok" and age is not None and age > 3)
    return out


def principal() -> int:
    r = evaluer()
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(r['collectes'])} collectes : " + ", ".join(f"{k} {v}" for k, v in r["compte"].items()))
    if r["alertes_bot"]:
        print(f"::warning::collectes qui alimentent le bot en panne ou en retard : {', '.join(r['alertes_bot'])}")
    for c in r["collectes"]:
        if c["etat"] != "ok":
            pb = "; ".join(f"{d['fichier']} {d['etat']}" + (f" ({d['age_jours']} j)" if d["age_jours"] else "")
                           for d in c["fichiers"] if d["etat"] != "ok")
            print(f"  {'[BOT] ' if c['alimente_le_bot'] else ''}{c['nom']} ({c['lieu']}, tous les {c['rythme_jours']:g} j) : "
                  f"{c['etat']} — {pb}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())

"""Notifications sur le téléphone (2026-12-07, accord de l'auteur à 8 h 22) : ntfy, application libre installée sur le
Samsung ; le serveur publie sur un « sujet » au nom secret (secret GitHub NTFY_SUJET, recopié par le workflow
d'installation dans ~/alphabet/secrets/env). Lancé toutes les 15 minutes par la crontab.

Deux sortes de messages :
1. le calendrier des rappels (serveur/rappels.txt, heure de Paris), chacun envoyé une seule fois ;
2. les alertes automatiques, une fois par jour au plus chacune tant que le problème dure :
   - sauvegarde Hugging Face de plus de 36 heures, ou en échec ;
   - disque du serveur au-dessus de 80 % ;
   - données sauvegardées au-dessus de 80 Go ;
   - dernier essai de restauration (lecteur-local, docs/restauration.json) en échec.
Le serveur public ntfy.sh voit passer le texte : messages NEUTRES seulement, jamais une donnée privée.
    uv run python serveur/notifications.py
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parent
RAPPELS = ICI / "rappels.txt"
ETAT = Path(os.environ.get("NOTIFICATIONS_ETAT") or Path.home() / "alphabet" / "notifications-envoyees.json")
PARIS = ZoneInfo("Europe/Paris")
SERVEUR_NTFY = os.environ.get("NTFY_SERVEUR", "https://ntfy.sh")
RESTAURATION = "https://raw.githubusercontent.com/Othman-Benbrahim/lecteur-local/main/docs/restauration.json"
ACTIONS_LECTEUR = "https://github.com/Othman-Benbrahim/lecteur-local/actions"
SEUIL_SAUVEGARDE_H = 36
SEUIL_DONNEES = 80e9


JOURS = {"lun": 0, "mar": 1, "mer": 2, "jeu": 3, "ven": 4, "sam": 5, "dim": 6}


def lire_rappels(texte: str, maintenant: datetime | None = None) -> list[dict]:
    """Une ligne par rappel (heure de Paris), « | » entre les champs, # = commentaire :
      AAAA-MM-JJ HH:MM | titre | lien facultatif          (une fois)
      chaque lun,jeu HH:MM | titre | lien facultatif      (chaque semaine ; seule l'occurrence du jour compte)"""
    maintenant = maintenant or datetime.now(timezone.utc)
    jour_paris = maintenant.astimezone(PARIS).date()
    out = []
    for l in texte.splitlines():
        l = l.strip()
        if not l or l.startswith("#"):
            continue
        p = [x.strip() for x in l.split("|")]
        try:
            if p[0].startswith("chaque "):
                jours, heure = p[0][7:].rsplit(" ", 1)
                if jour_paris.weekday() not in {JOURS[j.strip()[:3]] for j in jours.split(",")}:
                    continue
                quand = datetime.combine(jour_paris, datetime.strptime(heure, "%H:%M").time(), tzinfo=PARIS)
                p[0] = quand.strftime("%Y-%m-%d %H:%M")
            else:
                quand = datetime.strptime(p[0], "%Y-%m-%d %H:%M").replace(tzinfo=PARIS)
        except (ValueError, KeyError):
            continue
        if len(p) >= 2 and p[1]:
            out.append({"cle": f"rappel:{p[0]}:{p[1]}", "quand": quand, "titre": p[1], "lien": p[2] if len(p) > 2 else ""})
    return out


SEUIL_TELEPHONE_H = 30


def dernier_depot_telephone(depot: Path) -> datetime | None:
    import subprocess
    try:
        t = subprocess.run(["git", "-C", str(depot), "log", "-1", "--author=Téléphone", "--format=%ct"],
                           capture_output=True, text=True, timeout=30).stdout.strip()
        return datetime.fromtimestamp(int(t), timezone.utc) if t else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def alertes(maintenant: datetime, depot: Path = DEPOT, restauration: dict | None = None) -> list[dict]:
    out = []

    def lire(nom):
        try:
            return json.loads((depot / "registre" / nom).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
    s = lire("sauvegarde-hf.json")
    if s:
        try:
            age = (maintenant - datetime.strptime(s["date"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)).total_seconds() / 3600
        except (KeyError, ValueError):
            age = None
        if s.get("etat") != "ok" or age is None or age > SEUIL_SAUVEGARDE_H:
            out.append({"cle": "alerte:sauvegarde", "titre": "Sauvegarde du serveur : à vérifier",
                        "message": f"Dernière sauvegarde : {s.get('date', '?')} (état {s.get('etat', '?')})."})
        if (s.get("octets") or 0) > SEUIL_DONNEES:
            out.append({"cle": "alerte:volume", "titre": "Sauvegarde : plus de 80 Go",
                        "message": f"{s['octets'] / 1e9:.0f} Go sauvegardés : décider d'un nettoyage."})
    d = lire("serveur-disque.json")
    if d.get("alerte"):
        out.append({"cle": "alerte:disque", "titre": "Disque du serveur au-dessus de 80 %",
                    "message": f"{100 * d.get('part_utilisee', 0):.0f} % utilisés."})
    # 2026-12-10 (demande de l'auteur : « que cette situation ne se répète pas ») : Termux du téléphone vidé sans que
    # personne ne le voie. Le téléphone dépose chaque jour (briefs le matin, flux le soir) sous l'auteur git
    # « Téléphone (briefs) » ; plus rien depuis 30 heures → alerte, avec la page des commandes du téléphone.
    dernier = dernier_depot_telephone(depot)
    if dernier is not None and (maintenant - dernier).total_seconds() / 3600 > SEUIL_TELEPHONE_H:
        h = int((maintenant - dernier).total_seconds() // 3600)
        out.append({"cle": "alerte:telephone", "titre": "Le téléphone ne dépose plus rien",
                    "message": f"Dernier dépôt il y a {h} h ({dernier:%d/%m %H:%M} UTC). Vérifier Termux sur le téléphone.",
                    "lien": "https://othman-benbrahim.github.io/lecteur-local/tel.html"})
    if restauration and restauration.get("reussi") is False:
        out.append({"cle": f"alerte:restauration:{restauration.get('date', '')[:10]}", "titre": "Essai de restauration échoué",
                    "message": f"{restauration.get('echecs', '?')} vérification(s) en échec.", "lien": ACTIONS_LECTEUR})
    return out


def a_envoyer(maintenant: datetime, rappels: list[dict], alertes_: list[dict], deja: dict) -> list[dict]:
    """Rappels échus non envoyés (sauf ceux de plus de 3 jours : pas de rafale au démarrage) ; alertes pas encore
    envoyées dans les 24 dernières heures."""
    out = []
    for r in rappels:
        if r["quand"] <= maintenant and r["cle"] not in deja and maintenant - r["quand"] < timedelta(days=3):
            out.append({**r, "message": r["titre"], "titre": "Rappel", "priorite": 4})
    for a in alertes_:
        prec = deja.get(a["cle"])
        if not prec or maintenant - datetime.fromisoformat(prec) > timedelta(hours=24):
            out.append({**a, "priorite": 4})
    return out


def publier(sujet: str, n: dict) -> None:
    corps = {"topic": sujet, "title": n["titre"], "message": n.get("message") or n["titre"],
             "priority": n.get("priorite", 3), "tags": ["bell"] if n["cle"].startswith("rappel:") else ["warning"]}
    if n.get("lien"):
        corps["click"] = n["lien"]
    req = urllib.request.Request(SERVEUR_NTFY, data=json.dumps(corps).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        r.read()


def principal() -> int:
    sujet = os.environ.get("NTFY_SUJET", "").strip()
    if not sujet:
        print("NTFY_SUJET absent : rien envoyé")
        return 0
    maintenant = datetime.now(timezone.utc)
    try:
        deja = json.loads(ETAT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        deja = {}
    try:
        with urllib.request.urlopen(RESTAURATION, timeout=20) as r:
            restauration = json.loads(r.read().decode("utf-8"))
    except Exception:                                        # noqa: BLE001 — pas encore d'essai, ou GitHub injoignable
        restauration = None
    rappels = lire_rappels(RAPPELS.read_text(encoding="utf-8"), maintenant) if RAPPELS.exists() else []
    envoyes = 0
    for n in a_envoyer(maintenant, rappels, alertes(maintenant, restauration=restauration), deja):
        try:
            publier(sujet, n)
            deja[n["cle"]] = maintenant.isoformat()
            envoyes += 1
        except Exception as e:                               # noqa: BLE001
            print(f"envoi impossible ({type(e).__name__})")
    ETAT.parent.mkdir(parents=True, exist_ok=True)
    ETAT.write_text(json.dumps(deja, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{maintenant:%Y-%m-%d %H:%M}Z : {envoyes} notification(s)")
    return 0


if __name__ == "__main__":
    sys.exit(principal())

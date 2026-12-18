#!/usr/bin/env bash
# Score de nuit (2026-12-09, décision de l'auteur : « toutes les automatisations passent par le serveur ») : mêmes étapes
# que le workflow « Score du bot alphabet » (score_alphabet.yaml, devenu manuel). Lancé par serveur/tache.sh score_alphabet,
# dans le dépôt, clés chargées. Chaque étape secondaire peut échouer sans arrêter les autres (comme les « || true »).
set -uo pipefail
# listes validées et carte de lecteur-local (dépôt public, lecture seule), dans ./lecteur comme sur GitHub
rm -rf lecteur && git clone -q --depth 1 https://github.com/Othman-Benbrahim/lecteur-local lecteur || echo "lecteur-local injoignable"
if [ -f registre/journal-bot.jsonl ]; then
  METACULUS_TOKEN="${METACULUS_TOKEN_LECTURE:-${METACULUS_TOKEN:-}}" uv run python score_registre.py --metaculus --enregistrer \
    || echo "score : échec"
else
  echo "Registre vide : rien à scorer."
fi
uv run python couverture_numerique.py || true
uv run python choix_multiple_ancre.py || true
uv run python suivi_liens.py || true
uv run python cotes_ombre.py --suivi || true
uv run python sondes_etat.py || true
uv run python mise_au_point/lacunes_carte.py || true
uv run python mise_au_point/couverture_donnees.py || true
uv run python juge.py || true
uv run python angles_morts_briques.py || true   # 2026-12-18 : angles morts des briques (n° 1)
rm -f alarmes-nouvelles.txt
uv run python alarme_nuisance.py || true
if [ -s alarmes-nouvelles.txt ]; then
  # ticket (jeton de l'auteur, tickets de ce dépôt seulement) + notification ntfy au texte neutre
  uv run python - <<'PY' || echo "alarme : ticket ou notification non envoyés"
import json, os, sys, urllib.request
from datetime import date
sys.path.insert(0, "serveur")
corps = ("Alarme de nuisance (test séquentiel, e ≥ 20) : une étape fait perdre des points de façon nette.\n\n"
         + open("alarmes-nouvelles.txt", encoding="utf-8").read()
         + "\nDétail : registre/alarme-nuisance.json. Rien n'est coupé : à toi de décider.\n")
jeton = os.environ.get("VEILLE_JETON_GITHUB", "").strip()
try:
    req = urllib.request.Request(
        "https://api.github.com/repos/Othman-Benbrahim/metac-bot-template/issues", method="POST",
        data=json.dumps({"title": f"Alarme de nuisance du {date.today()}", "body": corps,
                         "assignees": ["Othman-Benbrahim"]}).encode(),
        headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {jeton}",
                 "Content-Type": "application/json", "User-Agent": "alphabet-situationnel"})
    if jeton:
        urllib.request.urlopen(req, timeout=60).read()
        print("ticket d'alarme ouvert")
except Exception as e:
    print(f"ticket d'alarme non ouvert ({type(e).__name__})")
sujet = os.environ.get("NTFY_SUJET", "").strip()
if sujet:
    import notifications
    notifications.publier(sujet, {"cle": "alarme", "titre": "Alarme de nuisance", "message": "Une étape du bot fait perdre des points : voir registre/alarme-nuisance.json.",
                                  "priorite": 4})
    print("notification envoyée")
PY
fi
rm -f alarmes-nouvelles.txt
if [ -f registre/journal-bot.jsonl ]; then
  uv run python pepiniere.py --enregistrer || true
  uv run python episodes.py --enregistrer || true
fi
rm -rf /tmp/chaine && git clone -q --depth 1 https://github.com/Othman-Benbrahim/alphabet-chaine /tmp/chaine || true
if [ -d /tmp/chaine/registre ]; then uv run python apprentissage_lambda.py --chaine /tmp/chaine/registre --enregistrer || true
else uv run python apprentissage_lambda.py --enregistrer || true; fi
rm -rf lecteur /tmp/chaine

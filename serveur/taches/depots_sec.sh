# 2026-12-08 (accord de l'auteur, 12 h 33) : dépôts SEC (introductions en Bourse, fusions, offres publiques) de la
# veille et des jours manqués, depuis l'index quotidien public d'EDGAR. Adresse de contact exigée par la SEC lue dans le
# secret SEC_CONTACT_EMAIL (déjà utilisé par collecte_edgar.py ; jamais dans le dépôt). Nom, type de document, date et
# lien seulement ; entrent dans l'index (espace « officiel ») au passage suivant de recherche_index.
# État privé : ~/alphabet/recherche/depots-sec.json.
COMMANDE="uv run python -u depots_sec.py"
FICHIERS=""
MESSAGE="dépôts SEC"
DUREE_MAX="10m"

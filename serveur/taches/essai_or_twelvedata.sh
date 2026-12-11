# 2026-12-11 (accord de l'auteur, 16 h 58, « à condition qu'on ne dépasse pas le quota ») : UN appel à Twelve Data pour
# l'or quotidien (XAU/USD) ; affiche seulement l'état, le nombre de jours et les dates extrêmes (aucun cours écrit :
# conditions de l'offre gratuite ; clé jamais affichée). Quota de l'offre : 8 appels par minute, 800 par jour.
COMMANDE="uv run python -c \"
import os, httpx
cle = os.environ.get('TWELVEDATA_API_KEY')
print('clé présente :', bool(cle))
r = httpx.get('https://api.twelvedata.com/time_series', params={'symbol': 'XAU/USD', 'interval': '1day', 'start_date': '2004-01-01', 'outputsize': 5000, 'order': 'ASC', 'apikey': cle}, timeout=60)
d = r.json(); v = d.get('values') or []
print('HTTP', r.status_code, '; état :', d.get('status'), '; message :', str(d.get('message', ''))[:200].replace(cle or '§', '***'))
print('jours :', len(v), '; du', v[0]['datetime'] if v else None, 'au', v[-1]['datetime'] if v else None)
\""
FICHIERS=""
MESSAGE="essai or Twelve Data"
DUREE_MAX="5m"

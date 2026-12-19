"""Politesse des collectes (bot 0.10.299) : identité claire, robots.txt respecté, aucun contournement.

Règles de l'auteur : respecter robots.txt, ne jamais contourner un blocage, sources publiques et institutionnelles,
aucune personne privée. Une source qui refuse est notée « refusée » dans le bilan de santé, jamais forcée.
"""
from __future__ import annotations

from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

UA = "alphabet-situationnel/0.10 (recherche non commerciale ; https://github.com/Othman-Benbrahim/metac-bot-template)"
_ROBOTS: dict[str, RobotFileParser | None] = {}
# 2026-11-25, 18 h 36 (décision de l'auteur, option « a ») : EXCEPTION DOCUMENTÉE. Le service de requêtes de Wikidata
# refuse les robots d'exploration dans son robots.txt, mais sa politique d'accès (wikidata.org/wiki/Wikidata:Data_access)
# le présente comme une interface pour les programmes : identité claire (UA ci-dessus), requêtes étroites, pas de rafale,
# respect des réponses 429 (Retry-After). Condition de l'auteur : « dans la mesure, petit à petit » → `pause_api`.
# 2026-12-03, 23 h 2x (décision de l'auteur, « exception documentée ») : même raisonnement pour Zenodo. Son robots.txt
# refuse /api/ aux robots d'exploration, mais l'API REST est documentée pour les programmes (developers.zenodo.org).
# Conditions : identité claire, quelques dépôts nommés à la main (collecte_zenodo.py), requêtes espacées, aucune rafale.
API_OFFICIELLES = {"https://query.wikidata.org": "Wikidata:Data_access (interface prévue pour les programmes)",
                   "https://zenodo.org": "API REST de Zenodo (developers.zenodo.org), dépôts nommés à la main seulement",
                   # 2026-12-04 (décision de l'auteur) : API en lecture seule de 4chan, documentée pour les programmes
                   # (github.com/4chan/4chan-API) ; robots.txt de a.4cdn.org refuse les robots d'exploration. Règles de
                   # l'API tenues dans collecte_pol.py : 1 requête/s au plus, If-Modified-Since, source citée.
                   "https://a.4cdn.org": "API officielle de 4chan (github.com/4chan/4chan-API), règles de l'API respectées",
                   # 2026-12-19, 15 h 41 (décision de l'auteur, « L'API avec une exception ») : robots.txt de
                   # export.arxiv.org refuse tout aux robots d'exploration ; l'API est documentée pour les programmes
                   # (info.arxiv.org/help/api). Conditions : identité claire, peu de requêtes, 10 s entre deux,
                   # Retry-After respecté (veille_articles.py, collecte_series_publiques.py).
                   # 2026-12-19, 18 h 47 (décision de l'auteur, « Oui ») : robots.txt de api.ukhsa-dashboard.data.gov.uk
                   # refuse tout ; l'API du tableau de bord de l'UKHSA est documentée pour les programmes, sans clé
                   # (ukhsa-dashboard.data.gov.uk/access-our-data). Chemin /alerts/ seulement (alertes santé-météo),
                   # requêtes rares (une par question), identité claire.
                   "https://api.ukhsa-dashboard.data.gov.uk/alerts/": "API de l'UKHSA, alertes santé-météo (chemin /alerts/ seulement)",
                   "https://export.arxiv.org/api/": "API d'arXiv (chemin /api/ seulement ; les flux RSS restent soumis au robots.txt) (info.arxiv.org/help/api), requêtes peu nombreuses et espacées"}
PAUSE_API = 10   # secondes entre deux requêtes à une interface officielle


def pause_api(reponse=None) -> None:
    """Attente entre deux requêtes ; sur une réponse 429, attend ce que demande Retry-After (au moins 60 s)."""
    import time
    if reponse is not None and getattr(reponse, "status_code", 0) == 429:
        try:
            time.sleep(max(60, int(reponse.headers.get("Retry-After", "60"))))
        except ValueError:
            time.sleep(60)
        return
    time.sleep(PAUSE_API)


def autorise(client, url: str) -> bool:
    """robots.txt du site lu une fois par passage ; absent ou illisible = autorisé (usage courant), refus explicite = non."""
    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base in API_OFFICIELLES or any(k.endswith("/") and url.startswith(k) for k in API_OFFICIELLES):
        return True                              # exception documentée (hôte entier, ou chemin quand la clé finit par /)
    if base not in _ROBOTS:
        try:
            r = client.get(base + "/robots.txt", headers={"User-Agent": UA}, timeout=20)
            if r.status_code >= 400:
                _ROBOTS[base] = None
            else:
                rp = RobotFileParser()
                # 2026-11-25 (cas d'intellinews.com : /feed lu à tort) : des lignes vides À L'INTÉRIEUR d'un groupe
                # font oublier à l'analyseur de Python le « User-agent » et donc les refus qui suivent ; une ligne
                # « Disallow: » vide ne doit rien changer (norme) mais peut devenir « tout autorisé ». On retire les
                # commentaires, les lignes vides et les « Disallow: » vides : les groupes restent séparés par « User-agent ».
                lignes = []
                for l in r.text.splitlines():
                    l = l.split("#", 1)[0].strip()
                    if l and l.lower().replace(" ", "") != "disallow:":
                        lignes.append(l)
                rp.parse(lignes)
                _ROBOTS[base] = rp
        except Exception:
            _ROBOTS[base] = None
    rp = _ROBOTS[base]
    return True if rp is None else rp.can_fetch(UA, url)

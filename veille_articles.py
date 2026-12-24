"""Veille d'articles, chaque jour depuis le 2026-11-14 (chaque semaine avant), SANS modèle (décision d'auteur du 2026-11-11).

Quatre sources :
  1. arXiv (API publique) : les articles soumis dans les derniers jours, dans les rubriques IA, langage,
     apprentissage, statistiques, économie et réseaux sociaux, qui contiennent au moins une expression [fort] ;
  2. DAIR.AI, « AI Papers of the Week » : la dernière semaine publiée (complément, articles les plus visibles) ;
  3. GitHub (API de recherche, 2026-11-14) : les dépôts créés dans la fenêtre, nom, description ou sujets ;
  4. Zenodo (API publique, 2026-11-14) : les dépôts publiés dans la fenêtre (rapports, livres, jeux de données).
  Les sources 3 et 4 viennent de la prospection LinkedIn du 2026-11-14 : presque tout ce qui y valait la peine
  renvoyait à un dépôt GitHub ou Zenodo, que l'on peut lire directement sans passer par LinkedIn.

Chaque article est noté sur son titre et son résumé : 3 points par expression [fort], 1 par expression [faible]
différente ; 2 si elle est dans le titre ; il est retenu à partir de 3 points. Les mots-clés sont dans veille/mots-cles.txt,
modifiable à la main. Les articles déjà signalés (veille/vus.json) ne reviennent pas.

Sortie : veille/semaine-<date>.md. Depuis le 2026-12-08 (demande de l'auteur : « passer par le serveur, car parfois GitHub
est capricieux »), lancée par le serveur Oracle (serveur/taches/veille_articles.sh) ; avec --ticket, le ticket GitHub assigné à l'auteur
(e-mail) comme avant ; avec --avis, une notification sur le téléphone serveur (ntfy). Le workflow GitHub reste en secours (manuel).
Rien n'entre dans le bot : c'est une liste de lecture, le tri reste humain.

Depuis le 2026-12-24 (accord de l'auteur, 10 h 43) : arXiv refusait (429) à 4 h 37 UTC dès la première requête les 23 et
24/12, alors qu'une requête à 9 h 41 passait en 0,45 s. La partie arXiv tourne donc à part en fin de matinée
(--arxiv-seul : veille/arxiv-attente.json) et entre dans le ticket du lendemain (--arxiv-differe), avec un jour de retard.

    python veille_articles.py [--jours 8] [--max 20] [--sans-arxiv] [--sans-dair] [--arxiv-seul | --arxiv-differe]
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ICI = Path(__file__).resolve().parent / "veille"
CATEGORIES = ["cs.AI", "cs.CL", "cs.LG", "cs.SI", "cs.CY", "stat.ML", "stat.ME", "stat.AP", "econ.EM", "econ.GN",
              "physics.soc-ph"]
ARXIV = "https://export.arxiv.org/api/query"
DAIR = "https://raw.githubusercontent.com/dair-ai/AI-Papers-of-the-Week/main/years/{annee}.md"
UA = {"User-Agent": "alphabet-bot-veille/1.0 (https://github.com/Othman-Benbrahim/metac-bot-template)"}
NS = {"a": "http://www.w3.org/2005/Atom"}


def lire_mots(f: Path = ICI / "mots-cles.txt") -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"fort": [], "faible": [], "malus": [], "exemption": []}
    section = None
    for ligne in f.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#"):
            continue
        m = re.fullmatch(r"\[(fort|faible|malus|exemption)\]", ligne)
        if m:
            section = m.group(1)
        elif section:
            out[section].append(ligne)
    return out


def motif(expr: str) -> re.Pattern:
    """« forecast* » : forecast, forecasting… ; les espaces acceptent aussi un tiret ; bornes de mot."""
    etoile = expr.endswith("*")
    e = r"[\s\-]*".join(re.escape(p) for p in re.split(r"[\s\-]+", expr.rstrip("*")) if p)
    return re.compile(rf"(?<![A-Za-z0-9]){e}{'[A-Za-z]*' if etoile else ''}(?![A-Za-z0-9])", re.I)


def noter(texte: str, mots: dict[str, list[str]], titre: str = "") -> tuple[int, list[str], list[str]]:
    """3 points par expression forte ; 1 par faible, 2 si elle est dans le titre (« Forecasting Scientific Progress
    with AI » : le titre dit le sujet mieux que le résumé)."""
    tout = f"{titre} {texte}"
    forts = [m for m in mots["fort"] if motif(m).search(tout)]
    faibles = [m for m in mots["faible"] if motif(m).search(tout)]
    s = 3 * len(forts) + sum(2 if titre and motif(m).search(titre) else 1 for m in faibles)
    malus = [m for m in mots.get("malus", []) if motif(m).search(tout)]
    if malus and not any(motif(m).search(tout) for m in mots.get("exemption", [])):
        s -= 4
        faibles = faibles + [f"malus : {malus[0]}"]
    return s, forts, faibles


TITRE_MAX = 300


def retenu(score: int) -> bool:
    return score >= 3


def _get(url: str, essais: int = 3) -> bytes:
    for i in range(essais):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except Exception:
            if i == essais - 1:
                raise
            time.sleep(5 * (i + 1))
    return b""


def requete_arxiv(exprs: list[str], debut: date, fin: date) -> str:
    """Une requête arXiv : (rubriques) AND (expressions, titre ou résumé) AND date de soumission."""
    cats = " OR ".join(f"cat:{c}" for c in CATEGORIES)
    termes = []
    for e in exprs:
        # arXiv racinise les mots mais pas les expressions entre guillemets : une expression de plusieurs mots est
        # cherchée mot à mot (rappel large) ; le tri local, lui, exige l'expression (précision)
        mots_ = re.split(r"[\s\-]+", e.rstrip("*"))
        if len(mots_) == 1 or min(len(m) for m in mots_) < 3:
            t = f'"{e.rstrip("*")}"' if len(mots_) > 1 else mots_[0]
            termes += [f"ti:{t}", f"abs:{t}"]
        else:
            termes += ["(" + " AND ".join(f"{c}:{m}" for m in mots_) + ")" for c in ("ti", "abs")]
    return (f"({cats}) AND ({' OR '.join(termes)}) AND "
            f"submittedDate:[{debut:%Y%m%d}0000 TO {fin:%Y%m%d}2359]")


def parser_atom(xml: bytes) -> list[dict]:
    out = []
    for e in ET.fromstring(xml).findall("a:entry", NS):
        ident = (e.findtext("a:id", "", NS) or "").rsplit("/abs/", 1)[-1]
        ident = re.sub(r"v\d+$", "", ident)
        out.append({"id": f"arxiv:{ident}", "titre": " ".join((e.findtext("a:title", "", NS) or "").split()),
                    "resume": " ".join((e.findtext("a:summary", "", NS) or "").split()),
                    "url": f"https://arxiv.org/abs/{ident}", "date": (e.findtext("a:published", "", NS) or "")[:10],
                    "source": "arXiv"})
    return out


# 2026-12-19 (décision de l'auteur, 15 h 41 : « L'API avec une exception ») : le robots.txt de export.arxiv.org refuse
# tout aux robots d'exploration ; l'API est documentée pour les programmes (info.arxiv.org/help/api). Exception
# documentée dans politesse.API_OFFICIELLES. Conditions : identité claire (UA), moins de requêtes (16 expressions par
# requête, 200 résultats au plus), 10 s entre deux requêtes, 429 respecté (Retry-After, au moins 60 s, un seul nouvel
# essai, puis arrêt d'arXiv pour la journée en gardant ce qui est déjà lu). Avant : 20 requêtes de 500 à 3 s, sans
# lecture du robots.txt (429 du serveur depuis le 17/12).
PAR_REQUETE_ARXIV = 16
MAX_RESULTATS_ARXIV = 200


def _get_arxiv(url: str, attendre=time.sleep) -> bytes:
    for essai in (1, 2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or essai == 2:
                raise
            try:
                attendre(max(60, int(e.headers.get("Retry-After") or 60)))
            except ValueError:
                attendre(60)
        except Exception:
            if essai == 2:
                raise
            attendre(10)
    return b""


def arxiv(mots: dict[str, list[str]], jours: int, attendre=time.sleep, lire=None) -> tuple[list[dict], str | None]:
    """(articles lus, erreur ou None) : une erreur arrête arXiv pour la journée sans perdre les lots déjà lus."""
    import politesse
    lire = lire or (lambda u: _get_arxiv(u, attendre))
    fin = date.today()
    debut = fin - timedelta(days=jours)
    vus, out, erreurs, echecs = set(), [], [], 0
    fortes = mots["fort"]
    if not politesse.autorise(None, ARXIV):    # exception documentée : vrai sans lire le robots.txt
        return out, "refusé par robots.txt"
    for n, i in enumerate(range(0, len(fortes), PAR_REQUETE_ARXIV)):
        if n:
            attendre(politesse.PAUSE_API)
        q = requete_arxiv(fortes[i:i + PAR_REQUETE_ARXIV], debut, fin)
        url = f"{ARXIV}?{urllib.parse.urlencode({'search_query': q, 'start': 0, 'max_results': MAX_RESULTATS_ARXIV, 'sortBy': 'submittedDate'})}"
        try:
            lot = parser_atom(lire(url))
            echecs = 0
        except urllib.error.HTTPError as e:
            if e.code == 429:                  # refus d'arXiv : arrêt pour la journée (exception documentée)
                return out, f"429 (lot {n + 1} ; {len(out)} articles gardés)"
            echecs += 1
            erreurs.append(f"lot {n + 1} : HTTP {e.code}")
            lot = []
        except Exception as e:
            # 2026-12-20 : délai dépassé la nuit du 19 au 20 (arXiv répondait en moins d'une seconde le matin) : un
            # lot en panne n'arrête plus tout ; deux pannes de suite arrêtent arXiv pour la journée
            echecs += 1
            erreurs.append(f"lot {n + 1} : {type(e).__name__}")
            lot = []
        if echecs >= 2:
            return out, f"{' ; '.join(erreurs)} ({len(out)} articles gardés)"
        if len(lot) >= MAX_RESULTATS_ARXIV:
            print(f"arXiv : lot {n + 1} plein ({len(lot)} résultats) : les plus anciens peuvent manquer", flush=True)
        for a in lot:
            if a["id"] not in vus:
                vus.add(a["id"])
                out.append(a)
    return out, (f"{' ; '.join(erreurs)} ({len(out)} articles gardés)" if erreurs else None)


GITHUB = "https://api.github.com/search/repositories"
ZENODO = "https://zenodo.org/api/records"


def _get_json(url: str, headers: dict | None = None) -> dict:
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            # 2026-11-24 : une requête refusée (4xx sauf 429) ne se réessaie pas ; avant, chaque lot Zenodo refusé coûtait
            # 30 s de pauses (13 lots : 6 à 7 minutes perdues par passage). Le motif du refus est gardé pour le journal.
            if 400 <= e.code < 500 and e.code != 429:
                try:
                    e.motif = e.read()[:300].decode("utf-8", "replace")
                except Exception:
                    e.motif = ""
                raise
            if i == 2:
                raise
            time.sleep(10 * (i + 1))
        except Exception:
            if i == 2:
                raise
            time.sleep(10 * (i + 1))
    return {}


def _termes(exprs: list[str]) -> list[str]:
    return [e.replace("*", "").strip() for e in exprs if len(e.replace("*", "").strip()) >= 4]   # « * » au milieu cassait Zenodo


def parser_github(d: dict) -> list[dict]:
    out = []
    for r in d.get("items") or []:
        out.append({"id": f"github:{r.get('full_name')}", "titre": r.get("full_name") or "",
                    "resume": " ".join(filter(None, [r.get("description") or "", " ".join(r.get("topics") or [])])),
                    "url": r.get("html_url") or "", "date": (r.get("created_at") or "")[:10],
                    "source": f"GitHub · ★{r.get('stargazers_count', 0)}"})
    return out


def github(mots: dict[str, list[str]], jours: int) -> list[dict]:
    """Dépôts créés dans la fenêtre. 5 expressions par requête (limite de l'API : 5 opérateurs OR) ; jeton facultatif
    (GITHUB_TOKEN dans le workflow : 30 requêtes par minute au lieu de 10)."""
    import os
    debut = (date.today() - timedelta(days=jours)).isoformat()
    h = {"Accept": "application/vnd.github+json"}
    jeton = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or os.environ.get("VEILLE_JETON_GITHUB")
    if jeton:
        h["Authorization"] = f"Bearer {jeton}"
    # 2026-12-08 : sans jeton (serveur Oracle), l'API de recherche n'accepte que 10 requêtes par minute
    pause = 2.5 if jeton else 6.5
    out, termes = [], _termes(mots["fort"])
    for i in range(0, len(termes), 5):
        q = " OR ".join(f'"{t}"' for t in termes[i:i + 5]) + f" in:name,description,topics created:>={debut}"
        out += parser_github(_get_json(f"{GITHUB}?{urllib.parse.urlencode({'q': q, 'per_page': 50, 'sort': 'updated'})}", h))
        time.sleep(pause)
    return out


def parser_zenodo(d: dict) -> list[dict]:
    out = []
    for r in (d.get("hits") or {}).get("hits") or []:
        m = r.get("metadata") or {}
        resume = re.sub(r"<[^>]+>", " ", m.get("description") or "")
        out.append({"id": f"zenodo:{r.get('id')}", "titre": m.get("title") or "", "resume": " ".join(resume.split()),
                    "url": (r.get("links") or {}).get("self_html") or f"https://zenodo.org/records/{r.get('id')}",
                    "date": (m.get("publication_date") or "")[:10],
                    "source": f"Zenodo · {(m.get('resource_type') or {}).get('title') or 'dépôt'}"})
    return out


def zenodo(mots: dict[str, list[str]], jours: int) -> list[dict]:
    debut = (date.today() - timedelta(days=jours)).isoformat()
    out, termes = [], _termes(mots["fort"])
    for i in range(0, len(termes), 8):
        q = "(" + " OR ".join(f'"{t}"' for t in termes[i:i + 8]) + f") AND publication_date:[{debut} TO *]"
        try:                                  # 2026-11-16 : un lot refusé (HTTP 400) ne fait plus tomber toute la source
            # 2026-11-24 : size 25, plafond de l'API Zenodo pour une requête sans jeton (50 : refus 400 de tous les lots)
            out += parser_zenodo(_get_json(f"{ZENODO}?{urllib.parse.urlencode({'q': q, 'size': 25, 'sort': 'newest'})}"))
        except Exception as e:
            print(f"Zenodo : lot {i // 8 + 1} refusé ({type(e).__name__}: {str(e)[:80]}) : {termes[i:i + 8]}"
                  + (f" ; réponse : {e.motif}" if getattr(e, "motif", "") else ""))
        time.sleep(1)
    return out


def parser_dair(md: str) -> tuple[str, list[dict]]:
    """La première section « ## Top AI Papers of the Week (…) » : une ligne de tableau par article."""
    m = re.search(r"^## (Top AI Papers of the Week[^\n]*)\n(.*?)(?=^## |\Z)", md, re.M | re.S)
    if not m:
        return "", []
    out = []
    for ligne in m.group(2).splitlines():
        if not re.match(r"\|\s*\d+\)", ligne):
            continue
        cellules = [c.strip() for c in ligne.strip().strip("|").split("|")]
        titre = re.search(r"\*\*(.+?)\*\*", cellules[0])
        liens = re.findall(r"\((https?://[^)\s]+)\)", " ".join(cellules[1:])) or re.findall(r"https?://\S+", cellules[0])
        papier = next((l for l in liens if "arxiv.org" in l), liens[0] if liens else "")
        ax = (re.search(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})", papier)
              or re.search(r"academy\.dair\.ai/papers/\S*?(\d{4}\.\d{4,5})$", papier))
        resume = re.sub(r"<br>|●", " ", cellules[0])
        out.append({"id": f"arxiv:{ax.group(1)}" if ax else f"dair:{titre.group(1) if titre else ligne[:60]}",
                    "titre": titre.group(1) if titre else ligne[:80], "resume": " ".join(resume.split()),
                    "url": papier, "date": "", "source": "DAIR.AI"})
    return m.group(1), out


def dair() -> tuple[str, list[dict]]:
    return parser_dair(_get(DAIR.format(annee=date.today().year)).decode("utf-8", "replace"))


def lire_exclus(f: Path | None = None) -> list[str]:
    """Titres exclus (veille/exclus.txt, un motif par ligne, insensible à la casse, # = commentaire). 2026-12-12, demande
    de l'auteur : « On vire voclab qui est du bruit » (chaque version Zenodo revenait sous un nouveau numéro)."""
    f = f or ICI / "exclus.txt"
    if not f.exists():
        return []
    return [x.strip().lower() for x in f.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]


def trier(articles: list[dict], mots: dict[str, list[str]], deja: set[str], n: int,
          exclus: list[str] | None = None) -> list[dict]:
    garde = {}
    exclus = lire_exclus() if exclus is None else exclus
    for a in articles:
        if a["id"] in deja:
            continue
        if any(x in a["titre"].lower() for x in exclus):
            continue
        if len(a["titre"]) > TITRE_MAX:                # 2026-11-25 : titre-fleuve = bourrage de mots-clés (Zenodo)
            continue
        s, forts, faibles = noter(a["resume"], mots, a["titre"])
        if not retenu(s):
            continue
        a = dict(a, score=s, forts=forts, faibles=faibles)
        if a["id"] not in garde or garde[a["id"]]["score"] < s:
            sources = {garde[a["id"]]["source"], a["source"]} if a["id"] in garde else {a["source"]}
            garde[a["id"]] = dict(a, source=" + ".join(sorted(sources)))
    return sorted(garde.values(), key=lambda a: (-a["score"], a["titre"]))[:n]


def rediger(retenus: list[dict], semaine_dair: str, erreurs: list[str], jours: int) -> str:
    l = [f"Nouveautés des {jours} derniers jours (arXiv, GitHub, Zenodo) et dernière semaine de DAIR.AI"
         f"{f' ({semaine_dair})' if semaine_dair else ''}, triées par mots-clés (`veille/mots-cles.txt`), sans modèle, "
         "déjà vues écartées. Transmets à Claude celles qui méritent une lecture.", ""]
    if erreurs:
        l += [f"> Source indisponible : {e}" for e in erreurs] + [""]
    if not retenus:
        l.append("Rien de retenu cette semaine.")
    for i, a in enumerate(retenus, 1):
        # 2026-12-08 (demande de l'auteur) : le lien en clair sur sa propre ligne, pour qu'il survive au copier-coller
        l += [f"**{i}. [{a['titre'][:200]}]({a['url']})** — {a['source']}{(' · ' + a['date']) if a['date'] else ''} · score {a['score']}",
              f"Lien : {a['url']}" if a.get("url") else "Lien : (aucun)",
              f"Mots : {', '.join(a['forts'] + a['faibles'])}", "",
              f"> {a['resume'][:420]}{'…' if len(a['resume']) > 420 else ''}", ""]
    return "\n".join(l)


F_ATTENTE = ICI / "arxiv-attente.json"


def lire_attente(f: Path | None = None) -> dict:
    f = f or F_ATTENTE
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def mettre_en_attente(lus: list[dict], err: str | None, f: Path | None = None) -> dict:
    """Relevé arXiv différé : s'ajoute aux articles pas encore passés dans un ticket (dédoublonnés par id). L'appelant
    ne passe que les articles déjà retenus par la note et pas encore signalés (fichier léger)."""
    f = f or F_ATTENTE
    d = lire_attente(f)
    garde = {a["id"]: a for a in d.get("articles", []) if isinstance(a, dict) and a.get("id")}
    for a in lus:
        garde.setdefault(a["id"], a)
    releves = (d.get("releves") or [])[-9:] + [{"le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                                               "lus": len(lus), "erreur": err}]
    d = {"articles": list(garde.values()), "releves": releves}
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return d


def prendre_attente(f: Path | None = None) -> tuple[list[dict], list[str]]:
    """(articles en attente, erreurs à signaler). Ne vide pas le fichier : vider_attente, une fois le ticket écrit."""
    f = f or F_ATTENTE
    d = lire_attente(f)
    rel = d.get("releves") or []
    if not rel:
        return [], ["arXiv (aucun relevé différé)"]
    arts = [a for a in d.get("articles", []) if isinstance(a, dict) and a.get("id")]
    erreurs = [f"arXiv (relevé du {r.get('le', '?')[:16]} : {r['erreur']})" for r in rel if r.get("erreur")]
    return arts, erreurs


def vider_attente(n: int, f: Path | None = None) -> None:
    f = f or F_ATTENTE
    f.write_text(json.dumps({"articles": [], "releves": [], "pris_le": datetime.now(timezone.utc).isoformat(
        timespec="minutes"), "pris": n}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--jours", type=int, default=2)
    p.add_argument("--max", type=int, default=12)
    p.add_argument("--sans-arxiv", action="store_true")
    p.add_argument("--sans-dair", action="store_true")
    p.add_argument("--sans-github", action="store_true")
    p.add_argument("--sans-zenodo", action="store_true")
    p.add_argument("--arxiv-seul", action="store_true", help="relevé arXiv seul, mis en attente (veille/arxiv-attente.json)")
    p.add_argument("--arxiv-differe", action="store_true", help="arXiv pris dans l'attente au lieu d'être interrogé")
    p.add_argument("--avis", action="store_true", help="notification ntfy (NTFY_SUJET) une fois le fichier écrit")
    p.add_argument("--ticket", action="store_true",
                   help="ouvre le ticket GitHub assigné à l'auteur (jeton VEILLE_JETON_GITHUB : tickets de ce dépôt seulement)")
    a = p.parse_args()
    mots = lire_mots()
    f_vus = ICI / "vus.json"
    deja = set(json.loads(f_vus.read_text(encoding="utf-8"))) if f_vus.is_file() else set()
    articles, erreurs, semaine = [], [], ""
    if a.arxiv_seul:
        lus, err = arxiv(mots, a.jours)
        n_lus = len(lus)
        lus = [x for x in lus if x["id"] not in deja and retenu(noter(x.get("resume", ""), mots, x.get("titre", ""))[0])]
        d = mettre_en_attente(lus, err)
        print(f"arXiv : {n_lus} articles lus, {len(lus)} retenus{f' ({err})' if err else ''} ; {len(d['articles'])} en attente")
        return 0
    differe = a.arxiv_differe and not a.sans_arxiv
    if differe:
        lus, errs = prendre_attente()
        articles += lus
        erreurs += errs
    elif not a.sans_arxiv:
        lus, err = arxiv(mots, a.jours)
        articles += lus
        if err:
            erreurs.append(f"arXiv ({err})")
    if not a.sans_dair:
        try:
            semaine, d = dair()
            articles += d
        except Exception as e:
            erreurs.append(f"DAIR.AI ({type(e).__name__}: {str(e)[:120]})")
    for nom, f, sans in (("GitHub", github, a.sans_github), ("Zenodo", zenodo, a.sans_zenodo)):
        if not sans:
            try:
                articles += f(mots, a.jours)
            except Exception as e:
                erreurs.append(f"{nom} ({type(e).__name__}: {str(e)[:120]})")
    retenus = trier(articles, mots, deja, a.max)
    texte = rediger(retenus, semaine, erreurs, a.jours)
    jour = datetime.now(timezone.utc).date().isoformat()
    (ICI / f"semaine-{jour}.md").write_text(texte + "\n", encoding="utf-8")
    f_vus.write_text(json.dumps(sorted(deja | {x["id"] for x in retenus}), ensure_ascii=False, indent=0) + "\n",
                     encoding="utf-8")
    if differe:                     # vidée seulement une fois la liste et vus.json écrits (relecture du 24/12)
        vider_attente(len(lus))
    print(f"{len(articles)} articles lus, {len(retenus)} retenus → veille/semaine-{jour}.md")
    if a.ticket:
        print(ouvrir_ticket(texte, jour, len(retenus)))
    if a.avis:
        print(aviser(len(retenus), jour, len(erreurs)))
    return 0


DEPOT_API = "https://api.github.com/repos/Othman-Benbrahim/metac-bot-template/issues"
AUTEUR = "Othman-Benbrahim"


def corps_ticket(texte: str, jour: str) -> str:
    """Un ticket est limité à 65 536 caractères (2026-11-25) : au-delà, début de la liste et lien vers le fichier."""
    if len(texte) <= 60000:
        return texte
    return texte[:58000] + f"\n\n… liste complète : {DEPOT}/semaine-{jour}.md\n"


def ouvrir_ticket(texte: str, jour: str, n: int) -> str:
    """2026-12-08 (choix de l'auteur) : sur le serveur, le ticket (et donc l'e-mail de GitHub) comme avant. Le jeton,
    créé par l'auteur, ne permet que les tickets de ce dépôt ; il n'est jamais écrit ni affiché."""
    import os
    jeton = os.environ.get("VEILLE_JETON_GITHUB", "").strip()
    if not n:
        return "Rien de retenu : pas de ticket."
    if not jeton:
        return "pas de ticket (VEILLE_JETON_GITHUB absent)"
    corps = json.dumps({"title": f"Veille du {jour}", "body": corps_ticket(texte, jour), "assignees": [AUTEUR]}).encode()
    req = urllib.request.Request(DEPOT_API, data=corps, method="POST", headers={
        **UA, "Accept": "application/vnd.github+json", "Authorization": f"Bearer {jeton}",
        "Content-Type": "application/json"})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return f"ticket ouvert (n° {json.loads(r.read()).get('number')})"
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500 and e.code != 429:
                return f"ticket refusé (HTTP {e.code})"
        except Exception:                                    # noqa: BLE001
            pass
        time.sleep(10 * (i + 1))
    return "ticket non ouvert après 3 essais"


DEPOT = "https://github.com/Othman-Benbrahim/metac-bot-template/blob/main/veille"


def avis(n: int, jour: str, erreurs: int) -> dict | None:
    """Texte neutre (le sujet ntfy est public ; la veille elle-même est publique dans le dépôt)."""
    if not n:
        return None
    pb = f" ({erreurs} source{'s' if erreurs > 1 else ''} indisponible{'s' if erreurs > 1 else ''})" if erreurs else ""
    return {"cle": f"rappel:veille:{jour}", "titre": f"Veille du {jour} : {n} article{'s' if n > 1 else ''}{pb}",
            "message": "Ouvre le fichier et transmets à Claude ceux qui méritent une lecture.",
            "lien": f"{DEPOT}/semaine-{jour}.md", "priorite": 3}


def aviser(n: int, jour: str, erreurs: int) -> str:
    import os
    import sys
    sujet = os.environ.get("NTFY_SUJET", "").strip()
    a = avis(n, jour, erreurs)
    if not sujet or a is None:
        return "pas de notification (rien de retenu ou NTFY_SUJET absent)"
    sys.path.insert(0, str(Path(__file__).resolve().parent / "serveur"))
    import notifications
    try:
        notifications.publier(sujet, a)
        return "notification envoyée"
    except Exception as e:                                   # noqa: BLE001 — la veille est faite, l'avis est accessoire
        return f"notification non envoyée ({type(e).__name__})"


if __name__ == "__main__":
    raise SystemExit(main())

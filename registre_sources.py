"""Registre des sources (étape 1 du moteur de faits, accord de l'auteur du 2026-12-01, 23 h 44).

Relève, sans aucun appel réseau, tous les domaines cités dans le registre du bot (recherches par question, flux RSS
collectés, signaux, bancs, dossiers) et les décrit : nombre de citations, questions distinctes où ils ont servi,
première et dernière date, origine (recherche / flux / signal / autre), catégorie par règle fixe.

    python registre_sources.py
Sorties : registre/sources/registre-sources.json, registre/sources/registre-sources.md

Ne garde que des noms de domaine et des comptes : jamais de texte d'article. Les lignes issues de Tavily sont
écartées (ses conditions interdisent de stocker ses résultats ou d'en faire une base). Les sites de marchés de prédiction et
de prévisions collectives sont marqués « exclu » (règle de l'auteur : jamais en entrée).
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

REG = Path("registre")
SORTIE = REG / "sources"
URL = re.compile(r"https?://[^\s\"'<>|\\)\]]+")
DATE = re.compile(r"20\d\d-\d\d-\d\d")

ORIGINES = {  # fichier (motif) → origine
    "trace-recherche-jugement": "recherche", "dossiers/": "recherche", "briefs-questions": "recherche",
    "veille-flux": "flux", "rss-": "flux", "signaux-faibles": "signal", "gdelt": "signal",
}
EXCLUS = ("polymarket.", "kalshi.", "manifold.markets", "metaculus.", "predictit.", "goodjudgment.", "gjopen.",
          "infer-pub.", "betfair.", "smarkets.", "oddschecker.")
CATEGORIES = [
    ("exclu", EXCLUS),
    ("données", ("fred.stlouisfed.org", "db.nomics.world", "finance.yahoo.com", "acleddata.com", "ourworldindata.org",
                 "wikidata.org", "data.", "ucdp.uu.se", "gdeltproject.org", "tradingeconomics.com", "coinmarketcap.",
                 "eia.gov", "bls.gov", "census.gov", "imf.org/en/data", "worldbank.org", "fao.org", "who.int/data")),
    ("encyclopédie", ("wikipedia.org", "britannica.com")),
    ("officiel", (".gov", ".gouv.", ".gob.", ".gc.ca", "europa.eu", ".int", "un.org", "imf.org", "bis.org", "oecd.org",
                  "ecb.europa.eu", "federalreserve.gov", "bankofengland.co.uk", "boj.or.jp", "rbi.org.in", ".mil",
                  "parliament.", "senate.", "congress.", "kremlin.ru", "elysee.fr", "whitehouse.gov")),
    ("agence", ("reuters.com", "apnews.com", "afp.com", "bloomberg.com", "xinhuanet.com", "tass.", "aa.com.tr",
                "efe.com", "ansa.it", "dpa", "kyodonews", "yna.co.kr", "pap.pl")),
    ("groupe de réflexion", ("brookings.edu", "csis.org", "rand.org", "carnegie", "atlanticcouncil.org",
                             "chathamhouse.org", "crisisgroup.org", "iiss.org", "sipri.org", "cfr.org", "ecfr.eu",
                             "ifri.org", "iris-france.org", "rusi.org", "understandingwar.org", "piie.com",
                             "bruegel.org", "csis", "stimson.org", "wilsoncenter.org", "lowyinstitute.org")),
    ("académique", ("doi.org", "arxiv.org", "ssrn.com", "nature.com", "sciencedirect.com", ".edu", ".ac.uk",
                    "springer.com", "wiley.com", "jstor.org", "nber.org", "researchgate.net", "pubmed", "medrxiv",
                    "biorxiv")),
    ("blog", ("substack.com", "medium.com", "blogspot.", "wordpress.com", "tumblr.com")),
    ("réseau social", ("x.com", "twitter.com", "reddit.com", "youtube.com", "facebook.com", "t.me", "telegram.",
                       "instagram.com", "tiktok.com", "linkedin.com", "bsky.app")),
]


def domaine(url: str) -> str:
    d = re.sub(r"^https?://", "", url).split("/", 1)[0].split(":", 1)[0].lower()
    return d[4:] if d.startswith("www.") else d


def categorie(dom: str, url: str = "") -> str:
    cible = "." + dom + "/" + (url.split(dom, 1)[-1] if url else "")
    for cat, motifs in CATEGORIES:
        if any(m in cible for m in motifs):
            return cat
    return "presse ou autre"


def origine(chemin: str) -> str:
    for motif, o in ORIGINES.items():
        if motif in chemin:
            return o
    return "autre"


def moteur_tavily(o) -> bool:
    """2026-12-01 : les conditions de Tavily (Search API Agreement, restrictions 1, 13, 15, 16) interdisent de stocker
    ses résultats, d'en faire une base ou de s'en servir pour bâtir un service : ses liens n'entrent pas au registre."""
    if not isinstance(o, dict):
        return False
    t = o.get("trace") if isinstance(o.get("trace"), dict) else {}
    return "tavily" in str(o.get("moteur") or t.get("moteur") or "").lower()


def texte_sans_tavily(chemin: Path, texte: str) -> str:
    if chemin.suffix != ".jsonl":
        return texte
    garde = []
    for l in texte.splitlines():
        try:
            if moteur_tavily(json.loads(l)):
                continue
        except Exception:
            pass
        garde.append(l)
    return "\n".join(garde)


def questions_par_url(chemin: Path) -> dict[str, set]:
    """Lignes JSON portant une question : URL → identifiants de question (recherches, bancs)."""
    out = defaultdict(set)
    if chemin.suffix != ".jsonl":
        return out
    for l in chemin.open(encoding="utf-8", errors="replace"):
        try:
            o = json.loads(l)
        except Exception:
            continue
        if moteur_tavily(o):
            continue
        q = o.get("question_id") if isinstance(o, dict) else None
        if q:
            for u in URL.findall(l):
                out[u].add(str(q))
    return out


def main() -> int:
    stats: dict[str, dict] = {}
    fichiers = [p for p in REG.rglob("*") if p.is_file() and p.suffix in (".json", ".jsonl", ".csv", ".md", ".txt")
                and SORTIE not in p.parents]
    # flux RSS déclarés dans la collecte (adresses seules)
    flux_collecte = set()
    try:
        import collecte_rss
        for v in getattr(collecte_rss, "FLUX", {}).values():
            for u in (v if isinstance(v, (list, tuple)) else [v]):
                if isinstance(u, str):
                    flux_collecte.add(domaine(u))
                elif isinstance(u, (list, tuple)):
                    flux_collecte.update(domaine(x) for x in u if isinstance(x, str) and x.startswith("http"))
    except Exception as e:
        print(f"⚠️  flux de collecte_rss non lus : {e}")
    for p in fichiers:
        try:
            texte = texte_sans_tavily(p, p.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        rel = str(p.relative_to(REG))
        o = origine(rel)
        qpu = questions_par_url(p)
        for u in URL.findall(texte):
            d = domaine(u)
            if not d or "." not in d or d.endswith(("github.com", "githubusercontent.com")):
                continue
            s = stats.setdefault(d, {"domaine": d, "citations": 0, "questions": set(), "origines": defaultdict(int),
                                     "fichiers": set(), "categorie": categorie(d, u), "dates": [], "exemple": u})
            s["citations"] += 1
            s["origines"][o] += 1
            s["fichiers"].add(rel.split("/")[0])
            s["questions"].update(qpu.get(u, ()))
        for d in {domaine(u) for u in URL.findall(texte)}:
            if d in stats:
                stats[d]["dates"].extend(DATE.findall(rel)[:1])
    lignes = []
    for d, s in stats.items():
        lignes.append({
            "domaine": d, "categorie": s["categorie"], "citations": s["citations"],
            "questions_distinctes": len(s["questions"]),
            "origines": dict(sorted(s["origines"].items(), key=lambda x: -x[1])),
            "fichiers": sorted(s["fichiers"])[:12], "nb_fichiers": len(s["fichiers"]),
            "flux_rss_collecte": d in flux_collecte, "exemple": s["exemple"][:300],
        })
    lignes.sort(key=lambda x: (-x["questions_distinctes"], -x["citations"]))
    SORTIE.mkdir(parents=True, exist_ok=True)
    meta = {"genere_le": datetime.now(timezone.utc).isoformat(timespec="minutes"), "domaines": len(lignes),
            "fichiers_lus": len(fichiers),
            "note": "comptes de citations dans le registre du bot ; aucun texte d'article ; « exclu » = marché ou "
                    "prévision collective, jamais en entrée"}
    (SORTIE / "registre-sources.json").write_text(json.dumps({"meta": meta, "sources": lignes}, ensure_ascii=False,
                                                             indent=1), encoding="utf-8")
    par_cat = defaultdict(int)
    for l in lignes:
        par_cat[l["categorie"]] += 1
    md = [f"# Registre des sources ({meta['genere_le'][:10]})", "",
          f"{len(lignes)} domaines cités dans {len(fichiers)} fichiers du registre. Classement : questions distinctes, "
          "puis citations.", "", "Par catégorie : " + ", ".join(f"{k} {v}" for k, v in
                                                                  sorted(par_cat.items(), key=lambda x: -x[1])), "",
          "| # | domaine | catégorie | questions | citations | origines | RSS déjà collecté |", "|---|---|---|---|---|---|---|"]
    for i, l in enumerate(lignes[:150], 1):
        o = ", ".join(f"{k} {v}" for k, v in l["origines"].items())
        md.append(f"| {i} | {l['domaine']} | {l['categorie']} | {l['questions_distinctes']} | {l['citations']} | {o} | "
                  f"{'oui' if l['flux_rss_collecte'] else ''} |")
    (SORTIE / "registre-sources.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"{len(lignes)} domaines ; " + ", ".join(f"{k} {v}" for k, v in sorted(par_cat.items(), key=lambda x: -x[1])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

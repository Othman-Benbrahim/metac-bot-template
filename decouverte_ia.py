"""Découverte de sources par une IA (2026-12-06, 9 h 53, accord de l'auteur).

Les termes propres aux questions Metaculus sont mal couverts par nos sources ; la recherche mécanique (Wikidata,
GDELT, associations de noms) en trouvait trop peu. Pour chaque question, un petit enquêteur :
1. L'IA PROPOSE jusqu'à 5 sources précises (site officiel d'un acteur, institution qui tranchera, régulateur, agence
   statistique, média spécialisé du sujet ou de la région, toute langue), chacune avec sa raison, et 2 recherches web.
2. KEENABLE exécute ces 2 recherches (rattrape ce que la mémoire de l'IA ne connaît pas) : les domaines qui reviennent
   le plus sont ajoutés aux candidats.
3. CONTRÔLES MÉCANIQUES inchangés (decouverte_sources) : site existant, robots.txt, flux lisible avec des titres
   récents, pas déjà suivi ni déjà proposé ou refusé, jamais un site de paris ou de prévisions de foule.
4. L'IA JUGE SUR PIÈCES : les 10 derniers titres de chaque flux (titres seuls, jetés après l'appel), note de 0 à 3
   « aide à trancher cette question ? » et une phrase. Proposée à partir de NOTE_MIN.
5. L'auteur décide sur sa page, comme avant.
Modèles, dans l'ordre, selon les clés présentes (décision de l'auteur : Azure tant que ses crédits durent, puis OVH,
puis Qwen de la passerelle, crédits gratuits ; plus de Gemini depuis le 2026-12-13) : DECOUVERTE_MODELES (liste séparée par des virgules) ou MODELES ci-dessous. Aucune clé dans le code.
Plafond : MAX_APPELS par passage.
"""
from __future__ import annotations

import json
import os
import re
from collections import Counter
from datetime import date, timedelta

NOTE_MIN = 2
MAX_IA, MAX_KEENABLE, MAX_CANDIDATS = 5, 4, 8
MAX_APPELS = 40
OVH_BASE = "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1"
MODELES = [("azure_ai/gpt-5-mini", "AZURE_AI_API_KEY"),
           ("ovh/gpt-oss-120b", "OVH_AI_ENDPOINTS_ACCESS_TOKEN"),
           # 2026-12-13 (demande de l'auteur, 5 h 46 : tout ce qui repose sur Azure doit basculer) : Haiku 5.5, crédits
           # Anthropic de l'auteur, en secours temporaire derrière Azure et OVH
           ("anthropic/claude-haiku-5-5", "ANTHROPIC_API_KEY"),
           # 2026-12-13, 21 h 15 (auteur : « ce sont des modèles payants, met Qwen en dernier (la version gratuite) ») :
           # plus de Gemini ; en dernier, Qwen de la passerelle de l'auteur (crédits gratuits Qwen)
           ("passerelle/qwen3.8:27b", "FANTASY_API_KEY")]
CLES = {"azure_ai/": "AZURE_AI_API_KEY", "ovh/": "OVH_AI_ENDPOINTS_ACCESS_TOKEN", "anthropic/": "ANTHROPIC_API_KEY",
        "gemini/": "GEMINI_API_KEY", "passerelle/": "FANTASY_API_KEY"}

REGLES = ("Tu aides à trouver des sources d'information qui publient un flux RSS ou Atom, utiles pour suivre une "
          "question de prévision jusqu'à son échéance. Règles : jamais de marché de paris, de site de prédiction, "
          "d'agrégateur de prévisions ou de cotes ; jamais Metaculus. Privilégie les sources primaires (site officiel "
          "des acteurs, institution ou source qui tranchera la question, régulateur, agence statistique, tribunal, "
          "parlement), puis les médias spécialisés du sujet ou de la région, dans n'importe quelle langue. Pas de "
          "grand média généraliste (Reuters, AP, BBC, CNN, Le Monde…) : ils sont déjà suivis. Réponds uniquement par "
          "un objet JSON.")


class Compteur:
    def __init__(self):
        self.appels, self.entree, self.sortie, self.modeles = 0, 0, 0, Counter()
        self.etapes = Counter()        # 2026-12-06, 11 h 46 (accord de l'auteur) : où tombent les candidats (nombres seuls)


def ordre_modeles(env=os.environ) -> list[str]:
    liste = [m.strip() for m in (env.get("DECOUVERTE_MODELES") or "").split(",") if m.strip()] or [m for m, _ in MODELES]
    return [m for m in liste if all(not m.startswith(p) or (env.get(k) or "").strip() for p, k in CLES.items())]


def _appel_litellm(modele: str, messages: list[dict], env=os.environ) -> tuple[str, int, int]:
    import litellm
    kw = {"timeout": 120, "max_tokens": 3000}
    if modele.startswith("azure_ai/"):
        import alphabet_modeles as am
        m, k = am.adapter(modele, {}, env)
        kw.update(k)
    elif modele.startswith("local/"):              # 2026-12-13 : modèles locaux du serveur (modeles_locaux.py)
        import modeles_locaux as ml
        m = "openai/" + modele.split("/", 1)[1]
        # relecture du 13/12 : une seule tentative (pas de relance pendant que le modèle travaille encore), réponse
        # bornée et JSON imposé (grammaire de llama-server) : un petit modèle qui boucle ne tourne pas 8 minutes
        kw.update(base_url=f"http://127.0.0.1:{ml.port(modele.split('/', 1)[1])}/v1", api_key="local", timeout=900,
                  max_retries=0, max_tokens=800, response_format={"type": "json_object"})
    elif modele.startswith("passerelle/"):        # passerelle compatible OpenAI de l'auteur (variable ALPHABET_API_BASE)
        m = "openai/" + modele.split("/", 1)[1]
        kw.update(base_url=env.get("ALPHABET_API_BASE") or env.get("OPENAI_API_BASE"),
                  api_key=env.get("FANTASY_API_KEY") or env.get("OPENAI_API_KEY"))
    elif modele.startswith("ovh/"):
        m = "openai/" + modele.split("/", 1)[1]
        kw.update(base_url=OVH_BASE, api_key=env.get("OVH_AI_ENDPOINTS_ACCESS_TOKEN"))
    else:
        m = modele
    if "gpt-5" in m or "gpt-oss" in m or m.startswith("anthropic/"):   # raisonnement : effort bas, sinon réponse vide
        kw.update(drop_params=True, reasoning_effort="low")
    r = litellm.completion(model=m, messages=messages, **kw)
    u = getattr(r, "usage", None)
    return r.choices[0].message.content or "", getattr(u, "prompt_tokens", 0) or 0, getattr(u, "completion_tokens", 0) or 0


def lire_json(t: str) -> dict | None:
    t = re.sub(r"(?s)<think>.*?</think>", "", t or "")
    m = re.search(r"(?s)\{.*\}", t)
    try:
        d = json.loads(m.group(0)) if m else None
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def demander(messages: list[dict], compteur: Compteur, appel=None, env=None) -> dict | None:
    """Premier modèle de la liste qui rend un JSON lisible ; None si aucun (ou plafond atteint)."""
    appel = appel or _appel_litellm
    env = os.environ if env is None else env
    for modele in ordre_modeles(env):
        if compteur.appels >= MAX_APPELS:
            return None
        compteur.appels += 1
        try:
            t, e, s = appel(modele, messages, env)
        except Exception as ex:
            compteur.modeles[f"{modele} : {type(ex).__name__}"] += 1
            continue
        compteur.entree += e
        compteur.sortie += s
        d = lire_json(t)
        if d is not None:
            compteur.modeles[modele] += 1
            return d
        compteur.modeles[f"{modele} : réponse illisible"] += 1
    return None


def proposer(q: dict, compteur: Compteur, appel=None, env=None) -> dict:
    """{"sources": [{site, type, pourquoi}], "recherches": [...]} (vide si aucune IA ne répond)."""
    texte = (f"Question : {q.get('titre', '')}\nÉchéance : {q.get('fin') or 'non précisée'}\n"
             f"Acteurs : {', '.join((q.get('acteurs') or [])[:6]) or 'non précisés'}\n"
             f"Source qui tranchera : {', '.join((q.get('sources') or [])[:3]) or 'non précisée'}\n\n"
             f"Donne jusqu'à {MAX_IA} sources (domaine du site) et 2 recherches web courtes pour en trouver d'autres. "
             'Format : {"sources": [{"site": "exemple.org", "type": "officiel|specialise|donnees", '
             '"pourquoi": "une phrase"}], "recherches": ["…", "…"]}')
    d = demander([{"role": "system", "content": REGLES}, {"role": "user", "content": texte}], compteur, appel, env) or {}
    sources = [s for s in d.get("sources") or [] if isinstance(s, dict) and s.get("site")][:MAX_IA]
    recherches = [str(r)[:200] for r in d.get("recherches") or [] if str(r).strip()][:2]
    return {"sources": sources, "recherches": recherches}


def juger(q: dict, candidats: list[dict], compteur: Compteur, appel=None, env=None) -> dict[str, dict]:
    """domaine → {"note": 0-3, "pourquoi": …} ; les titres ne servent qu'à cet appel."""
    if not candidats:
        return {}
    blocs = "\n\n".join(f"Site {i + 1} : {c['domaine']}\n" + "\n".join(f"- {a['titre'][:160]}" for a in c["arts"][:10])
                        for i, c in enumerate(candidats))
    texte = (f"Question : {q.get('titre', '')}\nÉchéance : {q.get('fin') or 'non précisée'}\n\n"
             f"Voici les derniers titres du flux de chaque site.\n\n{blocs}\n\n"
             "Pour chaque site, note de 0 à 3 : ce flux aidera-t-il à trancher cette question d'ici son échéance ? "
             "(0 = sans rapport, 1 = rapport lointain, 2 = utile, 3 = très utile ou source qui tranchera). "
             'Format : {"notes": [{"site": "exemple.org", "note": 2, "pourquoi": "une phrase"}]}')
    d = demander([{"role": "system", "content": REGLES}, {"role": "user", "content": texte}], compteur, appel, env) or {}
    out = {}
    for n in d.get("notes") or []:
        try:
            out[str(n.get("site", "")).lower().removeprefix("www.")] = {"note": max(0, min(3, int(n.get("note")))),
                                                                       "pourquoi": str(n.get("pourquoi") or "")[:300]}
        except (TypeError, ValueError, AttributeError):
            continue
    return out


def domaines_keenable(recherches: list[str], jour: str, chercher=None) -> list[str]:
    import keenable
    chercher = chercher or keenable.chercher
    compte = Counter()
    for r in recherches:
        for x in chercher(r, jour).get("resultats") or []:
            if x.get("domaine"):
                compte[x["domaine"]] += 1
    return [d for d, _ in compte.most_common(12)]


def candidats_question(client, q: dict, deja: set, auj: date, compteur: Compteur, appel=None, chercher=None,
                       trouver_flux=None, env=None) -> list[dict]:
    """Propositions (format de sources-proposees.json) pour une question."""
    import decouverte_sources as ds
    trouver_flux = trouver_flux or ds.trouver_flux
    p = proposer(q, compteur, appel, env)
    e = compteur.etapes
    pistes = [(s["site"], "IA", str(s.get("type") or ""), str(s.get("pourquoi") or "")[:300]) for s in p["sources"]]
    e["proposes_ia"] += len(pistes)
    lendemain = (auj + timedelta(days=1)).isoformat()
    pistes += [(d, "Keenable", "", "") for d in domaines_keenable(p["recherches"], lendemain, chercher)[:MAX_KEENABLE * 3]]
    candidats, vus, n_keen = [], set(), 0
    for site, origine, genre, raison in pistes:
        d = ds.domaine(str(site))
        if not d or "." not in d:
            e["illisibles"] += origine == "IA"
            continue
        if d in vus:
            continue
        if ds.INTERDITS.search(d):
            e["paris_ecartes"] += 1
            continue
        if d in deja:
            e[f"deja_suivis_{origine.lower()}"] += 1
            continue
        if origine == "Keenable":
            if n_keen >= MAX_KEENABLE:
                continue
            n_keen += 1
            e["proposes_keenable"] += 1
        vus.add(d)
        f = trouver_flux(client, d)
        if not f:
            e[f"sans_flux_{origine.lower()}"] += 1
            continue
        url, arts = f
        recents = [a for a in arts if (a.get("jour") or "") >= (auj - timedelta(days=60)).isoformat()]
        if not recents:
            e[f"sans_titre_recent_{origine.lower()}"] += 1
            continue
        candidats.append({"domaine": d, "flux": url, "arts": recents, "origine": origine, "genre": genre, "raison": raison})
        if len(candidats) >= MAX_CANDIDATS:
            break
    notes = juger(q, candidats, compteur, appel, env)
    out = []
    for c in candidats:
        n = notes.get(c["domaine"])
        e["juges"] += 1
        if not n:
            e["non_notes_par_ia"] += 1
            continue
        e[f"note_{n['note']}"] += 1
        if n["note"] < NOTE_MIN:
            continue
        pourquoi = f"IA {n['note']}/3 : {n['pourquoi']}" + (f" (proposée par l'IA : {c['raison']})" if c["raison"] else
                                                            " (trouvée par une recherche Keenable)")
        out.append({"id": c["domaine"], "domaine": c["domaine"], "flux": c["flux"], "pourquoi": pourquoi[:600],
                    "origine": c["origine"], "note_ia": n["note"], "question": q.get("titre", "")[:300],
                    "recents": len(c["arts"]), "parlants": None, "questions_couvertes": 1,
                    "exemples": [{"titre": a["titre"][:200], "lien": a.get("lien", ""), "jour": a.get("jour")}
                                 for a in c["arts"][:5]],
                    "date": auj.isoformat(), "statut": "proposee"})
    return out

"""Briefs standardisés (2026-11-25, demande de l'auteur à 12 h 38).

Chaîne : flux RSS choisis → filtre mécanique (un terme validé de la carte dans le titre) → page lue en mémoire (robots.txt
respecté, jamais écrite) → un modèle de langage remplit une grille fixe en JSON → contrôles par le code → brief Markdown
court (150 à 200 mots) dans briefs/<jour>/, et une ligne au journal briefs/journal.jsonl.

Le code fait le plus possible ; le modèle ne fait que reformuler et extraire :
- les compartiments candidats viennent des listes validées (routage de la carte), le modèle en choisit au plus deux ;
- chaque chiffre rendu par le modèle est cherché dans le texte de la source : retrouvé → « vérifié dans la source »,
  sinon → « chiffre non retrouvé dans la source » ;
- une origine citée autre que le média → « relayé (attribué à …) » ;
- un fait qui recopie 10 mots de suite de la source est retiré (pas de texte d'article conservé) ;
- les domaines de manipulation (domaines_manipulation.txt) sont écartés avant toute lecture.

Relais de modèles (ordre décidé par l'auteur le 2026-11-25) : OpenRouter (crédit jusqu'au 24 mai 2027), Gemini, Mistral,
Cerebras ; un fournisseur sans clé est sauté ; un échec passe au suivant. BRIEF_MODELES (liste séparée par des virgules)
remplace l'ordre par défaut.
    uv run python brief.py [--max 10] [--url https://… ...] [--sec]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI / "mise_au_point"))

import garde_fournisseurs  # noqa: E402  (2026-12-04 : fournisseurs coupés, plafond Mistral)

DOSSIER = ICI / "briefs"
JOURNAL = DOSSIER / "journal.jsonl"
# 2026-12-09 (essai préenregistré réussi, preenregistrements/brief-telephone.md ; décision de l'auteur à 17 h 46) : les
# articles choisis au-delà du plafond du serveur partent dans une file que le téléphone (Qwen3 14 B, lecteur-local
# telephone/brief_relais.py) traite la nuit, avec la même consigne et les mêmes contrôles ; il écrit dans ce journal.
FILE_TELEPHONE = DOSSIER / "file-telephone.json"
# flux de collecte_rss.FLUX, nombre maximal de briefs par famille et par passage. 2026-11-25, 13 h 01 (demande de
# l'auteur) : regards diversifiés pour limiter le biais occidental des premiers flux — Asie (Dawn, The Diplomat,
# Korea.net), Afrique (AllAfrica, presse burkinabè et marocaine de « presse »), voix citoyennes du monde entier (Global
# Voices), Amériques (InSight Crime), tech hors Occident (Rest of World). Les familles sont servies à tour de rôle.
FAMILLES = {"geopolitique_europe": 1, "moyen_orient": 2, "chine": 1, "russie": 1, "amerique_latine": 2, "asie": 1,
            "inde": 1, "afrique": 1, "voix_citoyennes": 1, "voix_etat": 1, "analyse": 1, "tech": 1, "crime": 1,
            "surveillance": 1, "defense": 1}   # 2026-11-25, 13 h 09 : zones ajoutées (sources validées par l'auteur)
# médias d'État : leurs faits ne sont jamais « vérifiés », seulement « affirmé par un média d'État »
MEDIAS_ETAT = {"tass.com": "TASS, agence d'État russe", "chinadaily.com.cn": "China Daily, quotidien d'État chinois",
               "xinhuanet.com": "Xinhua, agence d'État chinoise", "news.cn": "Xinhua, agence d'État chinoise"}
FLUX_PRESSE_SUD = ("burkina24.com", "lefaso", "hespress")   # flux de « presse » retenus pour les briefs (Afrique)
RELAIS = [("openrouter/openai/gpt-oss-120b", "OPENROUTER_API_KEY"),
          ("gemini/gemini-flash-latest", "GEMINI_API_KEY"),    # alias de Google vers le Flash courant
          ("mistral/mistral-small-latest", "MISTRAL_API_KEY"),
          ("cerebras/gpt-oss-120b", "CEREBRAS_API_KEY"),
          # 2026-12-05 (décision de l'auteur, 21 h 38) : Z.AI, GLM-4.7-Flash, gratuit en entrée et en sortie (format OpenAI).
          # Secours pour les briefs seulement (titres et textes publics), jamais pour la prévision postée. Compte sans
          # carte ni crédit : seuls les modèles gratuits peuvent répondre. Gratuité vue par l'auteur sur la grille de prix de
          # Z.AI le 5/12 (« Free » en entrée, cache et sortie). Limites et politique des données non publiées.
          ("zai/glm-4.7-flash", "ZAI_API_KEY"),
          ("zai/glm-4.5-flash", "ZAI_API_KEY"),   # gratuit aussi (grille de prix Z.AI, « Other Pricing », 5/12)
          # 2026-11-30 (décision de l'auteur, 16 h 51) : CCode (api.ccode.si, format OpenAI), dernier relais. Exploitant
          # non identifié sur le site : uniquement pour les briefs (textes publics), jamais pour la prévision postée.
          # Le plan gratuit refuse les appels hors de son application (403 plan_required) : il faut Starter ou Pro.
          ("ccode/deepseek-v4.1-flash", "CCODE_API_KEY")]
CCODE_BASE = "https://api.ccode.si/v1"
ZAI_BASE = "https://api.z.ai/api/paas/v4"
TEXTE_MAX = 12_000
MOTS_MAX_CHANGE = 45

CONSIGNE = """Tu rédiges un brief factuel et court en français à partir d'UN document. Règles strictes :
- N'utilise que le document fourni. Aucune connaissance extérieure, aucune supposition présentée comme un fait.
- Reformule toujours avec tes mots ; ne recopie jamais une phrase du document.
- Au plus 3 faits, les plus importants. Chaque fait : une phrase de 25 mots au plus.
- "chiffre" : le nombre exact tel qu'il apparaît dans le document (ex. "9 745", "37 %"), ou "" s'il n'y en a pas.
- "origine" : qui avance ce fait selon le document (une institution, une étude, une personne publique, ou le média lui-même).
- "ce_que_ca_change" : une ou deux phrases, 40 mots au plus, sur la portée du document, sans prédiction, ton neutre,
  sans superlatif ni jugement (pas de « révolutionne », « historique », « majeur ») ; dis ce que le document affirme, pas ce qui est vrai.
- "compartiments" : au plus 2 identifiants choisis UNIQUEMENT dans la liste fournie ; [] si aucun ne convient.
- "limites" : ce que le document ne dit pas ou ne prouve pas (1 ou 2 points courts).
Réponds par un objet JSON seul, sans texte autour :
{"titre": "...", "faits": [{"fait": "...", "chiffre": "...", "origine": "..."}], "ce_que_ca_change": "...",
 "compartiments": ["..."], "limites": ["..."]}"""


# ---------- entrées ----------

def items_flux(xml: bytes) -> list[dict]:
    racine = ET.fromstring(xml)
    ns = lambda t: t.split("}", 1)[-1]
    out = []
    for e in racine.iter():
        if ns(e.tag) not in ("item", "entry"):
            continue
        c = {}
        for f in e:
            t = ns(f.tag)
            if t == "link" and f.get("href"):
                c.setdefault("link", f.get("href"))
            elif f.text:
                c.setdefault(t, f.text.strip())
        lien = c.get("link", "")
        if lien:
            out.append({"url": lien, "titre": html.unescape(re.sub(r"<[^>]+>", " ", c.get("title", ""))).strip(),
                        "resume": html.unescape(re.sub(r"<[^>]+>", " ", c.get("description") or c.get("summary") or "")).strip(),
                        "date": c.get("pubDate") or c.get("published") or c.get("updated") or ""})
    return out


def date_iso(brut: str) -> str | None:
    """Date de publication du flux (RFC 822 ou ISO 8601) en AAAA-MM-JJ ; None si illisible (2026-11-29)."""
    if not brut:
        return None
    from email.utils import parsedate_to_datetime
    try:
        return parsedate_to_datetime(brut).date().isoformat()
    except (TypeError, ValueError, IndexError):
        pass
    try:
        return dt.datetime.fromisoformat(brut.strip().replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        m = re.match(r"(\d{4}-\d{2}-\d{2})", brut.strip())
        return m.group(1) if m else None


FRAICHEUR_JOURS = 3   # 2026-11-29 (décision de l'auteur, 21 h 58) : Metaculus se joue sur les faits récents


def trop_ancien(brut: str, aujourdhui: str) -> bool:
    """Article publié plus de FRAICHEUR_JOURS avant le jour de traitement : écarté du choix des briefs (il reste dans le
    puits). Sans date lisible, l'article est gardé."""
    d = date_iso(brut)
    try:
        return bool(d) and (dt.date.fromisoformat(aujourdhui) - dt.date.fromisoformat(d)).days > FRAICHEUR_JOURS
    except ValueError:            # date de flux impossible (ex. 2026-11-31) : article gardé, le passage continue
        return False


def texte_page(brut: str) -> str:
    t = re.sub(r"(?is)<(script|style|nav|header|footer|aside|form)[^>]*>.*?</\1>", " ", brut)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()[:TEXTE_MAX]


# ---------- filtre et compartiments (mécanique) ----------

def candidats(texte: str, routage=None) -> list[str]:
    if routage is None:
        import lecture_mecanique as lm
        routage = lm.routage()[0]
    vus = []
    for motif, comps in routage:
        if motif.search(texte):
            for c in sorted(comps):
                if c not in vus:
                    vus.append(c)
    return vus[:25]


# ---------- priorité (2026-11-25, décision de l'auteur à 13 h 16) ----------
# Score calculé par le code sur le titre (et le résumé du flux) :
#   mot déclencheur validé (type de bascule)                     +2
#   + entité validée ou pays du registre dans le même texte     +3
#   compartiment candidat partagé avec une question ouverte      +3
# Un déclencheur marqué « seulement associé à une entité » ne compte qu'avec une entité. Une entité seule ne compte pas.
# Seules les lignes validées (« + ») de listes/declencheurs-proposes.txt et listes/entites-prioritaires-proposees.txt
# sont actives. Sélection : la meilleure de chaque famille d'abord (diversité), puis les meilleurs scores.

def _liste_validee(nom: str) -> list[tuple[list[str], str]]:
    import lecture_mecanique as lm
    f = lm.LISTES / nom
    if not f.exists():
        return []
    out = []
    for l in f.read_text(encoding="utf-8").splitlines():
        p = [x.strip() for x in l.split("|")]
        if len(p) >= 3 and p[0] == "+":
            out.append(([t.strip() for t in p[1].split("/") if t.strip()], " ".join(p[2:])))
    return out


def _motifs(variantes: list[str]):
    return re.compile(r"(?<![\w-])(" + "|".join(re.escape(v) for v in sorted(variantes, key=len, reverse=True)) + r")(?![\w-])", re.I)


def priorites(routage_pays=None) -> dict:
    dec = [(_motifs(v), "seulement associé" in r) for v, r in _liste_validee("declencheurs-proposes.txt")]
    ent = [_motifs(v) for v, _ in _liste_validee("entites-prioritaires-proposees.txt")]
    # 2026-11-25 (sources validées par l'auteur à 13 h 20) : entités mises à jour chaque semaine (collecte_entites.py :
    # CIA World Leaders via OpenSanctions, Wikidata) ; regroupées en motifs de 300 noms pour rester rapides
    f_ent = ICI / "registre" / "entites" / "entites.csv"
    if f_ent.exists():
        import csv as _csv
        with f_ent.open(encoding="utf-8") as h:
            noms = [v for r in _csv.DictReader(h) for v in r["variantes"].split("/") if len(v) >= 4]
        ent += [_motifs(noms[i:i + 300]) for i in range(0, len(noms), 300)]
    if routage_pays is None:
        import lecture_mecanique as lm
        routage_pays = [m for m, _ in lm.routage()[1]]
    ouvertes = set()
    f = ICI / "registre" / "briefs-questions.json"
    try:
        import dossier_interne as di
        import briefs_questions as bq
        for q in bq.questions_ouvertes(dt.date.today().isoformat()).values():
            ouvertes |= di.rattachement(q["titre"])[0]
    except Exception:
        pass
    return {"dec": dec, "ent": ent, "pays": routage_pays, "ouvertes": ouvertes}


def score(texte: str, comps: list[str], P: dict) -> int:
    entite = any(m.search(texte) for m in P["ent"]) or any(m.search(texte) for m in P["pays"])
    s = 0
    for m, seulement_entite in P["dec"]:
        if m.search(texte) and (entite or not seulement_entite):
            s = max(s, 2 + (3 if entite else 0))
    if set(comps) & P["ouvertes"]:
        s += 3
    return s


def choisir(files: dict[str, list[dict]], plafond: int) -> list[dict]:
    """La meilleure de chaque famille d'abord, puis les meilleurs scores toutes familles confondues."""
    for v in files.values():
        v.sort(key=lambda x: -x.get("score", 0))
    choisis = [v.pop(0) for v in files.values() if v]
    choisis.sort(key=lambda x: -x.get("score", 0))
    reste = sorted((x for v in files.values() for x in v), key=lambda x: -x.get("score", 0))
    return (choisis + reste)[:plafond]


def noms_compartiments() -> dict[str, str]:
    import ecosystemes as e
    out = {}
    for theme, fiche in e.charger(ICI / "ecosystemes").items():
        for c in fiche.get("compartiments") or []:
            out[f"{theme}:{c['id']}"] = c.get("nom", "")
    return out


# ---------- modèle (relais) ----------

P_PAYS: list = []        # motifs des noms de pays de la carte (lecture_mecanique.routage), posés par principal()
ESSAIS: list[str] = []   # échecs des fournisseurs précédents pour le dernier appel (écrits au journal)


def appeler(messages: list[dict], relais=None, appel=None) -> tuple[str, str]:
    """Rend (texte, modèle utilisé). appel(model, messages) est injectable pour les tests."""
    if appel is None:
        import litellm

        def appel(m, msgs):
            # gpt-oss est un modèle à raisonnement : ses jetons de réflexion comptent dans max_tokens ; trop bas, la
            # réponse sort vide sur un texte long (premier passage du 2026-11-25). Effort bas et marge large.
            extra = {"reasoning": {"effort": "low"}} if m.startswith("openrouter/") else {}
            if m.startswith(("ccode/", "zai/")):        # passerelles au format OpenAI
                base, cle = (CCODE_BASE, "CCODE_API_KEY") if m.startswith("ccode/") else (ZAI_BASE, "ZAI_API_KEY")
                r = litellm.completion(model="openai/" + m.split("/", 1)[1], messages=msgs, temperature=0.2,
                                       max_tokens=4000, timeout=120, api_base=base, api_key=os.environ.get(cle))
                return r.choices[0].message.content or ""
            r = litellm.completion(model=m, messages=msgs, temperature=0.2, max_tokens=4000, timeout=120,
                                   **({"extra_body": extra} if extra else {}))
            if garde_fournisseurs.mistral_direct(m):     # 2026-12-04 : plafond mensuel de l'API Mistral
                try:
                    c = litellm.completion_cost(completion_response=r)
                except Exception:
                    c = 0
                u = getattr(r, "usage", None)
                garde_fournisseurs.noter_mistral(garde_fournisseurs.cout_prudent(
                    c, getattr(u, "prompt_tokens", 0) or 0, getattr(u, "completion_tokens", 0) or 0))
            return r.choices[0].message.content or ""
    ordre = relais or [(m.strip(), None) for m in os.environ.get("BRIEF_MODELES", "").split(",") if m.strip()] or RELAIS
    erreurs = []
    for modele, cle in ordre:
        if cle and not os.environ.get(cle):
            erreurs.append(f"{modele}: clé {cle} absente")
            continue
        ok, raison = garde_fournisseurs.autorise(modele)  # 2026-12-04 : OpenRouter coupé, Mistral plafonné
        if not ok:
            erreurs.append(f"{modele}: {raison}")
            continue
        try:
            t = appel(modele, messages)
            if extraire_json(t) is not None:
                ESSAIS[:] = erreurs
                return t, modele
            erreurs.append(f"{modele}: réponse non JSON")
        except Exception as ex:                                  # quota, réseau, modèle retiré : on passe au suivant
            erreurs.append(f"{modele}: {type(ex).__name__}: {str(ex)[:120]}")
    raise RuntimeError(" ; ".join(erreurs))


def extraire_json(t: str) -> dict | None:
    t = re.sub(r"(?s)<think>.*?</think>", "", t or "")
    m = re.search(r"(?s)\{.*\}", t)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, dict) and isinstance(d.get("faits", []), list) else None


# ---------- contrôles par le code ----------

def _norm_nombre(s: str) -> str:
    return re.sub(r"[\s  ,.]", "", s)


def chiffre_present(chiffre: str, texte: str) -> bool:
    nums = re.findall(r"\d[\d\s  .,]*\d|\d", chiffre or "")
    if not nums:
        return True
    plat = _norm_nombre(texte)
    return all(_norm_nombre(n) in plat for n in nums)


def recopie(fait: str, texte: str, n: int = 10) -> bool:
    m = re.findall(r"\w+", fait.lower())
    plat = " ".join(re.findall(r"\w+", texte.lower()))
    return any(" ".join(m[i:i + n]) in plat for i in range(0, max(0, len(m) - n + 1)))


def _plat(t: str) -> str:
    import unicodedata
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode())


def _meme_media(origine: str, media: str) -> bool:
    """« Le Grand Continent » = legrandcontinent.eu ; « Atlantic Council » = atlanticcouncil.org ; « le média » aussi."""
    o, m = _plat(origine), _plat(media.split(".")[0])
    return o in ("lemedia", "ledocument", "media", "document", "auteur", "lauteur") or (len(m) >= 4 and (m in o or o.removeprefix("le").removeprefix("la") in m))


def controler(d: dict, texte: str, media: str, permis: list[str], page_lue: bool = True) -> dict:
    faits = []
    for f in (d.get("faits") or [])[:3]:
        fait = str(f.get("fait", "")).strip()
        if not fait or recopie(fait, texte):
            continue
        chiffre, origine = str(f.get("chiffre", "")).strip(), str(f.get("origine", "")).strip()
        if chiffre and not chiffre_present(chiffre, texte):
            statut = "chiffre non retrouvé dans la source"
        elif media in MEDIAS_ETAT:
            statut = f"affirmé par un média d'État ({MEDIAS_ETAT[media]})"
        elif origine and not _meme_media(origine, media):
            statut = f"relayé (attribué à {origine})"
        else:
            statut = "vérifié dans la source" if page_lue else "affirmé par le média (résumé du flux)"
        faits.append({"fait": fait, "chiffre": chiffre, "origine": origine, "statut": statut})
    change = " ".join(str(d.get("ce_que_ca_change", "")).split()[:MOTS_MAX_CHANGE])
    comps = [c for c in (d.get("compartiments") or []) if c in permis][:2]
    limites = [str(x).strip() for x in (d.get("limites") or []) if str(x).strip()][:2]
    return {"titre": str(d.get("titre", "")).strip(), "faits": faits, "ce_que_ca_change": change,
            "compartiments": comps, "limites": limites}


# ---------- rendu ----------

def rendre(b: dict, url: str, media: str, classe: str, date: str, modele: str, page_lue: bool, noms: dict) -> str:
    l = [f"# {b['titre'] or 'Sans titre'}", "",
         f"Source : {media} ({classe}) · {date} · {url}"]
    if b["compartiments"]:
        l.append("Carte : " + ", ".join(f"{c} ({noms.get(c, '')})" for c in b["compartiments"]))
    l += ["", "## Faits"]
    l += [f"- {f['fait']}" + (f" — {f['chiffre']}" if f["chiffre"] else "") + f" — *{f['statut']}*" for f in b["faits"]] or ["- aucun fait retenu"]
    l += ["", "## Ce que ça change", b["ce_que_ca_change"] or "—", "", "## Limites"]
    l += [f"- {x}" for x in b["limites"]] or ["- non précisées"]
    if not page_lue:
        l.append("- page non lue (robots.txt ou accès refusé) : brief fait sur le résumé du flux seulement")
    l += ["", f"*Brief automatique, modèle {modele} ; chiffres contrôlés par le code, pas de prédiction.*", ""]
    return "\n".join(l)


# ---------- principal ----------

def deja_traites() -> set[str]:
    if not JOURNAL.exists():
        return set()
    return {json.loads(l)["url"] for l in JOURNAL.read_text(encoding="utf-8").splitlines() if l.strip()}


def traiter(item: dict, routage, noms: dict, aujourdhui: str, appel=None, lecteur=None, relais=None) -> dict:
    import sources_preuve as sp
    url, media = item["url"], sp.domaine(item["url"])
    if media in sp.domaines_manipulation():
        return {"url": url, "statut": "domaine_de_manipulation"}
    perm = candidats(item["titre"] + " " + item.get("resume", ""), routage)
    if not perm:
        return {"url": url, "statut": "filtre_aucun_terme"}
    brut = (lecteur or sp.lire_page)(url)
    page_lue = brut is not None
    texte = texte_page(brut) if page_lue else f"{item['titre']}. {item.get('resume', '')}"
    liste = "\n".join(f"- {c} : {noms.get(c, '')}" for c in perm)
    msgs = [{"role": "system", "content": CONSIGNE},
            {"role": "user", "content": f"Média : {media}\nTitre : {item['titre']}\nCompartiments permis :\n{liste}\n\nDocument :\n{texte}"}]
    try:
        rep, modele = appeler(msgs, relais=relais, appel=appel)
    except RuntimeError as ex:
        return {"url": url, "statut": "echec_relais", "erreur": str(ex)[:500]}
    b = controler(extraire_json(rep), texte, media, perm, page_lue)
    md = rendre(b, url, media, sp.classe(url, item["titre"]), aujourdhui, modele, page_lue, noms)
    jour = DOSSIER / aujourdhui
    jour.mkdir(parents=True, exist_ok=True)
    import unicodedata
    base = unicodedata.normalize("NFKD", (b["titre"] or item["titre"]).lower()).encode("ascii", "ignore").decode()
    nom = re.sub(r"[^a-z0-9]+", "-", base)[:60].strip("-") or hashlib.sha1(url.encode()).hexdigest()[:10]
    (jour / f"{nom}.md").write_text(md, encoding="utf-8")
    # 2026-11-25 : pays du brief (noms de pays de la carte et villes GeoNames), en ISO2, pour la vue des entités
    import villes_pays as vp
    texte_b = " ".join([item["titre"], item.get("resume", ""), b["titre"]] + [f["fait"] for f in b["faits"]])
    iso2 = {v[1]: v[0] for v in vp.table().values()}
    pays_b = vp.pays(texte_b) | {iso2[i] for m, i in (P_PAYS or []) if m.search(texte_b) and i in iso2}
    # le journal garde le brief structuré : la page « briefs » de la carte (lecteur-local, carte/briefs.py) le lit
    return {"url": url, "statut": "ok", "fichier": f"{aujourdhui}/{nom}.md", "modele": modele, "page_lue": page_lue,
            "media": media, "classe": sp.classe(url, item["titre"]), "titre_source": item["titre"],
            "brief": b, "compartiments": b["compartiments"], "mots": len(md.split()), "echecs_relais": list(ESSAIS),
            "pays": sorted(pays_b), "publie": date_iso(item.get("date", ""))}


def entrees_telephone(items: list[dict], routage, noms: dict) -> list[dict]:
    """Ce dont le téléphone a besoin pour faire le brief comme traiter() (sauf lire la page) ; articles sans compartiment
    permis ou de médias de manipulation écartés."""
    import sources_preuve as sp
    import villes_pays as vp
    iso2 = {v[1]: v[0] for v in vp.table().values()}
    file = []
    for it in items:
        media = sp.domaine(it["url"])
        if media in sp.domaines_manipulation():
            continue
        perm = candidats(it["titre"] + " " + it.get("resume", ""), routage)
        if not perm:
            continue
        t = it["titre"] + " " + it.get("resume", "")
        pays = vp.pays(t) | {iso2[i] for m, i in (P_PAYS or []) if m.search(t) and i in iso2}
        file.append({"url": it["url"], "titre": it["titre"], "resume": it.get("resume", ""), "media": media,
                     "classe": sp.classe(it["url"], it["titre"]), "famille": it.get("famille", ""),
                     "score": it.get("score"), "publie": date_iso(it.get("date", "")),
                     "permis": [[c, noms.get(c, "")] for c in perm], "pays": sorted(pays)})
    return file


def ecrire_file_telephone(items: list[dict], routage, noms: dict, aujourdhui: str) -> int:
    """File du téléphone : tout ce dont il a besoin pour faire le brief comme traiter() (sauf lire la page)."""
    file = entrees_telephone(items, routage, noms)
    DOSSIER.mkdir(exist_ok=True)
    FILE_TELEPHONE.write_text(json.dumps({"jour": aujourdhui, "cree": dt.datetime.now(dt.timezone.utc).isoformat(
        timespec="seconds"), "articles": file}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"file du téléphone : {len(file)} articles")
    return len(file)


def principal() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=16)
    ap.add_argument("--url", nargs="*", default=[])
    ap.add_argument("--sec", action="store_true", help="sans appel au modèle : liste seulement ce qui passerait le filtre")
    ap.add_argument("--file-telephone", type=int, default=0, help="nombre d'articles en plus confiés au téléphone")
    a = ap.parse_args()
    import httpx

    import collecte_rss as cr
    import lecture_mecanique as lm
    import politesse
    aujourdhui = dt.datetime.now(dt.timezone.utc).date().isoformat()
    routage, noms, vus = lm.routage()[0], noms_compartiments(), deja_traites()
    P = priorites()
    global P_PAYS
    P_PAYS = lm.routage()[1]
    items = [{"url": u, "titre": u, "resume": ""} for u in a.url]
    files = {}
    with httpx.Client(headers={"User-Agent": politesse.UA}, follow_redirects=True, timeout=30) as c:
        sources = {f: list(cr.FLUX.get(f, [])) for f in FAMILLES}
        sources["afrique"] = sources.get("afrique", []) + [u for u in cr.FLUX.get("presse", []) if any(k in u for k in FLUX_PRESSE_SUD)]
        for fam, liste in sources.items():
            pris = []
            for flux in liste:
                if not politesse.autorise(c, flux):
                    continue
                try:
                    pris += [x for x in items_flux(cr.lire(c, flux).content) if x["url"] not in vus]
                except Exception as ex:
                    print("flux illisible :", flux, type(ex).__name__)
            files[fam] = []
            for x in pris:
                if trop_ancien(x.get("date", ""), aujourdhui):
                    continue
                t = x["titre"] + " " + x["resume"]
                comps = candidats(t, routage)
                if comps:
                    files[fam].append(dict(x, famille=fam, score=score(t, comps, P)))
            files[fam] = sorted(files[fam], key=lambda x: -x["score"])[:max(FAMILLES[fam], 5)]
    n_serveur = max(0, a.max - len(items))
    tous = choisir(files, n_serveur + max(0, a.file_telephone))
    items += tous[:n_serveur]
    if a.file_telephone > 0 and not a.sec:
        ecrire_file_telephone(tous[n_serveur:], routage, noms, aujourdhui)
    lignes = []
    for it in items[:a.max]:
        if a.sec:
            print("passerait :", it.get("score"), it.get("famille"), it["titre"][:90], "→", candidats(it["titre"] + " " + it["resume"], routage)[:3])
            continue
        r = traiter(it, routage, noms, aujourdhui)
        r["jour"] = aujourdhui
        r["famille"] = it.get("famille", "url")
        r["score"] = it.get("score")
        lignes.append(r)
        print(json.dumps(r, ensure_ascii=False))
    if lignes:
        DOSSIER.mkdir(exist_ok=True)
        with JOURNAL.open("a", encoding="utf-8") as h:
            for r in lignes:
                h.write(json.dumps(r, ensure_ascii=False) + "\n")
        ok = [r for r in lignes if r["statut"] == "ok"]
        idx = DOSSIER / aujourdhui / "index.md"
        if ok:
            idx.parent.mkdir(parents=True, exist_ok=True)
            idx.write_text(f"# Briefs du {aujourdhui}\n\n" + "\n".join(f"- [{Path(r['fichier']).stem}]({Path(r['fichier']).name}) ({r['modele']})" for r in ok) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(principal())

"""Hypothèses d'actualité (preenregistrements/hypotheses-actualite.md, validé par l'auteur le 2026-12-11 à 16 h 23, ajouts
de 16 h 23 et 16 h 27). Un lot par semaine sur le serveur.

Sujets en pic du moteur de recherche → compartiments de la carte (rattachement mécanique) → gabarits (écrits une fois par
le petit modèle local, puis appliqués par Python) → mémoire (rien de déjà invalidé) → test des micro-hypothèses →
tableau gris / rouge / vert et fichier texte hebdomadaire des verts. Rien n'entre dans le bot.

    uv run python hypotheses_actualite.py              # lot complet (petit modèle si de nouveaux gabarits manquent)
    uv run python hypotheses_actualite.py --sans-modele
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import time
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import adaptateurs as ad
import calibrer as cb
import ecosystemes as ec
import micro_boursieres as mbo
import micro_hypotheses as mh

DOSSIER = Path("registre/hypotheses-actualite")
ATTENTION = Path.home() / "alphabet/recherche/attention.json"
PROBABLES = Path("registre/questions-probables")
POSSIBLES = Path("registre/questions-possibles")
MAX_SEUIL, MAX_CALENDRIER, JOURS_POSSIBLES = 20, 10, 7      # ajout validé par l'auteur le 2026-12-13 à 16 h 08
# même ajout, puis 2026-12-13, 20 h 51 (tout local, validé à 19 h 53) : relectures et vérifications par le RELECTEUR local
# (Gemma 3 4B, autre famille que l'écrivain Qwen), plus de Gemini ni de service extérieur
MODELE_RELECTEUR = "local/relecteur"
MAX_SUJETS, MAX_SOURCES, MAX_CIBLES, MAX_GABARITS = 40, 3, 6, 30
MAX_FAMILLES, MAX_PROPOSITIONS, JOURS_RECURRENCE, RECURRENCE_MIN = 20, 15, 28, 2
MAX_RELECTURES = 40     # relecture des gabarits par un modèle plus grand (ajout validé par l'auteur le 2026-12-11, 19 h 59)
GENERIQUES = {"avec", "dans", "pour", "sans", "sous", "leur", "leurs", "entre", "apres", "avant", "contre", "plus",
              "monde", "mondial", "mondiale", "general", "generale", "national", "nationale", "public", "publique",
              "politique", "economie", "systeme", "the", "and", "with", "from", "that", "this", "will", "world", "global",
              "international", "nouveau", "nouvelle", "grands", "grande", "local", "locale", "locales", "autres"}

# Petit modèle (précisions techniques) : Qwen3 4B Instruct par llama.cpp (Q4_0 depuis le 2026-12-13) ; fichier dans /tmp, effacé en fin de lot.
MODELE_DEPOT = "unsloth/Qwen3-4B-Instruct-2507-GGUF"
MODELE_FICHIER = "Qwen3-4B-Instruct-2507-Q4_0.gguf"      # 2026-12-13 : Q4_0 (+46 % en lecture sur le serveur ARM)
LLAMA = Path.home() / "llama.cpp/build/bin/llama-server"
PORT = 8091


# ------------------------------------------------------------------ sujets
def sujets(auj: date) -> list[dict]:
    try:
        att = json.loads(ATTENTION.read_text(encoding="utf-8"))
        S = att.get("pics") or []
    except (OSError, ValueError):
        S = []
        fs = sorted(PROBABLES.glob("*.json"))
        if fs:
            d = json.loads(fs[-1].read_text(encoding="utf-8"))
            S = [s for s in d.get("sujets", []) if any(str(r).startswith("en hausse") for r in s.get("raisons", []))]
    S = sorted(S, key=lambda s: -(s.get("rapport") or 0))[:MAX_SUJETS]
    return [{k: s.get(k) for k in ("id", "type", "nom", "mots", "famille", "rapport", "date")} for s in S]


def sujets_possibles(auj: date, dossier: Path = POSSIBLES) -> list[dict]:
    """Ajout validé par l'auteur le 2026-12-13 à 16 h 08 : nouveaux épisodes « seuil » des listes de questions possibles
    des 7 derniers jours (sujet rattaché directement à son compartiment) et moments « calendrier » de la dernière liste."""
    debut = (auj - timedelta(days=JOURS_POSSIBLES)).isoformat()
    fs = sorted(f for f in dossier.glob("20*.json") if debut <= f.stem <= auj.isoformat())
    seuil, cal = {}, []
    for f in reversed(fs):                                     # les plus récents d'abord
        try:
            L = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for p in L.get("possibles") or []:
            if p.get("mecanisme") == "seuil" and p.get("nouveau") and p.get("compartiment"):
                seuil.setdefault(p["compartiment"], {"id": f"theme:{p['compartiment']}", "type": "theme", "nom": p["nom"],
                                                     "mots": p.get("mots") or [], "famille": None, "rapport": None,
                                                     "date": f.stem, "origine": "seuil"})
            elif p.get("mecanisme") == "calendrier" and f is fs[-1]:
                cal.append({"id": p["id"], "type": "moment", "nom": p["nom"], "mots": p.get("mots") or [],
                            "famille": p.get("famille") or None, "rapport": None, "date": p.get("jusquau"),
                            "origine": "calendrier"})
    return list(seuil.values())[:MAX_SEUIL] + cal[:MAX_CALENDRIER]


def mots_de(texte: str) -> set[str]:
    t = unicodedata.normalize("NFKD", texte or "").encode("ascii", "ignore").decode().lower()
    return {w for w in re.findall(r"[a-z]{4,}", t) if w not in GENERIQUES}


def sigles_de(texte: str) -> set[str]:
    return set(re.findall(r"\b[A-Z]{2,6}\b", texte or ""))


def rattacher(sujet: dict, noeuds: dict, avec_serie: set[str], themes: dict) -> list[str]:
    """Compartiments source d'un sujet (précisions techniques : identifiant direct pour un thème ; sinon mots communs)."""
    sid = sujet.get("id") or ""
    if sid.startswith("theme:"):
        nid = sid.removeprefix("theme:")
        return [nid] if nid in avec_serie else []
    texte = " ".join([sujet.get("nom") or ""] + list(sujet.get("mots") or []))
    M, G = mots_de(texte), sigles_de(texte)
    notes = []
    for nid in sorted(avec_serie):
        n = noeuds[nid]
        tn = " ".join([n.get("nom", ""), themes.get(n.get("theme"), "")] + [a.get("nom", "") for a in n.get("acteurs") or []])
        commun, sig = len(M & mots_de(tn)), len(G & sigles_de(tn))
        if commun >= 2 or sig >= 1:
            notes.append((-(commun + 2 * sig), nid))
    return [nid for _, nid in sorted(notes)[:MAX_SOURCES]]


def cle_gabarit(sujet: dict, source: str) -> str:
    fiche = source.split(":")[0]
    return f"{fiche}|{sujet.get('famille')}" if sujet.get("type") == "moment" and sujet.get("famille") else fiche


# ------------------------------------------------------------------ petit modèle
class PetitModele:
    """Télécharge le modèle dans /tmp, lance llama-server, l'arrête et efface le fichier à la sortie."""

    def __init__(self):
        self.proc, self.fichier, self.appels = None, Path("/tmp") / MODELE_FICHIER, 0

    def __enter__(self):
        if not LLAMA.exists():
            raise RuntimeError(f"llama.cpp absent ({LLAMA}) : lancer la tâche petit_modele")
        if not self.fichier.exists():
            url = f"https://huggingface.co/{MODELE_DEPOT}/resolve/main/{MODELE_FICHIER}"
            subprocess.run(["curl", "-sSfL", "--retry", "3", "-o", str(self.fichier), url], check=True, timeout=1800)
        self.proc = subprocess.Popen([str(LLAMA), "-m", str(self.fichier), "--port", str(PORT), "-c", "8192",
                                      "-t", str(os.cpu_count() or 4), "--temp", "0"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(180):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=5) as r:
                    if r.status == 200:
                        return self
            except Exception:
                pass
            time.sleep(2)
        self.__exit__(None, None, None)
        raise RuntimeError("llama-server n'a pas démarré")

    def __exit__(self, *a):
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(30)
            except Exception:
                self.proc.kill()
        self.fichier.unlink(missing_ok=True)          # règle de l'auteur : pas de fichier de plusieurs Go sur le serveur

    def demander(self, systeme: str, question: str) -> dict:
        self.appels += 1
        corps = {"messages": [{"role": "system", "content": systeme}, {"role": "user", "content": question}],
                 "temperature": 0, "max_tokens": 600, "response_format": {"type": "json_object"}, "cache_prompt": True}
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", data=json.dumps(corps).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                txt = json.loads(r.read())["choices"][0]["message"]["content"]
            return json.JSONDecoder().raw_decode(txt[txt.find("{"):])[0]
        except Exception:
            return {}


def consigne_gabarits(liste: list[tuple[str, str]]) -> str:
    """Partie fixe (mise en cache par llama-server) : la liste des compartiments à série."""
    return ("Tu aides à construire des hypothèses mesurables sur une carte des écosystèmes. Voici la liste des "
            "compartiments qui ont une série chiffrée (identifiant : nom) :\n"
            + "\n".join(f"{i} : {n[:60]}" for i, n in liste)
            + "\n\nOn te donne un type de sujet d'actualité. Choisis au plus 6 compartiments de la liste dont la série "
            "réagit d'habitude, dans les semaines ou les mois qui suivent, quand ce type de sujet monte. Donne pour "
            "chacun le sens attendu : « + » (la série monte), « - » (elle baisse) ou « ? » (sens inconnu). N'utilise que "
            'des identifiants de la liste. Réponds en JSON : {"cibles": [{"id": "fiche:compartiment", "sens": "+"}]}')


def question_gabarit(cle: str, exemple: dict, noms_fiches: dict, nom_source: str) -> str:
    fiche, _, famille = cle.partition("|")
    return (f"Type de sujet : fiche « {noms_fiches.get(fiche, fiche)} » ({fiche})"
            + (f", événement de la famille « {famille} »" if famille else "")
            + f". Exemple de sujet : « {exemple.get('nom')} » ; compartiment touché : « {nom_source} ».")


def valider_gabarit(rep: dict, avec_serie: set[str]) -> list[dict]:
    out, vus = [], set()
    for c in rep.get("cibles") or []:
        if not isinstance(c, dict):
            continue
        i, s = str(c.get("id") or "").strip(), str(c.get("sens") or "?").strip().replace("−", "-")
        if i in avec_serie and i not in vus:
            vus.add(i)
            out.append({"id": i, "sens": s if s in ("+", "-") else "?"})
    return out[:MAX_CIBLES]


def question_famille(famille: str, exemple: dict) -> str:
    """Table famille → compartiment (ajout validé à 16 h 43) : même partie fixe que les gabarits (liste en cache)."""
    return (f"Autre tâche, même liste. Famille d'événements du calendrier : « {famille} » (exemple : « {exemple.get('nom')} »). "
            "Quels compartiments de la liste (au plus 3) COUVRENT directement ce type d'événement (pas ses conséquences) ? "
            'Réponds en JSON : {"cibles": [{"id": "fiche:compartiment", "sens": "?"}]}')


def question_proposition(sujet: dict) -> str:
    """Proposition de catégorie pour un sujet récurrent hors carte (ajout validé à 16 h 43, pistes de sources : 16 h 43)."""
    return (f"Autre tâche. Ce sujet revient dans l'actualité mais ne touche aucun compartiment de la liste : « {sujet.get('nom')} »"
            f" (mots : {', '.join((sujet.get('mots') or [])[:6])}). Propose où l'ajouter à la carte : une fiche existante (préfixe "
            "d'un identifiant de la liste) ou une nouvelle fiche, un nom de compartiment, et UNE série chronologique publique, "
            "gratuite, mise à jour au moins chaque mois, qui le mesurerait. N'invente pas d'identifiant : si tu n'en connais pas "
            'de sûr, laisse vide. Réponds en JSON : {"fiche": "id-de-fiche", "nouvelle_fiche": false, "compartiment": "nom", '
            '"serie": "nom", "source": "organisme", "identifiant": "code", "url": "https://...", "certitude": "haute|moyenne|faible"}')


def valider_proposition(rep: dict) -> dict | None:
    d = {k: str(rep.get(k) or "")[:200] for k in ("fiche", "compartiment", "serie", "source", "identifiant", "url", "certitude")}
    if not d["compartiment"]:
        return None
    d["nouvelle_fiche"] = bool(rep.get("nouvelle_fiche"))
    d["piste_exploitable"] = bool(d["identifiant"] and d["url"].startswith("https://") and d["certitude"] in ("haute", "moyenne"))
    return d


def verifier_source(pr: dict, sujet: dict, compteur=None, jour: str | None = None, **kw) -> dict:
    """2026-12-13 (même vérification que le puits des grises, suggestion de l'auteur du 13/12 à 5 h 21) : la piste de
    source n'est plus inventée par le petit modèle ; une recherche Keenable est faite, le relais des modèles gratuits
    choisit au plus un résultat par son numéro, Python vérifie (foule, accès payant, historique, adresse, robots.txt).
    Une série de volatilité implicite (VIX…) est écartée (règle : jamais en entrée)."""
    import puits_grises as pg
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz
    jour = jour or (_dt.now(_tz.utc).date() + _td(days=1)).isoformat()
    noeud = {"nom": f"{pr.get('compartiment') or ''} ({sujet.get('nom') or ''})"}
    fiche = (pr.get("fiche") or "proposition").split(":")[0] or "proposition"
    try:
        r = pg.chercher_puits(f"{fiche}:proposition", noeud, compteur, jour, **kw)
    except Exception as e:
        r = {"statut": "introuvable", "raison": f"recherche impossible ({type(e).__name__})"}
    if r.get("statut") == "propose" and re.search(r"volatil|\bvix\b", f"{r.get('serie', '')} {r.get('url', '')}", re.I):
        r = {**r, "statut": "ecarte", "raison": "volatilité implicite (jamais en entrée)"}
    out = {**pr, "serie": "", "source": "", "identifiant": "", "url": "", "certitude": "", "piste_exploitable": False,
           "verification": r.get("statut"), "raison_source": r.get("raison", "")}
    if r.get("statut") == "propose":
        out.update(serie=r.get("serie", ""), source=r.get("domaine", ""), identifiant=r.get("domaine", ""),
                   url=r.get("url", ""), certitude=f"vérifiée ({r.get('acces')}, depuis {r.get('debut') or '?'})",
                   piste_exploitable=True)
    return out


def relire_gabarit(cle: str, gab: dict, noms: dict, noms_fiches: dict, compteur, famille: bool, agent) -> list[dict] | None:
    """Relecture par un modèle plus grand : garde ou retire chaque cible. None si pas de réponse exploitable."""
    fiche, _, fam = cle.partition("|")
    if famille:
        quoi = f"la famille d'événements « {cle} » (exemple : « {gab.get('exemple')} ») est COUVERTE par ces compartiments"
    else:
        quoi = (f"quand monte un sujet d'actualité de la fiche « {noms_fiches.get(fiche, fiche)} »"
                + (f" (événement de la famille « {fam} »)" if fam else "") + f", par exemple « {gab.get('exemple')} », "
                "les séries de ces compartiments réagissent dans les semaines ou les mois qui suivent")
    lignes = "\n".join(f"- {c['id']} : {noms.get(c['id'], c['id'])} (sens attendu : {c['sens']})" for c in gab["cibles"])
    texte = (f"Un petit modèle propose ce gabarit : {quoi}.\n{lignes}\nPour chaque compartiment, dis s'il faut le GARDER "
             "(lien direct et plausible) ou le RETIRER (sans lien, trop indirect, mauvaise région ou mauvais pays). "
             'Réponds en JSON : {"cibles": [{"id": "...", "garde": true, "raison": "quelques mots"}]}')
    d = agent([{"role": "system", "content": "Tu es un relecteur exigeant et bref. Tu réponds en français."},
               {"role": "user", "content": texte}], compteur)
    if not isinstance(d.get("cibles"), list):
        return None
    ok = {str(x.get("id")) for x in d["cibles"] if isinstance(x, dict) and x.get("garde") is True}
    return [c for c in gab["cibles"] if c["id"] in ok]


def testable_le(n_total: int, pas: str, auj: date) -> str | None:
    """Date où l'historique commun atteindra 2 × 24 couples (coupure propre possible)."""
    manque = 2 * mh.N_MIN - n_total
    if manque <= 0:
        return None
    return (auj + timedelta(days=manque * (7 if pas == "semaine" else 31))).isoformat()


# ------------------------------------------------------------------ lot
def lot(reg: Path = ad.REG, modele: bool = True, dossier_carte: Path = ec.DOSSIER, auj: date | None = None,
        sujets_lot: list[dict] | None = None, fabrique_modele=PetitModele, relire: bool = True) -> dict:
    auj = auj or datetime.now(timezone.utc).date()
    jour = auj.isoformat()
    s = ec.assembler(ec.charger(dossier_carte, automatique=False))
    noeuds = {n["id"]: n for n in s["noeuds"]}
    noms = {nid: n.get("nom", nid) for nid, n in noeuds.items()}
    noms_fiches = {t["id"]: t.get("nom", t["id"]) for t in s.get("themes", []) if isinstance(t, dict) and t.get("id")}
    S = mh.Series(noeuds, reg)
    avec_serie = set(S.s)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    f_gab, f_mem = DOSSIER / "gabarits.json", DOSSIER / "memoire.json"
    G = json.loads(f_gab.read_text(encoding="utf-8")) if f_gab.exists() else {}
    MEM = json.loads(f_mem.read_text(encoding="utf-8")) if f_mem.exists() else {}
    f_auto = Path("registre/micro-hypotheses/carte-auto.json")
    contestees = set()
    if f_auto.exists():
        for k, v in json.loads(f_auto.read_text(encoding="utf-8")).get("statuts", {}).items():
            if v.get("statut") == "conteste":
                theme, rel = k.split(":", 1)
                de, vers = rel.split(">")
                contestees.add((f"{theme}:{de}", f"{theme}:{vers}"))
    SJ = sujets_lot if sujets_lot is not None else sujets(auj) + sujets_possibles(auj)
    f_fam, f_nr, f_prop = DOSSIER / "familles.json", DOSSIER / "non-rattaches.jsonl", DOSSIER / "propositions-faites.json"
    FAM = json.loads(f_fam.read_text(encoding="utf-8")) if f_fam.exists() else {}
    FAITES = json.loads(f_prop.read_text(encoding="utf-8")) if f_prop.exists() else {}

    def sources_de(sj: dict) -> list[str]:
        f = sj.get("famille")
        if sj.get("type") == "moment" and f and FAM.get(f, {}).get("relu") and FAM[f].get("cibles"):   # famille relue d'abord
            return [c["id"] for c in FAM[f]["cibles"] if c["id"] in avec_serie][:MAX_SOURCES]
        return rattacher(sj, noeuds, avec_serie, noms_fiches)

    def tous_rattaches():
        """Un compartiment source déjà pris (par un pic ou un sujet précédent) n'est pas repris par un sujet venu des
        questions possibles (ajout du 2026-12-13)."""
        out, pris = [], set()
        for sj in SJ:
            for src in sources_de(sj):
                if sj.get("origine") in ("seuil", "calendrier") and src in pris:
                    continue
                out.append((sj, src))
                pris.add(src)
        return out

    def manquants_gabarits(R_):
        m = {}
        for sj, src in R_:
            k = cle_gabarit(sj, src)
            if k not in G and k not in m:
                m[k] = (sj, src)
        return m

    rattaches = tous_rattaches()
    import contextlib
    pile, essai = contextlib.ExitStack(), {"fait": False}

    def assurer_relecteur():
        """Lance le relecteur local une seule fois, s'il le faut (les relectures passent par local/relecteur) ; sans lui,
        les gabarits restent en attente de relecture (lignes grises), rien de faux n'entre."""
        if essai["fait"] or not os.environ.get("DECOUVERTE_MODELES", "").startswith("local/"):
            return
        essai["fait"] = True
        try:
            import modeles_locaux as ml
            pile.enter_context(ml.Serveur("relecteur"))
        except Exception:
            pass
    fam_manquantes = {}
    for sj in SJ:
        f = sj.get("famille")
        if sj.get("type") == "moment" and f and f not in FAM and f not in fam_manquantes:
            fam_manquantes[f] = sj
    # récurrence des sujets hors carte (au moins RECURRENCE_MIN lots sur JOURS_RECURRENCE jours)
    lies_ids = {sj.get("id") for sj, _ in rattaches}
    hors = [sj for sj in SJ if sj.get("id") not in lies_ids]
    hist = [json.loads(l) for l in f_nr.read_text(encoding="utf-8").splitlines() if l.strip()] if f_nr.exists() else []
    hist = [h for h in hist if h.get("date") != jour]
    depuis = (auj - timedelta(days=JOURS_RECURRENCE)).isoformat()
    vu = {}
    for h in hist:
        if h["date"] >= depuis:
            vu.setdefault(h["id"], set()).add(h["date"])
    recurrents = [sj for sj in hors if len(vu.get(sj.get("id"), set()) | {jour}) >= RECURRENCE_MIN and sj.get("id") not in FAITES]
    with open(f_nr, "w", encoding="utf-8") as f:
        for h in hist + [{"date": jour, "id": sj.get("id"), "nom": sj.get("nom"), "type": sj.get("type")} for sj in hors]:
            if h["date"] >= (auj - timedelta(days=90)).isoformat():
                f.write(json.dumps(h, ensure_ascii=False) + "\n")
    manquants = manquants_gabarits(rattaches)
    appels, erreur, propositions = 0, None, []
    if modele and (manquants or fam_manquantes or recurrents):
        liste = sorted((i, noms[i]) for i in avec_serie)
        try:
            with fabrique_modele() as pm:
                syst = consigne_gabarits(liste)
                for f, sj in list(fam_manquantes.items())[:MAX_FAMILLES]:
                    c = valider_gabarit(pm.demander(syst, question_famille(f, sj)), avec_serie)[:MAX_SOURCES]
                    FAM[f] = {"cibles": c, "date": jour, "exemple": sj.get("nom"), "modele": MODELE_FICHIER}
                rattaches = tous_rattaches()
                manquants = manquants_gabarits(rattaches)
                for k, (sj, src) in list(manquants.items())[:MAX_GABARITS]:
                    cibles = valider_gabarit(pm.demander(syst, question_gabarit(k, sj, noms_fiches, noms[src])), avec_serie)
                    if cibles:
                        G[k] = {"cibles": cibles, "date": jour, "exemple": sj.get("nom"), "modele": MODELE_FICHIER}
                lies_ids = {sj.get("id") for sj, _ in rattaches}
                for sj in [s_ for s_ in recurrents if s_.get("id") not in lies_ids][:MAX_PROPOSITIONS]:
                    pr = valider_proposition(pm.demander(syst, question_proposition(sj)))
                    if pr:
                        propositions.append({"sujet": sj.get("nom"), "sujet_id": sj.get("id"), **pr})
                        FAITES[sj.get("id")] = jour
                appels = pm.appels
        except Exception as e:                                 # pas de modèle : les clés restent en attente (gris)
            erreur = str(e)[:300]
        if propositions:                                       # pistes de source vérifiées (2026-12-13)
            assurer_relecteur()
            try:
                import decouverte_ia as _dia
                _cpt = _dia.Compteur()
            except Exception:
                _cpt = None
            propositions = [verifier_source(p_, {"nom": p_.get("sujet")}, _cpt) for p_ in propositions]
        for fch, obj in ((f_gab, G), (f_fam, FAM), (f_prop, FAITES)):
            fch.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    # relecture de chaque nouveau gabarit (et ligne de la table famille) avant usage, par le relais des modèles gratuits
    # (ajout validé par l'auteur le 2026-12-11 à 19 h 59) ; un gabarit non relu n'est pas utilisé (lignes grises).
    relus = 0
    if relire and any(not g.get("relu") for t in (G, FAM) for g in t.values()):
        assurer_relecteur()
    if relire:
        import micro_hypotheses as _mh
        cpt = None
        try:
            import decouverte_ia as dia
            cpt = dia.Compteur()
        except Exception:
            pass
        for nom_table, table, est_famille in (("gabarits", G, False), ("familles", FAM, True)):
            for k, gab in table.items():
                if gab.get("relu") or relus >= MAX_RELECTURES or cpt is None:
                    continue
                garde = relire_gabarit(k, gab, noms, noms_fiches, cpt, est_famille, _mh.agent)
                relus += 1
                if garde is None:
                    continue                                   # pas de réponse : relu au lot suivant
                gab["propose"] = gab.get("propose", gab["cibles"])
                gab["cibles"], gab["relu"] = garde, jour
        f_gab.write_text(json.dumps(G, ensure_ascii=False, indent=1), encoding="utf-8")
        f_fam.write_text(json.dumps(FAM, ensure_ascii=False, indent=1), encoding="utf-8")
    pile.close()                                               # le relecteur local s'arrête, son fichier est effacé
    rattaches = tous_rattaches()
    # hypothèses
    lignes, H, vus = [], [], set()
    for sj, src in rattaches:
        k = cle_gabarit(sj, src)
        base = {"sujet": sj.get("nom"), "sujet_id": sj.get("id"), "rapport": sj.get("rapport"), "gabarit": k, "de": src,
                "origine": sj.get("origine") or "pic"}
        if k not in G:
            lignes.append({**base, "vers": None, "couleur": "gris", "raison": "pas encore de gabarit"})
            continue
        if not G[k].get("relu"):
            lignes.append({**base, "vers": None, "couleur": "gris", "raison": "gabarit en attente de relecture"})
            continue
        for c in G[k]["cibles"]:
            a, b = src, c["id"]
            if a == b or (a, b) in vus:
                continue
            vus.add((a, b))
            sa, sb = S.s[a][0], S.s[b][0]
            L = {**base, "vers": b, "attendu": c["sens"], "serie_de": sa, "serie_vers": sb}
            if sa == sb or not cb.compatibles(sa, sb) or mh.meme_nature(sa, sb):
                continue                                         # écartées (précisions techniques), pas affichées
            cle = f"{a}>{b}"
            if (a, b) in contestees:
                continue                                         # mémoire : déjà invalidée par les micro-hypothèses
            if cle in MEM:
                if MEM[cle]["couleur"] == "rouge":
                    continue                                     # mémoire : déjà invalidée ici
                lignes.append({**L, **{x: MEM[cle].get(x) for x in ("couleur", "sens", "delai", "r_d", "r_c", "n")},
                               "deja_mesuree": MEM[cle]["date"]})
                continue
            h = {"de": a, "vers": b, "_L": L}
            H.append(h)
    mh.tester(S, H)
    # lignes grises « séries trop courtes » : second lot en coupure propre (ajout validé à 16 h 43, voie b), retards 0 à 12,
    # sa propre correction de Benjamini-Hochberg
    G2 = []
    for h in H:
        if h.get("n_d", 0) < mh.N_MIN and h.get("pas"):
            G2.append({"pas": h["pas"], "_src": S.groupe(h["de"], h["pas"]),
                       "_cib": (lambda g: {b: g[b] - g[a] for a, b in zip(sorted(g), sorted(g)[1:])})(S.groupe(h["vers"], h["pas"])),
                       "_h": h})
    mbo.tester_lot(G2, retards={"semaine": mh.RETARD_MAX, "mois": mh.RETARD_MAX}, k_min=0)
    a_chercher = set()
    for g in G2:
        h = g["_h"]
        h["coupure"], h["n_total"] = g["coupure"], g["n_total"]
        if g["couleur"] != "gris":
            h.update(tient=g["tient"], decouverte_ok=g["decouverte_ok"], k=g["k"], r_d=g["r_d"], n_d=g["n_d"],
                     r_c=g.get("r_c", 0.0), n_c=g.get("n_c", 0), sens=g["sens"])
        else:
            for nid in (h["de"], h["vers"]):
                if not any(j[:4] <= mh.FIN_DECOUVERTE for j, _ in S.s[nid][1]):
                    a_chercher.add(nid)
    (DOSSIER / "a-chercher.json").write_text(json.dumps(sorted(a_chercher), ensure_ascii=False, indent=1), encoding="utf-8")
    for h in H:
        L = h.pop("_L")
        if h.get("n_d", 0) < mh.N_MIN:
            couleur = "gris"
            quand = testable_le(h.get("n_total", 0), h.get("pas") or "mois", auj) if h.get("pas") else None
            raison = " ; ".join(x for x in (
                "série plus ancienne cherchée" if (h["de"] in a_chercher or h["vers"] in a_chercher) else "",
                f"testable le {quand}" if quand else ("pas de période commune" if not h.get("pas") else "")) if x) \
                or "séries trop courtes"
        elif h["tient"] and (L["attendu"] == "?" or L["attendu"] == h["sens"]):
            couleur, raison = "vert", "coupure propre" if h.get("coupure") else ""
        else:
            couleur = "rouge"
            raison = ("sens contraire à l'attendu" if h["tient"] else
                      "confirmation échouée" if h["decouverte_ok"] else "découverte échouée") \
                + (" (coupure propre)" if h.get("coupure") else "")
        sens = ("+" if h["r_d"] > 0 else "-") if h.get("r_d") and couleur != "gris" else None
        L.update(couleur=couleur, raison=raison, sens=sens, coupure=bool(h.get("coupure")), delai=mh.delai_texte(h["k"], h["pas"]) if sens else None,
                 r_d=round(h.get("r_d", 0.0), 3), r_c=round(h.get("r_c", 0.0), 3) if "r_c" in h else None,
                 n=[h.get("n_d", 0), h.get("n_c", 0)])
        lignes.append(L)
        if couleur != "gris":
            MEM[f"{L['de']}>{L['vers']}"] = {"couleur": couleur, "date": jour, **{x: L[x] for x in ("sens", "delai", "r_d", "r_c", "n")}}
    f_mem.write_text(json.dumps(MEM, ensure_ascii=False, indent=1), encoding="utf-8")
    for L in lignes:
        L["nom_de"], L["nom_vers"] = noms.get(L["de"]), noms.get(L["vers"]) if L.get("vers") else None
    nouveaux_verts = [L for L in lignes if L["couleur"] == "vert" and not L.get("deja_mesuree")]
    pistes = pistes_mesures(a_chercher, noms)
    if nouveaux_verts:
        (DOSSIER / f"verts-{jour}.txt").write_text(texte_verts(jour, nouveaux_verts, pistes), encoding="utf-8")
    if propositions:
        (DOSSIER / f"propositions-{jour}.txt").write_text(texte_propositions(jour, propositions), encoding="utf-8")
    compte = {c: sum(L["couleur"] == c for L in lignes) for c in ("vert", "rouge", "gris")}
    par_origine = {o: {c: sum(L["couleur"] == c and L.get("origine") == o for L in lignes) for c in ("vert", "rouge", "gris")}
                   for o in ("pic", "seuil", "calendrier")}
    R = {"preenregistrement": "preenregistrements/hypotheses-actualite.md", "date": jour,
         "calcule": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "sujets": len(SJ),
         "sujets_rattaches": len({sj.get("id") for sj, _ in rattaches}), "gabarits": len(G),
         "gabarits_en_attente": len([k for k in manquants if k not in G]), "appels_modele": appels, "erreur_modele": erreur,
         "testees_cette_semaine": len(H), "compte": compte, "compte_par_origine": par_origine, "nouveaux_verts": len(nouveaux_verts),
         "fichier_verts": f"verts-{jour}.txt" if nouveaux_verts else None,
         "familles": len(FAM), "gabarits_relus_ce_lot": relus, "sujets_hors_carte": len(hors), "sujets_recurrents": len(recurrents),
         "propositions": propositions, "fichier_propositions": f"propositions-{jour}.txt" if propositions else None,
         "a_chercher": sorted(a_chercher), "lignes": lignes}
    (DOSSIER / f"lot-{jour}.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    (DOSSIER / "dernier.json").write_text(json.dumps({k: v for k, v in R.items() if k != "lignes"}, ensure_ascii=False,
                                                     indent=1), encoding="utf-8")
    return R


def pistes_mesures(compartiments: set[str], noms: dict) -> list[dict]:
    """Pistes de sources (ajout de l'auteur, 16 h 43) : propositions sûres du chercheur de mesure pour ces compartiments."""
    f = Path("registre/micro-hypotheses/mesures-manquantes.jsonl")
    if not f.exists():
        return []
    out = []
    for l in f.read_text(encoding="utf-8").splitlines():
        if not l.strip():
            continue
        m = json.loads(l)
        if m.get("compartiment") in compartiments and m.get("identifiant") and m.get("certitude") in ("haute", "moyenne") \
                and str(m.get("url", "")).startswith("https://") and not m.get("rejetee"):   # F3, 2026-12-14
            out.append({**m, "nom": noms.get(m["compartiment"], m["compartiment"])})
    return out


def texte_pistes(pistes: list[dict]) -> list[str]:
    if not pistes:
        return []
    t = ["Pistes de sources (proposées par le chercheur de mesure, à vérifier) :"]
    for m in pistes:
        t.append(f"- {m['nom']} : {m.get('serie')} — {m.get('source')} ({m.get('identifiant')}) {m.get('url')} [{m.get('certitude')}]")
    return t + [""]


def texte_propositions(jour: str, P: list[dict]) -> str:
    """Fichier hebdomadaire des propositions de catégories (ajout validé à 16 h 43). Rien n'entre dans la carte sans l'auteur."""
    t = [f"Hypothèses d'actualité — propositions de catégories pour la carte — semaine du {jour}",
         f"Sujets en pic au moins {RECURRENCE_MIN} semaines sur {JOURS_RECURRENCE // 7}, qui ne touchent aucun compartiment mesuré.",
         "Catégories proposées par le petit modèle ; sources trouvées par recherche (Keenable), choisies dans les résultats et "
         "vérifiées (adresse, robots.txt, accès) ; rien n'entre dans la carte sans l'accord de l'auteur.", ""]
    for i, p in enumerate(P, 1):
        t += [f"{i}. {p['sujet']}",
              f"   où : {'nouvelle fiche ' if p['nouvelle_fiche'] else 'fiche '}{p['fiche'] or '?'} ; compartiment : {p['compartiment']}"]
        if p["piste_exploitable"]:
            t.append(f"   piste de source : {p['serie']} — {p['source']} ({p['identifiant']}) {p['url']} [{p['certitude']}]")
        else:
            r = p.get("raison_source")
            t.append("   piste de source : aucune sûre" + (f" ({r})" if r else ""))
        t.append("")
    return "\n".join(t) + "\n"


def texte_verts(jour: str, verts: list[dict], pistes: list[dict] | None = None) -> str:
    """Fichier texte de la semaine (ajout de l'auteur, 16 h 27) : à envoyer à Claude pour la seconde étape."""
    t = [f"Hypothèses d'actualité — première étape franchie — semaine du {jour}",
         "Procédure : preenregistrements/hypotheses-actualite.md (validée le 2026-12-11).",
         "Test : découverte jusqu'à fin 2022, confirmation depuis 2023, Benjamini-Hochberg à 5 %.",
         "Seconde étape : vérification par Claude, puis test de deuxième niveau avant tout usage dans le bot.", ""]
    for i, L in enumerate(verts, 1):
        t += [f"{i}. {L['nom_de']} → {L['nom_vers']}",
              f"   sujet en pic : {L['sujet']} (×{L.get('rapport')}) ; gabarit : {L['gabarit']}",
              f"   séries : {L['serie_de']} → {L['serie_vers']}",
              f"   sens trouvé : {'même sens' if L['sens'] == '+' else 'sens opposé'} (attendu : {L['attendu']}) ; "
              f"délai : {L['delai']}",
              f"   r découverte {L['r_d']:+.3f}, r confirmation {L['r_c']:+.3f} ; couples {L['n'][0]} et {L['n'][1]}"
              + (" ; coupure propre (test plus faible)" if L.get("coupure") else ""), ""]
    if not verts:
        t.append("Aucune nouvelle hypothèse verte cette semaine.")
    t += [""] + texte_pistes(pistes or [])
    return "\n".join(t).rstrip() + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sans-modele", action="store_true")
    a = ap.parse_args()
    # 2026-12-13 : relectures et vérifications par le relecteur local (tout local, validé à 19 h 53, lancé à 20 h 51)
    os.environ["DECOUVERTE_MODELES"] = MODELE_RELECTEUR
    R = lot(modele=not a.sans_modele)
    print(json.dumps({k: v for k, v in R.items() if k != "lignes"}, ensure_ascii=False, indent=1))

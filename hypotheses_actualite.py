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
from datetime import date, datetime, timezone
from pathlib import Path

import adaptateurs as ad
import calibrer as cb
import ecosystemes as ec
import micro_hypotheses as mh

DOSSIER = Path("registre/hypotheses-actualite")
ATTENTION = Path.home() / "alphabet/recherche/attention.json"
PROBABLES = Path("registre/questions-probables")
MAX_SUJETS, MAX_SOURCES, MAX_CIBLES, MAX_GABARITS = 40, 3, 6, 30
GENERIQUES = {"avec", "dans", "pour", "sans", "sous", "leur", "leurs", "entre", "apres", "avant", "contre", "plus",
              "monde", "mondial", "mondiale", "general", "generale", "national", "nationale", "public", "publique",
              "politique", "economie", "systeme", "the", "and", "with", "from", "that", "this", "will", "world", "global",
              "international", "nouveau", "nouvelle", "grands", "grande", "local", "locale", "locales", "autres"}

# Petit modèle (précisions techniques) : Qwen3 4B Instruct Q4_K_M par llama.cpp ; fichier dans /tmp, effacé en fin de lot.
MODELE_DEPOT = "unsloth/Qwen3-4B-Instruct-2507-GGUF"
MODELE_FICHIER = "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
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


# ------------------------------------------------------------------ lot
def lot(reg: Path = ad.REG, modele: bool = True, dossier_carte: Path = ec.DOSSIER, auj: date | None = None,
        sujets_lot: list[dict] | None = None, fabrique_modele=PetitModele) -> dict:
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
    SJ = sujets_lot if sujets_lot is not None else sujets(auj)
    rattaches = [(sj, src) for sj in SJ for src in rattacher(sj, noeuds, avec_serie, noms_fiches)]
    # gabarits manquants → petit modèle (au plus MAX_GABARITS par lot)
    manquants = {}
    for sj, src in rattaches:
        k = cle_gabarit(sj, src)
        if k not in G and k not in manquants:
            manquants[k] = (sj, src)
    appels, erreur = 0, None
    if modele and manquants:
        liste = sorted((i, noms[i]) for i in avec_serie)
        try:
            with fabrique_modele() as pm:
                syst = consigne_gabarits(liste)
                for k, (sj, src) in list(manquants.items())[:MAX_GABARITS]:
                    cibles = valider_gabarit(pm.demander(syst, question_gabarit(k, sj, noms_fiches, noms[src])), avec_serie)
                    if cibles:
                        G[k] = {"cibles": cibles, "date": jour, "exemple": sj.get("nom"), "modele": MODELE_FICHIER}
                appels = pm.appels
        except Exception as e:                                 # pas de modèle : les clés restent en attente (gris)
            erreur = str(e)[:300]
        f_gab.write_text(json.dumps(G, ensure_ascii=False, indent=1), encoding="utf-8")
    # hypothèses
    lignes, H, vus = [], [], set()
    for sj, src in rattaches:
        k = cle_gabarit(sj, src)
        base = {"sujet": sj.get("nom"), "sujet_id": sj.get("id"), "rapport": sj.get("rapport"), "gabarit": k, "de": src}
        if k not in G:
            lignes.append({**base, "vers": None, "couleur": "gris", "raison": "pas encore de gabarit"})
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
    for h in H:
        L = h.pop("_L")
        if h.get("n_d", 0) < mh.N_MIN:
            couleur, raison = "gris", "séries trop courtes"
        elif h["tient"] and (L["attendu"] == "?" or L["attendu"] == h["sens"]):
            couleur, raison = "vert", ""
        else:
            couleur = "rouge"
            raison = ("sens contraire à l'attendu" if h["tient"] else
                      "confirmation échouée" if h["decouverte_ok"] else "découverte échouée")
        sens = ("+" if h["r_d"] > 0 else "-") if h.get("r_d") and couleur != "gris" else None
        L.update(couleur=couleur, raison=raison, sens=sens, delai=mh.delai_texte(h["k"], h["pas"]) if sens else None,
                 r_d=round(h.get("r_d", 0.0), 3), r_c=round(h.get("r_c", 0.0), 3) if "r_c" in h else None,
                 n=[h.get("n_d", 0), h.get("n_c", 0)])
        lignes.append(L)
        if couleur != "gris":
            MEM[f"{L['de']}>{L['vers']}"] = {"couleur": couleur, "date": jour, **{x: L[x] for x in ("sens", "delai", "r_d", "r_c", "n")}}
    f_mem.write_text(json.dumps(MEM, ensure_ascii=False, indent=1), encoding="utf-8")
    for L in lignes:
        L["nom_de"], L["nom_vers"] = noms.get(L["de"]), noms.get(L["vers"]) if L.get("vers") else None
    nouveaux_verts = [L for L in lignes if L["couleur"] == "vert" and not L.get("deja_mesuree")]
    texte = texte_verts(jour, nouveaux_verts)
    if nouveaux_verts:
        (DOSSIER / f"verts-{jour}.txt").write_text(texte, encoding="utf-8")
    compte = {c: sum(L["couleur"] == c for L in lignes) for c in ("vert", "rouge", "gris")}
    R = {"preenregistrement": "preenregistrements/hypotheses-actualite.md", "date": jour,
         "calcule": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "sujets": len(SJ),
         "sujets_rattaches": len({sj.get("id") for sj, _ in rattaches}), "gabarits": len(G),
         "gabarits_en_attente": len([k for k in manquants if k not in G]), "appels_modele": appels, "erreur_modele": erreur,
         "testees_cette_semaine": len(H), "compte": compte, "nouveaux_verts": len(nouveaux_verts),
         "fichier_verts": f"verts-{jour}.txt" if nouveaux_verts else None, "lignes": lignes}
    (DOSSIER / f"lot-{jour}.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    (DOSSIER / "dernier.json").write_text(json.dumps({k: v for k, v in R.items() if k != "lignes"}, ensure_ascii=False,
                                                     indent=1), encoding="utf-8")
    return R


def texte_verts(jour: str, verts: list[dict]) -> str:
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
              f"   r découverte {L['r_d']:+.3f}, r confirmation {L['r_c']:+.3f} ; couples {L['n'][0]} et {L['n'][1]}", ""]
    if not verts:
        t.append("Aucune nouvelle hypothèse verte cette semaine.")
    return "\n".join(t) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sans-modele", action="store_true")
    a = ap.parse_args()
    R = lot(modele=not a.sans_modele)
    print(json.dumps({k: v for k, v in R.items() if k != "lignes"}, ensure_ascii=False, indent=1))

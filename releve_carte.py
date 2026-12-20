"""Relevé de la carte des mécanismes, deux fois par semaine (2026-12-06, 17 h 26, accord de l'auteur).

Sur le serveur (les apports de l'auteur y sont, privés) : rassemble ce qui est nouveau depuis le relevé précédent :
apports (commentaires, jugements, chiffres datés, mécanismes et hypothèses proposés, statuts proposés), jugements
arrivés à échéance (à trancher), autopsies nouvelles ; l'IA du serveur (decouverte_ia : Azure, puis OVH, puis Gemini)
rédige un bilan : synthèse par branche, tests à préenregistrer, statuts à revoir, questions pour l'auteur. RIEN n'est
lancé ni corrigé : c'est une liste de propositions.
Chaque relevé produit un petit fichier Markdown téléchargeable depuis la carte des mécanismes (derrière la clé) :
l'auteur le transmet à Claude, qui fait la liaison avec le reste du travail. Fichier privé (releves-carte.json,
sauvegardé avec les notes) ; jamais dans le dépôt public.
    uv run python releve_carte.py
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import recherche_index as ri

DOSSIER = ri.INDEX.parent
APPORTS = DOSSIER / "apports-carte.jsonl"
RELEVES = DOSSIER / "releves-carte.json"
REGISTRE = Path("registre")
TYPES = {"commentaire": "commentaire", "evolution": "évolution à 30 jours", "chiffre": "chiffre daté",
         "plausibilite": "jugement", "mecanisme": "mécanisme proposé", "hypothese": "hypothèse proposée",
         "statut": "statut proposé"}
REGLES = ("Tu aides un chercheur qui construit un bot de prévision et une carte des écosystèmes. Tu relis ses apports "
          "(commentaires, jugements, mécanismes et hypothèses proposés) et l'état des hypothèses testées. Tu proposes, tu "
          "ne décides rien. Toute hypothèse doit pouvoir être testée par un essai préenregistré (données, critère écrit "
          "avant le calcul) ; jamais à partir d'un seul cas ; jamais de cotes de marché ni de prévisions de foule en "
          "entrée ; tout algorithme se construit et se mesure sur ForecastBench ou des données publiques, jamais sur les "
          "questions du tournoi Metaculus. Sois bref, concret, en français simple. Réponds uniquement par un objet JSON.")


def _jsonl(f: Path) -> list[dict]:
    try:
        return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
    except (OSError, ValueError):
        return []


def _lire(f: Path, defaut):
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaut


def rassembler(depuis: str, aujourdhui: str, apports=None, autopsies=None, hypotheses=None) -> dict:
    apports = _jsonl(APPORTS) if apports is None else apports
    autopsies = _jsonl(REGISTRE / "autopsies.jsonl") if autopsies is None else autopsies
    H = {h["id"]: h for h in (_lire(REGISTRE / "hypotheses.json", {}).get("hypotheses", []) if hypotheses is None else hypotheses)}
    nouveaux = [a for a in apports if (a.get("le") or "") > depuis]
    echus = [a for a in apports if a.get("echeance") and depuis[:10] < a["echeance"] <= aujourdhui]
    statuts = [a for a in nouveaux if a.get("type") == "statut"]
    import autopsie as au
    # 2026-12-20 : une seule autopsie par question (la plus récente), cause cohérente avec le gain
    return {"nouveaux": nouveaux, "echus": echus, "statuts": statuts, "H": H,
            "autopsies": au.dernieres([x for x in autopsies if (x.get("autopsie_le") or "") > depuis])}


# 2026-12-20 (relevés du 14 et du 17/12, décision de l'auteur) : la consigne ne suffit pas, le code écarte et affiche
# les propositions contraires aux règles (cotes, foule, réseaux sociaux, questions Metaculus) et les statuts qui visent
# une hypothèse inconnue.
INTERDITS = re.compile(r"\b(cotes? (des |de |du )?(paris|bookmakers?|marché|matchs?)|betting odds|odds(?!\s*ratio)|"
                       r"bookmakers?|paris sportifs|point spread|betting spread|signal (de|du) marché|"
                       r"market signal|marchés? de prédiction|prediction markets?|polymarket|kalshi|"
                       r"prévisions? (de la )?(foule|communauté)|crowd forecasts?|wisdom of (the )?crowds?|"
                       r"sagesse des foules|twitter|tweets?|réseaux sociaux|social media|reddit|"
                       r"metaculus|prix gris|grey market( premium)?)\b", re.I)


def filtrer_bilan(b: dict, H: dict) -> dict:
    tests, ecartes = [], []
    for t in b.get("tests_proposes") or []:
        texte = " ".join(str(t.get(k) or "") for k in ("sujet", "test", "donnees", "critere"))
        m = INTERDITS.search(texte)
        (ecartes.append({**t, "motif": f"règle du projet (« {m.group(0)} »)"}) if m else tests.append(t))
    statuts, inconnus = [], []
    for x in b.get("statuts_a_revoir") or []:
        (statuts if str(x.get("hypothese") or "") in H else inconnus).append(x)
    return {**b, "tests_proposes": tests, "tests_ecartes": ecartes, "statuts_a_revoir": statuts,
            "statuts_inconnus": inconnus}


def demander_bilan(r: dict, compteur, appel=None) -> dict:
    import decouverte_ia as dia
    if not (r["nouveaux"] or r["autopsies"] or r["echus"]):
        return {}

    def nom(a):
        c = a.get("cible", "")
        return (r["H"].get(c[4:], {}).get("titre") if c.startswith("hyp:") else None) or a.get("cible_nom") or c
    lignes = [f"- [{TYPES.get(a['type'], a['type'])}] sur « {nom(a)} » ({a.get('cible')}) : {a.get('texte', '')[:400]}"
              + (f" | valeur {a.get('valeur')}" if a.get("valeur") is not None else "")
              + (f" | échéance {a.get('echeance')}" if a.get("echeance") else "")
              + (f" | statut proposé {a.get('statut_propose')}" if a.get("statut_propose") else "") for a in r["nouveaux"][:80]]
    aut = [f"- {x.get('titre', '')[:120]} : cause {x.get('cause')}, gain {x.get('gain_sur_reference')} ; pistes : "
           + " ; ".join(p.get("piste", "") for p in x.get("pistes") or []) for x in r["autopsies"][:20]]
    comptes = Counter(h.get("statut") for h in r["H"].values())
    texte = (f"État des hypothèses : {dict(comptes)}.\n\nApports nouveaux de l'auteur :\n" + ("\n".join(lignes) or "- aucun")
             + "\n\nAutopsies nouvelles des prévisions résolues :\n" + ("\n".join(aut) or "- aucune")
             + f"\n\nJugements arrivés à échéance : {len(r['echus'])}.\n\n"
             'Format : {"resume": "3 phrases au plus", "par_branche": [{"cible": "…", "synthese": "une phrase"}], '
             '"tests_proposes": [{"sujet": "…", "test": "comment le tester", "donnees": "lesquelles", '
             '"critere": "écrit avant le calcul"}], "statuts_a_revoir": [{"hypothese": "id", "propose": "statut", '
             '"avis": "une phrase"}], "questions_pour_l_auteur": ["…"]}')
    return dia.demander([{"role": "system", "content": REGLES}, {"role": "user", "content": texte}], compteur, appel) or {}


def markdown(date: str, depuis: str, r: dict, b: dict, ia: str) -> str:
    def nom(a):
        c = a.get("cible", "")
        return (r["H"].get(c[4:], {}).get("titre") if c.startswith("hyp:") else None) or a.get("cible_nom") or c
    L = [f"# Relevé de la carte des mécanismes — {date}", "",
         f"Période : depuis {depuis[:16].replace('T', ' ') or 'le début'}. Fichier à transmettre à Claude : il fait la "
         "liaison entre la carte, les tests et le bot. Rien n'a été lancé ni corrigé.", ""]
    if b.get("resume"):
        L += ["## En bref", "", b["resume"], ""]
    L += [f"## Apports nouveaux ({len(r['nouveaux'])})", ""]
    for a in r["nouveaux"]:
        v = []
        if a.get("valeur") is not None:
            v.append(f"valeur {a['valeur']}" + (" %" if a["type"] == "chiffre" else ""))
        if a.get("echeance"):
            v.append(f"échéance {a['echeance']}")
        if a.get("statut_propose"):
            v.append(f"statut proposé : {a['statut_propose']}")
        L.append(f"- **{TYPES.get(a['type'], a['type'])}** — {nom(a)} (`{a.get('cible')}`, {a.get('le', '')[:10]})"
                 + (f" : {a['texte']}" if a.get("texte") else "") + (f" ({' ; '.join(v)})" if v else ""))
    if not r["nouveaux"]:
        L.append("- aucun")
    L += ["", f"## Jugements arrivés à échéance ({len(r['echus'])}) — à trancher", ""]
    L += [f"- {nom(a)} : {TYPES.get(a['type'], a['type'])} « {a.get('texte') or a.get('valeur')} » "
          f"({a.get('valeur')}{' %' if a['type'] == 'chiffre' else ''}), échéance {a['echeance']}" for a in r["echus"]] or ["- aucun"]
    L += ["", f"## Autopsies nouvelles ({len(r['autopsies'])})", ""]
    L += [f"- {x.get('titre', '')[:140]} — cause : {x.get('cause')}, gain sur la référence {x.get('gain_sur_reference')} ; "
          + " ; ".join(f"[{p.get('type')}] {p.get('piste')}" for p in x.get("pistes") or []) for x in r["autopsies"]] or ["- aucune"]
    if b.get("par_branche"):
        L += ["", "## Synthèse par branche (IA)", ""] + [f"- **{x.get('cible')}** : {x.get('synthese')}" for x in b["par_branche"]]
    if b.get("tests_proposes"):
        L += ["", "## Tests proposés (IA, à préenregistrer si tu valides)", ""]
        L += [f"- **{x.get('sujet')}** — test : {x.get('test')} ; données : {x.get('donnees')} ; critère : {x.get('critere')}"
              for x in b["tests_proposes"]]
    if b.get("tests_ecartes"):
        L += ["", "## Tests écartés par le code (contraires aux règles)", ""]
        L += [f"- {x.get('sujet')} : {x.get('motif')}" for x in b["tests_ecartes"]]
    if b.get("statuts_a_revoir"):
        L += ["", "## Statuts à revoir (IA)", ""] + [f"- `{x.get('hypothese')}` → {x.get('propose')} : {x.get('avis')}"
                                                       for x in b["statuts_a_revoir"]]
    if b.get("statuts_inconnus"):
        L += ["", "## Statuts écartés (hypothèse inconnue du registre)", ""]
        L += [f"- `{x.get('hypothese')}` → {x.get('propose')}" for x in b["statuts_inconnus"]]
    if b.get("questions_pour_l_auteur"):
        L += ["", "## Questions pour toi (IA)", ""] + [f"- {q}" for q in b["questions_pour_l_auteur"]]
    L += ["", f"---", f"Bilan rédigé par : {ia or 'aucune IA (relevé brut)'}."]
    return "\n".join(L) + "\n"


def principal(aujourdhui: datetime | None = None, appel=None) -> dict:
    import decouverte_ia as dia
    maintenant = aujourdhui or datetime.now(timezone.utc)
    releves = _lire(RELEVES, [])
    depuis = releves[-1]["jusqua"] if releves else ""
    jusqua = maintenant.strftime("%Y-%m-%dT%H:%M:%SZ")
    r = rassembler(depuis, maintenant.date().isoformat())
    compteur = dia.Compteur()
    b = filtrer_bilan(demander_bilan(r, compteur, appel) if dia.ordre_modeles() else {}, r["H"])
    ia = ", ".join(m for m in compteur.modeles if " : " not in m)
    date = maintenant.date().isoformat()
    texte = markdown(date, depuis, r, b, ia)
    releves.append({"date": date, "depuis": depuis, "jusqua": jusqua, "nom": f"releve-carte-{date}.md",
                    "apports": len(r["nouveaux"]), "echus": len(r["echus"]), "autopsies": len(r["autopsies"]),
                    "resume": (b.get("resume") or "")[:500], "markdown": texte})
    DOSSIER.mkdir(parents=True, exist_ok=True)
    RELEVES.write_text(json.dumps(releves, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"date": date, "apports": len(r["nouveaux"]), "echus": len(r["echus"]), "autopsies": len(r["autopsies"]),
            "appels_ia": compteur.appels, "jetons_entree": compteur.entree, "jetons_sortie": compteur.sortie}


if __name__ == "__main__":
    print(json.dumps(principal(), ensure_ascii=False))    # chiffres seulement (le contenu est privé)
    sys.exit(0)

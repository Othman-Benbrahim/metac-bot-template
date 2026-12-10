"""Mode « question » de la page de recherche (2026-12-05, 23 h 19, l'auteur : « on ne peut pas le faire maintenant ? »).

Une question précise (« Will Lavrov visit Florida before December 31? ») ne se juge pas comme un mot : un article est
utile s'il aide à TRANCHER. Sans modèle de langue :
1. DÉCOUPAGE : objets nommés de la question (noms propres), famille et mots propres à la famille, échéance, acteurs
   et sources si la question est au registre questions-acteurs.jsonl.
2. FILTRES DURS : espace actualité ; article des RECENT derniers jours et pas postérieur à l'échéance ; au moins un
   objet nommé dans le titre, sa traduction ou ses mots-clés (si la question en a).
3. SCORE (poids fixés ici, à apprendre plus tard sur les notes « utile pour trancher ») : part des objets trouvés,
   mots de la famille, proximité de sens avec la question entière (petit modèle local, si disponible), qualité de la
   source selon les notes, fraîcheur.
Les notes données dans ce mode gardent la QUESTION entière (champ q) et mode = « question ».
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

import recherche_index as ri

RECENT = 60
POIDS = {"objets": 2.0, "famille": 0.6, "sens": 2.0, "source": 1.0, "fraicheur": 0.4}   # poids de départ (à la main)
POIDS_FICHIER = ri.INDEX.parent / "poids-question.json"   # poids appris (apprentissage_question.py), s'ils ont gagné


def poids_actuels(fichier: Path = POIDS_FICHIER) -> dict:
    """Poids en service : ceux appris et retenus par le protocole continu, sinon ceux de départ."""
    try:
        d = json.loads(fichier.read_text(encoding="utf-8"))
        p = {k: float(d["poids"][k]) for k in POIDS}
        return p
    except (OSError, ValueError, KeyError, TypeError):
        return dict(POIDS)
MOTS_FAMILLE = {   # tournures qui aident à trancher, par famille (anglais et français)
    "rencontre": "visit visits meeting meet meets talks summit trip travel call phone visite rencontre sommet entretien",
    "election": "election vote poll polls polling candidate campaign ballot runoff élection scrutin sondage candidat",
    "maintien": "resign resignation ousted fired step down impeachment confidence démission limogé motion censure",
    "accord_general": "agreement deal treaty signed negotiations talks accord traité négociations signature",
    "accord_conflit": "ceasefire truce hostages peace talks cessez-le-feu trêve otages",
    "conflit_escalade": "strike strikes attack troops missile drone offensive frappe attaque troupes missile offensive",
    "justice": "court ruling judge trial verdict indictment appeal tribunal jugement procès verdict appel",
    "banque_centrale": "rate rates cut hike fed fomc ecb inflation taux baisse hausse banque centrale",
    "marche_prix": "price prices record high low rally falls surges prix record hausse baisse",
    "statistique_publiee": "data report figures released statistics données rapport chiffres publiés",
    "autorisation_reglementaire": "approval approved fda authorization ban decision approbation autorisation interdiction",
    "procedure_legislative": "bill vote parliament senate assembly law passed dissolved loi vote parlement assemblée dissolution",
    "action_executive": "order announces declares executive withdraw decree annonce décret retrait",
    "entreprise": "funding round valuation ipo acquisition deal levée valorisation rachat",
    "technologie_ia": "model release launch benchmark ai modèle sortie lancement",
    "distinction_classement": "award prize ranking winner record prix classement lauréat",
    "sport": "match final win wins cup championship finale victoire coupe championnat",
    "sante_epidemie": "outbreak cases deaths virus epidemic épidémie cas décès virus",
    "climat_catastrophe": "storm flood earthquake hurricane wildfire tempête inondation séisme ouragan incendie",
    "jalon_projet": "launch delay completed milestone lancement retard achèvement",
}
TITRES = set("minister foreign president prime secretary chancellor king queen governor senator representative ceo "
             "chair chairman general state states united national federal government republic democratic official "
             "officials department ministry office".split())
MOIS = set("january february march april may june july august september october november december jan feb mar apr jun "
           "jul aug sep sept oct nov dec monday tuesday wednesday thursday friday saturday sunday".split())
# adjectifs de nationalité : ne désignent pas un acteur (correction de l'auteur sur « Russian », 2026-12-05)
NATIONALITES = set("russian ukrainian chinese american iranian israeli palestinian british french german italian spanish "
                   "japanese korean indian pakistani turkish saudi syrian lebanese iraqi afghan egyptian european african "
                   "asian arab venezuelan mexican brazilian argentinian canadian australian polish dutch belgian swiss "
                   "swedish norwegian finnish danish greek hungarian romanian serbian georgian armenian azerbaijani "
                   "taiwanese vietnamese thai indonesian filipino nigerian ethiopian sudanese yemeni qatari emirati "
                   "cuban colombian chilean peruvian north south western eastern".split())
# mots à majuscule qui ne désignent rien de précis (2026-12-06 : « U.S », « EST », « Week » ramenaient n'importe quoi)
GENERIQUES = set("u.s us usa u.k uk eu un est pst gmt utc week weekend day year today christmas new old".split())
DERNIER_GENERIQUE = set("court council assembly summit government party framework bank parliament senate house "
                        "committee commission ministry agency office association union league conference".split())
VIDES = set("will the a an of to in on at by for and or is are be as with from before after than more less least "
            "any this that which who what when how many much there their its his her between during end".split())


def decouper(question: str, registre: Path = Path("registre/questions-acteurs.jsonl"), aujourdhui: date | None = None) -> dict:
    import brique_marche as bm
    from familles_situation import familles
    q = " ".join((question or "").split())
    objets, groupes, courant, fin_prec = [], [], [], -2
    for m in re.finditer(r"\b[A-ZÀ-Ý][\w&'’.-]*", q):           # un nom par mot (pastilles) ; les mots qui se
        w = re.sub(r"['’]s$", "", m.group(0)).strip(".")        # suivent forment UNE entité (« Sergey Lavrov »)
        garde = not (len(w) < 3 or w.lower() in VIDES or w.lower() in TITRES or w.lower() in MOIS
                     or w.lower() in NATIONALITES or w.lower() in GENERIQUES or w.isdigit())
        suite = (q[fin_prec:m.start()].strip() == "" and not re.search(r"['’]s$", q[:fin_prec])) if fin_prec >= 0 else False
        if garde:
            if not (suite and courant):
                courant = []
                groupes.append(courant)
            if w.lower() not in [o.lower() for o in objets]:
                objets.append(w)
                courant.append(w)
        else:
            courant = []
        fin_prec = m.end()
    groupes = [g for g in groupes if g]
    fam = familles(q)
    acteurs, sources = [], []
    if registre.exists():
        for l in registre.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if ri.norme(d.get("titre") or "") == ri.norme(q):
                acteurs, sources = d.get("acteurs") or [], d.get("sources") or []
                break
    return {"question": q, "objets": objets[:8], "groupes": [g for g in groupes if set(g) & set(objets[:8])],
            "familles": fam,
            "mots_famille": sorted({w for f in fam for w in MOTS_FAMILLE.get(f, "").split()}),
            "echeance": bm.echeance(q, aujourdhui), "acteurs": acteurs, "sources": sources}


def _plat(t: str) -> set[str]:
    return ri._plat(t)


PAYS_FICHIER = Path(__file__).resolve().parent / "donnees" / "pays.txt"
FACTEUR = {"nom propre": 1.5, "pays": 1.0, "mot": 0.6, "institution générique": 0.3}   # 2026-12-06, 8 h 05 (auteur)


def _pays() -> set[str]:
    try:
        return {l.strip() for l in PAYS_FICHIER.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")}
    except OSError:
        return set()


def priorites(c, entites: list[list[str]], mots_seuls: bool = False) -> list[dict]:
    """Force de ciblage de chaque entité (2026-12-06, remarque de l'auteur : un pays précise une recherche, un nom
    propre encore plus) : rareté dans l'index (log de N / nombre d'articles qui la contiennent) × facteur de catégorie
    (nom propre 1,5 ; pays 1 ; mot 0,6). Les plus fortes d'abord."""
    import math
    pays = _pays()
    n = max(1, c.execute("SELECT COUNT(*) FROM docs").fetchone()[0])
    out = []
    for g in entites:
        nom = " ".join(g)
        generique = all(w.lower() in DERNIER_GENERIQUE or w.lower() in TITRES for w in g)   # « Assembly », « Court »
        cat = ("mot" if mots_seuls else "institution générique" if generique else
               "pays" if nom.lower() in pays or g[-1].lower() in pays else "nom propre")
        cle = g[-1] if not (len(g) > 1 and g[-1].lower() in DERNIER_GENERIQUE) else nom
        try:
            df = c.execute("SELECT COUNT(*) FROM docs_fts WHERE docs_fts MATCH ?",
                           ("{titre mots titre_fr} : " + " ".join(f'"{w}"' for w in re.findall(r"\w+", cle)),)).fetchone()[0]
        except Exception:
            df = 0
        rarete = math.log((n + 1) / (df + 1)) + 1
        out.append({"nom": nom, "categorie": cat, "articles": df, "poids": round(rarete * FACTEUR[cat], 2)})
    return out


def profil(c, dec: dict) -> dict:
    """Entités de la question et leur force de ciblage (2026-12-06, 7 h 57 et 8 h 05, remarques de l'auteur) :
    une ENTITÉ (« Sergey Lavrov ») compte une fois et se trouve par son mot distinctif (le dernier), ou par tous ses mots
    si ce dernier est générique ; sans nom propre, les mots importants de la question servent d'entités."""
    if dec.get("corrige"):
        entites = [[o] for o in dec["objets"]]
    elif dec.get("groupes"):
        entites = dec["groupes"]
    else:
        entites = [[w] for w in dict.fromkeys(w.lower() for w in re.findall(r"[A-Za-zÀ-ÿ][\w-]{3,}", dec["question"])
                                              if w.lower() not in VIDES and w.lower() not in MOIS)][:10]

    def cles(g):
        if len(g) > 1 and g[-1].lower() in DERNIER_GENERIQUE:
            return [_plat(" ".join(g))]
        return [_plat(g[-1])]
    mots_seuls = not dec.get("groupes") and not dec.get("corrige")
    prio = priorites(c, entites, mots_seuls=mots_seuls)
    return {"entites": entites, "entites_plates": [cles(g) for g in entites], "poids": [p["poids"] for p in prio],
            "seuil": min(2, len(entites)), "mots_seuls": mots_seuls,
            "priorites": sorted(prio, key=lambda p: -p["poids"])}


def ciblage(prof: dict, texte: set[str]) -> tuple[list[int], float, bool]:
    """(entités trouvées, part de la force trouvée, assez ?) pour un texte déjà aplati (_plat). Assez : PLUS de la
    moitié de la force de ciblage (« Eisenkot » seul oui, « Israel » seul non ; deux noms de force égale ensemble),
    ou, sans nom propre, au moins deux mots importants."""
    ent, plates, poids = prof["entites"], prof["entites_plates"], prof["poids"]
    couvre = [i for i, g in enumerate(plates) if any(p and p <= texte for p in g)]
    force = sum(poids[i] for i in couvre) / max(1e-9, sum(poids)) if ent else 1.0
    if not ent:
        return couvre, force, True
    if prof["mots_seuls"]:
        return couvre, force, len(couvre) >= prof["seuil"]
    return couvre, force, len(couvre) == len(ent) or force > 0.5 + 1e-9


EXPLORATION_TOUS = 10     # 2026-12-05, 23 h 36 : un résultat sur 10 vient de l'extérieur des filtres (marqué)


def nettoyer_objets(objets) -> list[str]:
    out = []
    for o in objets or []:
        o = " ".join(str(o).split())[:60]
        if len(o) >= 2 and o.lower() not in [x.lower() for x in out]:
            out.append(o)
    return out[:12]


def chercher_question(c, question: str, n: int = 200, plongeur=None, stats=None, aujourdhui: date | None = None,
                      registre: Path = Path("registre/questions-acteurs.jsonl"), objets=None, carnet=None) -> dict:
    """{"decoupage": …, "resultats": [… avec score_question et raisons]} ; plongeur(textes) -> vecteurs, facultatif.
    objets : noms corrigés par l'auteur (pastilles retirées ou ajoutées), à la place de ceux lus dans la question.
    Un résultat sur EXPLORATION_TOUS vient de l'extérieur des filtres (champ exploration, avec le motif d'exclusion) :
    s'ils sont souvent jugés utiles, les filtres sont trop stricts.
    carnet : briques de recherche (recherche_briques, 2026-12-06) ; les résultats des sources ciblées par les noms et
    la famille de la question passent en tête (étiquette « ciblée »), avant le créneau d'exploration."""
    auj = aujourdhui or date.today()
    dec = decouper(question, registre, auj)
    if objets is not None:
        dec["objets_lus"], dec["objets"], dec["corrige"] = dec["objets"], nettoyer_objets(objets), True
    termes = dec["objets"] + [a for a in dec["acteurs"] if len(a) < 40]
    mots = sorted({w for t in termes for w in re.findall(r"\w+", t) if len(w) > 2 and w.lower() not in GENERIQUES})
    if not mots:
        mots = [w for w in re.findall(r"\w+", dec["question"]) if len(w) > 3 and w.lower() not in VIDES][:8]
    if not mots:
        return {"decoupage": dec, "resultats": []}
    expr = "{titre mots titre_fr} : (" + " OR ".join(f'"{m}"' for m in mots[:20]) + ")"
    debut = (auj - timedelta(days=RECENT)).isoformat()
    fin = dec["echeance"] or "9999"
    # 2026-12-10 : le puits entre dans l'espace « actualité » (≈ 4 000 articles par jour) ; les 600 lus sont désormais
    # les mieux classés (BM25) de la fenêtre élargie d'un jour de chaque côté (les exclus « hors fenêtre » restent montrés),
    # et non 600 pris au hasard de l'index.
    genres = ri.ESPACES["actualite"]
    marge_debut = (date.fromisoformat(debut) - timedelta(days=1)).isoformat()
    lignes = c.execute("SELECT d.lien, d.titre, d.date, d.source, d.genre, COALESCE(d.mots, ''), COALESCE(d.titre_fr, ''), "
                       "COALESCE(d.themes, '') FROM docs_fts JOIN docs d ON d.rowid = docs_fts.rowid WHERE docs_fts "
                       f"MATCH ? AND d.genre IN ({','.join('?' * len(genres))}) AND substr(COALESCE(d.date, ''), 1, 10) >= ? "
                       "ORDER BY bm25(docs_fts) LIMIT 600", (expr, *genres, marge_debut)).fetchall()
    objets_plats = [(o, _plat(o)) for o in dec["objets"]]
    prof = profil(c, dec)
    entites, entites_plates, poids_ent = prof["entites"], prof["entites_plates"], prof["poids"]
    seuil, mots_seuls = prof["seuil"], prof["mots_seuls"]
    dec["priorites"] = prof["priorites"]
    cue = set(dec["mots_famille"])
    candidats, exclus = [], []
    for lien, titre, d, src, genre, mo, fr, th in lignes:
        jour = (d or "")[:10]
        texte = _plat(f"{titre} {fr} {mo}")
        trouves = [o for o, p in objets_plats if p and p <= texte]
        couvre, force, assez = ciblage(prof, texte)
        n_ent = len(couvre)
        motif = ("hors de la fenêtre de dates" if jour and (jour < debut or jour > fin) else
                 "aucun nom de la question" if entites and n_ent == 0 else
                 "pas assez de noms de la question" if not assez else None)
        if motif:
            exclus.append({"lien": lien, "titre": titre, "date": d, "source": src, "genre": genre, "mots": mo,
                           "titre_fr": fr, "themes": th, "objets_trouves": trouves,
                           "mots_famille_trouves": sorted(set(dec["mots_famille"]) & texte), "exploration": True,
                           "motif_exclusion": motif, "score_question": 0.0, "raisons": {}})
            continue
        candidats.append({"lien": lien, "titre": titre, "date": d, "source": src, "genre": genre, "mots": mo,
                          "titre_fr": fr, "themes": th, "objets_trouves": trouves, "entites": n_ent,
                          "poids_couvert": sum(poids_ent[i] for i in couvre) / max(1e-9, sum(poids_ent)),
                          "toutes": bool(entites) and n_ent == len(entites),
                          "mots_famille_trouves": sorted(cue & texte)})
    sens = {}
    if plongeur and candidats:
        try:
            import numpy as np
            textes = [dec["question"]] + [x["titre_fr"] or x["titre"] for x in candidats[:150]]
            v = np.asarray(plongeur(textes), dtype=float)
            v = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-12)
            for x, s in zip(candidats[:150], v[1:] @ v[0]):
                sens[x["lien"]] = float(s)
        except Exception:
            sens = {}
    import recherche_boucle as rb
    poids = poids_actuels()
    for x in candidats:
        jour = (x["date"] or "")[:10]
        age = (auj - date.fromisoformat(jour)).days if jour else RECENT
        parts = {"objets": x["poids_couvert"] if entites else 0.5,   # part de la FORCE des entités trouvée
                 "famille": min(1.0, len(x["mots_famille_trouves"]) / 2),
                 "sens": sens.get(x["lien"], 0.0),
                 "source": rb.utilite(x["source"], stats or {}),
                 "fraicheur": max(0.0, 1 - age / RECENT)}
        x["score_question"] = round(sum(poids[k] * v for k, v in parts.items()), 3)
        x["raisons"] = {k: round(v, 2) for k, v in parts.items()}
    import recherche_briques as rbq
    cles = sorted(set(rbq.cles_texte(" ".join(dec["objets"]))) | {f"famille:{f}" for f in dec["familles"]})
    rbq.marquer(candidats, rbq.sources_ciblees(carnet or {}, cles))
    for x in exclus:
        x["ciblee"] = False
    # sources ciblées d'abord, puis toutes les entités d'abord, puis le score
    candidats.sort(key=lambda x: (x["ciblee"], x["toutes"], x["score_question"]), reverse=True)
    garde = candidats[:max(1, min(int(n), 500))]
    exclus.sort(key=lambda x: x["date"] or "", reverse=True)       # les plus récents des exclus
    out, k = [], 0
    for i, x in enumerate(garde):
        out.append(x)
        if (i + 2) % EXPLORATION_TOUS == 0 and k < len(exclus):      # dixième place de chaque page
            out.append(exclus[k])
            k += 1
    if not garde and exclus:
        out = exclus[:3]
    elif len(garde) < EXPLORATION_TOUS - 1 and exclus:        # liste courte : un exploratoire à la fin
        out.append(exclus[0])
    return {"decoupage": dec, "resultats": out, "sens": bool(sens), "exclus": len(exclus)}


def liste_questions(registre: Path, notes: dict[str, int] | None = None) -> list[dict]:
    """Questions ouvertes du bot (registre questions-acteurs.jsonl), à cliquer sur la page (2026-12-05, 23 h 27) :
    échéance la plus proche d'abord ; nombre de notes déjà données pour chacune."""
    import recherche_nuages as rn
    out, vus = [], set()
    if registre.exists():
        for l in registre.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(l)
            except ValueError:
                continue
            t = " ".join(str(d.get("titre") or "").split())
            if not t or ri.norme(t) in vus:
                continue
            vus.add(ri.norme(t))
            out.append({"titre": t, "fin": str(d.get("fin") or "")[:10], "famille": rn.famille(t), "url": d.get("url"),
                        "notes": (notes or {}).get(ri.norme(t), 0)})
    return sorted(out, key=lambda x: x["fin"] or "9999")

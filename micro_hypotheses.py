"""Automate des micro-hypothèses de la carte (preenregistrements/micro-hypotheses.md, validé par l'auteur le 2026-12-11
à 14 h 40). Un lot par semaine sur le serveur.

    uv run python micro_hypotheses.py            # lot complet (tests + agents)
    uv run python micro_hypotheses.py --sans-agents

Sortes : relations existantes (fiches et ponts) ; chaînes A → C issues de A → B et B → C confirmées (second lot, avec
sa propre correction) ; angles morts (paires de compartiments à série sans lien). Test : variations d'une période à
l'autre ; découverte (2022 et avant) puis confirmation (2023 et après) ; Benjamini-Hochberg à 5 %.
Droits sur la carte : registre/micro-hypotheses/carte-auto.json (lu par ecosystemes.charger) — statut vérifié /
contesté des relations « à vérifier », relations « ombre » pour les angles morts d'une même fiche. Rien n'entre dans le bot.
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import NormalDist

import numpy as np

import adaptateurs as ad
import calibrer as cb
import ecosystemes as ec

DOSSIER = Path("registre/micro-hypotheses")
FIN_DECOUVERTE = "2022"
RETARD_MAX, N_MIN, Q = 12, 24, 0.05
RETARD_CHAINE_MAX = 24
MAX_CHERCHEUR, MAX_RELECTEUR = 20, 40
N = NormalDist()


# ------------------------------------------------------------------ séries alignées
def plus_ancienne(noeud: dict, reg: Path, sauf: str | None = None) -> tuple[str, list] | None:
    """Série du compartiment qui remonte dans la période de découverte (la plus ancienne), ou None."""
    import carte
    best = None
    for tr in noeud.get("traces") or []:
        b = tr.get("adaptateur")
        if not b or b == sauf or carte.est_compte_a_rebours(b):
            continue
        try:
            s = ad.lire(b, reg)
        except Exception:
            continue
        if len(s) >= cb.N_MIN and s[0][0][:4] <= FIN_DECOUVERTE and (best is None or s[0][0] < best[1][0][0]):
            best = (b, s)
    return best


class Series:
    def __init__(self, noeuds: dict, reg: Path):
        self.s = {nid: cb.premiere_serie(n, reg) for nid, n in noeuds.items()}
        self.s = {k: v for k, v in self.s.items() if v[0]}
        # 2026-12-13 (préenregistrement hypotheses-actualite, ajout 1a, et demande de l'auteur « s'occuper des grises ») :
        # un compartiment dont la première série n'a aucun point dans la période de découverte prend, s'il en a une,
        # une autre de ses séries qui y remonte (la plus ancienne)
        for nid, (a, serie) in list(self.s.items()):
            if not any(j[:4] <= FIN_DECOUVERTE for j, _ in serie):
                alt = plus_ancienne(noeuds[nid], reg, a)
                if alt:
                    self.s[nid] = alt
        self._g = {}

    def groupe(self, nid: str, pas: str) -> dict[str, float]:
        if (nid, pas) not in self._g:
            self._g[(nid, pas)] = cb.regrouper(self.s[nid][1], pas)
        return self._g[(nid, pas)]

    def paire(self, a: str, b: str):
        sa, sb = self.s[a][1], self.s[b][1]
        pas = "semaine" if max(cb.pas_jours(sa), cb.pas_jours(sb)) <= 10 else "mois"
        ga, gb = self.groupe(a, pas), self.groupe(b, pas)
        cles = sorted(set(ga) & set(gb))
        if len(cles) < 3:
            return None
        x, y = np.array([ga[k] for k in cles]), np.array([gb[k] for k in cles])
        return [k[:4] for k in cles[1:]], np.diff(x), np.diff(y), pas


def r_retard(an: list[str], x: np.ndarray, y: np.ndarray, k: int, periode: str) -> tuple[float, int]:
    """Corrélation de x(t) avec y(t + k), t et t + k dans la période (« d » : ≤ 2022 ; « c » : ≥ 2023)."""
    n = len(x)
    if k >= n:
        return 0.0, 0
    a = np.array(an)
    dedans = (a <= FIN_DECOUVERTE) if periode == "d" else (a > FIN_DECOUVERTE)
    ok = dedans[: n - k] & dedans[k:]
    xa, yb = x[: n - k][ok], y[k:][ok]
    if len(xa) < N_MIN or xa.std() == 0 or yb.std() == 0:
        return 0.0, len(xa)
    return float(np.corrcoef(xa, yb)[0, 1]), len(xa)


def p_de(r: float, n: int, unilateral: bool) -> float:
    if n < N_MIN:
        return 1.0
    z = math.atanh(max(-0.999999, min(0.999999, r))) * math.sqrt(n - 3)
    return (1 - N.cdf(z)) if unilateral else 2 * (1 - N.cdf(abs(z)))


def bh(ps: list[float], q: float = Q) -> list[bool]:
    """Benjamini-Hochberg : quelles hypothèses survivent."""
    m = len(ps)
    if not m:
        return []
    ordre = sorted(range(m), key=lambda i: ps[i])
    seuil = 0
    for rang, i in enumerate(ordre, 1):
        if ps[i] <= q * rang / m:
            seuil = rang
    garde = set(ordre[:seuil])
    return [i in garde for i in range(m)]


def tester(S: Series, H: list[dict]) -> list[dict]:
    """Découverte puis confirmation pour une liste d'hypothèses (un lot, une correction)."""
    for h in H:
        al = S.paire(h["de"], h["vers"])
        h["pas"] = al[3] if al else None
        if not al:
            h.update(p_d=1.0, r_d=0.0, n_d=0)
            continue
        an, x, y, _ = al
        if h.get("k_fixe") is not None:
            r, n = r_retard(an, x, y, h["k_fixe"], "d")
            h.update(k=h["k_fixe"], r_d=r, n_d=n, p_d=p_de(r, n, False))
        else:
            k0 = h.get("k_min", 0)
            best = max((r_retard(an, x, y, k, "d") + (k,) for k in range(k0, RETARD_MAX + 1)), key=lambda t: abs(t[0]))
            r, n, k = best
            h.update(k=k, r_d=r, n_d=n, p_d=min(1.0, p_de(r, n, False) * (RETARD_MAX + 1 - k0)))
        h["_al"] = al
    s1 = bh([h["p_d"] for h in H])
    surv = [h for h, ok in zip(H, s1) if ok]
    ids_surv = {id(h) for h in surv}
    for h in surv:
        an, x, y, _ = h["_al"]
        r, n = r_retard(an, x, y, h["k"], "c")
        sens = 1 if h["r_d"] > 0 else -1
        h.update(r_c=r, n_c=n, p_c=p_de(sens * r, n, True))
    s2 = bh([h["p_c"] for h in surv])
    for h, ok in zip(surv, s2):
        h["tient"] = bool(ok)
    for h in H:
        h.pop("_al", None)
        h.setdefault("tient", False)
        h["decouverte_ok"] = id(h) in ids_surv
        if h["tient"]:
            h["sens"] = "+" if h["r_d"] > 0 else "-"
    return H


# Filtres des angles morts (proposés après le passage d'essai, validés par l'auteur le 2026-12-11 à 16 h 14) :
# 1 au moins une période de décalage ; 2 pas deux séries de même source ou de même nature ; 3 une fois chaque paire.
METEO = {"meteo", "climat", "era5", "pluie"}


def meme_nature(sa: str, sb: str) -> bool:
    fa, fb = sa.split(":")[0], sb.split(":")[0]
    return fa == fb or (fa in METEO and fb in METEO)


# Filtres ajoutés le 2026-12-14 (preenregistrements/micro-hypotheses.md, ajout du 14/12, accord de l'auteur à 15 h 20 :
# « ça évitera les faux positifs ») ; appliqués à partir du lot suivant, quel que soit le résultat, jamais à rebours.
# F1 : deux séries qui mesurent la même quantité ne sont pas testées (même série transformée, même paire de pays dans les
#      deux sens, deux mesures d'un même lieu d'une même source, même taux venant de deux sources).
EQUIVALENTS = [{"bis_taux:XM", "fred:ECBDFR"}, {"bis_taux:US", "fred:DFF", "fred:FEDFUNDS"}]
# trafic d'un port ou d'un détroit : une seule source (FMI PortWatch) sous plusieurs préfixes ; premier paramètre = lieu
PORTWATCH = {"portwatch", "portwatch_long", "portwatch_ref", "port"}


def meme_quantite(sa: str, sb: str) -> bool:
    def base(x):
        p = x.split(":")
        while len(p) > 1 and (p[-1][:3] == "var" and p[-1][3:].isdigit()):
            p = p[:-1]
        return ["portwatch"] + p[1:] if p[0] in PORTWATCH else p
    a, b = base(sa), base(sb)
    if a == b:
        return True
    if a[0] in METEO and b[0] in METEO and a[1:] == b[1:]:
        return True                                     # même lieu, deux sources météo
    if a[0] == b[0] == "gestes" and len(a) == len(b) == 3 and a[1:] == b[1:][::-1]:
        return True
    if a[0] == b[0] == "portwatch" and len(a) >= 2 and len(b) >= 2 and a[1] == b[1]:
        return True                                     # deux mesures de trafic d'un même port ou détroit
    return any({":".join(a), ":".join(b)} <= e for e in EQUIVALENTS)


# F2 : à retard 0, une relation qui tient est un « co-mouvement » (ni vérifiée ni contestée dans un sens) ; une chaîne
#      à retard 0 n'entre pas en ombre.
# F3 : une mesure proposée par le chercheur n'est gardée que si son adresse répond (code < 400).
def adresse_repond(url: str) -> str | None:
    """None si l'adresse répond ; sinon le motif du rejet."""
    if not url.startswith(("http://", "https://")):
        return "pas d'adresse"
    try:
        import httpx
        import politesse
        with httpx.Client(headers={"User-Agent": politesse.UA}, timeout=20, follow_redirects=True) as c:
            if not politesse.autorise(c, url):
                return "refusée par robots.txt"
            with c.stream("GET", url) as r:
                return None if r.status_code < 400 else f"adresse qui ne répond pas (code {r.status_code})"
    except Exception as e:
        return f"adresse qui ne répond pas ({type(e).__name__})"


def delai_texte(k: int, pas: str) -> str:
    j = k * (7 if pas == "semaine" else 30)
    return "immédiat" if j == 0 else f"{j} jours"


# ------------------------------------------------------------------ agents (modèles gratuits)
def agent(messages: list[dict], compteur) -> dict:
    import decouverte_ia as dia
    try:
        return dia.demander(messages, compteur) or {}
    except Exception:
        return {}


def relecteur(h: dict, noms: dict, compteur) -> dict:
    texte = (f"Deux séries mesurées bougent ensemble avec un décalage de {delai_texte(h['k'], h['pas'])} :\n"
             f"- A : {noms.get(h['de'], h['de'])} (série {h['serie_de']})\n- B : {noms.get(h['vers'], h['vers'])} (série {h['serie_vers']})\n"
             f"Sens : quand A varie, B varie ensuite dans le sens {'identique' if h['sens'] == '+' else 'opposé'}.\n"
             "Sans recalculer, dis s'il existe un mécanisme plausible de A vers B, ou si c'est probablement une cause "
             "commune ou une coïncidence. Réponds en JSON : "
             '{"avis": "mecanisme_plausible|cause_commune|coincidence|inconnu", "explication": "une ou deux phrases"}')
    d = agent([{"role": "system", "content": "Tu es un relecteur prudent et bref. Tu réponds en français."},
               {"role": "user", "content": texte}], compteur)
    avis = d.get("avis") if d.get("avis") in ("mecanisme_plausible", "cause_commune", "coincidence") else "inconnu"
    return {"avis": avis, "explication": str(d.get("explication") or "")[:400]}


def chercheur(nid: str, noeud: dict, compteur, ancienne: bool = False) -> dict:
    """2026-12-15 (demande de l'auteur, 11 h 23 : « branche la recherche du modèle à Keenable ») : la mesure est cherchée
    par Keenable et choisie DANS la liste des résultats (même procédure que puits_grises.chercher_puits : adresse
    vérifiée, accès payant, série annuelle et historique trop récent écartés) ; le modèle n'invente plus d'adresse. Si la
    recherche ne donne rien, on retombe sur l'ancienne question au modèle, marquée « de mémoire »."""
    from datetime import datetime, timezone
    try:
        import puits_grises as pg
        r = pg.chercher_puits(nid, noeud, compteur, datetime.now(timezone.utc).date().isoformat())
    except Exception as e:
        r = {"statut": "introuvable", "raison": f"recherche en panne ({type(e).__name__})"}
    if r.get("statut") == "propose":
        return {"serie": r["serie"], "source": r.get("domaine", ""), "identifiant": r["url"], "url": r["url"],
                "certitude": "moyenne", "par": "keenable", "debut": r.get("debut", ""), "pas": r.get("pas", ""),
                "acces": r.get("acces", "")}
    if r.get("statut") == "ecarte":
        return {"serie": r.get("serie", ""), "source": r.get("domaine", ""), "identifiant": "", "url": r.get("url", ""),
                "certitude": "faible", "par": "keenable", "rejetee": r.get("raison", "écartée")}
    return {**memoire(nid, noeud, compteur, ancienne), "par": "memoire", "recherche": r.get("raison", "")}


def memoire(nid: str, noeud: dict, compteur, ancienne: bool = False) -> dict:
    texte = (f"Compartiment d'une carte des écosystèmes : « {noeud.get('nom', nid)} » ({nid}).\n"
             "Propose UNE série chronologique publique, gratuite et sans inscription payante, mise à jour au moins "
             "chaque mois, qui mesurerait ce compartiment"
             + (" et dont l'historique commence AVANT 2022 (la série actuelle est trop récente)" if ancienne else "") + ". Donne la source, l'identifiant exact de la série (par exemple "
             "un code FRED) et l'adresse. Si tu n'en connais pas de sûre, dis-le. Réponds en JSON : "
             '{"serie": "nom", "source": "organisme", "identifiant": "code", "url": "https://...", "certitude": "haute|moyenne|faible"}')
    d = agent([{"role": "system", "content": "Tu es un documentaliste prudent ; tu n'inventes pas d'identifiant."},
               {"role": "user", "content": texte}], compteur)
    return {k: str(d.get(k) or "")[:300] for k in ("serie", "source", "identifiant", "url", "certitude")}


def verifier(m: dict) -> dict:
    """F3 : la proposition reste écrite (pour ne pas redemander), marquée rejetée si son adresse ne répond pas."""
    motif = adresse_repond(m.get("url", ""))
    return m if motif is None else {**m, "rejetee": motif}


# ------------------------------------------------------------------ lot
def lot(reg: Path = ad.REG, agents: bool = True, dossier_carte: Path = ec.DOSSIER) -> dict:
    s = ec.assembler(ec.charger(dossier_carte, automatique=False))
    noeuds = {n["id"]: n for n in s["noeuds"]}
    noms = {nid: n.get("nom", nid) for nid, n in noeuds.items()}
    S = Series(noeuds, reg)
    lies = set()
    H = []
    for r in s["relations"]:
        if r.get("module") or r["de"] == r["vers"]:
            continue
        lies |= {(r["de"], r["vers"]), (r["vers"], r["de"])}
        if r["de"] in S.s and r["vers"] in S.s and not meme_quantite(S.s[r["de"]][0], S.s[r["vers"]][0]):
            H.append({"sorte": "relation", "de": r["de"], "vers": r["vers"], "effet_ecrit": r.get("effet"),
                      "statut_avant": r.get("statut")})
    for p in s["ponts"]:
        if not p["resolu"] or p["de"] == p["vers"]:
            continue
        lies |= {(p["de"], p["vers"]), (p["vers"], p["de"])}
        if p["de"] in S.s and p["vers"] in S.s and not meme_quantite(S.s[p["de"]][0], S.s[p["vers"]][0]):
            H.append({"sorte": "pont", "de": p["de"], "vers": p["vers"], "effet_ecrit": None})
    ids = sorted(S.s)
    paires_vues = set()
    for a in ids:
        for b in ids:
            sa, sb = S.s[a][0], S.s[b][0]
            if (a == b or (a, b) in lies or sa == sb or not cb.compatibles(sa, sb) or meme_nature(sa, sb)
                    or meme_quantite(sa, sb) or (sa, sb) in paires_vues):
                continue
            paires_vues.add((sa, sb))                       # filtre 3 : une seule fois chaque paire de séries
            H.append({"sorte": "angle_mort", "de": a, "vers": b, "effet_ecrit": None, "k_min": 1})
    for h in H:
        h["serie_de"], h["serie_vers"] = S.s[h["de"]][0], S.s[h["vers"]][0]
    tester(S, H)
    confirmees = [h for h in H if h["tient"] and h["sorte"] in ("relation", "pont")]
    par_de = {}
    for h in confirmees:
        par_de.setdefault(h["de"], []).append(h)
    C = []
    for ab in confirmees:
        for bc in par_de.get(ab["vers"], []):
            ac = (ab["de"], bc["vers"])
            if ac[0] != ac[1] and ab["pas"] == bc["pas"] and ab["k"] + bc["k"] <= RETARD_CHAINE_MAX and ac not in lies \
                    and not meme_quantite(S.s[ac[0]][0], S.s[ac[1]][0]):
                C.append({"sorte": "chaine", "de": ac[0], "vers": ac[1], "par": ab["vers"], "k_fixe": ab["k"] + bc["k"],
                          "effet_ecrit": None, "serie_de": S.s[ac[0]][0], "serie_vers": S.s[ac[1]][0]})
    tester(S, C)
    # carte-auto
    DOSSIER.mkdir(parents=True, exist_ok=True)
    f_auto = DOSSIER / "carte-auto.json"
    A = json.loads(f_auto.read_text(encoding="utf-8")) if f_auto.exists() else {"statuts": {}, "ombre": []}
    jour = date.today().isoformat()
    for h in H:
        if not h["tient"] or h["sorte"] != "relation" or h.get("statut_avant") != "a_verifier":
            continue
        ecrit = h["effet_ecrit"]
        if h["k"] == 0:
            statut = "co_mouvement"                     # F2 : à retard 0, pas de sens
        else:
            statut = "conteste" if ecrit in ("+", "-") and ecrit != h["sens"] else "verifie"
        theme, de = h["de"].split(":", 1)
        vers = h["vers"].split(":", 1)[1]
        if statut == "co_mouvement" and f"{theme}:{de}>{vers}" in A["statuts"]:
            continue                                    # jamais à rebours : un statut déjà écrit reste tel quel
        A["statuts"][f"{theme}:{de}>{vers}"] = {
            "statut": statut, "date": jour,
            "note": (f"micro-hypothèses {jour} : {h['serie_de']} → {h['serie_vers']}, retard {h['k']} {h['pas']}(s), "
                     f"r découverte {h['r_d']:+.2f} (n {h['n_d']}), r confirmation {h['r_c']:+.2f} (n {h['n_c']}), sens écrit {ecrit}")}
    deja = {(o["de"], o["vers"]) for o in A["ombre"]}
    nouveaux = [h for h in H + C if h["tient"] and h["sorte"] in ("angle_mort", "chaine") and (h["de"], h["vers"]) not in deja
                and h.get("k", 0) > 0]                  # F2 : une chaîne à retard 0 n'entre pas en ombre
    cpt = None
    if agents:
        import decouverte_ia as dia
        cpt = dia.Compteur()
    for i, h in enumerate(nouveaux):
        rel = relecteur(h, noms, cpt) if agents and i < MAX_RELECTEUR else {"avis": "non_relu", "explication": ""}
        o = {"de": h["de"], "vers": h["vers"], "sorte": h["sorte"], "effet": h["sens"], "delai": delai_texte(h["k"], h["pas"]),
             "date": jour, "series": [h["serie_de"], h["serie_vers"]], "r_decouverte": round(h["r_d"], 3),
             "r_confirmation": round(h["r_c"], 3), "n": [h["n_d"], h["n_c"]], "relecteur": rel,
             "meme_fiche": h["de"].split(":")[0] == h["vers"].split(":")[0],
             "source": f"micro-hypothèses {jour} (registre/micro-hypotheses)",
             "texte": f"angle mort mesuré : {noms.get(h['de'])} → {noms.get(h['vers'])} ({'même sens' if h['sens'] == '+' else 'sens opposé'})"
                      + (f", par {noms.get(h['par'])}" if h.get("par") else "")}
        A["ombre"].append(o)
    f_auto.write_text(json.dumps(A, ensure_ascii=False, indent=1), encoding="utf-8")
    # mesures manquantes
    f_mm = DOSSIER / "mesures-manquantes.jsonl"
    faits = {json.loads(l)["compartiment"] for l in f_mm.read_text(encoding="utf-8").splitlines() if l.strip()} if f_mm.exists() else set()
    # 2026-12-11, 16 h 43 (ajout validé, hypotheses-actualite.md, voie a) : d'abord les compartiments dont la série est trop
    # récente pour les hypothèses d'actualité (série remontant avant 2022), puis ceux sans série ; plafond commun.
    f_ac = Path("registre/hypotheses-actualite/a-chercher.json")
    deja_anc = {json.loads(l)["compartiment"] for l in f_mm.read_text(encoding="utf-8").splitlines()
                if l.strip() and json.loads(l).get("but") == "serie_ancienne"} if f_mm.exists() else set()
    prio = [nid for nid in (json.loads(f_ac.read_text(encoding="utf-8")) if f_ac.exists() else [])
            if nid in noeuds and nid not in deja_anc] if agents else []
    sans = [nid for nid in sorted(noeuds) if nid not in S.s and nid not in faits] if agents else []
    travail = ([(nid, True) for nid in prio] + [(nid, False) for nid in sans])[:MAX_CHERCHEUR]
    with open(f_mm, "a", encoding="utf-8") as f:
        for nid, anc in travail:
            f.write(json.dumps({"compartiment": nid, "nom": noms[nid], "date": jour,
                                **({"but": "serie_ancienne"} if anc else {}), **verifier(chercheur(nid, noeuds[nid], cpt, anc))},
                               ensure_ascii=False) + "\n")
    sans = [nid for nid, _ in travail]
    def resume(L):
        return {"testees": len(L), "decouverte": sum(h["decouverte_ok"] for h in L), "tiennent": sum(h["tient"] for h in L)}
    R = {"preenregistrement": "preenregistrements/micro-hypotheses.md", "date": jour,
         "calcule": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
         "compartiments_avec_serie": len(S.s), "compartiments": len(noeuds),
         "lot1": {s_: resume([h for h in H if h["sorte"] == s_]) for s_ in ("relation", "pont", "angle_mort")},
         "lot2_chaines": resume(C),
         "verifiees": sum(v["statut"] == "verifie" and v["date"] == jour for v in A["statuts"].values()),
         "contestees": sum(v["statut"] == "conteste" and v["date"] == jour for v in A["statuts"].values()),
         "co_mouvements": sum(v["statut"] == "co_mouvement" and v["date"] == jour for v in A["statuts"].values()),
         "angles_morts_nouveaux": len(nouveaux), "mesures_manquantes_cherchees": len(sans),
         "mesures_rejetees": sum(1 for l in f_mm.read_text(encoding="utf-8").splitlines()[-len(sans):]
                                 if sans and l.strip() and json.loads(l).get("rejetee")) if f_mm.exists() else 0,
         "appels_agents": getattr(cpt, "appels", 0),
         "tiennent": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in h.items()} for h in H + C if h["tient"]]}
    (DOSSIER / f"lot-{jour}.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    (DOSSIER / "dernier.json").write_text(json.dumps({k: v for k, v in R.items() if k != "tiennent"}, ensure_ascii=False, indent=1), encoding="utf-8")
    return R


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sans-agents", action="store_true")
    a = ap.parse_args()
    R = lot(agents=not a.sans_agents)
    print(json.dumps({k: v for k, v in R.items() if k != "tiennent"}, ensure_ascii=False, indent=1))

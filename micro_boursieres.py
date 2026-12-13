"""Micro-hypothèses boursières (preenregistrements/micro-hypotheses-boursieres.md, validé par l'auteur le 2026-12-11 à
16 h 46). Un lot par semaine sur le serveur.

Sources : séries de la carte (première série de chaque compartiment). Cibles : séries de marché (direction = rendement,
agitation = rendement en valeur absolue). Retards 1 à 12 semaines (1 à 3 mois pour une source mensuelle). Découverte
≤ 2022, confirmation ≥ 2023, Benjamini-Hochberg à 5 %. Deuxième niveau (mesure seulement) : banc des seuils synthétiques.
Rien n'entre dans le bot.

    uv run python micro_boursieres.py
"""
from __future__ import annotations

import csv
import json
import math
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

import adaptateurs as ad
import calibrer as cb
import ecosystemes as ec
import micro_hypotheses as mh

DOSSIER = Path("registre/micro-boursieres")
CIBLES = ["NASDAQCOM", "NIKKEI225", "SP500", "DJIA", "CBBTCUSD", "CBETHUSD", "DCOILWTICO", "DCOILBRENTEU", "DGS10", "OR"]
# Or (ajout validé par l'auteur le 2026-12-11 à 17 h 02) : cours quotidien XAU/USD lu à la demande chez Twelve Data (offre
# gratuite : un appel par lot, aucun cours écrit dans le dépôt) ; à défaut, prix mensuel de la Banque mondiale (Pink
# Sheet, registre/matieres), alors au pas mois seulement et sans banc.
MENSUELLES: set[str] = set()
_OR_QUOTIDIEN: list[tuple[str, float]] = []
BANC = {"NASDAQCOM", "NIKKEI225", "CBBTCUSD", "CBETHUSD", "OR"}   # or : seulement avec le cours quotidien
EXCLUS = {"fred:VIXCLS"} | {f"fred:{c}" for c in CIBLES}
FOULE = ("polymarket", "manifold", "kalshi", "metaculus", "predictit", "forecastbench")
RETARDS = {"semaine": 12, "mois": 3}
MESURES = ("direction", "agitation")


# ------------------------------------------------------------------ cibles
def cours_cible(nom: str, reg: Path = ad.REG) -> list[tuple[str, float]]:
    if nom == "OR":
        if not _OR_QUOTIDIEN:
            try:
                import collecte_actions as ca
                _OR_QUOTIDIEN.extend(ca.cours("XAU/USD", "2004-01-01"))
            except Exception:
                pass
        if len(_OR_QUOTIDIEN) > 1000:
            MENSUELLES.discard("OR")
            return list(_OR_QUOTIDIEN)
        MENSUELLES.add("OR")
        f = reg / "matieres" / "banque-mondiale-mensuel.csv"
        return sorted((r["mois"] + "-15", float(r["valeur"])) for r in csv.DictReader(open(f, encoding="utf-8"))
                      if r["serie"] == "Gold" and r["valeur"] not in ("", "."))
    if nom == "DGS10":
        f = reg / "bots-taux.csv"
        return sorted((r["jour"], float(r["dgs10"])) for r in csv.DictReader(open(f, encoding="utf-8")) if r["dgs10"] not in ("", "."))
    f = reg / ("humeur-indices.csv" if nom in ("NASDAQCOM", "NIKKEI225") else "fred.csv")
    return sorted((r["jour"], float(r["valeur"])) for r in csv.DictReader(open(f, encoding="utf-8"))
                  if r["serie"] == nom and r["valeur"] not in ("", ".") and float(r["valeur"]) > 0)


def cle(j: str, pas: str) -> str:
    d = date.fromisoformat(j[:10])
    return f"{d.isocalendar()[0]}-S{d.isocalendar()[1]:02d}" if pas == "semaine" else d.strftime("%Y-%m")


def mesure_cible(serie: list[tuple[str, float]], pas: str, nom: str) -> dict[str, dict[str, float]]:
    """Dernière valeur de chaque période → variation (log pour un cours, en points pour un taux) → direction, agitation."""
    der = {}
    for j, v in serie:
        der[cle(j, pas)] = v
    K = sorted(der)
    out = {"direction": {}, "agitation": {}}
    for a, b in zip(K, K[1:]):
        r = der[b] - der[a] if nom == "DGS10" else math.log(der[b] / der[a])
        out["direction"][b], out["agitation"][b] = r, abs(r)
    return out


# ------------------------------------------------------------------ test d'une paire
def couples(src: dict[str, float], cib: dict[str, float], k: int):
    """Variation de la source en t, mesure de la cible en t + k (t et t + k pris dans l'ordre des périodes de la source)."""
    K = sorted(src)
    dx = {b: src[b] - src[a] for a, b in zip(K, K[1:])}
    Kd = sorted(dx)
    pos = {c: i for i, c in enumerate(Kd)}
    tous = sorted(set(Kd) | set(cib))
    rang = {c: i for i, c in enumerate(tous)}
    out = []
    for c in Kd:
        i = rang[c] + k
        if i < len(tous) and tous[i] in cib:
            out.append((c[:4], dx[c], cib[tous[i]], pos[c]))
    return out


def r_de(C: list[tuple], masque) -> tuple[float, int]:
    xs = np.array([x for (an, x, y, p), m in zip(C, masque) if m])
    ys = np.array([y for (an, x, y, p), m in zip(C, masque) if m])
    if len(xs) < mh.N_MIN or xs.std() == 0 or ys.std() == 0:
        return 0.0, len(xs)
    return float(np.corrcoef(xs, ys)[0, 1]), len(xs)


def tester_lot(H: list[dict], retards: dict | None = None, k_min: int = 1) -> list[dict]:
    """Découverte (≤ 2022, ou première moitié en coupure propre) puis confirmation ; Benjamini-Hochberg sur le lot.
    p de découverte multiplié par le nombre de retards essayés."""
    retards = retards or RETARDS
    for h in H:
        best = None
        for k in range(k_min, retards[h["pas"]] + 1):
            C = couples(h["_src"], h["_cib"], k)
            md = [an <= mh.FIN_DECOUVERTE for an, *_ in C]
            mc_ = [an > mh.FIN_DECOUVERTE for an, *_ in C]
            coupure = False
            if sum(md) < mh.N_MIN or sum(mc_) < mh.N_MIN:          # coupure propre à la paire (ajout validé à 16 h 43)
                if len(C) >= 2 * mh.N_MIN:
                    moitie = len(C) // 2
                    md, mc_, coupure = [i < moitie for i in range(len(C))], [i >= moitie for i in range(len(C))], True
            r, n = r_de(C, md)
            if best is None or abs(r) > abs(best[0]):
                best = (r, n, k, C, mc_, coupure)
        r, n, k, C, mc_, coupure = best
        h.update(k=k, r_d=r, n_d=n, coupure=coupure, p_d=min(1.0, mh.p_de(r, n, False) * (retards[h["pas"]] - k_min + 1)), _C=C, _mc=mc_,
                 n_total=len(C))
    s1 = mh.bh([h["p_d"] for h in H])
    surv = [h for h, ok in zip(H, s1) if ok]
    for h in surv:
        r, n = r_de(h["_C"], h["_mc"])
        sens = 1 if h["r_d"] > 0 else -1
        h.update(r_c=r, n_c=n, p_c=mh.p_de(sens * r, n, True))
    s2 = mh.bh([h["p_c"] for h in surv])
    ok2 = {id(h) for h, ok in zip(surv, s2) if ok}
    ids1 = {id(h) for h in surv}
    for h in H:
        h["decouverte_ok"], h["tient"] = id(h) in ids1, id(h) in ok2
        h.pop("_C"), h.pop("_mc")
        if h["n_d"] < mh.N_MIN:
            h["couleur"], h["raison"] = "gris", "moins de 24 couples, même en coupure propre"
        elif h["tient"]:
            h["couleur"], h["raison"] = "vert", "coupure propre" if h["coupure"] else ""
        else:
            h["couleur"] = "rouge"
            h["raison"] = "confirmation échouée" if h["decouverte_ok"] else "découverte échouée"
        h["sens"] = ("+" if h["r_d"] > 0 else "-") if h["couleur"] != "gris" and h["r_d"] else None
    return H


# ------------------------------------------------------------------ deuxième niveau (banc des seuils synthétiques)
def niveau2(verts: list[dict]) -> None:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from mise_au_point import marches_bots as mb
    from mise_au_point import marches_bots_combinaisons as mcb
    from mise_au_point import marches_largeur as ml
    res = {}
    for h in verts:
        if h["cible"] not in BANC or h["cible"] in MENSUELLES:
            h["niveau2"] = {"etat": "banc à construire"}
            continue
        if h["cible"] == "OR":                          # cours quotidien gardé en mémoire (jamais écrit)
            mb.JOURS_AN["OR"] = 252
            ancien = mb.cours
            mb.cours = lambda nom, _a=ancien: ([j for j, _ in _OR_QUOTIDIEN], np.array([v for _, v in _OR_QUOTIDIEN])) \
                if nom == "OR" else _a(nom)
            try:
                s = mb.Serie("OR")
            finally:
                mb.cours = ancien
        else:
            s = mb.Serie(h["cible"])
        j = s.jours
        K = sorted(h["_src"])
        dx = {b: h["_src"][b] - h["_src"][a] for a, b in zip(K, K[1:])}
        Kd = sorted(dx)
        idx = {c: i for i, c in enumerate(Kd)}
        x = np.full(len(j), np.nan)
        for i, jj in enumerate(j):                      # au jour i : variation de la période p(i) − k (déjà connue)
            c = cle(jj, h["pas"])
            p = idx.get(c)
            if p is None:
                p = int(np.searchsorted(np.array(Kd), c))
            q = p - h["k"]
            if 0 <= q < len(Kd):
                x[i] = dx[Kd[q]]
        V = {"source": x}
        fit = np.array([jj < "2023-01-01" and i + 5 < len(j) and j[i + 5] < "2023-01-01" for i, jj in enumerate(j)])
        if np.sum(fit & ~np.isnan(x)) < 250:
            h["niveau2"] = {"etat": "pas assez de jours avant 2023"}
            continue
        nu = {}
        for hz in ml.HORIZONS:
            z = [math.log(o["s_fin"] / s.P[i]) / (sd * math.sqrt(s.N * hz / 365))
                 for i, hh, o, sd in mcb.departs(s, "2015-01-01", "2023-01-01", "2023-01-01") if hh == hz]
            nu[hz] = ml.nu_ajuster(np.array(z))
        combo = (("source",), ()) if h["mesure"] == "direction" else ((), ("source",))
        d, m = mcb.regler(s, V, combo, fit & ~np.isnan(x))
        h["niveau2"] = {"etat": "mesuré", **mcb.tirer(mcb.ecarts(s, mcb.departs(s, "2023-01-01", None, None), nu, d, m))}
        res[f"{h['source']}|{h['cible']}|{h['mesure']}"] = h["niveau2"]["p"]
    if res:
        H = ml.holm(res)
        for h in verts:
            k = f"{h['source']}|{h['cible']}|{h['mesure']}"
            if k in H:
                e = h["niveau2"]
                e["p_holm"] = H[k]
                e["pertinente"] = bool(e["delta"] < 0 and e["ic"][1] < 0 and H[k] < 0.05)


# ------------------------------------------------------------------ lot
def lot(reg: Path = ad.REG, dossier_carte: Path = ec.DOSSIER, auj: date | None = None) -> dict:
    jour = (auj or datetime.now(timezone.utc).date()).isoformat()
    s = ec.assembler(ec.charger(dossier_carte, automatique=False))
    noeuds = {n["id"]: n for n in s["noeuds"]}
    S = mh.Series(noeuds, reg)
    sources = {}
    for nid in sorted(S.s):
        a, serie = S.s[nid]
        if a in EXCLUS or a.split(":")[0].lower().startswith(FOULE) or a in sources:
            continue
        sources[a] = (nid, serie)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    f_mem = DOSSIER / "memoire.json"
    MEM = json.loads(f_mem.read_text(encoding="utf-8")) if f_mem.exists() else {}
    cibles = {c: cours_cible(c, reg) for c in CIBLES}
    cibles = {c: v for c, v in cibles.items() if len(v) > 100}
    mes = {(c, p): mesure_cible(v, p, c) for c, v in cibles.items() for p in RETARDS if p == "mois" or c not in MENSUELLES}
    H, deja = [], []
    for a, (nid, serie) in sources.items():
        pas0 = "semaine" if cb.pas_jours(serie) <= 10 else "mois"
        grp = {p: cb.regrouper(serie, p) for p in {pas0, "mois"}}
        for c in cibles:
            pas = "mois" if c in MENSUELLES else pas0
            src = grp[pas]
            for m in MESURES:
                k = f"{a}|{c}|{m}"
                base = {"source": a, "compartiment": nid, "nom": noeuds[nid].get("nom", nid), "cible": c, "mesure": m, "pas": pas}
                if k in MEM:
                    if MEM[k]["couleur"] != "rouge":
                        deja.append({**base, **MEM[k], "deja_mesuree": MEM[k]["date"]})
                    continue
                H.append({**base, "_src": src, "_cib": mes[(c, pas)][m]})
    tester_lot(H)
    verts = [h for h in H if h["couleur"] == "vert"]
    niveau2(verts)
    for h in H:
        h.pop("_cib", None)
        h.pop("_src", None)
        if h["couleur"] != "gris":
            MEM[f"{h['source']}|{h['cible']}|{h['mesure']}"] = {
                "couleur": h["couleur"], "date": jour, "sens": h["sens"], "k": h["k"], "pas": h["pas"],
                "r_d": round(h["r_d"], 3), "r_c": round(h.get("r_c", 0.0), 3), "niveau2": h.get("niveau2")}
    f_mem.write_text(json.dumps(MEM, ensure_ascii=False, indent=1), encoding="utf-8")
    lignes = [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in h.items()} for h in H]
    if verts:
        (DOSSIER / f"verts-{jour}.txt").write_text(texte_verts(jour, verts), encoding="utf-8")
    compte = {c: sum(h["couleur"] == c for h in H) for c in ("vert", "rouge", "gris")}
    R = {"preenregistrement": "preenregistrements/micro-hypotheses-boursieres.md", "date": jour,
         "calcule": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "sources": len(sources),
         "cibles": sorted(cibles), "testees": len(H), "compte": compte, "deja_mesurees": len(deja),
         "niveau2_pertinentes": sum(bool((h.get("niveau2") or {}).get("pertinente")) for h in verts),
         "fichier_verts": f"verts-{jour}.txt" if verts else None,
         "verts": [l for l in lignes if l["couleur"] == "vert"] + [d for d in deja if d["couleur"] == "vert"],
         "gris": [l for l in lignes if l["couleur"] == "gris"][:300],
         # 2026-12-13 (procédure puits-grises) : toutes les sources grises, avec leur nombre de lignes
         "gris_sources": gris_sources(lignes)}
    (DOSSIER / f"lot-{jour}.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    (DOSSIER / "dernier.json").write_text(json.dumps({k: v for k, v in R.items() if k not in ("verts", "gris", "gris_sources")},
                                                     ensure_ascii=False, indent=1), encoding="utf-8")
    return R


def gris_sources(lignes: list[dict]) -> dict:
    out = {}
    for l in lignes:
        if l["couleur"] == "gris":
            x = out.setdefault(l["source"], {"n": 0, "compartiment": l.get("compartiment"), "raison": l.get("raison")})
            x["n"] += 1
    return out


def texte_verts(jour: str, verts: list[dict]) -> str:
    t = [f"Micro-hypothèses boursières — première étape franchie — semaine du {jour}",
         "Procédure : preenregistrements/micro-hypotheses-boursieres.md (validée le 2026-12-11).",
         "Test : découverte jusqu'à fin 2022 (ou première moitié en coupure propre), confirmation ensuite, "
         "Benjamini-Hochberg à 5 %.", "Seconde étape : vérification par Claude ; banc des seuils (mesure seulement).", ""]
    for i, h in enumerate(verts, 1):
        n2 = h.get("niveau2") or {}
        t += [f"{i}. {h['nom']} ({h['source']}) → {h['cible']}, {h['mesure']}",
              f"   sens : {'même sens' if h['sens'] == '+' else 'sens opposé'} ; retard : {h['k']} {h['pas']}(s)"
              + (" ; coupure propre" if h.get("coupure") else ""),
              f"   r découverte {h['r_d']:+.3f} (n {h['n_d']}), r confirmation {h['r_c']:+.3f} (n {h['n_c']})",
              f"   banc des seuils : {n2.get('etat', '–')}"
              + (f", δ {n2['delta']:+.5f} [{n2['ic'][0]:+.5f} ; {n2['ic'][1]:+.5f}], p Holm {n2.get('p_holm', 1):.3f}"
                 if n2.get("etat") == "mesuré" else ""), ""]
    return "\n".join(t) + "\n"


if __name__ == "__main__":
    R = lot()
    print(json.dumps({k: v for k, v in R.items() if k not in ("verts", "gris", "gris_sources")}, ensure_ascii=False, indent=1))

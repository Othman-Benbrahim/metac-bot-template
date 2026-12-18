"""Taux d'erreur des briques sur des questions résolues hors de Metaculus (preenregistrements/
erreurs-briques-hors-metaculus.md, validé par l'auteur le 2026-12-18 à 19 h 12).

Chaque jour sur le serveur :
  1. sceller : pour chaque question vue depuis le 18/12 dans registre/questions-externes/ (Manifold, Kalshi,
     Polymarket), les briques du bot (oui/non : chaîne du dossier interne ; numériques : prix, taux, indicateurs,
     rougeole, série à une date) avec les données antérieures au jour ; sortie scellée (sha256) avant toute issue ;
  2. relever les issues (oui/non ou valeur finale publiée ; jamais la cote) ;
  3. juger le domaine de chaque déclenchement résolu (contradicteur du bot, modèle local) ;
  4. lire chaque brique à 30, 60 et 120 issues (lectures figées) ; alarme → ticket, rien n'est coupé.
Écrit registre/banc-erreurs-briques/ (titres publics, nos sorties, l'issue ; aucun texte d'article).

    uv run python banc_erreurs_briques.py            # passage du jour (sceller, relever, juger, lire)
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import re
import sys
from datetime import date, timedelta
from pathlib import Path

DOSSIER = Path("registre") / "banc-erreurs-briques"
SCELLES, ISSUES, DOMAINE, LECTURES = (DOSSIER / "scelles.jsonl", DOSSIER / "issues.jsonl", DOSSIER / "domaine.jsonl",
                                      DOSSIER / "lectures.json")
EXTERNES = Path("registre") / "questions-externes"
DEBUT = "2026-12-18"
PALIERS = (30, 60, 120)
MAX_ISSUES, MAX_DOMAINE = 200, 40
MANIFOLD = "https://api.manifold.markets/v0/market/"
KALSHI = "https://api.elections.kalshi.com/trade-api/v2/events/"
POLYMARKET = "https://gamma-api.polymarket.com/events/"


def _jsonl(f: Path) -> list[dict]:
    out = []
    for l in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []):
        try:
            out.append(json.loads(l))
        except ValueError:
            continue
    return out


def _ajouter(f: Path, lignes: list[dict]) -> None:
    if not lignes:
        return
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a", encoding="utf-8", newline="\n") as h:
        for x in lignes:
            h.write(json.dumps(x, ensure_ascii=False, sort_keys=True, default=str) + "\n")


def sceau(x: dict) -> str:
    return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()


def norm_titre(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def cle(q: dict) -> str:
    return f"{q.get('plateforme')}:{q.get('id')}"


# ------------------------------------------------------------------ 1. sceller
def questions_du_jour(auj: str) -> list[dict]:
    """Questions vues depuis DEBUT, jusqu'à aujourd'hui, première vue gardée (même titre normalisé = doublon)."""
    out, vus = [], set()
    for f in sorted(EXTERNES.glob("20*.jsonl")):
        if not (DEBUT <= f.stem <= auj):
            continue
        for q in _jsonl(f):
            n = norm_titre(q.get("titre", ""))
            if not n or n in vus:
                continue
            vus.add(n)
            out.append(q)
    return out


def briques_numeriques(titre: str, jour: str, fin: str | None) -> list[dict]:
    import comptes_cumules as ccx
    import indicateurs_lents as ilx
    import series_date as sdx
    import seuils_prix as sp
    import taux_fourchette as txf
    out = []
    essais = (("prix", lambda: sp.fourchette(titre, jour, fin), "date_prix"),
              ("taux", lambda: txf.fourchette(titre, jour, fin), "date"),
              ("indicateur", lambda: ilx.fourchette_publication(titre), "date"),
              ("rougeole", lambda: ccx.fourchette_rougeole(titre, jour, fin), "date_total"),
              ("série à une date", lambda: sdx.fourchette_serie(titre, jour, fin), "date"))
    for fam, f, champ_date in essais:
        try:
            r = f()
        except Exception as e:
            out.append({"famille": fam, "type": "numerique", "echec": type(e).__name__})
            continue
        if r and r.get("percentiles"):
            out.append({"famille": fam, "type": "numerique", "percentiles": [[p, v] for p, v in r["percentiles"]],
                        "derniere_donnee": str(r.get(champ_date) or r.get("date_prix") or r.get("date") or "")[:10]})
    return out


def _caches() -> None:
    """COLT et SCDB relus à chaque appel des briques (rencontres, sommets, justice) : une seule lecture par passage."""
    import functools

    import rencontres_regle as rr
    import justice_regle as jr
    if not hasattr(rr.voyages, "cache_info"):
        rr.voyages = functools.lru_cache(maxsize=1)(rr.voyages)
    if not hasattr(jr._lire, "cache_info"):         # tables SCDB relues à chaque appel (0,8 s)
        jr._lire = functools.lru_cache(maxsize=8)(jr._lire)


def briques_binaires(titre: str, jour: str, fin: str | None) -> list[dict]:
    import dossier_interne as di
    _caches()
    out = []
    try:
        B = di._briques(titre, date.fromisoformat(jour), fin or "")
    except Exception as e:
        return [{"famille": "chaine", "type": "binaire", "echec": type(e).__name__}]
    for fam, _meca, sortie, _silence in B:
        if sortie and isinstance(sortie.get("p"), (int, float)):
            out.append({"famille": fam, "type": "binaire", "p": float(sortie["p"])})
    return out


def sceller(auj: str) -> dict:
    import alphabet_pipeline as ap
    import seuils_prix as sp
    faites = {x["cle"] for x in _jsonl(SCELLES)}
    nouvelles, echecs = [], 0
    for q in questions_du_jour(auj):
        k = cle(q)
        if k in faites:
            continue
        jour = q.get("cree") or auj
        fin = q.get("cloture") or sp.echeance(q.get("titre", ""), jour)
        t = q.get("titre", "")
        b = briques_binaires(t, jour, fin) + briques_numeriques(t, jour, fin)
        echecs += sum(1 for x in b if x.get("echec"))
        ligne = {"cle": k, "plateforme": q.get("plateforme"), "id": str(q.get("id")), "titre": t, "jour": jour,
                 "fin": fin, "scelle_le": auj, "version_bot": ap.VERSION_BOT, "briques": b}
        ligne["sceau"] = sceau(ligne)
        faites.add(k)
        nouvelles.append(ligne)
    # une ligne par question vue (déclenchée ou non) : le dénominateur reste connu ; seules les déclenchées sont suivies
    _ajouter(SCELLES, nouvelles)
    return {"scellees": len(nouvelles), "declenchees": sum(1 for x in nouvelles if any("echec" not in b for b in x["briques"])),
            "echecs_briques": echecs}


# ------------------------------------------------------------------ 2. relever
def _jour(x) -> str | None:
    """Date (AAAA-MM-JJ) d'un horodatage en millisecondes ou d'une chaîne ISO ; None si illisible."""
    if x in (None, ""):
        return None
    try:
        if isinstance(x, (int, float)):
            from datetime import datetime, timezone
            return datetime.fromtimestamp(float(x) / 1000, tz=timezone.utc).date().isoformat()
        return str(x)[:10] if re.match(r"\d{4}-\d\d-\d\d", str(x)) else None
    except (ValueError, OSError):
        return None


def issue_manifold(m: dict) -> dict | None:
    """None tant que non résolue ; sinon l'issue (oui/non ou valeur) ou « non_admissible » (état terminal)."""
    if not m.get("isResolved"):
        return None
    out = {"resolue_le": _jour(m.get("resolutionTime"))}
    o = {"YES": 1, "NO": 0}.get(str(m.get("resolution") or "").upper())
    if o is not None:
        out["oui"] = o
    elif isinstance(m.get("resolutionValue"), (int, float)):
        out["valeur"] = float(m["resolutionValue"])
    else:
        out["non_admissible"] = f"résolution {m.get('resolution')}"
    return out


def issue_kalshi(e: dict) -> dict | None:
    ms = (e.get("event") or e).get("markets") or e.get("markets") or []
    if not ms or any(str(m.get("status", "")).lower() not in ("settled", "finalized", "determined") for m in ms):
        return None
    out = {"resolue_le": max((d for d in (_jour(m.get("settlement_ts") or m.get("close_time") or m.get("expiration_time"))
                                          for m in ms) if d), default=None)}
    if len(ms) == 1 and str(ms[0].get("result", "")).lower() in ("yes", "no"):
        out["oui"] = 1 if str(ms[0]["result"]).lower() == "yes" else 0
    try:
        v = ms[0].get("expiration_value")
        if v not in (None, ""):
            out["valeur"] = float(str(v).replace(",", ""))
    except ValueError:
        pass
    if "oui" not in out and "valeur" not in out:
        out["non_admissible"] = "ni oui/non à un marché ni valeur finale"
    return out


def issue_polymarket(e: dict) -> dict | None:
    ms = e.get("markets") or []
    if not ms or not all(m.get("closed") for m in ms):
        return None
    if len(ms) != 1:
        return {"non_admissible": "événement à plusieurs marchés", "resolue_le": _jour(e.get("closedTime"))}
    m = ms[0]
    if str(m.get("umaResolutionStatus", "")).lower() != "resolved":
        return None
    out = {"resolue_le": _jour(m.get("closedTime") or e.get("closedTime"))}
    try:
        prix = json.loads(m.get("outcomePrices") or "[]")
        noms = json.loads(m.get("outcomes") or "[]")
    except (ValueError, TypeError):
        prix, noms = [], []
    if [str(n).lower() for n in noms] != ["yes", "no"] or sorted(prix) != ["0", "1"]:
        out["non_admissible"] = "pas un règlement oui/non 1/0"
    else:
        out["oui"] = 1 if prix[0] == "1" else 0
    return out


def tourner(L: list, auj: str) -> list:
    """Départ décalé chaque jour : des éléments jamais réglés ne bloquent pas la file."""
    if not L:
        return L
    k = date.fromisoformat(auj).toordinal() % len(L)
    return L[k:] + L[:k]


def relever(auj: str, client=None) -> dict:
    import httpx

    import politesse
    import questions_externes as qe
    faites = {x["cle"] for x in _jsonl(ISSUES)}
    # relecture : une question sans échéance connue (événements Kalshi) est relevée quand même ; échéances passées
    # d'abord, puis les autres en tournant chaque jour, pour que des questions jamais réglées ne bloquent pas la file
    a_voir = [x for x in _jsonl(SCELLES) if x["cle"] not in faites and any("echec" not in b for b in x["briques"])]
    passees = tourner([x for x in a_voir if x.get("fin") and str(x["fin"]) <= auj], auj)
    autres = tourner([x for x in a_voir if x.get("fin") is None or str(x["fin"]) > auj], auj)
    own = client is None
    client = client or httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60)
    n, erreurs, lignes = 0, 0, []
    try:
        for x in (passees + autres)[:MAX_ISSUES]:
            try:
                if x["plateforme"] == "manifold":
                    r = issue_manifold(qe.obtenir(client, MANIFOLD + x["id"], {}))
                elif x["plateforme"] == "kalshi":
                    r = issue_kalshi(qe.obtenir(client, KALSHI + x["id"], {"with_nested_markets": "true"}))
                elif x["plateforme"] == "polymarket":
                    r = issue_polymarket(qe.obtenir(client, POLYMARKET + x["id"], {}))
                else:
                    r = None
            except Exception:
                erreurs += 1
                continue
            if r:
                lignes.append({"cle": x["cle"], **r, "releve": auj})
                n += 1
    finally:
        if own:
            client.close()
    _ajouter(ISSUES, lignes)
    compter(auj, "relever_erreurs", erreurs)
    return {"a_voir": len(a_voir), "relevees": n, "erreurs": erreurs}


def compter(auj: str, nom: str, n: int) -> None:
    """Échecs silencieux comptés et gardés (affichés dans lectures.json)."""
    if not n:
        return
    f = DOSSIER / "compteurs.json"
    c = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    c.setdefault(nom, {})
    c[nom][auj] = c[nom].get(auj, 0) + n
    DOSSIER.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(c, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ 3. domaine
def criteres_plateforme(client, x: dict) -> str:
    import questions_externes as qe
    if x["plateforme"] == "manifold":
        return str(qe.obtenir(client, MANIFOLD + x["id"], {}).get("textDescription") or "")[:3000]
    if x["plateforme"] == "kalshi":
        e = qe.obtenir(client, KALSHI + x["id"], {"with_nested_markets": "true"})
        ms = (e.get("event") or e).get("markets") or e.get("markets") or []
        return " ".join(str(m.get("rules_primary") or "") for m in ms[:1])[:3000]
    if x["plateforme"] == "polymarket":
        return str(qe.obtenir(client, POLYMARKET + x["id"], {}).get("description") or "")[:3000]
    return ""


def mesure_texte(b: dict) -> str:
    import contradicteur_brique as cb
    if b["type"] == "numerique":
        return cb.mesure_texte([tuple(p) for p in b["percentiles"]])
    return f"{b['p']:.3f}"


def domaine_de(b: dict) -> str:
    import contradicteur_brique as cb
    import dossier_interne as di
    if b["type"] == "numerique":
        fam = {"prix": "prix_cloture", "série à une date": "serie_date"}.get(b["famille"], b["famille"])
        return cb.DOMAINES_FOURCHETTES.get(fam, "")
    return di.DOMAINES.get(b["famille"], "")


def juger(auj: str, demander=None, client=None) -> dict:
    """Contradicteur (consigne et vérification du bot) sur chaque déclenchement résolu et pas encore jugé."""
    import contextlib

    import httpx

    import contradicteur_brique as cb
    import politesse
    resolues = {x["cle"] for x in _jsonl(ISSUES) if not x.get("non_admissible")}
    jugees = {(x["cle"], x["famille"]) for x in _jsonl(DOMAINE)}
    a_juger = tourner([(x, b) for x in _jsonl(SCELLES) if x["cle"] in resolues for b in x["briques"]
                       if "echec" not in b and (x["cle"], b["famille"]) not in jugees], auj)[:MAX_DOMAINE]
    f_essais = DOSSIER / "essais-domaine.json"
    essais = json.loads(f_essais.read_text(encoding="utf-8")) if f_essais.exists() else {}
    if not a_juger:
        return {"jugees": 0}
    lignes, echecs = [], 0
    with contextlib.ExitStack() as pile:
        if demander is None:
            import modeles_locaux as ml
            import questions_possibles as qp
            pile.enter_context(ml.Serveur("ecrivain"))
            dem, compteur = qp.demander_local("ecrivain")
            demander = lambda texte: dem([{"role": "user", "content": texte}], compteur)  # noqa: E731
        own = client is None
        client = client or httpx.Client(headers={"User-Agent": politesse.UA}, timeout=60)
        try:
            for x, b in a_juger:
                try:
                    crit = criteres_plateforme(client, x)
                except Exception:
                    crit = ""
                    compter(auj, "criteres_illisibles", 1)
                try:
                    rep = demander(cb.consigne(x["titre"], crit, b["famille"], domaine_de(b), mesure_texte(b)))
                    v = cb.analyser(json.dumps(rep) if isinstance(rep, dict) else str(rep or ""), x["titre"], crit)
                except Exception:
                    echecs += 1                    # modèle en panne : rien d'écrit, repris au passage suivant
                    continue
                if rep is None:
                    # pas de JSON lisible (panne ou réponse illisible) : repris au passage suivant ; au 3e essai,
                    # verdict « illisible » écrit (la brique s'applique, comptée à part) pour ne pas bloquer la file
                    k_ = f"{x['cle']}|{b['famille']}"
                    essais[k_] = essais.get(k_, 0) + 1
                    if essais[k_] < 3:
                        echecs += 1
                        continue
                    v = {"verdict": "illisible", "motif": "trois essais sans JSON lisible"}
                lignes.append({"cle": x["cle"], "famille": b["famille"], "verdict": v, "juge_le": auj,
                               "criteres_lus": bool(crit)})
        finally:
            if own:
                client.close()
    _ajouter(DOMAINE, lignes)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    f_essais.write_text(json.dumps(essais, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    compter(auj, "juger_echecs", echecs)
    return {"jugees": len(lignes), "echecs": echecs}


# ------------------------------------------------------------------ 4. lire
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    d = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - d, c + d


def bootstrap_brier(paires: list[tuple[float, int]], n_tirages: int = 2000, graine: int = 20261218) -> tuple[float, float]:
    rng = random.Random(graine)
    bs = sorted(sum((p - o) ** 2 for p, o in (rng.choice(paires) for _ in paires)) / len(paires)
                for _ in range(n_tirages))
    return bs[int(0.025 * n_tirages)], bs[int(0.975 * n_tirages) - 1]


def dans(percentiles: list, v: float, bas: float, haut: float) -> bool | None:
    d = {round(float(p), 2): float(x) for p, x in percentiles}
    if bas not in d or haut not in d:
        return None
    return d[bas] <= v <= d[haut]


JUGEES = ("conforme", "contre_terrain", "hors_domaine", "rejete")   # rejete : citation refusée, la brique reste (bot)


def etat_par_brique() -> dict[str, dict]:
    """Par famille, dans l'ordre de scellement : événements jugés (verdict) et admis (issue comparable).
    Règle du bot : la brique s'applique sauf « hors domaine » à citation vérifiée ; « illisible » et « rejete » la
    laissent s'appliquer (comptés à part). Contrôles : sceau intact, scellement avant l'issue, donnée d'avant le jour."""
    issues = {x["cle"]: x for x in _jsonl(ISSUES)}
    verdicts = {(x["cle"], x["famille"]): x["verdict"].get("verdict") for x in _jsonl(DOMAINE)}
    E: dict[str, dict] = {}
    for x in _jsonl(SCELLES):
        r = issues.get(x["cle"])
        if not r:
            continue
        sc = {k: v for k, v in x.items() if k != "sceau"}
        for b in x["briques"]:
            if "echec" in b:
                continue
            e = E.setdefault(b["famille"], {"type": b["type"], "evenements": [], "integrite": {}, "verdicts": {}})
            v = verdicts.get((x["cle"], b["famille"]))
            if v is None:
                continue                                    # pas encore jugée : pas encore comptée
            e["verdicts"][v] = e["verdicts"].get(v, 0) + 1
            motif = None
            if x.get("sceau") != sceau(sc):
                motif = "sceau_altere"
            elif r.get("non_admissible"):
                motif = "issue_non_admissible"
            elif not r.get("resolue_le") or not x.get("scelle_le") or x["scelle_le"] >= r["resolue_le"]:
                motif = "scelle_pas_avant_issue"
            elif b["type"] == "numerique" and (not b.get("derniere_donnee") or b["derniere_donnee"] >= x["jour"]):
                motif = "donnee_pas_avant_le_jour"
            if motif:
                e["integrite"][motif] = e["integrite"].get(motif, 0) + 1
                continue
            ev = {"jugee": v in JUGEES, "hors": v == "hors_domaine"}
            if not ev["hors"]:
                if b["type"] == "numerique" and "valeur" in r:
                    a80, a60 = dans(b["percentiles"], r["valeur"], 0.1, 0.9), dans(b["percentiles"], r["valeur"], 0.2, 0.8)
                    if a80 is None or a60 is None:
                        e["integrite"]["percentiles_incomplets"] = e["integrite"].get("percentiles_incomplets", 0) + 1
                    else:
                        ev["admise"] = {"in80": a80, "in60": a60}
                elif b["type"] == "binaire" and "oui" in r:
                    ev["admise"] = {"p": b["p"], "o": r["oui"]}
            e["evenements"].append(ev)
    return E


def admises(e: dict) -> list[dict]:
    return [ev["admise"] for ev in e["evenements"] if "admise" in ev]


def lecture(fam: str, e: dict, palier: int) -> dict:
    """Lecture au palier : les événements jusqu'à la palier-ième issue admise (domaine compris)."""
    evs, k = [], 0
    for ev in e["evenements"]:
        evs.append(ev)
        k += "admise" in ev
        if k >= palier:
            break
    A = [ev["admise"] for ev in evs if "admise" in ev]
    jugees, hors = sum(ev["jugee"] for ev in evs), sum(ev["hors"] for ev in evs)
    lo_d, hi_d = wilson(hors, jugees)
    L = {"famille": fam, "type": e["type"], "palier": palier, "n": len(A), "jugees": jugees, "hors_domaine": hors,
         "domaine_wilson": [round(lo_d, 3), round(hi_d, 3)], "integrite": dict(e["integrite"]),
         "verdicts": dict(e["verdicts"]), "alarmes": []}
    if lo_d > 0.10:
        L["alarmes"].append("domaine")
    if e["type"] == "numerique":
        for nom, cible in (("in80", 0.80), ("in60", 0.60)):
            k = sum(1 for a in A if a[nom])
            lo, hi = wilson(k, len(A))
            L[f"couverture_{nom[2:]}"] = [round(k / len(A), 3), round(lo, 3), round(hi, 3)]
            if hi < cible:
                L["alarmes"].append(f"trop_etroite_{nom[2:]}")
            elif lo > cible:
                L["alarmes"].append(f"trop_large_{nom[2:]}(signalement)")
    else:
        paires = [(a["p"], a["o"]) for a in A]
        b = sum((p - o) ** 2 for p, o in paires) / len(paires)
        lo, hi = bootstrap_brier(paires)
        L["brier"] = [round(b, 4), round(lo, 4), round(hi, 4)]
        tr = {}
        for p, o in paires:
            t = min(int(p * 5), 4)
            tr.setdefault(t, []).append((p, o))
        L["calibration"] = {f"{t / 5:.1f}-{(t + 1) / 5:.1f}": [len(v), round(sum(p for p, _ in v) / len(v), 3),
                                                              round(sum(o for _, o in v) / len(v), 3)]
                            for t, v in sorted(tr.items())}
        if lo > 0.25:
            L["alarmes"].append("pire_que_pile_ou_face")
    return L


def lire(auj: str) -> dict:
    """Lectures figées aux paliers 30, 60, 120 (une seule fois chacune) ; état et échecs affichés."""
    faites = json.loads(LECTURES.read_text(encoding="utf-8")) if LECTURES.exists() else {"lectures": []}
    deja = {(l["famille"], l["palier"]) for l in faites["lectures"]}
    nouvelles = []
    etat = etat_par_brique()
    for fam, e in sorted(etat.items()):
        for palier in PALIERS:
            if len(admises(e)) >= palier and (fam, palier) not in deja:
                L = lecture(fam, e, palier)
                L["lue_le"] = auj
                L["sceau"] = sceau(L)
                nouvelles.append(L)
    S = _jsonl(SCELLES)
    faites["lectures"] += nouvelles
    faites["etat"] = {fam: {"type": e["type"], "issues_admises": len(admises(e)),
                            "jugees": sum(ev["jugee"] for ev in e["evenements"]),
                            "hors_domaine": sum(ev["hors"] for ev in e["evenements"]),
                            "verdicts": e["verdicts"], "integrite": e["integrite"]}
                      for fam, e in sorted(etat.items())}
    faites["echecs"] = {"briques_en_echec_au_scellement": sum(1 for x in S for b in x["briques"] if "echec" in b),
                        "compteurs": json.loads((DOSSIER / "compteurs.json").read_text(encoding="utf-8"))
                        if (DOSSIER / "compteurs.json").exists() else {}}
    faites["questions_vues"] = len(S)
    faites["questions_declenchees"] = sum(1 for x in S if any("echec" not in b for b in x["briques"]))
    faites["issues_non_admissibles"] = sum(1 for x in _jsonl(ISSUES) if x.get("non_admissible"))
    faites["mis_a_jour"] = auj
    DOSSIER.mkdir(parents=True, exist_ok=True)
    LECTURES.write_text(json.dumps(faites, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"nouvelles_lectures": nouvelles}


def alarmer(nouvelles: list[dict]) -> None:
    """Ticket (jeton de l'auteur, tickets de ce dépôt seulement) pour chaque lecture qui déclenche une alarme."""
    import os
    import urllib.request
    al = [l for l in nouvelles if any(not a.endswith("(signalement)") for a in l["alarmes"])]
    jeton = os.environ.get("VEILLE_JETON_GITHUB", "").strip()
    if not al or not jeton:
        return
    corps = ("Banc des erreurs des briques hors Metaculus (preenregistrements/erreurs-briques-hors-metaculus.md) : "
             "alarme à une lecture préenregistrée.\n\n" + "\n".join(
                 f"- {l['famille']} (palier {l['palier']}, n = {l['n']}) : {', '.join(l['alarmes'])}" for l in al)
             + "\n\nDétail : registre/banc-erreurs-briques/lectures.json. Rien n'est coupé : à toi de décider.\n")
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/Othman-Benbrahim/metac-bot-template/issues", method="POST",
            data=json.dumps({"title": f"Alarme : erreurs des briques ({date.today()})", "body": corps,
                             "assignees": ["Othman-Benbrahim"]}).encode(),
            headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {jeton}",
                     "Content-Type": "application/json", "User-Agent": "alphabet-situationnel"})
        urllib.request.urlopen(req, timeout=60).read()
        print("ticket d'alarme ouvert")
    except Exception as e:
        print(f"ticket d'alarme non ouvert ({type(e).__name__})")


def principal() -> int:
    auj = date.today().isoformat()
    print("sceller :", sceller(auj), flush=True)
    print("relever :", relever(auj), flush=True)
    try:
        print("juger :", juger(auj), flush=True)
    except Exception as e:
        print(f"juger : échec ({type(e).__name__} {e})"[:200], flush=True)
    r = lire(auj)
    for l in r["nouvelles_lectures"]:
        print("lecture :", json.dumps(l, ensure_ascii=False))
    alarmer(r["nouvelles_lectures"])
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())

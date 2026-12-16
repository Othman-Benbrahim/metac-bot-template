"""Essai préenregistré Kronos contre la brique en séance (preenregistrements/kronos-seance.md, validé 21 h 11,
amendé 21 h 22 avant tout calcul de score). UNE seule passe.

    python mise_au_point/kronos_seance.py tranche <produit> <k> <n>   # trajectoires d'une tranche → registre/kronos-seance-tranches/
    python mise_au_point/kronos_seance.py controles                   # contrôles 1 et 4 (un départ par actif, tiré avec la graine)
    python mise_au_point/kronos_seance.py mesure                      # R, critère, contrôles 2 et 3 → registre/kronos-seance.json

Code de Kronos : KRONOS_SRC (clone de github.com/shiyu-coder/Kronos), poids NeoQuasar/Kronos-small sur Hugging Face.
"""
from __future__ import annotations

import bisect
import io
import json
import math
import os
import random
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "mise_au_point"))
import marches_largeur as ml  # noqa: E402
import marches_seance as ms  # noqa: E402

GRAINE, TIRAGES, TRAJ, LOOKBACK, PAS = 20261216, 2000, 100, 400, 15
DEBUT = "2025-09-01"
COMMIT_CONTROLE = "f18e9b86a4891df1894da6be5e30a6c69b74e0aa"
TRANCHES = RACINE / "registre" / "kronos-seance-tranches"
SORTIE = RACINE / "registre" / "kronos-seance.json"


def departs(d: dict) -> list[int]:
    """Indices de la grille marches-seance (pas de 5 depuis CHAUFFE + 1) pris de 15 en 15, à partir du DEBUT."""
    j = d["jours"]
    return [i for i in range(ml.CHAUFFE + 1, len(j), PAS) if j[i] >= DEBUT and i >= LOOKBACK - 1]


def horizon_max(d: dict, i: int) -> int | None:
    ok = [h for h in ml.HORIZONS if ml.plus(d["jours"][i], h) <= d["jours"][-1]]
    return max(ok) if ok else None


# ---------------------------------------------------------------- Kronos
def charger():
    import torch
    sys.path.insert(0, os.environ.get("KRONOS_SRC", str(Path.home() / "Kronos")))
    from model import Kronos, KronosTokenizer
    torch.set_num_threads(os.cpu_count() or 2)
    tok = KronosTokenizer.from_pretrained("NeoQuasar/Kronos-Tokenizer-base").eval()
    mod = Kronos.from_pretrained("NeoQuasar/Kronos-small").eval()
    return tok, mod


def trajectoires(tok, mod, d: dict, i: int, h: int, graine: int) -> tuple[np.ndarray, np.ndarray]:
    """(plus hauts, plus bas) de TRAJ trajectoires sur h jours, à partir des LOOKBACK bougies jusqu'au jour i inclus.
    Même normalisation et même échantillonnage que KronosPredictor.predict, mais sans la moyenne des trajectoires."""
    import pandas as pd
    import torch
    from model.kronos import sample_from_logits
    torch.manual_seed(graine)
    a = i - LOOKBACK + 1
    o = np.where(np.isfinite(d["ouverture"][a:i + 1]), d["ouverture"][a:i + 1], d["cloture"][a:i + 1])
    x = np.stack([o, d["haut"][a:i + 1], d["bas"][a:i + 1], d["cloture"][a:i + 1],
                  np.zeros(LOOKBACK), np.zeros(LOOKBACK)], axis=1).astype(np.float32)
    jx = pd.to_datetime(d["jours"][a:i + 1])
    jy = pd.date_range(jx[-1] + pd.Timedelta(days=1), periods=h, freq="D")

    def tampons(t):
        return np.stack([np.zeros(len(t)), np.zeros(len(t)), t.weekday, t.day, t.month], axis=1).astype(np.float32)
    mu, sd = x.mean(axis=0), x.std(axis=0)
    xn = np.clip((x - mu) / (sd + 1e-5), -5, 5)
    with torch.no_grad():
        X = torch.from_numpy(xn)[None].repeat(TRAJ, 1, 1)
        S = torch.from_numpy(np.concatenate([tampons(jx), tampons(jy)]))[None].repeat(TRAJ, 1, 1)
        pre, post = tok.encode(X, half=True)
        L = pre.size(1)
        for k in range(h):
            w0 = max(0, L + k - 512)
            s1, ctx = mod.decode_s1(pre[:, w0:], post[:, w0:], S[:, w0:L + k])
            a1 = sample_from_logits(s1[:, -1, :], temperature=1.0, top_k=0, top_p=0.9, sample_logits=True)
            s2 = mod.decode_s2(ctx, a1)
            a2 = sample_from_logits(s2[:, -1, :], temperature=1.0, top_k=0, top_p=0.9, sample_logits=True)
            pre, post = torch.cat([pre, a1], dim=1), torch.cat([post, a2], dim=1)
        w0 = max(0, pre.size(1) - 512)
        z = tok.decode([pre[:, w0:], post[:, w0:]], half=True).numpy()[:, -h:, :]
    z = z * (sd + 1e-5) + mu
    return z[:, :, 1], z[:, :, 2]


def probas(hauts: np.ndarray, bas: np.ndarray, s0: float, h_max: int) -> dict:
    out = {}
    for h in ml.HORIZONS:
        if h > h_max:
            continue
        mh, mb = hauts[:, :h].max(axis=1), bas[:, :h].min(axis=1)
        for sgn in (1, -1):
            for ec in ml.ECARTS:
                k = s0 * (1 + sgn * ec)
                p = float(np.mean(mh >= k)) if sgn > 0 else float(np.mean(mb <= k))
                out[f"{h}|{sgn * ec}"] = min(0.99, max(0.01, p))
    return out


def lire_ohlc(texte: str | None = None) -> dict:
    """Comme marches_seance.lire (mêmes lignes), plus l'ouverture."""
    import csv
    src = io.StringIO(texte) if texte is not None else (RACINE / "registre" / "coinbase-ohlc.csv").open(encoding="utf-8")
    s = defaultdict(list)
    for r in csv.DictReader(src):
        try:
            h, b, c = float(r["haut"]), float(r["bas"]), float(r["cloture"])
        except (TypeError, ValueError):
            continue
        try:
            o = float(r["ouverture"])
        except (TypeError, ValueError):
            o = float("nan")
        if h > 0 and b > 0 and c > 0 and h >= b:
            s[r["produit"]].append((r["jour"], o, h, b, c))
    out = {}
    for p, v in s.items():
        v.sort()
        out[p] = {"jours": [x[0] for x in v], "ouverture": np.array([x[1] for x in v]), "haut": np.array([x[2] for x in v]),
                  "bas": np.array([x[3] for x in v]), "cloture": np.array([x[4] for x in v])}
    return out


def rang(produit: str, i: int) -> int:
    return list(ms.PRODUITS).index(produit) * 100000 + i


def tranche(produit: str, k: int, n: int) -> None:
    d = lire_ohlc()[produit]
    tok, mod = charger()
    TRANCHES.mkdir(parents=True, exist_ok=True)
    out = []
    for r, i in enumerate(departs(d)):
        if r % n != k:
            continue
        H = horizon_max(d, i)
        if H is None:
            continue
        hauts, bas = trajectoires(tok, mod, d, i, H, GRAINE + rang(produit, i))
        out.append({"depart": d["jours"][i], "i": i, "h_max": H, "p": probas(hauts, bas, float(d["cloture"][i]), H)})
        print(f"{produit} {d['jours'][i]} (h {H}) fait", flush=True)
    (TRANCHES / f"{produit}-{k}.json").write_text(json.dumps(out) + "\n", encoding="utf-8")


def controles() -> None:
    """1 : futur faussé ×1000 → mêmes probabilités ; 4 : même départ, même graine → mêmes probabilités."""
    S = lire_ohlc()
    tok, mod = charger()
    rng = random.Random(GRAINE)
    res = {}
    for p, d in S.items():
        if p not in ms.PRODUITS:
            continue
        D = [i for i in departs(d) if horizon_max(d, i)]
        i = D[rng.randrange(len(D))]
        H = min(horizon_max(d, i), 30)
        a = probas(*trajectoires(tok, mod, d, i, H, GRAINE + rang(p, i)), float(d["cloture"][i]), H)
        b = probas(*trajectoires(tok, mod, d, i, H, GRAINE + rang(p, i)), float(d["cloture"][i]), H)
        d2 = {k: (v if k == "jours" else np.concatenate([v[:i + 1], v[i + 1:] * 1000])) for k, v in d.items()}
        c = probas(*trajectoires(tok, mod, d2, i, H, GRAINE + rang(p, i)), float(d["cloture"][i]), H)
        res[p] = {"depart": d["jours"][i], "ecart_futur": max(abs(a[x] - c[x]) for x in a),
                  "ecart_relance": max(abs(a[x] - b[x]) for x in a)}
        print(p, res[p], flush=True)
    TRANCHES.mkdir(parents=True, exist_ok=True)
    (TRANCHES / "controles.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- mesure
def questions(S: dict, K: dict) -> list[dict]:
    qs = []
    for p, d in S.items():
        if p not in ms.PRODUITS:
            continue
        for i in departs(d):
            dep = d["jours"][i]
            s_cl, s_pk = ms.vols(d, i)
            sig = s_cl if s_pk > 3 * s_cl else s_pk                 # garde-fou du service
            s0 = float(d["cloture"][i])
            for h in ml.HORIZONS:
                fin = ml.plus(dep, h)
                if fin > d["jours"][-1]:
                    continue
                j = bisect.bisect_right(d["jours"], fin) - 1
                if j <= i:
                    continue
                hmax, bmin = float(d["haut"][i + 1:j + 1].max()), float(d["bas"][i + 1:j + 1].min())
                nu = ms.nu_de(p, h)
                for sgn in (1, -1):
                    for ec in ml.ECARTS:
                        k = s0 * (1 + sgn * ec)
                        y = int(hmax >= k) if sgn > 0 else int(bmin <= k)
                        pk = K.get((p, dep), {}).get(f"{h}|{sgn * ec}")
                        qs.append({"actif": p, "depart": dep, "mois": dep[:7], "h": h, "y": y,
                                   "R": ms.p_touche(math.log(k / s0), sig, h, nu), "K1": pk})
    return qs


def sanite_R() -> dict:
    texte = subprocess.run(["git", "-C", str(RACINE), "show", f"{COMMIT_CONTROLE}:registre/coinbase-ohlc.csv"],
                           capture_output=True, text=True, check=True).stdout
    S = ms.lire(Path("/dev/null")) if False else None
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write(texte)
    S = ms.lire(Path(f.name))
    qs = []
    for p, d in S.items():
        qs += ms.questions(p, d, "2023-01-01", "9999-12-31", "9999-12-31")
    perte = float(np.mean([ml.perte(q["d1"], q["y"]) for q in qs]))
    return {"questions": len(qs), "perte_D1": round(perte, 5), "attendu": 0.50441, "passe": abs(perte - 0.50441) <= 0.001}


def mesure() -> dict:
    S = lire_ohlc()
    K = {}
    for f in sorted(TRANCHES.glob("*-*.json")):
        p = f.stem.rsplit("-", 1)[0]
        for x in json.loads(f.read_text(encoding="utf-8")):
            K[(p, x["depart"])] = x["p"]
    qs = questions(S, K)
    ctrl = json.loads((TRANCHES / "controles.json").read_text(encoding="utf-8"))
    manques = sum(1 for q in qs if q["K1"] is None)
    invalides = sum(1 for q in qs for b in ("R", "K1") if not (isinstance(q[b], float) and 0 <= q[b] <= 1))
    controles = {
        "1_aucune_donnee_future": {**{p: c["ecart_futur"] for p, c in ctrl.items()},
                                   "passe": len(ctrl) == 4 and all(c["ecart_futur"] == 0 for c in ctrl.values())},
        "2_memes_questions": {"questions": len(qs), "sans_kronos": manques, "invalides": invalides,
                              "passe": len(qs) > 0 and manques == 0 and invalides == 0},
        "3_sanite_R": sanite_R(),
        "4_reproductibilite": {**{p: c["ecart_relance"] for p, c in ctrl.items()},
                               "passe": len(ctrl) == 4 and all(c["ecart_relance"] == 0 for c in ctrl.values())},
    }
    valide = all(c["passe"] for c in controles.values())
    res = {"preenregistrement": "preenregistrements/kronos-seance.md", "modele": "NeoQuasar/Kronos-small",
           "trajectoires": TRAJ, "controles": controles, "passe_valide": valide}
    if valide:
        par = defaultdict(lambda: [0.0, 0])
        for q in qs:
            par[q["mois"]][0] += ml.perte(q["K1"], q["y"]) - ml.perte(q["R"], q["y"])
            par[q["mois"]][1] += 1
        M = sorted(par)
        Sx, C = np.array([par[m][0] for m in M]), np.array([par[m][1] for m in M])
        rg = np.random.default_rng(GRAINE)
        t = np.array([Sx[ix].sum() / C[ix].sum() for ix in (rg.integers(0, len(M), len(M)) for _ in range(TIRAGES))])
        delta, lo, hi, pv = float(Sx.sum() / C.sum()), float(np.percentile(t, 2.5)), float(np.percentile(t, 97.5)), float(np.mean(t >= 0))
        res.update({"questions": len(qs), "mois": len(M), "departs": len({(q["actif"], q["depart"]) for q in qs}),
                    "perte_R": float(np.mean([ml.perte(q["R"], q["y"]) for q in qs])),
                    "perte_K1": float(np.mean([ml.perte(q["K1"], q["y"]) for q in qs])),
                    "delta": delta, "ic": [lo, hi], "p": pv, "p_holm": pv,
                    "gagne": bool(delta < 0 and hi < 0 and pv < 0.05)})
        res["verdict"] = "Kronos-small gagne" if res["gagne"] else "Kronos-small ne bat pas la brique"
        det = defaultdict(list)
        for q in qs:
            det[f"{q['actif']} {q['h']} j"].append(ml.perte(q["K1"], q["y"]) - ml.perte(q["R"], q["y"]))
        res["detail_hors_verdict"] = {k: {"n": len(v), "delta": round(float(np.mean(v)), 4)} for k, v in sorted(det.items())}
    else:
        res["verdict"] = "passe non valide : contrôle d'intégrité échoué, rien n'est conclu"
    SORTIE.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return res


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["tranche"]:
        tranche(a[1], int(a[2]), int(a[3]))
    elif a == ["controles"]:
        controles()
    elif a == ["mesure"]:
        print(json.dumps(mesure(), ensure_ascii=False, indent=1))
    else:
        sys.exit(__doc__)

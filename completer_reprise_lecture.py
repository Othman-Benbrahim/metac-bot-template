"""Complète les textes du test de lecture v3 (preenregistrements/lecture-v3.md, 2026-12-02).

La liste des questions résolues de l'API Metaculus ne renvoie pas les critères ni le contexte : le tirage
(`registre/reprise3-lecture-echantillon.json`) n'a que les titres. Ce script lit la fiche de chaque question tirée
(`/api/posts/{id}/`) et ajoute critères, précisions et contexte. Les questions tirées ne changent pas.
Jeton METACULUS_TOKEN ; une requête toutes les 0,5 s.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import httpx

F = Path("registre/reprise3-lecture-echantillon.json")


def main() -> int:
    E = json.loads(F.read_text(encoding="utf-8"))
    tete = {"Authorization": f"Token {os.environ.get('METACULUS_TOKEN', '')}", "Accept": "application/json"}
    faits = erreurs = diag = 0
    with httpx.Client(timeout=40, headers=tete) as c:
        for champ in ("date_limite", "seuil"):
            for x in E[champ]:
                if (x.get("resolution_criteria") or "").strip():
                    continue
                for essai in range(3):
                    try:
                        r = c.get(f"https://www.metaculus.com/api/posts/{x['id']}/")
                        if r.status_code == 429:
                            time.sleep(30); continue
                        r.raise_for_status()
                        j = r.json()
                        q = j.get("question") or {}
                        crit = q.get("resolution_criteria") or j.get("resolution_criteria") or ""
                        fp = q.get("fine_print") or j.get("fine_print") or ""
                        desc = q.get("description") or j.get("description") or ""
                        if not (crit or desc):              # 2026-12-02 : repli sur l'ancienne API
                            r2 = c.get(f"https://www.metaculus.com/api2/questions/{x['id']}/")
                            if r2.status_code == 200:
                                j2 = r2.json()
                                q2 = j2.get("question") or j2
                                crit = q2.get("resolution_criteria") or ""
                                fp = q2.get("fine_print") or ""
                                desc = q2.get("description") or ""
                        if diag < 3:                        # diagnostic : structure des premières réponses
                            print(f"{x['id']} : clés {sorted(j)[:25]} ; question {sorted(q)[:30]} ; "
                                  f"critères {len(crit)} ; contexte {len(desc)}", flush=True)
                            diag += 1
                        x["resolution_criteria"], x["fine_print"], x["background"] = crit, fp, desc[:1500]
                        faits += bool(crit or desc)
                        break
                    except Exception as e:
                        if essai == 2:
                            erreurs += 1
                            print(f"{x['id']} : {type(e).__name__}", flush=True)
                time.sleep(0.5)
    E["complete_le"] = time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime())
    F.write_text(json.dumps(E, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{faits} fiches avec texte ; {erreurs} erreurs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

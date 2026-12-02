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
    faits = erreurs = 0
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
                        q = r.json().get("question") or {}
                        x["resolution_criteria"] = q.get("resolution_criteria") or ""
                        x["fine_print"] = q.get("fine_print") or ""
                        x["background"] = (q.get("description") or "")[:1500]
                        faits += 1
                        break
                    except Exception as e:
                        if essai == 2:
                            erreurs += 1
                            print(f"{x['id']} : {type(e).__name__}", flush=True)
                time.sleep(0.5)
    E["complete_le"] = time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime())
    F.write_text(json.dumps(E, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{faits} fiches complétées ; {erreurs} erreurs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

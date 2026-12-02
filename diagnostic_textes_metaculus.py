"""Diagnostic (2026-12-02) : pourquoi la fiche d'une question RÉSOLUE revient sans critères ni contexte ?
Essaie plusieurs adresses de l'API pour 2 questions résolues du tirage v3 et 1 question ouverte du tirage précédent,
et affiche seulement des LONGUEURS de texte (rien n'est lu ni gardé). Une dizaine de requêtes ; aucun coût.
"""
import json
import os
from pathlib import Path

import httpx

E3 = json.loads(Path("registre/reprise3-lecture-echantillon.json").read_text(encoding="utf-8"))
E2 = json.loads(Path("registre/reprise2-lecture-echantillon.json").read_text(encoding="utf-8"))
ids = [("résolue", E3["date_limite"][0]["id"]), ("résolue", E3["date_limite"][1]["id"]),
       ("ouverte/fermée (tirage 2)", E2["date_limite"][0]["id"])]
tete = {"Authorization": f"Token {os.environ.get('METACULUS_TOKEN', '')}", "Accept": "application/json"}
with httpx.Client(timeout=40, headers=tete, follow_redirects=True) as c:
    for genre, i in ids:
        for url in (f"https://www.metaculus.com/api/posts/{i}/",
                    f"https://www.metaculus.com/api/posts/{i}/?with_cp=false",
                    f"https://www.metaculus.com/api/posts/?ids={i}",
                    f"https://www.metaculus.com/api2/questions/{i}/"):
            try:
                r = c.get(url)
                j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
                if "results" in j:
                    j = (j["results"] or [{}])[0]
                q = j.get("question") or j
                L = {k: len(str(q.get(k) or "")) for k in ("description", "resolution_criteria", "fine_print")}
                print(f"{genre} {i} {url.split('metaculus.com')[1]} → {r.status_code} ; longueurs {L} ; "
                      f"traduit={j.get('is_current_content_translated')} ; statut={j.get('status') or q.get('status')}")
            except Exception as e:
                print(f"{genre} {i} {url} → {type(e).__name__}")

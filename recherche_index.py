"""Index de recherche de nos propres sources (2026-12-05), première étape de la page de recherche.

Décision de l'auteur du 2026-12-05, 14 h 13 (« je valide, je choisis la clé secrète ») : une page à part, reliée à la
carte, interroge le serveur Oracle ; elle cherche d'abord dans ce que nous collectons déjà, en attendant le moteur de
recherche autonome. On n'indexe que des TITRES, des LIENS, des DATES et le nom de la source (jamais le texte d'un
article) :
- registre/veille-flux.json : articles des flux de la carte (instantané à chaque passage ; l'index les garde) ;
- briefs/<jour>/*.md : titre, source, date et lien de chaque brief ;
- veille/semaine-*.md : nouveautés arXiv, GitHub, Zenodo.

Index SQLite FTS5 hors dépôt : ~/alphabet/recherche/index.sqlite (variable ALPHABET_RECHERCHE_INDEX). Un lien n'est
gardé qu'une fois.
    uv run python recherche_index.py
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
from pathlib import Path

INDEX = Path(os.environ.get("ALPHABET_RECHERCHE_INDEX") or Path.home() / "alphabet" / "recherche" / "index.sqlite")
REG = Path("registre")


def ouvrir(chemin: Path = INDEX) -> sqlite3.Connection:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(chemin)
    c.execute("CREATE TABLE IF NOT EXISTS docs (lien TEXT PRIMARY KEY, titre TEXT, date TEXT, source TEXT, genre TEXT)")
    c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(titre, source, content='docs', "
              "content_rowid='rowid', tokenize='unicode61 remove_diacritics 2')")
    return c


def ajouter(c: sqlite3.Connection, docs: list[dict]) -> int:
    n = 0
    for d in docs:
        lien, titre = str(d.get("lien") or "").strip(), " ".join(str(d.get("titre") or "").split())
        if not lien.startswith(("http://", "https://")) or not titre:
            continue
        if c.execute("SELECT 1 FROM docs WHERE lien = ?", (lien,)).fetchone():
            continue
        cur = c.execute("INSERT INTO docs (lien, titre, date, source, genre) VALUES (?, ?, ?, ?, ?)",
                        (lien, titre[:400], str(d.get("date") or "")[:16], str(d.get("source") or "")[:120],
                         str(d.get("genre") or "")[:30]))
        c.execute("INSERT INTO docs_fts (rowid, titre, source) VALUES (?, ?, ?)", (cur.lastrowid, titre[:400],
                                                                                  str(d.get("source") or "")[:120]))
        n += 1
    c.commit()
    return n


def depuis_veille_flux(f: Path) -> list[dict]:
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for flux in d.values() if isinstance(d, dict) else []:
        for a in (flux or {}).get("articles") or []:
            out.append({"lien": a.get("lien"), "titre": a.get("titre"), "date": a.get("date"),
                        "source": flux.get("titre"), "genre": "flux"})
    return out


def depuis_briefs(dossier: Path) -> list[dict]:
    out = []
    for f in sorted(dossier.glob("*/*.md")):
        try:
            lignes = f.read_text(encoding="utf-8").splitlines()[:4]
        except OSError:
            continue
        titre = lignes[0].lstrip("# ").strip() if lignes else ""
        m = next((re.match(r"Source : (\S+).*?· (\d{4}-\d\d-\d\d) · (https?://\S+)", l) for l in lignes
                  if l.startswith("Source :")), None)
        if titre and m:
            out.append({"lien": m.group(3), "titre": titre, "date": m.group(2), "source": m.group(1), "genre": "brief"})
    return out


ITEM = re.compile(r"\*\*\d+\. \[(?P<titre>.+?)\]\((?P<lien>https?://[^)\s]+)\)\*\* — (?P<source>[^·\n]+)(?:·[^\n]*?(?P<date>\d{4}-\d\d-\d\d))?")


def depuis_veille(dossier: Path) -> list[dict]:
    out = []
    for f in sorted(dossier.glob("semaine-*.md")):
        for m in ITEM.finditer(f.read_text(encoding="utf-8", errors="replace")):
            out.append({"lien": m.group("lien"), "titre": m.group("titre"), "date": m.group("date") or "",
                        "source": m.group("source").strip(), "genre": "veille"})
    return out


def chercher(c: sqlite3.Connection, q: str, n: int = 200) -> list[dict]:
    """Recherche plein texte dans les TITRES seulement (2026-12-05, jugement de l'auteur : le nom de la source, ex.
    « Ukrainska Pravda (Ukraine) », faisait sortir tous ses articles) ; les mots de la requête sont cherchés tels quels,
    sans syntaxe FTS. Jusqu'à n résultats parmi les plus pertinents (BM25), rendus du plus RÉCENT au plus ancien."""
    mots = [m for m in re.findall(r"\w+", q or "", flags=re.UNICODE) if len(m) > 1][:12]
    if not mots:
        return []
    expr = "titre : (" + " ".join(f'"{m}"' for m in mots) + ")"
    rangs = c.execute("SELECT d.lien, d.titre, d.date, d.source, d.genre, bm25(docs_fts) AS r FROM docs_fts "
                      "JOIN docs d ON d.rowid = docs_fts.rowid WHERE docs_fts MATCH ? ORDER BY r LIMIT ?",
                      (expr, max(1, min(int(n), 500)))).fetchall()
    out = [{"lien": l, "titre": t, "date": d, "source": s, "genre": g, "score": round(-r, 3)} for l, t, d, s, g, r in rangs]
    return sorted(out, key=lambda x: x["date"] or "", reverse=True)


def principal() -> int:
    c = ouvrir()
    n = ajouter(c, depuis_veille_flux(REG / "veille-flux.json"))
    n += ajouter(c, depuis_briefs(Path("briefs")))
    n += ajouter(c, depuis_veille(Path("veille")))
    total = c.execute("SELECT COUNT(*) FROM docs").fetchone()[0]
    print(f"index de recherche : {n} nouveaux, {total} au total ({INDEX})")
    return 0


if __name__ == "__main__":
    sys.exit(principal())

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
from datetime import date, timedelta
import sys
from pathlib import Path

INDEX = Path(os.environ.get("ALPHABET_RECHERCHE_INDEX") or Path.home() / "alphabet" / "recherche" / "index.sqlite")
REG = Path("registre")


def ouvrir(chemin: Path = INDEX) -> sqlite3.Connection:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(chemin)
    c.execute("CREATE TABLE IF NOT EXISTS docs (lien TEXT PRIMARY KEY, titre TEXT, date TEXT, source TEXT, genre TEXT)")
    # 2026-12-05 (demande de l'auteur) : mots-clés associés (veille : ligne « Mots : » ; briefs : case de la carte),
    # cherchés et affichés comme métadonnées. Index plein texte sur titre + mots (le nom de la source n'y est plus).
    colonnes = {r[1] for r in c.execute("PRAGMA table_info(docs)")}
    if "mots" not in colonnes:
        c.execute("ALTER TABLE docs ADD COLUMN mots TEXT DEFAULT ''")
    if "themes" not in colonnes:                 # thèmes de la carte du FLUX : affichés, jamais cherchés (voir chercher)
        c.execute("ALTER TABLE docs ADD COLUMN themes TEXT DEFAULT ''")
    if "titre_fr" not in colonnes:               # traduction française du titre (traduction_titres.py), NULL = à faire
        c.execute("ALTER TABLE docs ADD COLUMN titre_fr TEXT")
    fts = {r[1] for r in c.execute("PRAGMA table_info(docs_fts)")}
    refaire = bool(fts) and not {"mots", "titre_fr"} <= fts
    if refaire:
        c.execute("DROP TABLE docs_fts")
    c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(titre, mots, titre_fr, content='docs', "
              "content_rowid='rowid', tokenize='unicode61 remove_diacritics 2')")
    if refaire:
        c.execute("INSERT INTO docs_fts(docs_fts) VALUES('rebuild')")
    c.commit()
    return c


def _remplacer(c: sqlite3.Connection, rowid: int, **nouveau) -> None:
    """Change mots ou titre_fr d'un document ; l'index plein texte suit (ancienne ligne retirée, nouvelle posée).
    Un titre_fr encore NULL (pas encore traduit) le reste si l'on ne change que les mots."""
    titre, mots, fr = c.execute("SELECT titre, mots, titre_fr FROM docs WHERE rowid = ?", (rowid,)).fetchone()
    c.execute("INSERT INTO docs_fts(docs_fts, rowid, titre, mots, titre_fr) VALUES('delete', ?, ?, ?, ?)",
              (rowid, titre, mots or "", fr or ""))
    mots, fr = nouveau.get("mots", mots), nouveau.get("titre_fr", fr)
    c.execute("UPDATE docs SET mots = ?, titre_fr = ? WHERE rowid = ?", (mots, fr, rowid))
    c.execute("INSERT INTO docs_fts (rowid, titre, mots, titre_fr) VALUES (?, ?, ?, ?)", (rowid, titre, mots or "", fr or ""))


def _poser_mots(c: sqlite3.Connection, rowid: int, titre: str, mots: str) -> None:
    _remplacer(c, rowid, mots=mots)


def poser_titre_fr(c: sqlite3.Connection, rowid: int, titre: str, mots: str, fr: str) -> None:
    """Enregistre la traduction française ('' = rien à traduire) ; elle devient cherchable."""
    _remplacer(c, rowid, titre_fr=fr)


def ajouter(c: sqlite3.Connection, docs: list[dict]) -> int:
    n = 0
    for d in docs:
        lien, titre = str(d.get("lien") or "").strip(), " ".join(str(d.get("titre") or "").split())
        mots = " ".join(str(d.get("mots") or "").split())[:300]
        themes = " ".join(str(d.get("themes") or "").split())[:300]
        if not lien.startswith(("http://", "https://")) or not titre:
            continue
        deja = c.execute("SELECT rowid, titre, mots FROM docs WHERE lien = ?", (lien,)).fetchone()
        if deja:
            if mots and not deja[2]:            # mots-clés ajoutés après coup (documents indexés avant le 2026-12-05)
                _poser_mots(c, deja[0], deja[1], mots)
            if themes:
                c.execute("UPDATE docs SET themes = ? WHERE rowid = ? AND COALESCE(themes, '') = ''", (themes, deja[0]))
            continue
        cur = c.execute("INSERT INTO docs (lien, titre, date, source, genre, mots, themes) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (lien, titre[:400], str(d.get("date") or "")[:16], str(d.get("source") or "")[:120],
                         str(d.get("genre") or "")[:30], mots, themes))
        c.execute("INSERT INTO docs_fts (rowid, titre, mots, titre_fr) VALUES (?, ?, ?, '')", (cur.lastrowid, titre[:400], mots))
        n += 1
    c.commit()
    return n


REGIONS = {"afrique": "Afrique", "moyen_orient": "Moyen-Orient", "asie": "Asie", "ameriques": "Amériques",
           "amerique_du_nord": "Amérique du Nord", "europe": "Europe", "oceanie": "Océanie", "monde": "Monde"}
ORGANISATIONS = {"geopolitique": "Géopolitique", "economie": "Économie", "convention": "Droit et traités",
                 "statut": "Politique", "societe": "Société", "technique": "Technique", "ideologie": "Idées",
                 "psychologique": "Psychologie", "mineral": "Minerais", "eau": "Eau", "animal": "Animaux",
                 "relief": "Relief", "chimique": "Chimie", "climat": "Climat", "meteo": "Météo", "corps": "Santé",
                 "vegetal": "Végétal", "microbiologique": "Microbes et épidémies", "physique": "Physique",
                 "entourage": "Entourage", "ocean": "Océans", "personne": "Personne", "atomique": "Nucléaire",
                 "sol_vivant": "Sols"}


def _court(nom: str) -> str:
    return re.sub(r"\s*\(.*\)\s*$", "", str(nom or "")).strip()


def themes_des_flux(catalogue: Path = Path("veille/catalogue.yaml"), dossier: Path = Path("ecosystemes")
                    ) -> tuple[dict[str, str], dict[str, str]]:
    """Étape 1 des mots-clés (2026-12-05, accord de l'auteur 17 h 33) : chaque flux de la carte reçoit les thèmes de la
    carte où il est branché. Ce sont les thèmes du FLUX, pas de l'article : ils sont affichés mais pas cherchés
    (sinon « Ukraine » ferait sortir tous les articles de TASS, comme le nom de la source avant le 2026-12-05).
    Thèmes — compartiments, fiches, organisation, région (veille/catalogue.yaml et les noms des
    fiches). Rend ({identifiant du flux: mots}, {titre du flux, secours compris: mots}). Sans modèle, sans réseau."""
    import yaml
    try:
        cat = yaml.safe_load(catalogue.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}, {}
    noms, comps = {}, {}
    for f in dossier.glob("*.yaml"):
        try:
            d = yaml.safe_load(f.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError):
            continue
        if isinstance(d, dict) and d.get("theme"):
            noms[d["theme"]] = _court(d.get("nom"))
            for x in d.get("compartiments") or []:
                if isinstance(x, dict) and x.get("id"):
                    comps[(d["theme"], x["id"])] = _court(x.get("nom"))
    etiquettes: dict[str, list[str]] = {}

    def poser(ident, nom):
        if nom and nom not in etiquettes.setdefault(ident, []):
            etiquettes[ident].append(nom)
    for theme, fiche in (cat.get("fiches") or {}).items():                 # le plus précis d'abord
        for comp, liste in (fiche.get("compartiments") or {}).items():
            for i in liste or []:
                poser(i, comps.get((theme, comp)))
    for theme, fiche in (cat.get("fiches") or {}).items():
        for i in fiche.get("flux") or []:
            poser(i, noms.get(theme))
    for org, liste in (cat.get("organisations") or {}).items():
        for i in liste or []:
            poser(i, ORGANISATIONS.get(org, org))
    for reg, liste in (cat.get("regions") or {}).items():
        for i in liste or []:
            poser(i, REGIONS.get(reg, reg))
    par_id = {i: ", ".join(v[:8]) for i, v in etiquettes.items()}
    par_titre = {}
    for i, f in (cat.get("flux") or {}).items():
        if i in par_id and isinstance(f, dict):
            for t in [f.get("titre")] + [x.get("titre") for x in f.get("secours") or [] if isinstance(x, dict)]:
                if t:
                    par_titre.setdefault(t, par_id[i])
    return par_id, par_titre


def depuis_veille_flux(f: Path, themes: dict[str, str] | None = None) -> list[dict]:
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for ident, flux in (d.items() if isinstance(d, dict) else []):
        for a in (flux or {}).get("articles") or []:
            out.append({"lien": a.get("lien"), "titre": a.get("titre"), "date": a.get("date"),
                        "source": flux.get("titre"), "genre": "flux", "themes": (themes or {}).get(ident, "")})
    return out


def completer_flux(c: sqlite3.Connection, par_titre: dict[str, str]) -> int:
    """Articles de flux déjà indexés sans thèmes (sortis depuis de l'instantané) : thèmes retrouvés par la source."""
    n = 0
    for rowid, source in c.execute("SELECT rowid, source FROM docs WHERE genre = 'flux' AND "
                                   "COALESCE(themes, '') = ''").fetchall():
        if par_titre.get(source):
            c.execute("UPDATE docs SET themes = ? WHERE rowid = ?", (par_titre[source], rowid))
            n += 1
    c.commit()
    return n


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
        carte = next((re.search(r"\(([^)]+)\)\s*$", l) for l in lignes if l.startswith("Carte :")), None)
        if titre and m:
            out.append({"lien": m.group(3), "titre": titre, "date": m.group(2), "source": m.group(1), "genre": "brief",
                        "mots": carte.group(1) if carte else ""})
    return out


ITEM = re.compile(r"\*\*\d+\. \[(?P<titre>.+?)\]\((?P<lien>https?://[^)\s]+)\)\*\* — (?P<source>[^·\n]+)(?:·[^\n]*?(?P<date>\d{4}-\d\d-\d\d))?")


def depuis_veille(dossier: Path) -> list[dict]:
    out = []
    for f in sorted(dossier.glob("semaine-*.md")):
        texte = f.read_text(encoding="utf-8", errors="replace")
        for m in ITEM.finditer(texte):
            suite = texte[m.end():m.end() + 600].split("\n")
            mots = next((l[len("Mots :"):].replace("*", "").strip() for l in suite[1:3] if l.startswith("Mots :")), "")
            mots = ", ".join(m.strip() for m in mots.split(",") if ":" not in m)     # sans les marques « malus : … »
            out.append({"lien": m.group("lien"), "titre": m.group("titre"), "date": m.group("date") or "",
                        "source": m.group("source").strip(), "genre": "veille", "mots": mots})
    return out


def _plat(t: str) -> set[str]:
    import unicodedata
    t = unicodedata.normalize("NFKD", (t or "").lower()).encode("ascii", "ignore").decode()
    return set(re.findall(r"\w+", t))


def champ(mots: list[str], titre: str, titre_fr: str, mots_cles: str) -> str:
    """Où la recherche a été trouvée (2026-12-05, contexte des notes) : « titre », « traduction » ou « mots »."""
    m = {next(iter(_plat(x)), "") for x in mots}
    for nom, texte in (("titre", titre), ("traduction", titre_fr), ("mots", mots_cles)):
        if m & _plat(texte):
            return nom
    return "titre"


def norme(q: str) -> str:
    """Forme comparable d'une requête (minuscules, mots séparés par une espace) : sert à retrouver les notes déjà données."""
    return " ".join(m.lower() for m in re.findall(r"\w+", q or "", flags=re.UNICODE))


ESPACES = {"actualite": ("flux", "brief", "", "puits"), "veille": ("veille",),   # 2026-12-05, 18 h 12 : jamais mélangés (auteur)
            "officiel": ("officiel",)}                                 # 2026-12-08 : dépôts SEC (depots_sec.py)


def chercher(c: sqlite3.Connection, q: str, n: int = 200, espace: str = "actualite") -> list[dict]:
    """Recherche plein texte dans les TITRES (et leur traduction française) et les MOTS-CLÉS propres à l'article (2026-12-05, jugement de l'auteur : le nom de
    la source, ex. « Ukrainska Pravda (Ukraine) », faisait sortir tous ses articles) ; les mots de la requête sont
    cherchés tels quels, sans syntaxe FTS. Deux espaces séparés (décision de l'auteur du 2026-12-05, 18 h 12) :
    « actualite » (flux de la carte et briefs, par défaut) et « veille » (arXiv, GitHub, Zenodo). Jusqu'à n résultats parmi les plus pertinents (BM25), rendus du plus RÉCENT
    au plus ancien."""
    mots = [m for m in re.findall(r"\w+", q or "", flags=re.UNICODE) if len(m) > 1][:12]
    if not mots:
        return []
    genres = ESPACES.get(espace, ESPACES["actualite"])
    expr = "{titre mots titre_fr} : (" + " ".join(f'"{m}"' for m in mots) + ")"
    rangs = c.execute("SELECT d.lien, d.titre, d.date, d.source, d.genre, d.mots, COALESCE(d.titre_fr, ''), COALESCE(d.themes, ''), "
                      "bm25(docs_fts) AS r FROM docs_fts "
                      f"JOIN docs d ON d.rowid = docs_fts.rowid WHERE docs_fts MATCH ? AND d.genre IN ({','.join('?' * len(genres))}) "
                      "ORDER BY r LIMIT ?", (expr, *genres, max(1, min(int(n), 500)))).fetchall()
    out = [{"lien": l, "titre": t, "date": d, "source": s, "genre": g, "mots": mo or "", "titre_fr": fr, "themes": th,
            "score": round(-r, 3), "champ": champ(mots, t, fr, mo)} for l, t, d, s, g, mo, fr, th, r in rangs]
    return sorted(out, key=lambda x: x["date"] or "", reverse=True)


def depuis_sources_ajoutees(fichier: Path | None = None, client=None) -> list[dict]:
    """Sources ajoutées par l'auteur depuis la page (2026-12-06, découverte de sources) : titres et liens de leur flux,
    robots.txt respecté. Genre « flux », thème « source ajoutée »."""
    fichier = fichier or INDEX.parent / "sources-ajoutees.json"
    try:
        liste = json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not liste:
        return []
    import httpx
    import collecte_rss
    import politesse
    client = client or httpx.Client()
    out = []
    for s in liste:
        try:
            if not politesse.autorise(client, s["flux"]):
                continue
            r = client.get(s["flux"], headers={"User-Agent": "alphabet-situationnel-bot/1.0 (recherche ; GitHub "
                                                             "Othman-Benbrahim)"}, timeout=20, follow_redirects=True)
            for a in collecte_rss.articles(r.content, titres_seuls=True)[:100]:
                out.append({"lien": a.get("lien"), "titre": a.get("titre"), "date": a.get("jour"), "source": s["domaine"],
                            "genre": "flux", "themes": "Source ajoutée depuis la page de recherche"})
        except Exception:
            continue
    return out


def depuis_puits(c: sqlite3.Connection, marge_jours: int = 3, aujourdhui: date | None = None) -> list[dict]:
    """2026-12-10 (essai préenregistré réussi, preenregistrements/puits-moteur.md ; accord de l'auteur, 10 h 01) : les
    articles du puits (registre/puits, collecte_rss) dans l'espace « actualité ». Lien, titre, date de publication, site,
    noms propres ; jamais le texte. Reprend depuis le dernier jour du puits déjà indexé (moins une marge), tout le puits
    la première fois."""
    import puits
    auj = aujourdhui or date.today()
    dernier = c.execute("SELECT MAX(substr(date, 1, 10)) FROM docs WHERE genre = 'puits'").fetchone()[0]
    debut = date.fromisoformat(dernier) - timedelta(days=marge_jours) if dernier else date(2026, 1, 1)
    return [{"lien": r.get("u"), "titre": r.get("t"), "date": r.get("j"), "source": r.get("d", ""), "genre": "puits",
             "mots": " ".join(r.get("n") or [])} for r in puits.charger(debut, auj)]


def principal() -> int:
    c = ouvrir()
    n_puits = ajouter(c, depuis_puits(c))
    import puits     # 2026-12-10 : sites satiriques retirés de l'index s'ils y étaient déjà entrés
    for d in puits.SATIRE:
        for rowid, titre, mots, fr in c.execute(
                "SELECT rowid, titre, mots, titre_fr FROM docs WHERE genre = 'puits' AND (source = ? OR source LIKE ?)",
                (d, "%." + d)).fetchall():
            c.execute("INSERT INTO docs_fts(docs_fts, rowid, titre, mots, titre_fr) VALUES('delete', ?, ?, ?, ?)",
                      (rowid, titre, mots or "", fr or ""))
            c.execute("DELETE FROM docs WHERE rowid = ?", (rowid,))
    # titres du puits jamais traduits (trop nombreux pour le service de traduction) : '' et non NULL
    c.execute("UPDATE docs SET titre_fr = '' WHERE genre = 'puits' AND titre_fr IS NULL")
    c.commit()
    print(f"puits : {n_puits} nouveaux")
    par_id, par_titre = themes_des_flux()
    n = ajouter(c, depuis_veille_flux(REG / "veille-flux.json", par_id))
    completer_flux(c, par_titre)
    n += ajouter(c, depuis_briefs(Path("briefs")))
    n += ajouter(c, depuis_veille(Path("veille")))
    n += ajouter(c, depuis_sources_ajoutees())
    try:                                          # 2026-12-06 : lettres d'information reçues (titres et liens seuls)
        import lettres
        n += ajouter(c, lettres.documents())
        import lecteur_pages                       # 2026-12-07 : pages sans RSS lues comme des flux
        n += ajouter(c, lecteur_pages.documents())
        import surveillance_pages                  # 2026-12-07 : changements des pages qui tranchent (titres seulement)
        n += ajouter(c, surveillance_pages.documents())
        import depots_sec                          # 2026-12-08 : dépôts SEC (introductions en Bourse, fusions)
        n += ajouter(c, depots_sec.documents())
        import officiels_index                     # 2026-12-10 : Federal Register, Congrès, tribunaux, Conseil, élections
        n += ajouter(c, officiels_index.documents())
    except Exception as e:
        print(f"lettres d'information : {type(e).__name__}")
    total = c.execute("SELECT COUNT(*) FROM docs").fetchone()[0]
    print(f"index de recherche : {n} nouveaux, {total} au total ({INDEX})")
    return 0


if __name__ == "__main__":
    sys.exit(principal())

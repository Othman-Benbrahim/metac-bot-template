"""Population et tirage de l'essai d'extraction des décisions de banques centrales (2026-12-08 ; préenregistrement
`preenregistrements/extraction-communiques.md`, ajout de 20 h 40).

    uv run python mise_au_point/extraction_population.py population   # serveur : registre/extraction-population.csv
    uv run python mise_au_point/extraction_population.py tirage       # après enregistrement de la population

Population : décisions du 2025-01-01 au 2026-11-30 dont le communiqué officiel est trouvé dans les archives de la
banque (Fed, BCE, Banque d'Angleterre, Banque du Canada). Vérité : tableaux officiels d'historique des taux (règle :
taux après une décision du jour J = dernière ligne du tableau datée ≤ J + 14 jours ; taux avant = dernière ligne
datée < J). Rien n'est corrigé à la main : les lignes qui ne se rattachent à rien sont signalées.
Les trois communiqués du FOMC déjà essayés le 2026-12-08 dans cette période (20250129, 20250730, 20250917) sont exclus.
"""
from __future__ import annotations

import csv
import random
import re
import sys
import time
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path

ICI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ICI))

DEBUT, FIN = date(2025, 1, 1), date(2026, 11, 30)
FENETRE = 14
DEJA_ESSAYES = {("fed", "2025-01-29"), ("fed", "2025-07-30"), ("fed", "2025-09-17")}
POPULATION = ICI / "registre" / "extraction-population.csv"
TIRAGE = ICI / "registre" / "extraction-tirage.csv"
GRAINE, PAR_BANQUE = 20261208, 5
MOIS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
        "november", "december"]

FED_CAL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
FED_TAUX = "https://www.federalreserve.gov/monetarypolicy/openmarket.htm"
FED_COM = "https://www.federalreserve.gov/newsevents/pressreleases/monetary{}a.htm"
BCE_TAUX = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/key_ecb_interest_rates/html/index.en.html"
BCE_LISTES = ["https://www.ecb.europa.eu/press/pr/date/{a}/html/index.en.html",
              "https://www.ecb.europa.eu/press/pr/date/{a}/html/index_include.en.html",
              "https://www.ecb.europa.eu/press/govcdec/mopo/{a}/html/index.en.html",
              "https://www.ecb.europa.eu/press/govcdec/mopo/{a}/html/index_include.en.html",
              "https://www.ecb.europa.eu/press/govcdec/mopo/html/index.en.html"]
BOE_TAUX = "https://www.bankofengland.co.uk/boeapps/database/Bank-Rate"
BOE_COM = "https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/{a}/{m}-{a}"
BOC_TAUX = "https://www.bankofcanada.ca/rates/interest-rates/key-interest-rate/"
BOC_COM = "https://www.bankofcanada.ca/{a}/{m:02d}/fad-press-release-{a}-{m:02d}-{j:02d}/"


class Lignes(HTMLParser):
    """Lignes de tableau (listes de cellules) dans l'ordre, et textes hors tableau (titres d'année)."""

    def __init__(self):
        super().__init__()
        self.evts, self.cell, self.ligne, self.dans_cell, self.prof_table = [], [], None, False, 0

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.prof_table += 1
        elif tag == "tr":
            self.ligne = []
        elif tag in ("td", "th") and self.ligne is not None:
            self.dans_cell, self.cell = True, []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.dans_cell:
            self.ligne.append(re.sub(r"\s+", " ", "".join(self.cell)).strip())
            self.dans_cell = False
        elif tag == "tr" and self.ligne is not None:
            if any(self.ligne):
                self.evts.append(("ligne", self.ligne))
            self.ligne = None
        elif tag == "table":
            self.prof_table = max(0, self.prof_table - 1)

    def handle_data(self, data):
        if self.dans_cell:
            self.cell.append(data)
        elif data.strip():
            self.evts.append(("texte", data.strip()))


def evenements(html: str) -> list:
    p = Lignes()
    p.feed(html)
    return p.evts


def nombre(t: str) -> float | None:
    m = re.search(r"-?\d+(?:\.\d+)?", t.replace("−", "-"))
    return float(m.group()) if m else None


def taux_fed(html: str) -> list[tuple[date, float]]:
    """Lignes « Mois Jour | hausse | baisse | niveau » ; l'année vient du titre qui précède (ou de la cellule)."""
    out, annee = [], None
    for kind, x in evenements(html):
        if kind == "texte":
            if re.fullmatch(r"(19|20)\d\d", x):
                annee = int(x)
            continue
        cells = [c for c in x if c]
        if len(cells) < 2:
            continue
        if re.fullmatch(r"(19|20)\d\d", cells[0]):           # année dans une cellule à part
            annee, cells = int(cells[0]), cells[1:]
        m = re.fullmatch(r"([A-Za-z]+)\.? (\d{1,2})", cells[0]) if cells else None
        niv = re.search(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*$", cells[-1]) if cells else None
        if m and niv and annee:
            try:
                d = datetime.strptime(f"{m.group(1)[:3]} {m.group(2)} {annee}", "%b %d %Y").date()
            except ValueError:
                continue
            out.append((d, float(niv.group(2))))
    return sorted(out)


def taux_bce(html: str) -> list[tuple[date, float]]:
    """Tableau des taux directeurs : l'année n'est écrite qu'à la première ligne de chaque année ; facilité de dépôt =
    premier nombre décimal après la date."""
    out, annee = [], None
    for kind, x in evenements(html):
        if kind != "ligne":
            continue
        cells = [c for c in x if c]
        reste = []
        jour = None
        for i, c in enumerate(cells):
            if re.fullmatch(r"(19|20)\d\d", c):
                annee = int(c)
            elif jour is None and re.fullmatch(r"\d{1,2} [A-Za-z]{3}\.?", c):
                jour = c.rstrip(".")
            elif jour is None and (m := re.fullmatch(r"(\d{1,2} [A-Za-z]{3})\.? ((?:19|20)\d\d)", c)):
                jour, annee = m.group(1), int(m.group(2))
            elif jour is not None:
                reste.append(c)
        if not (jour and annee):
            continue
        dep = next((v for c in reste if (v := nombre(c)) is not None), None)
        if dep is None:
            continue
        try:
            out.append((datetime.strptime(f"{jour} {annee}", "%d %b %Y").date(), dep))
        except ValueError:
            continue
    return sorted(out)


def taux_boe(html: str) -> list[tuple[date, float]]:
    out = []
    for kind, x in evenements(html):
        if kind != "ligne" or len(x) < 2:
            continue
        try:
            d = datetime.strptime(x[0].strip(), "%d %b %y").date()
        except ValueError:
            continue
        v = nombre(x[1])
        if v is not None:
            out.append((d, v))
    return sorted(out)


def taux_boc(html: str) -> list[tuple[date, float]]:
    out = []
    for kind, x in evenements(html):
        if kind != "ligne" or len(x) < 2:
            continue
        try:
            d = datetime.strptime(x[0].strip(), "%B %d, %Y").date()
        except ValueError:
            continue
        v = nombre(x[1])
        if v is not None:
            out.append((d, v))
    return sorted(out)


def verite(j: date, lignes: list[tuple[date, float]]) -> tuple[float | None, float | None]:
    apres = [v for d, v in lignes if d <= j + timedelta(days=FENETRE)]
    avant = [v for d, v in lignes if d < j]
    return (avant[-1] if avant else None), (apres[-1] if apres else None)


def decision(var: float) -> str:
    return "hausse" if var > 1e-9 else "baisse" if var < -1e-9 else "maintien"


def orphelines(decisions: list[date], lignes: list[tuple[date, float]]) -> list[date]:
    """Lignes du tableau, dans la période, qu'aucune décision ne précède de 14 jours au plus."""
    out = []
    for d, _ in lignes:
        if DEBUT <= d <= FIN + timedelta(days=FENETRE):
            if not any(timedelta(0) <= d - j <= timedelta(days=FENETRE) for j in decisions):
                out.append(d)
    return out


def dates_fed(html: str) -> list[date]:
    return sorted({datetime.strptime(m, "%Y%m%d").date()
                   for m in re.findall(r"/newsevents/pressreleases/monetary(\d{8})a\.htm", html)})


def liens_bce(html: str) -> dict[date, str]:
    out = {}
    for d, h in re.findall(r"ecb\.mp(\d{6})~([0-9a-f]+)\.", html):
        j = datetime.strptime(d, "%y%m%d").date()
        out[j] = f"https://www.ecb.europa.eu/press/pr/date/{j.year}/html/ecb.mp{d}~{h}.en.html"
    return out


def date_boe(html: str) -> date | None:
    """Date de la réunion (« meeting ending on 5 November 2025 »), sinon première date écrite de la page."""
    jour = r"(\d{1,2}) (" + "|".join(MOIS) + r") (20\d\d)\b"
    m = re.search(r"meeting ending on " + jour, html, re.I) or re.search(r"\b" + jour, html, re.I)
    if not m:
        return None
    return datetime.strptime(f"{m.group(1)} {m.group(2).capitalize()} {m.group(3)}", "%d %B %Y").date()


# ---------- réseau (serveur) ----------
class Lecteur:
    def __init__(self):
        import httpx
        import politesse
        self.politesse = politesse
        self.c = httpx.Client(follow_redirects=True, headers={"User-Agent": politesse.UA}, timeout=60)

    def lire(self, url: str) -> str | None:
        if not self.politesse.autorise(self.c, url):
            print(f"  robots.txt refuse : {url}")
            return None
        time.sleep(2)
        try:
            r = self.c.get(url)
        except Exception as e:
            print(f"  erreur {type(e).__name__} : {url}")
            return None
        return r.text if r.status_code == 200 else None


def dans_periode(d: date) -> bool:
    return DEBUT <= d <= FIN


def construire(lec) -> list[dict]:
    lignes_out = []

    def ajouter(banque, decisions_urls: dict[date, str], tableau, debut_banque=DEBUT):
        decs = sorted(d for d in decisions_urls if dans_periode(d) and d >= debut_banque)
        print(f"{banque} : {len(decs)} décisions trouvées, tableau de {len(tableau)} lignes"
              + (f" (dernière : {tableau[-1][0]})" if tableau else ""))
        for o in orphelines(decs, tableau):
            print(f"  {banque} : ligne du tableau sans décision rattachée : {o}")
        for d in decs:
            if (banque, d.isoformat()) in DEJA_ESSAYES:
                continue
            av, ap = verite(d, tableau)
            if av is None or ap is None:
                print(f"  {banque} {d} : vérité incomplète (avant={av}, après={ap}), écartée")
                continue
            var = round(ap - av, 4)
            lignes_out.append({"banque": banque, "date": d.isoformat(), "url": decisions_urls[d],
                               "taux_avant": av, "taux_apres": ap, "variation": var, "decision": decision(var)})

    # Fed
    cal, tab = lec.lire(FED_CAL), lec.lire(FED_TAUX)
    if cal and tab:
        urls = {}
        for d in dates_fed(cal):
            if not dans_periode(d):
                continue
            u = FED_COM.format(d.strftime("%Y%m%d"))
            h = lec.lire(u)
            if h and re.search(r"target range for the federal\s+funds rate", h):
                urls[d] = u
            else:
                print(f"  fed {d} : pas un communiqué de décision de taux, écarté")
        ajouter("fed", urls, taux_fed(tab))
    else:
        print("fed : pages illisibles")
    # BCE
    liens = {}
    for a in (2025, 2026):
        for modele in BCE_LISTES:
            h = lec.lire(modele.format(a=a))
            n = len(liens_bce(h)) if h else 0
            print(f"  bce liste {modele.format(a=a)} : " + (f"{n} liens" if h else "illisible"))
            if h:
                liens.update(liens_bce(h))
    tab = lec.lire(BCE_TAUX)
    if tab:
        ajouter("bce", liens, taux_bce(tab))
    # Banque d'Angleterre : une page de synthèse par mois de décision
    tab, decs = lec.lire(BOE_TAUX), {}
    d0 = DEBUT
    while d0 <= FIN:
        url = BOE_COM.format(a=d0.year, m=MOIS[d0.month - 1])
        h = lec.lire(url)
        if h and (dd := date_boe(h)) and dd.year == d0.year and dd.month == d0.month:
            decs[dd] = url
        elif h:
            print(f"  boe {url} : date lue {date_boe(h)}, écartée")
        d0 = (d0.replace(day=1) + timedelta(days=32)).replace(day=1)
    if tab:
        ajouter("boe", decs, taux_boe(tab))
    # Banque du Canada : toutes les décisions sont dans son tableau (depuis juin 2025)
    tab = lec.lire(BOC_TAUX)
    if tab:
        t = taux_boc(tab)
        decs = {}
        for d, _ in t:
            if dans_periode(d):
                url = BOC_COM.format(a=d.year, m=d.month, j=d.day)
                if lec.lire(url):
                    decs[d] = url
                else:
                    print(f"  boc {d} : communiqué introuvable ({url})")
        ajouter("boc", decs, t, debut_banque=t[0][0] if t else DEBUT)
    return lignes_out


CHAMPS = ["banque", "date", "url", "taux_avant", "taux_apres", "variation", "decision"]


def ecrire(lignes: list[dict], f: Path) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=CHAMPS, delimiter="|")
        w.writeheader()
        w.writerows(sorted(lignes, key=lambda x: (x["banque"], x["date"])))


def lire_csv(f: Path) -> list[dict]:
    with f.open(encoding="utf-8") as h:
        return list(csv.DictReader(h, delimiter="|"))


def tirer(pop: list[dict]) -> list[dict]:
    """5 décisions par banque : random.Random(20261208).sample(liste triée par date, 5), un générateur neuf par banque."""
    out = []
    for b in ("fed", "bce", "boe", "boc"):
        L = sorted((x for x in pop if x["banque"] == b), key=lambda x: x["date"])
        out += random.Random(GRAINE).sample(L, min(PAR_BANQUE, len(L)))
    return out


def principal(argv: list[str]) -> int:
    if argv[1:2] == ["population"]:
        L = construire(Lecteur())
        ecrire(L, POPULATION)
        from collections import Counter
        print(f"population : {len(L)} décisions {dict(Counter(x['banque'] for x in L))} → {POPULATION.name}")
        return 0
    if argv[1:2] == ["tirage"]:
        T = tirer(lire_csv(POPULATION))
        ecrire(T, TIRAGE)
        print(f"tirage : {len(T)} communiqués → {TIRAGE.name}")
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv))

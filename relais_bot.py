"""Harnais du bot (2026-12-04, plan de l'auteur du 3 déc. : « déclenché par GitHub en priorité, le serveur prenant le
relais s'il ne s'enclenche pas »).

2026-12-09 (décision de l'auteur, après la coupure des workflows du fork par GitHub) : le SERVEUR devient le lanceur
principal ; le veilleur GitHub n'a plus d'horaire (secours manuel) et le délai passe à 10 minutes. Les garde-fous
ci-dessous restent tous valables (un passage GitHub lancé à la main garde la priorité).

Avant le 9 déc. : GitHub restait le lanceur principal : le veilleur (veilleur.yaml) lance le bot dès qu'une question s'ouvre. Le serveur
Oracle ne prend le relais que si une question reste sans prévision trop longtemps alors qu'aucun passage GitHub du bot
n'est en cours ni en attente (veilleur arrêté, GitHub en panne ou en retard).

Jamais de double prévision :
1. le relais n'agit que si aucun passage GitHub du bot n'est en cours ou en attente (API publique de GitHub) ;
2. avant de lancer le bot, le serveur publie un marqueur dans le dépôt (registre/relais-bot.json), attend, puis revérifie
   GitHub ; un passage GitHub apparu entre-temps → le relais s'efface ;
3. côté GitHub, le veilleur ne lance pas le bot tant que le marqueur est actif, et le workflow du bot s'arrête avant
   « Prévoir » s'il le trouve actif sur main (lu par l'API au démarrage ; sauf le mode test_questions, qui ne poste que
   dans l'espace de test) ; le marqueur est rafraîchi juste avant le lancement du bot du serveur ;
GitHub injoignable : pas de relais.
4. en dernier recours, le bot saute toujours les questions déjà prévues (already_forecasted).
Un marqueur est actif s'il a un début sans fin depuis moins de VALIDITE (un relais planté n'empêche pas GitHub de
reprendre la main ensuite).

Usage (serveur/relais_bot.sh) :
    python relais_bot.py decider          # imprime le mode à lancer (minibench / tournament) ou rien
    python relais_bot.py github           # code 0 SEULEMENT si GitHub répond et n'a aucun passage du bot ; 1 = passage
                                          # en cours ou en attente ; 2 = GitHub injoignable
    python relais_bot.py marquer debut <mode> | marquer vu [<mode>] | marquer fin
    python relais_bot.py lancer <mode>    # le bot, avec l'environnement exact du workflow GitHub
    python relais_bot.py actif            # code 0 si le marqueur du dépôt local est actif (workflow GitHub)
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

INACTIF = 10          # code de sortie de « actif » pour un marqueur inactif (distinct du 1 d'un plantage de Python)
DEPOT = os.environ.get("GITHUB_REPOSITORY", "Othman-Benbrahim/metac-bot-template")
BOT = "run_alphabet_bot.yaml"
MARQUEUR = Path("registre") / "relais-bot.json"
# 2026-12-09 (décision de l'auteur : toutes les automatisations par le serveur) : le veilleur GitHub n'a plus d'horaire,
# le serveur devient le lanceur principal ; 10 minutes (au lieu de 45) laissées à un éventuel passage GitHub manuel.
# Nouvelle variable (ALPHABET_RELAIS_DELAI_SERVEUR_MIN) : une ancienne ALPHABET_RELAIS_DELAI_MIN restée dans le fichier
# de clés du serveur (copie des variables du dépôt) ne peut pas ramener l'ancien délai (relecture du 9 déc.).
DELAI = timedelta(minutes=int(os.environ.get("ALPHABET_RELAIS_DELAI_SERVEUR_MIN") or 10))   # délai avant lancement
# Validité du marqueur depuis son DERNIER battement (« vu », publié toutes les 5 minutes pendant le bot du serveur ;
# serveur/relais_bot.sh arrête le bot si le battement échoue 15 minutes) : un serveur éteint en plein relais ne bloque
# GitHub que 30 minutes au plus (relecture du 4 déc.).
VALIDITE = timedelta(minutes=30)
# GitHub injoignable (API sans jeton : limite horaire, incident) : on ne sait pas si un passage GitHub tourne, donc le
# relais NE PART PAS (relectures du 4 déc. : un « inconnu » pouvait doubler un passage GitHub en cours ; la règle
# « jamais de double prévision » passe avant la couverture d'une panne).
STATUTS_ACTIFS = ("in_progress", "queued", "waiting", "requested", "pending")


def maintenant() -> datetime:
    return datetime.now(timezone.utc)


# ---------- marqueur ----------

def lire_marqueur(texte: str | None) -> dict:
    try:
        return json.loads(texte or "{}") or {}
    except Exception:
        return {}


def etat_marqueur(texte: str, t: datetime | None = None) -> str:
    """« actif », « inactif » ou « illisible » (contenu qui n'est pas un objet avec « debut ») — relecture du 4 déc. :
    un contenu inattendu ne doit jamais valoir « inactif » côté GitHub."""
    try:
        m = json.loads(texte)
    except Exception:
        return "illisible"
    if not isinstance(m, dict) or "debut" not in m:
        return "illisible"
    try:
        datetime.fromisoformat(m["debut"])
        if m.get("vu"):
            datetime.fromisoformat(m["vu"])
        if m.get("fin"):
            datetime.fromisoformat(m["fin"])
    except Exception:
        return "illisible"
    return "actif" if marqueur_actif(m, t) else "inactif"


def marqueur_actif(m: dict, t: datetime | None = None) -> bool:
    t = t or maintenant()
    try:
        debut = max(datetime.fromisoformat(x) if datetime.fromisoformat(x).tzinfo
                    else datetime.fromisoformat(x).replace(tzinfo=timezone.utc)
                    for x in (m["debut"], m.get("vu") or m["debut"]))
    except Exception:
        return False
    if debut - t > timedelta(minutes=5):          # daté dans le futur (horloge décalée) : non valable
        return False
    return not m.get("fin") and t - debut < VALIDITE


def marquer(etat: str, mode: str = "", t: datetime | None = None) -> dict:
    t = t or maintenant()
    m = lire_marqueur(MARQUEUR.read_text(encoding="utf-8")) if MARQUEUR.exists() else {}
    if etat == "debut":
        m = {"debut": t.isoformat(timespec="seconds"), "vu": t.isoformat(timespec="seconds"), "mode": mode, "fin": None,
             "note": "relais du bot par le serveur Oracle (relais_bot.py) ; GitHub ne lance pas le bot pendant ce temps"}
    elif etat == "vu":
        m["vu"] = t.isoformat(timespec="seconds")
        m.setdefault("debut", m["vu"])
        m["fin"] = None
        if mode:
            m["mode"] = mode
    else:
        m["fin"] = t.isoformat(timespec="seconds")
    MARQUEUR.parent.mkdir(parents=True, exist_ok=True)
    MARQUEUR.write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return m


# ---------- GitHub (API publique, sans jeton : dépôt public) ----------

FILE_BLOQUEE = timedelta(minutes=30)      # un passage en file depuis plus longtemps : file d'Actions bloquée


def _date(x: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    except Exception:
        return None


def github_bot_actif(client=None, t: datetime | None = None) -> bool | None:
    """True si un passage GitHub du bot est en cours ou en attente ; None si GitHub ne répond pas.
    Relecture du 4 déc. : un passage resté en file plus de FILE_BLOQUEE (incident d'Actions) ne compte plus ; s'il
    démarre plus tard, il lit le marqueur et ne prévoit pas. Un passage « en cours » compte toujours, quel que soit son
    âge (le job est limité à 180 min par GitHub ; son temps de file n'est pas mesurable sans jeton)."""
    import httpx
    t = t or maintenant()
    c = client or httpx.Client(timeout=30, headers={"Accept": "application/vnd.github+json",
                                                     "User-Agent": "alphabet-relais-serveur"})
    try:
        for s in STATUTS_ACTIFS:
            r = c.get(f"https://api.github.com/repos/{DEPOT}/actions/workflows/{BOT}/runs",
                      params={"status": s, "per_page": 20})
            r.raise_for_status()
            for x in r.json().get("workflow_runs") or []:
                cree = _date(x.get("created_at")) or t
                if s == "in_progress":
                    return True
                elif t - cree < FILE_BLOQUEE:
                    return True
        return False
    except Exception as e:
        print(f"GitHub injoignable ({type(e).__name__}: {str(e)[:120]})", file=sys.stderr)
        return None


# ---------- questions en attente ----------

def en_attente(questions, t: datetime | None = None, delai: timedelta = DELAI, ecartee=lambda q: False,
               a_reprevoir=lambda q: False) -> int:
    """Questions ouvertes, pas encore prévues, ouvertes depuis au moins `delai` (le temps laissé à GitHub), hors
    questions mises à l'écart par le bot après des échecs répétés (il ne les traiterait pas). 2026-12-13 : plus les
    questions déjà prévues qui sont dans la file de la reprévision sur annonce."""
    t = t or maintenant()
    n = 0
    for q in questions:
        if ecartee(q):
            continue
        if getattr(q, "already_forecasted", False):
            n += bool(a_reprevoir(q))
            continue
        ouv = getattr(q, "open_time", None)
        if ouv is None:
            continue
        if ouv.tzinfo is None:
            ouv = ouv.replace(tzinfo=timezone.utc)
        if t - ouv >= delai:
            n += 1
    return n


def questions_en_attente() -> dict[str, int]:
    """{mode : questions en attente depuis DELAI}."""
    from forecasting_tools import MetaculusClient
    from alphabet_bot import _a_reprevoir, en_quarantaine
    c = MetaculusClient()
    out = {}
    for mode, cible in (("minibench", c.CURRENT_MINIBENCH_ID), ("tournament", c.CURRENT_AI_COMPETITION_ID)):
        try:
            out[mode] = en_attente(c.get_all_open_questions_from_tournament(cible), ecartee=en_quarantaine,
                                   a_reprevoir=_a_reprevoir)
        except Exception as e:
            print(f"{mode} : liste indisponible ({type(e).__name__}: {str(e)[:120]})", file=sys.stderr)
            out[mode] = 0
    return out


def decider(attente: dict[str, int], github: bool | None) -> str:
    """Mode à lancer par le serveur, ou "" : seulement si GitHub RÉPOND et n'a aucun passage du bot en cours ou en
    attente ; GitHub actif ou injoignable → rien."""
    modes = [m for m in ("minibench", "tournament") if attente.get(m)]
    return modes[0] if modes and github is False else ""


# ---------- environnement du bot : exactement celui du workflow GitHub ----------

WORKFLOW = Path(".github/workflows/run_alphabet_bot.yaml")


def valeur(expr, env: dict) -> str:
    """Évalue une valeur d'environnement du workflow (« ${{ secrets.X || vars.Y || 'défaut' }} ») avec les secrets et
    variables du dépôt recopiés sous leur propre nom (serveur/installer.sh). Les entrées manuelles valent vide."""
    import re
    s = str(expr)
    m = re.fullmatch(r"\s*\$\{\{(.*)\}\}\s*", s)
    if not m:
        return s
    for terme in m.group(1).split("||"):
        terme = terme.strip()
        if terme.startswith(("secrets.", "vars.")):
            v = env.get(terme.split(".", 1)[1], "")
        elif terme.startswith("github."):
            v = ""
        elif len(terme) >= 2 and terme[0] == terme[-1] == "'":
            v = terme[1:-1]
        else:
            v = ""
        if v:
            return v
    return ""


def environnement_du_bot(env: dict) -> dict:
    """Variables du pas « Prévoir » du workflow, évaluées ; plus le strict nécessaire au système (relecture du 4 déc. :
    le fichier de secrets du serveur contient aussi des variables que le bot ne reçoit pas sur GitHub)."""
    import yaml
    w = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    pas = next(e for e in w["jobs"]["prevoir"]["steps"] if e.get("name") == "Prévoir")
    out = {k: valeur(v, env) for k, v in pas["env"].items()}
    out = {k: v for k, v in out.items() if v != ""}
    out["FASTEMBED_CACHE_PATH"] = str(Path.home() / ".cache" / "fastembed")
    out["ALPHABET_MAX_QUESTIONS"] = "0"        # comme les passages lancés par le veilleur (max_questions = 0)
    for k in ("HOME", "PATH", "LANG", "LC_ALL", "TZ", "UV_CACHE_DIR", "VIRTUAL_ENV", "SSL_CERT_FILE"):
        if env.get(k):
            out[k] = env[k]
    return out


GARDE = 900          # secondes : âge maximal du dernier marqueur publié avant l'arrêt du bot (il vaut 30 min)


def age_vu(chemin: str | None, t: float | None = None) -> float:
    """Secondes depuis le dernier marqueur publié avec succès (fichier écrit par serveur/relais_bot.sh) ; illisible :
    très vieux (le bot s'arrête)."""
    import time
    try:
        return (t or time.time()) - float(Path(chemin).read_text().strip())
    except Exception:
        return float("inf")


def lancer_bot(mode: str) -> int:
    """Lance le bot et le surveille : s'il n'y a plus de marqueur publié depuis GARDE secondes (script de relais mort,
    dépôt injoignable), le bot est arrêté avant que le marqueur n'expire. Les signaux reçus lui sont transmis."""
    import signal
    import subprocess
    import time
    chemin = os.environ.get("RELAIS_VU")
    e = environnement_du_bot(dict(os.environ))
    lanceur = os.getpid()

    def mourir_avec_le_lanceur():           # relecture du 4 déc. : le bot ne survit jamais à son lanceur (Linux)
        try:
            import ctypes
            ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGKILL)   # PR_SET_PDEATHSIG
        except Exception:
            pass
        if os.getppid() != lanceur:         # lanceur mort avant prctl : ne pas démarrer
            os._exit(1)
    # Le bot ne garde pas le verrou du relais (timeout, uv et ce lanceur le gardent) ; il meurt avec ce lanceur
    # (PR_SET_PDEATHSIG), et la garde ci-dessous l'arrête si les battements cessent. Si toute la chaîne mourait sans
    # lui, le tour suivant le trouverait et l'arrêterait avant de clore le marqueur (serveur/relais_bot.sh, étape 1).
    p = subprocess.Popen([sys.executable, "alphabet_bot.py", "--mode", mode], env=e,
                         preexec_fn=mourir_avec_le_lanceur)
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, lambda num, _f: p.send_signal(num))
    try:
        while p.poll() is None:
            time.sleep(10)
            if chemin and age_vu(chemin) >= GARDE and p.poll() is None:
                p.terminate()                     # d'abord l'arrêt, ensuite le message (qui pourrait échouer)
                try:
                    print("relais : plus de marqueur publié depuis 15 minutes, bot arrêté", file=sys.stderr, flush=True)
                except Exception:
                    pass
                try:
                    p.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    p.kill()
        return p.wait()
    finally:
        if p.poll() is None:                      # sortie anormale du lanceur : le bot ne lui survit pas
            p.kill()


def principal(argv: list[str]) -> int:
    cmd = argv[0] if argv else ""
    if cmd == "decider":
        from alphabet_bot import en_pause
        if en_pause():
            print("ALPHABET_PAUSE : aucun relais", file=sys.stderr)
            return 0
        attente = questions_en_attente()
        g = github_bot_actif() if any(attente.values()) else None
        mode = decider(attente, g)
        print(f"{maintenant():%Y-%m-%dT%H:%MZ} en attente depuis {int(DELAI.total_seconds() // 60)} min ou plus : "
              f"{attente} ; GitHub actif : {g} ; relais : {mode or 'non'}", file=sys.stderr)
        if mode:
            print(mode)
        return 0
    if cmd == "github":
        # code 0 SEULEMENT si GitHub répond et n'a aucun passage du bot (toute autre issue, plantage compris : non 0)
        g = github_bot_actif()
        return 0 if g is False else (1 if g else 2)
    if cmd == "marquer":
        m = marquer(argv[1], argv[2] if len(argv) > 2 else "")
        print(json.dumps(m, ensure_ascii=False))
        return 0
    if cmd == "lancer":
        return lancer_bot(argv[1])
    if cmd == "actif":
        # code 0 = actif, INACTIF (10) = inactif, tout autre code (plantage de Python compris, qui rend 1) = illisible,
        # traité comme « actif » par le workflow GitHub. Fichier absent : inactif.
        try:
            f = Path(argv[2]) if len(argv) > 2 and argv[1] == "--fichier" else MARQUEUR
            if not f.exists():
                print("relais du serveur inactif : aucun marqueur")
                return INACTIF
            e = etat_marqueur(f.read_text(encoding="utf-8"))
            print(f"relais du serveur : {e}")
            return {"actif": 0, "inactif": INACTIF}.get(e, 3)
        except Exception as e:
            print(f"marqueur illisible ({type(e).__name__})")
            return 3
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))

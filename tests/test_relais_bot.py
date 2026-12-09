"""Harnais du bot (2026-12-04) : GitHub d'abord, le serveur en relais, jamais de double prévision."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as Q

import relais_bot as rb

T = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def test_en_attente_laisse_le_temps_a_github():
    qs = [Q(already_forecasted=False, open_time=T - timedelta(minutes=50)),     # en attente
          Q(already_forecasted=False, open_time=T - timedelta(minutes=5)),      # trop récente (délai de 10 min, 9 déc.)
          Q(already_forecasted=True, open_time=T - timedelta(hours=2)),         # déjà prévue
          Q(already_forecasted=False, open_time=None),
          Q(already_forecasted=False, open_time=(T - timedelta(hours=1)).replace(tzinfo=None))]
    assert rb.en_attente(qs, T) == 2
    assert rb.en_attente(qs, T, ecartee=lambda q: q is qs[0]) == 1                # mise à l'écart par le bot


def test_decider():
    assert rb.decider({"minibench": 0, "tournament": 0}, False) == ""
    assert rb.decider({"minibench": 2, "tournament": 1}, True) == ""           # GitHub s'en charge
    assert rb.decider({"minibench": 2, "tournament": 1}, False) == "minibench"
    assert rb.decider({"minibench": 0, "tournament": 3}, None) == ""              # GitHub injoignable : jamais de relais
    assert rb.decider({"minibench": 0, "tournament": 3}, False) == "tournament"


def test_marqueur(tmp_path, monkeypatch):
    monkeypatch.setattr(rb, "MARQUEUR", tmp_path / "relais-bot.json")
    m = rb.marquer("debut", "minibench", T)
    assert rb.marqueur_actif(m, T + timedelta(minutes=20))
    assert not rb.marqueur_actif(m, T + timedelta(minutes=31))                # sans battement : expire en 30 min
    m = rb.marquer("vu", t=T + timedelta(minutes=25))
    assert rb.marqueur_actif(m, T + timedelta(minutes=50))                    # battement : prolongé
    assert m["mode"] == "minibench" and m["debut"] == T.isoformat(timespec="seconds")
    m = rb.marquer("fin", t=T + timedelta(minutes=40))
    assert not rb.marqueur_actif(m, T + timedelta(minutes=41))
    assert not rb.marqueur_actif(rb.lire_marqueur("illisible"), T)
    assert not rb.marqueur_actif({}, T)


def test_github_bot_actif():
    def run(minutes, demarre=None):
        d = (T - timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")
        return {"created_at": d, "run_started_at": (T - timedelta(minutes=demarre)).isoformat() if demarre else d}

    class R:
        def __init__(self, runs):
            self.runs = runs

        def raise_for_status(self):
            pass

        def json(self):
            return {"total_count": len(self.runs), "workflow_runs": self.runs}

    class C:
        def __init__(self, par_statut=None, erreur=False):
            self.p, self.e = par_statut or {}, erreur

        def get(self, url, params):
            if self.e:
                raise OSError("réseau")
            assert url.endswith("/actions/workflows/run_alphabet_bot.yaml/runs")
            return R(self.p.get(params["status"], []))
    assert rb.github_bot_actif(C({"queued": [run(5)]}), T) is True
    assert rb.github_bot_actif(C({"queued": [run(45)]}), T) is False                  # file bloquée : ignorée
    assert rb.github_bot_actif(C({"in_progress": [run(100, 90)]}), T) is True
    assert rb.github_bot_actif(C({"in_progress": [run(300, 200)]}), T) is True        # en cours : toujours actif
    assert rb.github_bot_actif(C({}), T) is False
    assert rb.github_bot_actif(C(erreur=True), T) is None
    assert not rb.marqueur_actif({"debut": (T + timedelta(minutes=30)).isoformat(), "fin": None}, T)   # date future


def test_veilleur_respecte_le_marqueur(monkeypatch):
    import json
    import veilleur

    class R:
        def __init__(self, code, texte=""):
            self.status_code, self.text = code, texte

        def raise_for_status(self):
            if self.status_code >= 400:
                raise OSError(self.status_code)
    actif = json.dumps({"debut": datetime.now(timezone.utc).isoformat(), "mode": "minibench", "fin": None})
    for reponse, attendu in ((R(200, actif), True), (R(404), False), (R(500), True), (R(200, "[]"), True),
                             (R(200, json.dumps({"debut": "2026-01-01T00:00:00+00:00", "fin": None})), False)):
        gh = Q(c=Q(get=lambda *a, r=reponse, **k: r))
        assert veilleur.relais_serveur_actif(gh) is attendu


def test_workflow_et_crontab():
    from pathlib import Path
    import yaml
    w = yaml.safe_load(Path(".github/workflows/run_alphabet_bot.yaml").read_text())
    etapes = {e.get("name"): e for e in w["jobs"]["prevoir"]["steps"]}
    assert "contents/registre/relais-bot.json?ref=main" in etapes["Relais du serveur en cours ?"]["run"]
    assert etapes["GDELT par BigQuery, mise à jour courte (48 h)"]["if"] == "steps.relais.outputs.actif != '1'"
    assert etapes["Prévoir"]["if"] == "steps.relais.outputs.actif != '1'"
    # bash -e (GitHub) : la lecture d'un marqueur inactif (code 1) ne doit pas arrêter l'étape
    import subprocess
    script = etapes["Relais du serveur en cours ?"]["run"]
    assert "|| etat=$?" in script
    assert any(l.startswith("7,22,37,52 * * * *") and "serveur/relais_bot.sh" in l
               for l in Path("serveur/crontab").read_text().splitlines())          # relais actif (décision du 4 déc.)


def test_environnement_identique_au_workflow():
    env = {"METACULUS_TOKEN": "t", "FANTASY_API_KEY": "f", "ALPHABET_API_BASE": "b", "ALPHABET_JUGE": "x",
           "FEC_API_KEY": "y", "HOME": "/h", "PATH": "/p", "ALPHABET_MAX_QUESTIONS": "5"}
    e = rb.environnement_du_bot(env)
    assert e["OPENAI_API_KEY"] == "f" and e["OPENAI_API_BASE"] == "b" and e["METACULUS_TOKEN"] == "t"
    assert "ALPHABET_JUGE" not in e and "FEC_API_KEY" not in e                    # absentes du workflow
    assert e["ALPHABET_TRADUCTION"] == "1" and e["AWS_REGION_NAME"] == "us-east-1"
    assert e["ALPHABET_MAX_QUESTIONS"] == "0"                                     # comme le veilleur
    assert "ALPHABET_REPREVOIR" not in e and e["PATH"] == "/p"


def test_actif_lit_un_fichier(tmp_path):
    import json
    f = tmp_path / "m.json"
    f.write_text(json.dumps({"debut": datetime.now(timezone.utc).isoformat(), "fin": None}))
    assert rb.principal(["actif", "--fichier", str(f)]) == 0
    f.write_text(json.dumps({"debut": "2026-01-01T00:00:00+00:00", "fin": "2026-01-01T00:10:00+00:00"}))
    assert rb.principal(["actif", "--fichier", str(f)]) == rb.INACTIF == 10
    for illisible in ("{}", "[1, 2]", "pas du json", '{"debut": "pas une date"}'):
        f.write_text(illisible)
        assert rb.principal(["actif", "--fichier", str(f)]) == 3, illisible       # illisible : traité comme actif
    assert rb.principal(["actif", "--fichier", str(tmp_path / "absent")]) == 10


def test_codes_github(monkeypatch):
    for g, code in ((False, 0), (True, 1), (None, 2)):
        monkeypatch.setattr(rb, "github_bot_actif", lambda g=g: g)
        assert rb.principal(["github"]) == code
    assert rb.marqueur_actif({"debut": "2026-12-04T12:00:00", "fin": None}, T + timedelta(minutes=10))   # sans fuseau


def test_garde_du_bot(tmp_path, monkeypatch):
    import time
    f = tmp_path / "vu"
    f.write_text(str(time.time() - 100))
    assert 90 < rb.age_vu(str(f)) < 200
    assert rb.age_vu(str(tmp_path / "absent")) == float("inf")
    f.write_text("illisible")
    assert rb.age_vu(str(f)) == float("inf")

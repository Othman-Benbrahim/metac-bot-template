"""Lecture des questions de seuil de prix par le modèle (décision de l'auteur, 2026-12-11) : le code ne fait que vérifier
la fiche ; toute fiche douteuse → pas de brique."""
import asyncio
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

import alphabet_bot as ab
import lecture_enonce as le
import seuils_prix as spx

TITRE = "Will Bitcoin reach $150,000 before March 1, 2027?"
CRIT = "Resolves YES if the price of BTC/USD on Coinbase trades at or above $150,000 at any time before March 1, 2027."


def fiche(**k):
    d = {"reconnue": True, "actif": "CBBTCUSD", "seuil": 150000, "forme": "atteint_avant", "juge": "seance",
         "sens": "au_dessus", "echeance": "2027-02-28", "doute": ""}
    d.update(k)
    return "Here it is:\n" + json.dumps(d)


def lire(rep, res="2027-03-01"):
    return le.analyser(rep, "CBBTCUSD", TITRE, TITRE + "\n" + CRIT, "2026-12-11", res)


def test_fiche_complete_retenue():
    l, motif = lire(fiche())
    assert motif == "lue" and l == {"actif": "CBBTCUSD", "k": 150000.0, "type": "touche", "au_dessus": True,
                                    "juge": "seance", "echeance": "2027-02-28", "lu_par": "modele"}


def test_seuil_en_k_reconnu_dans_le_texte():
    T = "Will BTC close above $100k on Jan 1, 2027?"
    l, _ = le.analyser(fiche(seuil=100000, echeance="2027-01-01"), "CBBTCUSD", T, T, "2026-12-11", None)
    assert l and l["k"] == 100000.0


@pytest.mark.parametrize("rep,motif", [
    ("pas de json", "réponse illisible"),
    (fiche(reconnue=False, doute="range question"), "non reconnue par le modèle (range question)"),
    (fiche(actif="autre"), "actif différent du repérage"),
    (fiche(forme="maybe"), "champ de forme manquant ou hors liste"),
    (fiche(juge=None), "champ de forme manquant ou hors liste"),
    (fiche(sens="up"), "champ de forme manquant ou hors liste"),
    (fiche(seuil="beaucoup"), "seuil illisible"),
    (fiche(seuil=-5), "seuil non positif"),
    (fiche(seuil=140000), "seuil absent des montants du titre"),
    (fiche(seuil=2027), "seuil absent des montants du titre"),            # l'année n'est pas un montant
    (fiche(seuil=1), "seuil absent des montants du titre"),               # « March 1 » non plus
    (fiche(forme="reste"), "question « reste au-dessus / au-dessous » : hors du modèle"),
    (fiche(echeance="2027-01-15"), "échéance éloignée de toutes les dates du texte"),
    (fiche(echeance="demain"), "échéance illisible"),
    (fiche(echeance="2026-12-01"), "échéance passée"),
    (fiche(echeance="2027-06-30"), "échéance après la résolution prévue"),
])
def test_fiche_douteuse_refusee(rep, motif):
    l, m = lire(rep)
    assert l is None and m == motif


def test_seuil_cite_seulement_dans_les_criteres_refuse():
    """Le prix actuel cité dans les critères n'est pas un seuil (relecture indépendante, point 3)."""
    l, m = le.analyser(fiche(seuil=100000), "CBBTCUSD", TITRE, TITRE + "\nBTC traded at $100,000 last week.", "2026-12-11", "2027-03-01")
    assert l is None and m == "seuil absent des montants du titre"


@pytest.mark.parametrize("rep", [
    "<think>maybe {x} or {y}</think>\n" + fiche(),
    "```json\n" + fiche()[len("Here it is:\n"):] + "\n```\nNote: {none}",
])
def test_json_entoure_de_texte_et_d_accolades(rep):
    assert lire(rep)[0] is not None


def test_montants_du_titre():
    assert set(le._montants_titre("Will ETH hit $4,000.50 or 6,000 or 150K or $1.5M in 2027 on March 3?")) == \
        {4000.5, 6000.0, 150000.0, 1500000.0}


def test_reconnue_doit_etre_vrai_booleen():
    assert lire(fiche(reconnue="true"))[0] is None


def _prix(monkeypatch):
    pts = [(f"2026-{m:02d}-{d:02d}", 100000.0 * (1 + 0.01 * ((d * 7) % 5 - 2))) for m in (9, 10, 11, 12) for d in range(1, 29)]
    pts = [p for p in pts if p[0] < "2026-12-11"]
    monkeypatch.setattr(spx, "points", lambda s: pts)
    monkeypatch.setattr(spx, "vol_seance", lambda s, j, n=30: None)
    # 2026-12-12 : la vraie table Chronos-3 (clôture du 2026-12-10) tombe sur la dernière date de ces faux prix → le test
    # ne doit pas en dépendre
    monkeypatch.setattr(spx, "_table_chronos3", lambda: {})


def test_estimer_suit_la_fiche_pas_les_mots_cles(monkeypatch):
    """Le titre dit « close » ; la fiche dit « séance » : c'est la fiche qui décide (pas de correction de continuité)."""
    _prix(monkeypatch)
    t = "Will Bitcoin close above $150,000 before March 1, 2027?"
    base = {"actif": "CBBTCUSD", "k": 150000.0, "type": "touche", "au_dessus": True, "echeance": "2027-02-28", "lu_par": "modele"}
    s = spx.estimer(t, "2026-12-11", "2099-01-01", {**base, "juge": "seance"})
    c = spx.estimer(t, "2026-12-11", "2099-01-01", {**base, "juge": "cloture"})
    assert s["echeance"] == "2027-02-28"                      # échéance de la fiche, pas celle passée en argument
    assert "continuité" not in s["loi"] and "continuité" in c["loi"] and c["p"] < s["p"]


def test_sens_contraire_au_prix_refuse(monkeypatch):
    """« atteint avant » : la fiche dit « en dessous » d'un seuil au-dessus du prix → pas de brique (point 1)."""
    _prix(monkeypatch)
    base = {"actif": "CBBTCUSD", "k": 150000.0, "type": "touche", "juge": "seance", "echeance": "2027-02-28", "lu_par": "modele"}
    assert spx.estimer(TITRE, "2026-12-11", "x", {**base, "au_dessus": False}) is None
    assert spx.estimer(TITRE, "2026-12-11", "x", {**base, "au_dessus": True}) is not None
    assert spx.estimer(TITRE, "2026-12-11", "x", {**base, "k": 50000.0, "au_dessus": False}) is not None


def test_lire_ne_rend_que_les_fiches_du_modele(monkeypatch):
    monkeypatch.setattr(spx, "LECTURE_PAR_LE_MODELE", True)
    monkeypatch.setattr(spx, "LECTURES_MODELE", {})
    assert spx.lire(TITRE) is None                            # aucune lecture par mots-clés
    spx.LECTURES_MODELE[TITRE] = {"actif": "CBBTCUSD", "k": 1.0}
    assert spx.lire(TITRE) == {"actif": "CBBTCUSD", "k": 1.0}


def _question(titre=TITRE):
    return SimpleNamespace(question_text=titre, resolution_criteria=CRIT, fine_print="", id_of_question=7,
                           id_of_post=7, page_url="https://exemple/7",
                           scheduled_resolution_time=datetime(2027, 3, 1, tzinfo=timezone.utc), close_time=None)


def _bot(monkeypatch, tmp_path, reponses):
    import alphabet_pipeline as ap
    monkeypatch.setattr(ap, "registre_ecrivable", lambda: tmp_path)
    monkeypatch.setattr(spx, "LECTURE_PAR_LE_MODELE", False)
    monkeypatch.setattr(spx, "LECTURES_MODELE", {})
    bot = ab.AlphabetBot.__new__(ab.AlphabetBot)
    appels = []

    async def llm(c):
        appels.append(c)
        return reponses.pop(0)
    bot._llm = llm
    return bot, appels


def test_bot_lit_une_fois_et_scelle(monkeypatch, tmp_path):
    bot, appels = _bot(monkeypatch, tmp_path, [fiche()])
    l1 = asyncio.run(bot._lecture_prix(_question(), "2026-12-11"))
    l2 = asyncio.run(bot._lecture_prix(_question(), "2026-12-11"))
    assert l1 == l2 and l1["juge"] == "seance" and len(appels) == 1 and spx.LECTURE_PAR_LE_MODELE
    assert CRIT in appels[0]                                   # le modèle reçoit les critères de résolution
    j = [json.loads(x) for x in (tmp_path / "journal-lecture-prix.jsonl").read_text().splitlines()]
    assert len(j) == 1 and j[0]["motif"] == "lue" and j[0]["sceau"]


def test_bot_refus_mis_en_cache_et_pas_de_brique(monkeypatch, tmp_path):
    bot, appels = _bot(monkeypatch, tmp_path, [fiche(reconnue=False)])
    q = SimpleNamespace(id=7, url="u", titre=TITRE)
    assert asyncio.run(bot._seuil_de_prix(_question(), q, 0.3)) is None
    assert asyncio.run(bot._lecture_prix(_question(), "2026-12-11")) is None and len(appels) == 1


def test_bot_chemin_complet_jusqu_au_texte_poste(monkeypatch, tmp_path):
    _prix(monkeypatch)
    # 2026-12-16 : le bot prend la date du jour ; les faux prix s'arrêtent le 2026-12-10 → au-delà de 5 jours, la brique
    # les juge trop anciens et le test cassait avec le calendrier. On fige le « jour » du bot au 2026-12-11.
    class _Fige(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 11, 12, 0, tzinfo=tz)
    monkeypatch.setattr(ab, "datetime", _Fige)
    bot, _ = _bot(monkeypatch, tmp_path, [fiche()])
    bot._porte = lambda *a: True
    e = asyncio.run(bot._seuil_de_prix(_question(), SimpleNamespace(id=7, url="u", titre=TITRE), 0.3))
    assert e and e["juge"] == "seance" and "judged intraday" in e["texte"] and e["echeance"] == "2027-02-28"


def test_bot_meme_titre_autres_criteres_relu(monkeypatch, tmp_path):
    bot, appels = _bot(monkeypatch, tmp_path, [fiche(), fiche(reconnue=False)])
    q2 = _question()
    q2.resolution_criteria = "Different rules."
    assert asyncio.run(bot._lecture_prix(_question(), "2026-12-11")) is not None
    assert asyncio.run(bot._lecture_prix(q2, "2026-12-11")) is None and len(appels) == 2
    assert spx.lire(TITRE) is None                             # le dossier suit la question en cours


def test_dossier_interne_avec_la_fiche(monkeypatch):
    import dossier_interne as di
    _prix(monkeypatch)
    monkeypatch.setattr(spx, "LECTURE_PAR_LE_MODELE", True)
    monkeypatch.setattr(spx, "LECTURES_MODELE", {TITRE: {"actif": "CBBTCUSD", "k": 150000.0, "type": "touche",
                        "au_dessus": True, "juge": "seance", "echeance": "2027-02-28", "lu_par": "modele"}})
    D = di.construire(TITRE, "2027-03-01", __import__("datetime").date(2026, 12, 11))
    assert D["prix"] and D["prix"].get("seuil") == 150000.0
    monkeypatch.setattr(spx, "LECTURES_MODELE", {})
    D = di.construire(TITRE, "2027-03-01", __import__("datetime").date(2026, 12, 11))
    assert not (D["prix"] or {}).get("seuil")


def test_bot_sans_actif_suivi_n_appelle_pas_le_modele(monkeypatch, tmp_path):
    bot, appels = _bot(monkeypatch, tmp_path, [])
    assert asyncio.run(bot._lecture_prix(_question("Will it rain in Paris tomorrow?"), "2026-12-11")) is None
    assert appels == []


def test_bot_modele_injoignable(monkeypatch, tmp_path):
    bot, _ = _bot(monkeypatch, tmp_path, [])

    async def panne(c):
        raise TimeoutError
    bot._llm = panne
    assert asyncio.run(bot._lecture_prix(_question(), "2026-12-11")) is None
    j = json.loads((tmp_path / "journal-lecture-prix.jsonl").read_text())
    assert j["motif"].startswith("modèle injoignable")


def test_echeance_sans_date_complete_doit_coller_a_la_resolution():
    T = "Will Bitcoin reach $150,000 by end of 2027?"
    ok, _ = le.analyser(fiche(echeance="2027-12-31"), "CBBTCUSD", T, T, "2026-12-11", "2028-01-01")
    ko, m = le.analyser(fiche(echeance="2027-06-30"), "CBBTCUSD", T, T, "2026-12-11", "2028-01-01")
    sans, m2 = le.analyser(fiche(echeance="2027-12-31"), "CBBTCUSD", T, T, "2026-12-11", None)
    assert ok and ko is None and sans is None and m == m2 == "échéance sans date du texte ni résolution proche"


@pytest.mark.parametrize("mot", ["stay above", "remains above", "never falls below", "Will BTC STAY over"])
def test_garde_fou_stay_remain_never(mot):
    T = f"Will Bitcoin {mot} $150,000 before March 1, 2027?"
    l, m = le.analyser(fiche(), "CBBTCUSD", T, T, "2026-12-11", "2027-03-01")
    assert l is None and m == "énoncé avec stay / remain / never : brique tue (garde-fou)"


def test_garde_fou_ignore_les_petits_caracteres():
    texte = TITRE + "\n" + CRIT + "\nIf the source remains unavailable, another exchange is used."
    l, _ = le.analyser(fiche(), "CBBTCUSD", TITRE, texte, "2026-12-11", "2027-03-01", CRIT)
    assert l is not None

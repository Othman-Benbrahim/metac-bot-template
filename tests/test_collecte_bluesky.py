from collections import Counter
from datetime import date

import collecte_bluesky as cb

T0 = 1_765_360_800_000_000          # 2025-12-10T10:00Z en microsecondes


def ev(did, coll, rec, us=T0):
    return {"did": did, "time_us": us, "kind": "commit",
            "commit": {"operation": "create", "collection": coll, "record": rec}}


def test_sujets_mots_et_expressions():
    s = cb.Sujets([{"id": "a", "mots": ["Reko Diq", "Barrick"]}, {"id": "b", "mots": ["Détroit d'Ormuz", "Hormuz"]},
                   {"id": "c", "mots": ["air"]}])
    assert {s.ids[i] for i in s.trouver("Barrick and Pakistan sign the REKO DIQ deal")} == {"a"}
    assert {s.ids[i] for i in s.trouver("Le detroit d’Ormuz fermé ; Hormuz traffic")} == {"b"}
    assert s.trouver("fresh air") == set()                    # mot court en minuscules écarté
    assert s.trouver("Reko only") == set()


def test_tranche_comptes_sites_termes():
    comptes = [{"handle": "reuters.com", "did": "did:plc:r", "statut": "actif"},
               {"handle": "apnews.com", "did": "did:plc:a", "statut": "actif"}]
    t = cb.Tranche(comptes, cb.Sujets([{"id": "s", "mots": ["Hormuz"]}]), "sel")
    t.traiter(ev("did:plc:r", "app.bsky.feed.post", {"text": "Tankers in Hormuz", "langs": ["en"],
                 "embed": {"$type": "app.bsky.embed.external", "external": {"uri": "https://reut.rs/abc"}}}))
    t.traiter(ev("did:plc:x", "app.bsky.feed.post", {"text": "read this", "langs": ["fr"],
                 "facets": [{"features": [{"$type": "app.bsky.richtext.facet#link", "uri": "https://www.lemonde.fr/x"}]}],
                 "embed": {"record": {"uri": "at://did:plc:r/app.bsky.feed.post/1"}}}, T0 + 1))
    t.traiter(ev("did:plc:a", "app.bsky.feed.repost", {"subject": {"uri": "at://did:plc:r/app.bsky.feed.post/1"}}, T0 + 2))
    t.traiter(ev("did:plc:a", "app.bsky.feed.repost", {"subject": {"uri": "at://did:plc:inconnu/app.bsky.feed.post/9"}}, T0 + 3))
    t.traiter({"did": "did:plc:x", "time_us": T0 + 4, "kind": "identity"})
    assert t.lus == 2
    h = "2025-12-10T10"
    assert t.termes[(h, "__total__")] == 2 and t.termes[(h, "s")] == 1 and t.termes[(h, "__langue:fr")] == 1
    assert [m["type"] for m in t.messages] == ["message", "relais", "relais"]
    assert t.messages[1]["cite"] == "reuters.com" and t.messages[2]["cite"] == "~"      # jamais un nom inconnu
    assert t.cites == [("2025-12-10", "did:plc:inconnu", "did:plc:a")]
    assert t.raccourcis[0][0] == "https://reut.rs/abc"
    assert list(t.sites) == [("2025-12-10", "lemonde.fr", cb.empreinte("did:plc:x", "sel"))]
    assert "did:plc:x" not in str(t.sites)                                             # empreinte, pas le compte
    assert t.premier == T0 and t.dernier == T0 + 3


def test_sites_fichier_public_et_candidats(tmp_path, monkeypatch):
    monkeypatch.setattr(cb, "PRIVE", tmp_path / "prive")
    monkeypatch.setattr(cb, "DOSSIER", tmp_path / "reg")
    c = cb.ouvrir_sites()
    vus = Counter({("2026-12-09", "exemple-info.org", f"e{i}"): 1 for i in range(25)})
    vus.update({("2026-12-09", "youtube.com", f"e{i}"): 1 for i in range(30)})
    vus.update({("2026-12-09", "lemonde.fr", f"e{i}"): 1 for i in range(30)})
    vus.update({("2026-12-09", "petit.net", "e1"): 3})
    cb.enregistrer_sites(c, vus)
    cb.enregistrer_sites(c, Counter({("2026-12-09", "exemple-info.org", "e0"): 2}))
    assert cb.candidats_sites(c, date(2026, 12, 10), {"lemonde.fr"}) == [("exemple-info.org", 25)]
    cb.publier_sites(c, {"2026-12-09"})
    L = cb._lire_gz(tmp_path / "reg" / "sites-2026-12.csv.gz")
    assert {l["domaine"] for l in L} == {"exemple-info.org", "youtube.com", "lemonde.fr"}      # petit.net : 1 compte
    assert next(l for l in L if l["domaine"] == "exemple-info.org")["messages"] == "27"


def test_termes_additionnes(tmp_path, monkeypatch):
    monkeypatch.setattr(cb, "DOSSIER", tmp_path)
    cb.ajouter_termes(Counter({("2026-12-10T10", "__total__"): 5, ("2026-12-10T10", "s"): 1}))
    cb.ajouter_termes(Counter({("2026-12-10T10", "__total__"): 3}))
    L = cb._lire_gz(tmp_path / "termes-2026-12.csv.gz")
    assert {(l["sujet"], l["n"]) for l in L} == {("__total__", "8"), ("s", "1")}


def test_extension_seulement_identifiants_domaine(monkeypatch):
    profils = {"did:plc:j": {"handle": "journal.example"}, "did:plc:p": {"handle": "quelquun.bsky.social"}}
    monkeypatch.setattr(cb, "appel_api", lambda client, m, **p: profils.get(p["actor"]))
    comptes = [{"handle": "reuters.com", "did": "did:plc:r"}, {"handle": "apnews.com", "did": "did:plc:a"}]
    cites = {d: [["2026-12-0" + str(i), "did:plc:r" if i % 2 else "did:plc:a"] for i in range(1, 7)]
             for d in ("did:plc:j", "did:plc:p")}
    cites["did:plc:seul"] = [["2026-12-05", "did:plc:r"]] * 9                         # un seul compte qui cite
    assert cb.etendre_comptes(None, comptes, cites, date(2026, 12, 10)) == ["journal.example"]


def test_releves_colonne_ajoutee(tmp_path, monkeypatch):
    import csv
    monkeypatch.setattr(cb, "RELEVES", tmp_path / "r.csv")
    cb.noter_releve({"releve": "a", "messages_lus": 1})
    cb.noter_releve({"releve": "b", "messages_lus": 2, "coupures": 3})
    L = list(csv.DictReader((tmp_path / "r.csv").open()))
    assert [(x["releve"], x["coupures"]) for x in L] == [("a", ""), ("b", "3")]


def test_titres_carte_filtre_le_hors_sujet():
    import re
    import collecte_bluesky as cb
    motifs = [re.compile(r"(?<![\w])" + re.escape(m) + r"(?![\w])", re.I) for m in ("Federal Reserve", "Sudan", "ECB")]
    arts = [{"titre": "Federal Reserve holds rates"}, {"titre": "War in Sudan: talks stall"}, {"titre": "[第7話]うつろうカノジョたち"},
            {"titre": "Sudanese pound falls"}, {"titre": "ECBX launch"}]
    assert cb.titres_carte(arts, motifs) == 2
    assert cb.titres_carte([{"titre": "[22話]インターネット巫女"}], motifs) == 0

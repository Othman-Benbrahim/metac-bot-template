"""Chaînons environnement-humain (2026-12-11) : chaque compartiment cité existe dans la carte, chaque mécanisme a un
statut connu, et un mécanisme « documente » ou « discute » porte une source."""
import yaml

from mise_au_point import chainons_recoupements as cr


def test_compartiments_existent():
    assert cr.calculer()["compartiments_inconnus"] == []


def test_statuts_et_sources():
    t = yaml.safe_load(open("ecosystemes/chainons/transversal.yaml", encoding="utf-8"))
    ids = [m["id"] for m in t["mecanismes"]]
    assert len(ids) == len(set(ids))
    for m in t["mecanismes"]:
        assert m["statut"] in {"documente", "discute", "hypothese"}
        assert (m["statut"] == "hypothese") or m.get("source"), m["id"]
        assert m.get("tombe_sur"), m["id"]

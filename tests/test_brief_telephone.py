from mise_au_point import brief_telephone as bt


def L(url, jour, ok=True, lue=True):
    return {"url": url, "jour": jour, "statut": "ok" if ok else "echec_relais", "page_lue": lue, "brief": {"faits": []}}


def test_eligibles_deux_dernieres_nuits():
    lignes = [L("a", "2026-12-07"), L("b", "2026-12-08"), L("c", "2026-12-09"), L("d", "2026-12-09", lue=False),
              L("e", "2026-12-09", ok=False), L("c", "2026-12-08")]
    assert [l["url"] for l in bt.lignes_eligibles(lignes)] == ["b", "c"]


def test_tirage_reproductible():
    lignes = [L(f"u{i:02d}", "2026-12-09") for i in range(40)]
    assert [x["url"] for x in bt.tirer(lignes)] == [x["url"] for x in bt.tirer(list(reversed(lignes)))]
    assert len(bt.tirer(lignes)) == 20

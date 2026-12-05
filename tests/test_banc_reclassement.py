import json

import pytest

import recherche_index as ri


def test_banc_sur_donnees_synthetiques(tmp_path):
    pytest.importorskip("sklearn")
    import banc_reclassement as br
    c = ri.ouvrir(tmp_path / "i.sqlite")
    docs, notes = [], []
    for q in range(40):                              # 40 recherches ; la source « Bonne » est utile, « Mauvaise » non
        for k in range(6):
            src = "Bonne" if k % 2 == 0 else "Mauvaise"
            lien = f"https://x/{q}/{k}"
            docs.append({"lien": lien, "titre": f"sujet{q} article {k}", "date": f"2026-11-{10 + k:02d}", "source": src,
                         "genre": "flux"})
            notes.append({"q": f"sujet{q}", "lien": lien, "note": int(src == "Bonne"), "date": "2026-12-05T10:00:00Z",
                          "rang": k + 1})
    ri.ajouter(c, docs)
    j = tmp_path / "j.jsonl"
    j.write_text("\n".join(json.dumps(n) for n in notes) + "\n", encoding="utf-8")
    faux_plongeur = lambda textes: [[1.0, float(len(t) % 7)] for t in textes]       # noqa: E731
    r = br.calculer(c, j, faux_plongeur)
    assert r["retenues"] == 240 and r["recherches"] == {"apprentissage": 28, "test": 12, "test_mesurables": 12}
    assert r["auc_moyenne_test"]["modele"] == 1.0
    assert r["critere"].startswith("ATTEINT")
    texte = json.dumps(r)
    assert "sujet" not in texte and "https://" not in texte                         # aucune recherche ni lien publiés

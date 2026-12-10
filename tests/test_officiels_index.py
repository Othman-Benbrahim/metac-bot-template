import json

import officiels_index as oi
import recherche_index as ri


def test_documents_officiels(tmp_path):
    (tmp_path / "federal-register.jsonl").write_text(json.dumps({"numero": "2026-25258", "type": "Notice",
        "titre": "Meetings;  Sunshine Act ", "agences": ["Nuclear Regulatory Commission"], "depose_le": "2026-12-09",
        "publication_prevue": "2026-12-11"}) + "\n")
    (tmp_path / "congres-reunions.jsonl").write_text(json.dumps({"id": "338916", "chambre": "Senate", "titre": "Hearings to examine fraud",
        "etat": "Scheduled", "date": "2026-12-09", "commissions": ["Senate Aging (Special)"]}) + "\n")
    (tmp_path / "tribunaux-dossiers.jsonl").write_text(json.dumps({"id": "70684107", "tribunal": "cadc", "affaire": "John Doe v. SEC",
        "numero": "25-1152", "depot": "2025-06-30", "plaidoirie": "2026-05-05", "maj": "2026-12-09T12:15:24"}) + "\n")
    (tmp_path / "calendrier-consilium.csv").write_text("date,reunion,page\n2026-12-18,European Council,https://www.consilium.europa.eu/x/\n")
    (tmp_path / "elections.csv").write_text("qid,pays,date,type,nom\nQ1,AT,2026-06-01,election,Élection test\n")
    d = {x["source"]: x for x in oi.documents(tmp_path)}
    assert d["Federal Register"]["lien"] == "https://www.federalregister.gov/d/2026-25258"
    assert d["Federal Register"]["titre"].startswith("Meetings; Sunshine Act (Notice — Nuclear")
    assert d["Congrès américain"]["lien"] == "https://www.congress.gov/event/119th-congress/senate-event/338916"
    assert d["Tribunaux américains (CourtListener)"]["date"] == "2026-12-09"
    assert len(d) == 5 and all(x["genre"] == "officiel" for x in d.values())
    c = ri.ouvrir(tmp_path / "i.sqlite")
    assert ri.ajouter(c, oi.documents(tmp_path)) == 5
    assert [r["lien"] for r in ri.chercher(c, "Sunshine", espace="officiel")] == ["https://www.federalregister.gov/d/2026-25258"]
    assert ri.chercher(c, "Sunshine") == []                       # pas dans l'actualité


def test_numero_du_congres():
    assert oi.congres_numero("2026-12-09") == 119 and oi.congres_numero("2025-01-03") == 119
    assert oi.congres_numero("2027-02-01") == 120

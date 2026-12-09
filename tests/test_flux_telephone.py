"""2026-12-09 : copie réduite des flux refusés au serveur, relevée par le téléphone."""
import json
from datetime import datetime, timedelta, timezone

import collecte_rss as cr

XML = (b'<rss><channel><item><title>Titre A</title><link>https://x.fr/a</link><guid>g-a</guid>'
       b'<pubDate>Tue, 08 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>')


def test_copie_fraiche_seulement(tmp_path, monkeypatch):
    monkeypatch.setattr(cr, "FLUX_TELEPHONE", tmp_path)
    (tmp_path / "f.xml").write_bytes(XML)
    t = datetime(2026, 12, 9, 20, tzinfo=timezone.utc)
    (tmp_path / "index.json").write_text(json.dumps({"https://x.fr/feed": {"fichier": "f.xml",
                                                                            "releve": t.isoformat()}}))
    assert cr.copie_telephone("https://x.fr/feed", t + timedelta(hours=2)) == XML
    assert cr.copie_telephone("https://x.fr/feed", t + timedelta(hours=40)) is None
    assert cr.copie_telephone("https://autre/feed", t) is None
    a = cr.articles(cr.copie_telephone("https://x.fr/feed", t), titres_seuls=True)
    assert a[0]["titre"] == "Titre A" and a[0]["lien"] == "https://x.fr/a" and a[0]["jour"] == "2026-12-08"

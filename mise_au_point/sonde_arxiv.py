"""Sonde (2026-12-19) : robots.txt de rss.arxiv.org et taille du flux combiné des rubriques de la veille. À retirer."""
import time
import xml.etree.ElementTree as ET

import httpx

UA = {"User-Agent": "alphabet-bot-veille/1.0 (https://github.com/Othman-Benbrahim/metac-bot-template)"}
CATS = "cs.AI+cs.CL+cs.LG+cs.SI+cs.CY+stat.ML+stat.ME+stat.AP+econ.EM+econ.GN+physics.soc-ph"
with httpx.Client(headers=UA, timeout=60) as c:
    r = c.get("https://rss.arxiv.org/robots.txt")
    print("robots rss :", r.status_code, r.text[:400].replace("\n", " | "))
    time.sleep(5)
    r = c.get(f"https://rss.arxiv.org/rss/{CATS}")
    print("flux combiné :", r.status_code, len(r.text), "car.")
    try:
        items = ET.fromstring(r.content).findall(".//item")
        print("articles :", len(items))
        import collections
        print("types :", collections.Counter((i.findtext("{http://arxiv.org/schemas/atom}announce_type") or "?") for i in items))
        if items:
            i = items[0]
            print("exemple :", [(e.tag, (e.text or "")[:80]) for e in i])
    except Exception as e:
        print("lecture :", type(e).__name__, e)

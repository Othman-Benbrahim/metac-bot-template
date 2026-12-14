"""Sonde de la clé OVH AI Endpoints (2026-12-14, clé du nouveau projet) : modèles proposés et un petit appel par modèle
utilisé par le bot. N'affiche jamais la clé."""
import json
import os
import urllib.request

BASE = (os.environ.get("OVH_AI_ENDPOINTS_BASE") or "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1").rstrip("/")
CLE = (os.environ.get("OVH_AI_ENDPOINTS_ACCESS_TOKEN") or "").strip()
print("clé présente :", bool(CLE))


def appel(chemin, corps=None):
    r = urllib.request.Request(BASE + chemin, data=json.dumps(corps).encode() if corps else None,
                               headers={"Authorization": f"Bearer {CLE}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=90) as h:
            return h.status, json.loads(h.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300].decode("utf-8", "replace")
    except Exception as e:
        return None, repr(e)[:300]


s, m = appel("/models")
print("modèles :", s, sorted(x["id"] for x in m.get("data", [])) if isinstance(m, dict) else m)
for mod in ("gpt-oss-120b", "Mistral-Small-3.2-24B-Instruct-2506"):
    s, r = appel("/chat/completions", {"model": mod, "max_tokens": 300,
                                        "messages": [{"role": "user", "content": "Réponds seulement : OK"}]})
    txt = r["choices"][0]["message"].get("content") if isinstance(r, dict) else r
    print(mod, "→", s, repr(txt)[:120], (r.get("usage") if isinstance(r, dict) else ""))

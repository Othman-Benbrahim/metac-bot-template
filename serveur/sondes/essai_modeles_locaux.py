"""Essai des deux modèles locaux (2026-12-13, tout local) : chacun démarre, répond à une question en JSON, s'arrête et
son fichier est effacé. Affiche les durées."""
import time

import decouverte_ia as dia
import modeles_locaux as ml

for nom in ("ecrivain", "relecteur"):
    t = time.time()
    try:
        with ml.Serveur(nom):
            print(f"{nom} : démarré en {time.time() - t:.0f} s", flush=True)
            t = time.time()
            r = dia.demander([{"role": "system", "content": "Tu réponds en JSON."},
                              {"role": "user", "content": 'Donne {"ok": true, "capitale_france": "..."}.'}],
                             dia.Compteur(), env=ml.env_local(nom))
            print(f"{nom} : réponse {r} en {time.time() - t:.0f} s", flush=True)
    except Exception as e:
        print(f"{nom} : ÉCHEC {type(e).__name__} {e}")
    print(f"{nom} : fichier effacé : {not ml.Serveur(nom).fichier.exists()}")

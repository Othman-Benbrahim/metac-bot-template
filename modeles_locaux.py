"""Modèles locaux du serveur : se passer de Gemini et de tout service extérieur (décision de l'auteur, 2026-12-13,
19 h 52 « je veux devenir autonome et me passer de ce gémini », validée à 19 h 53, lancée à 20 h 51).

Deux modèles ouverts, de familles différentes, chacun lancé par llama.cpp le temps d'un travail puis arrêté, son
fichier téléchargé dans /tmp et effacé à la fin (règle de l'auteur : pas de fichier de plusieurs Go sur le serveur) :
- « ecrivain »  : Qwen3 4B Instruct 2507, Q4_0 (format réarrangé pour les puces ARM : +46 % en lecture sur le serveur,
                  mesuré le 13/12) ; écrit les gabarits, les mots-clés, les prévisions du banc des dossiers ;
- « relecteur » : Gemma 3 4B it, Q4_0, d'une autre famille : relit ce que l'écrivain a écrit (un modèle ne relit pas son
                  propre travail).
Ils parlent le format OpenAI de llama-server ; le relais de découverte (decouverte_ia) les appelle sous les noms
« local/ecrivain » et « local/relecteur ». Si un modèle ne démarre pas : une alerte ntfy (texte neutre).
"""
from __future__ import annotations

import os
import subprocess
import time
import urllib.request
from pathlib import Path

LLAMA = Path.home() / "llama.cpp/build/bin/llama-server"
MODELES = {"ecrivain": ("unsloth/Qwen3-4B-Instruct-2507-GGUF", "Qwen3-4B-Instruct-2507-Q4_0.gguf", 8091),
           "relecteur": ("unsloth/gemma-3-4b-it-GGUF", "gemma-3-4b-it-Q4_0.gguf", 8092)}


def port(nom: str) -> int:
    return MODELES[nom][2]


def env_local(nom: str, base=None) -> dict:
    """Environnement où le relais de découverte n'appelle QUE ce modèle local."""
    return dict(os.environ if base is None else base, DECOUVERTE_MODELES=f"local/{nom}")


def alerter(message: str) -> None:
    """Notification neutre sur le téléphone (ntfy) ; silencieuse si le sujet n'est pas configuré."""
    sujet = os.environ.get("NTFY_SUJET", "").strip()
    if not sujet:
        return
    try:
        import json
        corps = {"topic": sujet, "title": "Modèle local", "message": message, "priority": 4, "tags": ["warning"]}
        req = urllib.request.Request(os.environ.get("NTFY_SERVEUR", "https://ntfy.sh"), data=json.dumps(corps).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(req, timeout=20).read()
    except Exception:
        pass


class Serveur:
    """`with Serveur("relecteur"):` télécharge le modèle dans /tmp, lance llama-server, l'arrête et efface le fichier."""

    def __init__(self, nom: str, contexte: int = 8192):
        self.nom, self.contexte = nom, contexte
        depot, fichier, self.port = MODELES[nom]
        self.url = f"https://huggingface.co/{depot}/resolve/main/{fichier}"
        self.fichier, self.proc = Path("/tmp") / fichier, None

    def __enter__(self):
        try:
            if not LLAMA.exists():
                raise RuntimeError(f"llama.cpp absent ({LLAMA})")
            if not self.fichier.exists():                  # téléchargement complet seulement (fichier .part renommé)
                part = self.fichier.with_suffix(".gguf.part")
                subprocess.run(["curl", "-sSfL", "--retry", "3", "-o", str(part), self.url], check=True, timeout=1800)
                part.rename(self.fichier)
            self.proc = subprocess.Popen([str(LLAMA), "-m", str(self.fichier), "--port", str(self.port), "-c",
                                          str(self.contexte), "-t", str(os.cpu_count() or 4), "--temp", "0"],
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            import atexit
            atexit.register(self.__exit__)               # même si le programme s'arrête sur une erreur : serveur arrêté
            for _ in range(180):
                if self.proc.poll() is not None:
                    raise RuntimeError("llama-server s'est arrêté au démarrage")
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=5) as r:
                        if r.status == 200:
                            return self
                except Exception:
                    pass
                time.sleep(2)
            raise RuntimeError("llama-server n'a pas démarré")
        except Exception as e:
            self.__exit__(None, None, None)
            alerter(f"Le modèle local « {self.nom} » n'a pas démarré ({type(e).__name__}) : travail remis au passage suivant.")
            raise

    def __exit__(self, *a):
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(30)
            except Exception:
                self.proc.kill()
            self.proc = None
        self.fichier.unlink(missing_ok=True)
        self.fichier.with_suffix(".gguf.part").unlink(missing_ok=True)

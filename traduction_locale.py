"""Traducteur installé sur le serveur pour l'allemand, le russe et l'ukrainien (2026-12-05).

Décisions de l'auteur du 2026-12-05 (20 h 13 et 20 h 17) :
- l'anglais et l'espagnol restent SANS traduction (« je comprends à peu près ») ;
- le russe, l'ukrainien et l'allemand sont traduits par un petit modèle INSTALLÉ sur le serveur (aucun service
  extérieur, aucun crédit) ;
- les autres langues (chinois, japonais, persan, polonais…) passent par MyMemory (traduction_titres.py).

Modèles : OPUS-MT de l'université d'Helsinki (libres, directs vers le français, sans passer par l'anglais),
convertis une fois pour CTranslate2 (format compact, processeur seul) dans ~/alphabet/traduction/<langue>/.
L'installation (conversion) demande torch et transformers une seule fois ; la traduction ensuite n'a besoin que de
ctranslate2 et sentencepiece.
    uv run --with ctranslate2==4.6.0 --with sentencepiece==0.2.0 --with transformers==4.46.3 --with torch==2.5.1 \
        python traduction_locale.py --installer
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

MODELES = {"de": "Helsinki-NLP/opus-mt-de-fr", "ru": "Helsinki-NLP/opus-mt-ru-fr", "uk": "Helsinki-NLP/opus-mt-uk-fr"}
DOSSIER = Path(os.environ.get("ALPHABET_TRADUCTION") or Path.home() / "alphabet" / "traduction")
_charges: dict[str, tuple] = {}


def installe(langue: str, dossier: Path = DOSSIER) -> bool:
    d = dossier / langue
    return (d / "model.bin").exists() and (d / "source.spm").exists() and (d / "target.spm").exists()


def installer(dossier: Path = DOSSIER) -> int:
    """Convertit chaque modèle absent (téléchargement depuis Hugging Face, une fois). Rend le nombre d'échecs."""
    from ctranslate2.converters import TransformersConverter
    echecs = 0
    for langue, nom in MODELES.items():
        if installe(langue, dossier):
            print(f"  {langue} : déjà installé")
            continue
        sortie = dossier / langue
        try:
            sortie.parent.mkdir(parents=True, exist_ok=True)
            TransformersConverter(nom, copy_files=["source.spm", "target.spm"]).convert(
                str(sortie), quantization="int8", force=True)
            print(f"  {langue} : installé ({nom})")
        except Exception as e:
            echecs += 1
            print(f"  {langue} : échec de l'installation ({str(e)[:200]})")
    return echecs


def _charger(langue: str, dossier: Path):
    if langue not in _charges:
        import ctranslate2
        import sentencepiece as spm
        d = dossier / langue
        _charges[langue] = (ctranslate2.Translator(str(d), device="cpu", inter_threads=1, intra_threads=2),
                            spm.SentencePieceProcessor(model_file=str(d / "source.spm")),
                            spm.SentencePieceProcessor(model_file=str(d / "target.spm")))
    return _charges[langue]


def traduire(titres: list[str], langue: str, dossier: Path = DOSSIER) -> list[str]:
    """Traduit une liste de titres d'une langue de MODELES vers le français."""
    if not titres:
        return []
    tr, src, cib = _charger(langue, dossier)
    morceaux = [src.encode(t[:450], out_type=str) for t in titres]
    sorties = tr.translate_batch(morceaux, beam_size=4, max_decoding_length=200)
    return [cib.decode(s.hypotheses[0]).strip() for s in sorties]


if __name__ == "__main__":
    if "--installer" in sys.argv:
        e = installer()
        print("traducteur local :", "prêt" if not e else f"{e} modèle(s) en échec")
        sys.exit(1 if e else 0)
    print(__doc__)

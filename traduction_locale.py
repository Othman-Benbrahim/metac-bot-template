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
    # 2026-12-06 : les modèles OPUS-MT (Marian) attendent la marque de fin « </s> » après la phrase ; sans elle, le
    # modèle ne sait pas s'arrêter et répète les mêmes mots jusqu'à la limite (constaté par l'auteur sur toutes les
    # langues locales). En plus : pénalité de répétition, pas de triplet répété, longueur bornée par celle du titre.
    morceaux = [src.encode(t[:450], out_type=str) + ["</s>"] for t in titres]
    plus_long = max(len(m) for m in morceaux)
    sorties = tr.translate_batch(morceaux, beam_size=4, max_decoding_length=min(256, 2 * plus_long + 10),
                                 repetition_penalty=1.2, no_repeat_ngram_size=3)
    out = []
    for t, s in zip(titres, sorties):
        fr = cib.decode([x for x in s.hypotheses[0] if x not in ("</s>", "<pad>")]).strip()
        out.append("" if degeneree(fr, t) else fr)
    return out


def degeneree(fr: str, origine: str) -> bool:
    """Traduction qui bégaie (mots répétés) ou démesurée par rapport au titre d'origine : à jeter."""
    import re
    from collections import Counter
    mots = re.findall(r"\w+", (fr or "").lower())
    if not mots:
        return False
    if len(mots) > 2 * len(re.findall(r"\w+", origine or "")) + 6:
        return True
    k = Counter(w for w in mots if len(w) > 2)
    return bool(k) and max(k.values()) >= 4 and max(k.values()) / len(mots) > 0.2


if __name__ == "__main__":
    if "--installer" in sys.argv:
        e = installer()
        print("traducteur local :", "prêt" if not e else f"{e} modèle(s) en échec")
        sys.exit(1 if e else 0)
    print(__doc__)

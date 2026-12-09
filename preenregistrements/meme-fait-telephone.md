# « Même fait ? » jugé par le téléphone (préenregistrement)

Écrit le 2026-12-09 à 19 h 40 (heure de Paris), validé par l'auteur à 19 h 37, AVANT tout passage.

## Question
Le modèle local du Honor 100 (Qwen3 14 B Q4_0, llama.cpp) juge-t-il comme l'auteur si deux titres de l'index racontent
le même fait ? S'il le fait, le téléphone jugera chaque nuit les paires proches du seuil de regroupement des
événements (evenements.py, seuil 0,70), et le moteur regroupera selon ses verdicts.

## Vérité
Les 30 paires de registre/evenements-paires.json (tirées le 2026-12-07 par evenements.py, 6 tranches de cosinus)
et les réponses de l'auteur du 2026-12-07 (registre/evenements-seuil.json, « reponses », dans l'ordre des paires) :
O = même fait, N = faits différents, ? = ne sait pas. Les « ? » sont retirés : 23 paires (17 O, 6 N).

## Méthode (figée)
Un seul passage, température 0, sans réflexion (enable_thinking faux), 3 mots-unités au plus. Consigne système :
« You judge whether two news headlines report the same specific event (the same fact at the same moment), not merely
the same topic or the same actors. Answer with exactly one word: OUI if they report the same event, NON otherwise. »
Message : « Titre A : <titre_a>\nTitre B : <titre_b> ». Réponse lue : premier mot, OUI → O, NON → N, autre → invalide
(compté comme désaccord). Script : lecteur-local/telephone/meme_fait.py.

## Critères (écrits avant)
1. Au moins 20 accords sur les 23 paires tranchées.
2. Au plus 1 faux « même fait » (le modèle dit OUI là où l'auteur a dit N) : fusionner deux faits différents cache un
   résultat, c'est l'erreur la plus grave.
Les deux remplis → le téléphone juge chaque nuit les paires proches du seuil. Sinon, rien n'est branché.

Résultat : registre/meme-fait-telephone.json.

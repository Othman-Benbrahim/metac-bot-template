# Préenregistrement : parcours obligatoire de la carte, outil réparé (troisième essai, 2026-12-16)

Statut : VALIDÉ par l'auteur le 2026-12-16 à 14 h 43 (« Yep »), avant tout calcul. Une seule passe. L'auteur a repris la piste à 14 h 42 (« On reprend »)
après le second essai, déclaré non valide (contrôle 5 : parcours sur 61,2 % des questions ; l'outil « trouver »
ne trouvait rien quand le modèle cherchait en anglais). Les deux premiers verdicts restent tels quels.

Tout est repris du second essai (preenregistrements/parcours-carte-2.md : questions, tirage, bras, critère unique,
contrôles 1 à 5, plafond 3 $, décision), SAUF ce qui suit.

## Ce qui change (seulement l'outil et l'amorce)
1. **Noms anglais** : chaque compartiment reçoit un nom anglais, et ses éléments une traduction anglaise, produits
   AVANT la passe par le même modèle (gpt-oss-120b, température 0), à partir des seuls noms et éléments français.
   Le fichier (registre/carte-noms-anglais.json) est figé avant la passe ; son empreinte entre dans le contrôle 4.
   « trouver » cherche dans les deux langues.
2. **Jamais de liste vide** : si aucun mot ne correspond, « trouver » renvoie les 10 compartiments les plus proches par
   ressemblance de trigrammes de caractères (sur les noms des deux langues).
3. **Amorce** : au début de A1, le programme appelle lui-même « trouver » sur le titre de la question et montre le
   résultat au modèle (ce n'est pas compté comme un appel du modèle) ; le modèle doit ensuite appeler developper ou
   relier, comme dans le second essai (2 rappels au plus).

## Inchangé
- Mêmes 2 487 questions, même tirage proportionnel avec la graine 20261216, même modèle et mêmes réglages, A0
  identique, même critère unique (Brier, δ < 0 et borne haute < 0), même détail par source hors verdict.
- Mêmes contrôles, dont le 5 : parcours réel (developper ou relier appelé par le modèle) sur au moins 80 % des
  questions, sinon passe non valide.
- Plafond 3 $ ; estimation du second essai augmentée d'un appel (l'amorce ajoute des jetons d'entrée) ; la traduction
  des noms est comptée dans le plafond.

## Décision, fixée d'avance
- A1 gagne : candidat pour le bot (accord de l'auteur, relecture indépendante, suite complète des tests).
- A1 ne gagne pas : la piste est fermée.
- Passe non valide : la piste est fermée aussi (pas de quatrième essai sur ce point).

Programme prévu : mise_au_point/parcours_carte_3.py ; résultat : registre/parcours-carte-3.json. Une seule passe.

## Précisions techniques (écrites après la validation, AVANT tout appel au modèle)
- Estimation : celle du second essai avec 6 appels au lieu de 5 et 1 000 jetons d'entrée de plus par appel (l'amorce),
  plus 0,05 $ pour la traduction. Calculé avant tout appel : 445 questions jouées (et non 670 comme dit dans le message
  de présentation : c'est la conséquence de cette estimation, fixée dans le texte validé). Ce sont les 445 premières
  du même tirage (même graine), donc un sous-ensemble des 670 du second essai. Puissance : un écart d'environ 0,025.
- Traduction : lots de 40 compartiments, réponse JSON ; un compartiment mal traduit garde seulement son nom français.
- Lancement : GitHub Actions banc_parcours_carte_3, étape 1 la traduction (fichier écrit), étape 2 la passe ; le
  fichier des noms anglais est publié avec le résultat.

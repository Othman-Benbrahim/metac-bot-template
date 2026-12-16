# Préenregistrement : parcours OBLIGATOIRE de la carte, sur toutes les questions résolues de ForecastBench (2026-12-16)

Statut : VALIDÉ par l'auteur le 2026-12-16 à 14 h 03 (« Oui »), avant tout calcul. Une seule passe. Fait suite à preenregistrements/parcours-carte.md
(A1 ne gagne pas, δ −0,0086 [−0,0257 ; +0,0086] ; le modèle n'avait ouvert la carte que sur une petite part des
questions). Accord de l'auteur pour le rédiger à 14 h 01. C'est un NOUVEL essai, pas une reprise du premier : le premier
verdict reste tel quel.

## Question
Quand le modèle est obligé de parcourir la carte avant de répondre, prévoit-il mieux que le même modèle sans la carte,
sur l'ensemble des questions résolues disponibles ?

## Questions (aucune donnée Metaculus, jamais de cote)
- Toutes les questions résolues archivées dans registre/forecastbench, appariées tour par tour (fichier de questions et
  fichier de résolutions de la même date), une seule fois par question (premier tour où elle apparaît) :
  - questions de marché (Polymarket, Kalshi, Manifold, INFER) : issue finale ;
  - questions de séries (ACLED, FRED, Yahoo Finance, DBnomics, Wikipedia) : la première date de résolution résolue.
  Comptées avant tout appel : 939 de marché et 1 548 de séries, soit 2 487 questions.
- Pas de règle de correspondance cette fois : le parcours étant obligatoire, toutes les questions sont jouées.
- Entrées du modèle : texte de la question, critères de résolution, contexte, date de gel, date de résolution. Jamais
  la valeur du marché ni la valeur de la série au gel.
- Si le budget l'exige, tirage aléatoire de N questions, graine 20261216 (même proportion de marché et de séries).

## Bras (même modèle, gpt-oss-120b sur OVH, température 0, effort « low »)
- **A0** : la question seule.
- **A1** : mêmes outils que le premier essai (trouver, developper, relier ; au plus 8 appels), mais le parcours est
  OBLIGATOIRE : une réponse donnée avant au moins un appel à developper ou relier est refusée par le programme, qui
  redemande le parcours (au plus 2 rappels). La réponse finale doit citer au moins une relation renvoyée par les outils
  (porte du premier essai ; une relance si elle est refusée). La probabilité de A1 est notée dans tous les cas.

## Critère (un seul, sur l'ensemble)
- Score de Brier ; δ = Brier(A1) − Brier(A0), question par question.
- Intervalle à 95 % par tirage des questions, 2 000 tirages, graine 20261216 ; probabilités bornées à [0,01 ; 0,99].
- A1 gagne si δ < 0 et si la borne haute de l'intervalle est < 0.
- Le détail par source (chaque plateforme, chaque série) est publié HORS verdict : aucune « victoire » ne peut être
  tirée d'une source seule.

## Contrôles d'intégrité (fixés d'avance, passés automatiquement quel que soit le résultat, publiés avec lui)
1. Entrées : liste fermée de champs ; aucun champ de valeur au gel, aucune issue.
2. Outils : seuls les trois outils de la carte ; aucun accès au réseau pour le modèle.
3. Mêmes questions : un échec d'un bras retire la question des deux bras ; plus de 10 % de retraits → passe non valide.
4. Carte figée : même empreinte au début et à la fin.
5. Traitement appliqué : au moins un appel à developper ou relier sur au moins 80 % des questions de A1 ; sinon la passe
   est déclarée non valide (le traitement n'aurait pas été testé).

Si les cinq contrôles passent, le verdict est celui du critère, sans autre vérification, favorable ou non.

## Coût
- Plafond 3 $. Estimation avant appel, corrigée par le coût réel du premier essai (0,07 $ pour 239 questions) :
  A0 = consigne + 600 jetons de sortie ; A1 = 5 appels, chacun avec la consigne plus 3 000 jetons de résultats par
  appel précédent, et 500 jetons de sortie par appel. Tarifs OVH du 16/12 (0,09 $ et 0,47 $ par million). N = plus grand
  nombre de questions sous le plafond.
- Puissance (simulation du 15/12) : environ 1 000 questions pour un écart de 0,015, 3 000 pour 0,01.

## Décision, fixée d'avance
- A1 gagne : le parcours de la carte devient candidat pour le bot, après accord de l'auteur, relecture indépendante et
  suite complète des tests.
- A1 ne gagne pas : la piste « carte comme contexte du modèle » est fermée.

## Limites déclarées
- La carte a été écrite en novembre et décembre 2026 (formulations, pas de valeurs mesurées ; statuts mesurés jamais
  montrés).
- Sans recherche web dans les deux bras : l'essai mesure la carte seule.
- Questions de séries : sans la valeur au gel, le modèle ne voit pas le niveau de départ ; c'est vrai pour les deux bras.

Programme prévu : mise_au_point/parcours_carte_2.py (reprend les outils du premier) ; travail GitHub Actions ; résultat :
registre/parcours-carte-2.json. Une seule passe.

## Précisions techniques (écrites après la validation, AVANT tout appel au modèle)
- Tirage sous le plafond : chaque groupe (marché, séries) mélangé avec la graine, puis la même part de chaque groupe
  (plafond / coût estimé total) est gardée. Calculé avant tout appel : 670 questions jouées sur 2 487 (coût estimé
  3,00 $). Puissance attendue : un écart d'environ 0,02.
- Refus d'une réponse précoce : si le modèle donne PROBABILITE sans avoir appelé developper ou relier, le programme
  renvoie une consigne qui exige un appel (au plus 2 fois) ; ensuite sa réponse est prise telle quelle.
- Lancement par GitHub Actions (banc_parcours_carte_2), 6 questions en parallèle, comme le premier essai.

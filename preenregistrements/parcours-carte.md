# Préenregistrement : parcours de la carte façon Prospector (2026-12-16)

Statut : VALIDÉ par l'auteur le 2026-12-16 à 13 h 40 (« allons-y »), avant tout calcul. Une seule passe. Idée tirée de lamm-mit/Prospector (note du projet
claude/veille-2026-12-16-prospector-arbre.md) ; accord de l'auteur pour le préenregistrement à 13 h 36 (« Oui, on n'a
rien à perdre »).

## Question
Un modèle qui parcourt notre carte des écosystèmes avant de prévoir (outils trouver / développer / relier, et une
chaîne de liens citée et vérifiée) prévoit-il mieux que le même modèle sans la carte ?

## Questions (aucune donnée Metaculus)
- Questions de marché de ForecastBench déjà archivées et résolues dans registre/forecastbench (Polymarket, Kalshi,
  Manifold, INFER) : 939 questions uniques résolues à ce jour. Les questions de séries (ACLED, FRED, yfinance…) sont
  exclues : la brique des prix et C2 les traitent déjà autrement.
- Seules entrées données au modèle : le texte de la question, les critères de résolution, le contexte (background), la
  date de gel et la date de résolution. Jamais la valeur du marché au gel ni aucune cote.
- Questions retenues : celles où la règle fixe de correspondance trouve au moins un compartiment de la carte dans le
  titre (noms et éléments des compartiments, mots d'au moins 4 lettres, sans accents ni casse). La règle est appliquée
  avant tout appel au modèle, identique pour les deux bras.
- Si le budget l'exige (voir Coût), tirage aléatoire de N questions parmi les retenues, graine 20261216.

## Modèle et bras
- Même modèle pour les deux bras : gpt-oss-120b sur OVH AI Endpoints (poids ouverts, connaissances arrêtées bien avant
  juin 2026 : toutes les questions sont gelées après). Température 0, même consigne de base.
- **A0, sans carte** : la question seule ; réponse « PROBABILITE: x ».
- **A1, avec carte** : même consigne, plus trois outils sur la carte (au plus 8 appels par question) :
  - trouver(nom) → jusqu'à 10 compartiments dont le nom ou les éléments correspondent ;
  - développer(compartiment) → jusqu'à 40 relations qui le touchent (identifiant, de, vers, signe, délai, mécanisme
    écrit), et les ponts ;
  - relier(a, b) → jusqu'à 3 plus courts chemins (au plus 4 pas).
  Réponse « PROBABILITE: x » et « CHAINE: identifiants des relations citées ».
- **Porte** (comme Prospector, sans juge) : la chaîne doit citer au moins une relation, et chaque relation citée doit
  avoir été renvoyée par un outil pendant l'épisode. Si la porte refuse, une seule relance demande de corriger la
  chaîne. Dans tous les cas, la probabilité de A1 est notée (aucune question n'est retirée selon la porte) ; le taux de
  passage de la porte est publié, hors verdict.
- La carte donnée au modèle : fiches (compartiments, relations, ponts) telles qu'au commit du lancement, SANS les
  statuts mesurés sur nos séries (ces mesures utilisent des données de 2026, période des questions).

## Critère
- Score de Brier ; δ = Brier(A1) − Brier(A0), question par question, sur les mêmes questions.
- Intervalle à 95 % par tirage des questions, 2 000 tirages, graine 20261216 ; probabilités bornées à [0,01 ; 0,99].
- A1 gagne si δ < 0 et si la borne haute de l'intervalle est < 0.

## Contrôles d'intégrité (fixés d'avance, passés automatiquement quel que soit le résultat, publiés avec lui)
1. Entrées : chaque consigne est construite à partir d'une liste fermée de champs ; un test vérifie qu'aucun champ de
   valeur de marché n'y entre et qu'aucun chiffre de la question résolue (resolved_to) n'est accessible au modèle.
2. Outils : le journal de A1 ne contient que les trois outils de la carte ; aucun accès au réseau pour le modèle.
3. Mêmes questions : une question dont l'un des bras échoue (erreur d'appel après 3 essais, réponse illisible après
   une relance) est retirée des DEUX bras ; plus de 10 % de retraits : passe déclarée non valide, rien n'est conclu.
4. Carte figée : empreinte des fichiers de la carte enregistrée au début et vérifiée à la fin.

Si les quatre contrôles passent, le verdict est celui du critère, sans autre vérification, favorable ou non.

## Coût
- Plafond 3 $. Avant tout appel, le coût est estimé à partir des tarifs publics d'OVH et de la longueur des consignes ;
  N est réduit par tirage (graine ci-dessus) pour tenir sous le plafond. Le N retenu est écrit dans le résultat.
- Puissance (simulation du 15/12) : 250 questions détectent un écart d'environ 0,03 ; un écart plus petit risque de ne
  pas être vu.

## Décision, fixée d'avance
- A1 gagne : le parcours de la carte devient candidat pour le bot (outils branchés sur le modèle principal pendant la
  rédaction), après accord de l'auteur, relecture indépendante et suite complète des tests.
- A1 ne gagne pas : dossier fermé.

## Limites déclarées
- La carte a été écrite en novembre et décembre 2026 : ses mécanismes écrits peuvent refléter des événements de la
  période des questions (pas de valeurs mesurées, mais des formulations).
- Deux essais de propagation numérique sur la carte ont perdu (12/12) ; mécanisme différent ici (parcours dirigé par
  la question), attente modeste.
- Le modèle n'a pas de recherche web dans les deux bras : l'essai mesure l'apport de la carte seule, pas le bot entier.

Programme prévu : mise_au_point/parcours_carte.py ; résultat : registre/parcours-carte.json. Une seule passe.

## Précisions techniques (écrites après la validation, AVANT tout appel au modèle ; ni les bras ni le critère ne changent)
- Lancement par un travail GitHub Actions (clé OVH dans les secrets GitHub) plutôt que sur le serveur, pour ne pas
  bloquer les tâches du serveur pendant la passe ; 6 questions traitées en parallèle.
- Règle de correspondance, appliquée au mot près : les mots d'au moins 4 lettres (sans accents ni casse) des noms et
  des éléments de tous les compartiments forment une liste ; une question est retenue si un mot de son titre (même
  normalisation) y figure. Comptée avant tout appel : 709 questions sur 939. La règle est large (mots courants
  compris) : elle est gardée telle quelle, puisqu'elle a été fixée avant.
- Carte : les fiches ecosystemes/*.yaml qui ont des compartiments ; nœud = « thème:identifiant » ; relations internes
  (de, vers, effet, délai, force, coupure, texte) et ponts (depuis/de, vers, nature, type/canal). Les champs statut,
  vérification, séries, source et paramètres ne sont jamais montrés au modèle.
- Protocole des outils en texte : le modèle écrit une ligne « OUTIL: trouver("…") », « OUTIL: developper("…") » ou
  « OUTIL: relier("…", "…") » ; le programme répond par le résultat ; après 8 appels, la réponse finale est exigée.
- Modèle : gpt-oss-120b, température 0, effort de raisonnement « low », jusqu'à 2 500 jetons de sortie par appel,
  identique pour A0 et A1.
- Estimation du coût avant appel (tarifs publics OVH relevés le 16/12 : 0,09 $ par million de jetons d'entrée,
  0,47 $ en sortie) : A0 = consigne (caractères / 4) + 1 500 jetons de sortie ; A1 = 9 appels, chacun avec la consigne
  plus 2 500 jetons de résultats d'outils par appel précédent, et 800 jetons de sortie par appel ; N = plus grand
  nombre de questions sous 3 $, tiré au hasard avec la graine. Le coût réel (jetons comptés par l'API) est publié.


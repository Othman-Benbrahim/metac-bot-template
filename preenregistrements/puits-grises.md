# Procédure « puits des hypothèses grises » (hypothèses d'actualité et boursières)

Validée par l'auteur le 2026-12-13 à 5 h 21 (« je valide le reste »), avec sa suggestion : la recherche de puits passe
par le moteur Keenable, et les modèles gratuits choisissent seulement parmi les résultats rendus (pas d'adresse
inventée). Origine (5 h 17) : « associer un mécanisme précis de vérification à chacun de ces types d'hypothèse, avec
des puits de données ; quand la ressource manque et qu'on peut potentiellement l'obtenir, un document à télécharger,
une seule fois par ressource manquante, archivé au bout d'un mois comme le reste ».

Ce n'est pas un essai : rien n'est mesuré ici, aucune prévision n'est touchée, rien n'entre dans la carte ni dans le bot
sans l'accord de l'auteur.

## Causes et mécanisme de vérification (appliqués mécaniquement à chaque ligne grise)
1. Gabarit absent ou en attente de relecture (actualité) → se règle au lot suivant ; rien à chercher.
2. Série trop récente (aucun point avant 2023, période de découverte vide) → d'abord une autre série du même compartiment
   qui remonte avant 2023 (prise automatiquement, `micro_hypotheses.plus_ancienne`) ; à défaut, recherche de puits.
3. Pas de période commune entre les deux séries → la série la plus courte est la ressource manquante (comme 2).
4. Série annuelle face à un pas mensuel ou hebdomadaire (boursières) → « pas testable à ce pas de temps », écrit, sans
   recherche (changer le pas serait une autre procédure, à préenregistrer).
5. Compartiment sans aucune série → recherche de puits.

## Recherche de puits (causes 2, 3 et 5)
- Une ressource = un compartiment de la carte. Mémoire `registre/puits-grises/memoire.json` : une ressource déjà
  traitée ne l'est plus jamais (pas de doublon), sauf si l'auteur le demande.
- Deux requêtes Keenable (nom du compartiment + « monthly data series historical download », et la même en français)
  ; au plus 12 résultats (titre, adresse, domaine ; jamais le texte des pages).
- Le relais des modèles gratuits (`decouverte_ia`) choisit AU PLUS un résultat par son numéro, ou aucun, et dit :
  la série, le début de l'historique annoncé, le pas, l'accès (libre / inscription gratuite / clé gratuite / payant).
- Contrôles Python : le numéro existe ; domaine hors des sites de cotes et de prévisions de foule (Polymarket,
  Manifold, Kalshi, Metaculus, PredictIt, ForecastBench) ; accès payant écarté ; l'adresse répond (code < 400) ;
  robots.txt l'autorise. Un échec garde la ressource en mémoire avec la raison (« introuvable », « refus robots »…).
- Plafond : 25 ressources par semaine, les plus utiles d'abord (celles qui débloqueraient le plus d'hypothèses grises).

## Document téléchargeable
- `ressources-DATE.txt`, un par page (actualité, bourse), seulement s'il y a au moins une ressource nouvelle :
  pour chacune, le compartiment, le nombre d'hypothèses grises qu'elle débloquerait, la série proposée, l'adresse,
  l'accès, et ce qu'il faut faire (« à brancher : ton accord suffit » pour un accès libre, « demande ta main :
  inscription / clé » sinon).
- Affiché sur la page comme les fichiers des vertes ; archivé (liens numérotés en bas de page) au bout de 30 jours.
- Une ressource validée par l'auteur est branchée par Claude (collecte, trace dans la carte, tests) ; les lignes grises
  concernées sont alors testées par le lot suivant, avec la procédure habituelle.

## Rythme et code
- Chaque dimanche 7 h 17 UTC, après les lots d'actualité (5 h 17) et boursier (6 h 17) ; tâche serveur `puits_grises`.
- Code : `puits_grises.py` ; le lot boursier garde désormais, pour chaque source grise, le nombre de lignes et la raison.

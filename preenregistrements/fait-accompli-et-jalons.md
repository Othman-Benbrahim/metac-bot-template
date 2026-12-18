# Deux règles communes pour les questions oui/non « avant telle date » : le fait accompli et les jalons datés
(préenregistrement, 2026-12-18 ; validé par l'auteur le 2026-12-18 à 5 h 04, « Je valide », avant toute collecte et tout calcul)

Origine : diagnostic du 17/12 (pertes du tournoi) et consigne de l'auteur : « il ne suffit pas de calibrer, il faut
trouver des solutions », corriger par des règles communes et non question par question. Mesuré hors de Metaculus
(règle : aucun algorithme bâti ou mesuré sur des données Metaculus).

## Questions de mesure (communes aux deux règles)
Questions oui/non de Manifold (déjà collectées par questions_externes.py), créées après le 27/11/2026 (début complet
du puits d'actualité), de la forme « Will … by/before <date> ? », résolues OUI ou NON, hors questions personnelles,
humoristiques ou sans source (filtre `questions_externes.bruit`). Date de prévision = jour de création + 1 jour.
Seuls les titres d'articles du puits datés au plus tard ce jour-là sont lus (aucun regard vers l'avant).

## Règle 1 : le fait accompli
- **Idée** : quand l'actualité dit déjà que l'événement demandé a eu lieu (ou qu'il est acté de façon irréversible :
  signé, voté, publié au journal officiel), la probabilité doit être près de 1 ; le bot hésite parfois encore.
- **Détecteur** : le modèle local (Qwen3 4B, relecture Gemma 3 4B) reçoit la question et les 20 titres du puits ; il
  rend au plus une citation qui dit que l'événement a eu lieu. Le code vérifie : citation telle quelle dans un titre,
  datée avant la prévision, au passé accompli (« signed », « passed », « announced », « was appointed »…), sans
  conditionnel ni futur (« would », « will », « plans to », « expected to »), et le sujet de la question y figure.
- **Critère** : parmi les questions où le détecteur se déclenche, au moins 30, la part résolue OUI est ≥ 95 %
  (borne basse de l'intervalle de Wilson à 95 % ≥ 0,90).
- **Si atteint** : proposition à l'auteur de brancher « p ≥ 0,95 quand le détecteur se déclenche » (essai scellé,
  relecture indépendante). Sinon : verdict publié tel quel.

## Règle 2 : les jalons datés
- **Idée** : beaucoup de « avant telle date » exigent des étapes obligatoires dont la durée minimale est connue
  (une loi : vote des deux chambres puis promulgation ; une élection anticipée : dissolution puis délai légal ; un
  traité : signature puis ratification). Si les étapes restantes ne tiennent pas dans le temps qui reste, la
  probabilité doit être basse, quelle que soit l'agitation de l'actualité.
- **Lecture** : le modèle local liste les étapes restantes et, pour chacune, un délai minimal cité tel quel dans les
  titres du puits ou dans une table fixe écrite AVANT le calcul (délais légaux connus : promulgation, délais
  électoraux, préavis). Le code additionne les délais minimaux et compare au nombre de jours restants.
- **Critère** : parmi les questions où les étapes ne tiennent pas (somme des délais > jours restants), au moins 30, la
  part résolue OUI est ≤ 10 % (borne haute de Wilson à 95 % ≤ 0,15).
- **Si atteint** : proposition de brancher « p ≤ 0,10 quand les étapes ne tiennent pas » (essai scellé, relecture).

## Contrôles automatiques (fixés d'avance)
1. Aucun titre daté après la prévision.
2. Chaque citation retenue figure telle quelle dans un titre.
3. La table des délais est versionnée (empreinte SHA-256) avant le premier calcul.

## Calendrier et coût
Coût : 0 $ (modèles locaux du serveur). Collecte continue ; passe unique quand 30 déclenchements de chaque règle
seront réunis, au plus tard le 31/03/2027 (sinon : non conclue, verdict publié tel quel).

## Limites connues
Manifold n'est pas Metaculus (questions plus faciles ou plus légères) ; les titres seuls peuvent manquer un fait ; le
modèle local est petit (la vérification du code compense en partie).

## Corrections après relectures indépendantes (2026-12-18, avant tout passage)
Construction : banc_fait_accompli.py, table donnees/delais-minimaux.json (Canada 36 jours ; Sénat américain retiré, pas
un vrai minimum), tâche serveur quotidienne. Le détecteur refuse les négations ; années et mois ne prouvent pas le
sujet ; l'échéance est lue dans le titre seulement (jamais la clôture Manifold) ; « by » doit être suivi d'une date ;
une clé de la table ne compte qu'une fois et seulement si la question nomme le pays ; un délai cité doit se lire « n
days » ; les réponses vides ne sont pas scellées (3 reprises au plus). Limite ajoutée : les questions créées du 9 au
17/12 sont scellées après coup, avec les seuls titres datés au plus tard le jour de prévision.

## Amendement du 2026-12-18 (validé par l'auteur, avant tout calcul)
Sur Manifold, une question se résout OUI dès que l'événement a lieu, mais NON seulement à l'échéance : mesurer trop
tôt gonflerait la part de OUI de la règle 1. Un déclenchement ne compte que si l'échéance écrite dans le titre est
passée le jour de la passe. Collecte jusqu'au 31/03/2027 ; passe unique quand les deux règles ont chacune au moins 30
déclenchements résolus à échéance passée, au plus tard le 30/06/2027 (sinon non conclue).

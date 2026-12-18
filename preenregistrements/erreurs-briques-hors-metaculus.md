# Taux d'erreur des briques sur des questions résolues hors de Metaculus (préenregistrement, projet du 2026-12-18)

Origine : proposition n° 3 du 18/12 (« cibler les mécanismes défaillants avant qu'ils ne se présentent ») ; accord de
l'auteur (« Oui », 18/12, 19 h 08). Texte à valider par l'auteur avant tout calcul.

## Question

Chaque brique en service dans le bot se trompe-t-elle plus que ce qu'elle annonce, sur des questions qu'elle n'a jamais
vues et qui ne viennent pas de Metaculus ?

## Questions utilisées

- Celles que le serveur relève déjà chaque jour dans `registre/questions-externes/` (Manifold, Kalshi, Polymarket),
  vues pour la première fois à partir du jour de validation de ce texte. Rien d'antérieur.
- Seule l'issue de la plateforme sert (oui/non, ou valeur finale publiée, par exemple `expiration_value` chez Kalshi).
  Jamais les cotes ni les prévisions de la foule. Aucune question Metaculus.

## Ce qui est scellé chaque jour

Pour chaque nouvelle question, le serveur lance les reconnaissances et les briques telles qu'elles tournent dans le bot
ce jour-là (mêmes fonctions, données antérieures au jour seulement) :
- brique oui/non : la probabilité ;
- brique numérique : les percentiles P10, P20, P40, P60, P80, P90.
La sortie est écrite avec son empreinte (sha256), la date et la version du bot, avant toute issue. Une question qu'aucune
brique ne reconnaît n'est pas gardée.

## Trois taux d'erreur, par brique

1. Erreur de domaine : part des déclenchements où la brique ne répond pas à la question posée (autre grandeur, autre
   pays, autre période, négation…). Jugée par le contradicteur du bot (modèle local, gratuit) sur le texte de la
   plateforme, avec la règle de citation vérifiée du 18/12.
2. Brique numérique : part des valeurs finales hors de l'intervalle 80 % (P10–P90) et hors de l'intervalle 60 %
   (P20–P80). Annoncé : 20 % et 40 %. Les déclenchements en erreur de domaine sont comptés à part, pas ici.
3. Brique oui/non : score de Brier, et écart de calibration par tranches (0–0,2, 0,2–0,4, …).

## Règles d'alarme (fixées maintenant)

Une brique n'est lue qu'à 30 issues, puis à 60 et à 120 (trois lectures au plus, pas de lecture entre deux).
- Domaine : alarme si la borne basse de l'intervalle de Wilson à 95 % de l'erreur de domaine dépasse 10 %.
- Numérique : alarme « trop étroite » si la borne haute de Wilson à 95 % de la couverture 80 % est sous 0,80 (ou
  celle de la couverture 60 % sous 0,60) ; signalement « trop large » si la borne basse dépasse 0,80 (ou 0,60).
- Oui/non : alarme si la borne basse de l'intervalle bootstrap à 95 % du Brier dépasse 0,25 (pire qu'un pile ou face).
Une alarme ouvre un ticket et s'écrit au registre. Rien n'est coupé automatiquement : l'auteur décide.

## Contrôles d'intégrité (fixés maintenant)

- Toute sortie scellée a une date antérieure à l'issue ; sinon elle est exclue et comptée.
- Les données de la brique ne dépassent pas la veille du jour de scellement (vérifié sur la dernière date utilisée).
- Les questions en double (même événement sur deux plateformes) comptent une fois, la première vue.
- Les échecs silencieux (brique qui plante, issue illisible) sont comptés et affichés.

## Coût et limites

- Aucun modèle payant : contradicteur local. Coût attendu : 0 $.
- Les briques peu présentes hors de Metaculus (rencontres, BPA…) n'atteindront peut-être jamais 30 issues : cela sera
  dit tel quel, sans conclusion.
- Les marchés Kalshi à tranches posent une question oui/non sur une tranche ; pour une brique numérique on compare la
  valeur finale publiée à ses percentiles, pas la tranche.

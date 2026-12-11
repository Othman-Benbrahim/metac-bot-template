# Essai juge-agitation — un juge informé de l'agitation annoncée par les programmes améliore-t-il les prévisions ?

Texte validé par l'auteur le 2026-12-11 à 13 h 43 (« Je valide »), avant tout calcul. Une seule passe.

## Questions
Questions de prix ForecastBench résolues (actions, indices, cryptomonnaies), créées après la date de connaissance du
modèle du bot ; actif suivi par la brique ; signal fort le jour de la question (ventes forcées dans leurs 10 % les plus
forts pour les indices, taux de financement dans ses 10 % les plus forts pour les cryptomonnaies).

## Deux bras, même modèle, même brique, sans recherche en ligne
- Juge actuel : les trois motifs d'écart d'aujourd'hui.
- Juge informé : le même juge, plus une ligne factuelle sur l'agitation annoncée et un quatrième motif autorisé
  (« agitation annoncée par les programmes »), écart plafonné à 10 points.

## Critère
Le juge informé gagne s'il réduit la perte des prévisions avec un intervalle à 95 % entièrement du bon côté. Une seule
passe. Coût : modèles gratuits du bot, 0 $.

## Limite déclarée d'avance
Si moins de 40 questions remplissent les conditions, l'essai est déclaré trop petit pour conclure et le motif n'entre
pas dans le bot.

## Précisions techniques (avant tout calcul)
- Date de connaissance du modèle : 2026-07-01 (valeur « apres » du banc ForecastBench du dépôt) ; jeux ForecastBench
  postérieurs, registre/forecastbench/.
- Actifs suivis : NASDAQCOM, SP500, DJIA (indices) ; CBBTCUSD, CBETHUSD (cryptomonnaies). Question admise si la
  lecture hors ligne de la brique (seuils_prix.lire, bancs sans appel au modèle) la reconnaît et si elle est résolue.
- Signal fort : indices = ventes forcées (fenêtre 20 jours, marches_bots) du jour de gel au-dessus du 90e centile de
  2004-2015 (NASDAQ) ; cryptomonnaies = taux de financement du jour de gel au-dessus du 90e centile de
  septembre 2019-2021.
- ÉTAPE 1, COMPTAGE (sans modèle) : mise_au_point/juge_agitation.py compte les questions admissibles → registre/
  juge-agitation-comptage.json. Si le compte est < 40, l'essai s'arrête là (limite déclarée) ; sinon, préparation des
  deux bras (étape 2) sur le banc ForecastBench.

# Essai « modèles de fondation contre brique des prix »

Idée de l'auteur (2026-12-11, 20 h 20) : se servir de TS-ICL (EDF) comme étalon de comparaison, pour voir si un modèle
de ce genre vaut vraiment la peine. Texte proposé puis validé par l'auteur le 2026-12-11 à 20 h 23 (« Oui »).

**Question** : des modèles de prévision pré-entraînés font-ils mieux que notre brique des prix (loi de Student V2,
dérive NASDAQ comprise) sur des questions de seuil de prix ?

**Concurrents**
1. TS-ICL v2 (EDF) : étalon seulement, il n'entre jamais dans le bot (licence non commerciale).
2. Chronos-Bolt Small (Amazon, 48 millions de paramètres, licence Apache 2.0).
3. TimesFM 2.5 (Google, 200 millions de paramètres, code et poids sous Apache 2.0 jusqu'à la version 2.5).

**Questions posées** : le banc synthétique habituel, sur NASDAQ, Nikkei, bitcoin et éther.
- Horizons de 7, 30 et 90 jours ; seuils de ±2, 5, 10 et 20 %.
- Seulement la forme « à la date » (le prix à l'échéance dépasse-t-il le seuil ?). Ces modèles prévoient une
  distribution à chaque date, pas le plus haut atteint sur le trajet. La forme « touche » est donc hors de l'essai.
- Départs chaque semaine, depuis le 1er janvier 2023. Chaque modèle reçoit les 512 dernières clôtures, et rien d'autre.

**Mesure**
- Chaque modèle rend des quantiles. La probabilité de dépasser le seuil se lit sur ces quantiles, par interpolation,
  avec un prolongement linéaire des queues. Elle est bornée entre 0,001 et 0,999, et la même règle vaut pour tous.
- Score : la perte logarithmique moyenne, comparée à celle de la brique sur les mêmes questions (δ).

**Critère, fixé d'avance**
- Un concurrent bat la brique si les trois conditions suivantes sont réunies :
  - δ < 0 ;
  - la borne haute de l'intervalle est sous 0 (rééchantillonnage par blocs mensuels, 2 000 tirages, graine 20261211) ;
  - p de Holm < 0,05 sur les trois concurrents.
- Garde-fou contre la contamination. Ces modèles ont peut-être vu les années 2023 à 2025 pendant leur entraînement.
  - Une défaite sur la période complète est donc probante.
  - Une victoire doit être confirmée sur la période qui suit la sortie publique de chaque modèle : décembre 2024 pour
    Chronos-Bolt, octobre 2025 pour TimesFM 2.5. Le critère est le même, sauf la borne d'intervalle, prise à 90 %.
  - TS-ICL v2 est sorti ce mois-ci et n'a aucune période propre. Une victoire de sa part ne vaut que « à confirmer » :
    ses prévisions seraient alors scellées chaque jour pendant 6 mois, puis jugées avec le même critère.

**Décision, fixée d'avance**
- TS-ICL ne bat pas la brique : on ferme le dossier.
- Un modèle libre bat la brique, confirmation comprise : il devient candidat pour le bot. Il passe alors par la
  procédure habituelle : accord de l'auteur, relecture indépendante, suite complète des tests.
- Seul TS-ICL bat la brique : la question d'une licence auprès d'EDF se pose, et c'est l'auteur qui décide.

**Conditions** : une seule passe, gratuite. Rien n'entre dans le bot. (Texte validé : « faite dans l'espace de travail
cloud, rien à installer sur le serveur ». Constat d'après validation, avant tout calcul : l'espace de travail ne peut pas
joindre Hugging Face, d'où viennent les poids des trois modèles ; le lieu d'exécution est soumis à l'auteur.)

## Précisions techniques
À écrire après la décision sur le lieu d'exécution, avant tout calcul.

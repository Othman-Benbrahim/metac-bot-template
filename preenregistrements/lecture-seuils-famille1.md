# Banc de lecture par règles : seuil et sens des questions de marché et de statistiques (préenregistrement,
2026-12-02, 3 h 15)

Suite du plan des fiches de procédure (décision de l'auteur, 2 h 23 : « let's go »). Palier 1, famille 1, questions
rédigées librement sur les plateformes. Écrit avant toute règle de seuil et avant tout appel au professeur.

## Questions
Questions binaires de plateformes (metaculus, polymarket, kalshi, manifold, infer) des jeux ForecastBench, dont le titre
relève de la famille 1 selon `familles_situation.familles` (marche_prix, statistique_publiee ou banque_centrale) ET
contient au moins un nombre. Une question par (source, id). Développement : premier jeu antérieur à 2026 ; test :
questions apparues en 2026.

## Champs
- **seuil** : le nombre qui décide l'issue (ex. 100 000 pour « Bitcoin above $100,000 »), en valeur numérique
  (« 1.5 trillion » → 1,5e12 ; « 4% » → 4).
- **sens** : au-dessus (« above, over, exceed, at least, more than, reach, higher than ») / au-dessous (« below, under,
  less than, fewer than, lower than ») / égal ou intervalle (« exactly, between ») .
- **unite** : pourcentage, monnaie, points de base, nombre (autre).

## Vérité
- **Professeur** : gpt-5-mini (température 0,2) lit chaque question (titre et critères) et rend les trois champs en
  JSON ; il ne voit jamais la prévision de la foule. Plafond 0,50 $.
- **Contrôle du professeur par l'auteur** : 30 questions du TEST tirées au hasard (graine 20261202), présentées à
  l'auteur avec la réponse du professeur ; l'auteur dit juste ou faux par champ. Si le professeur se trompe sur plus
  de 2 des 30 pour un champ, la vérité de ce champ est jugée non fiable : ce champ n'est noté que sur les 30 questions
  jugées (l'auteur donnant la bonne réponse).

## Critère
Comme le banc précédent : exactitude ≥ 95 % (seuil : égalité à 0,5 % près ; sens et unité : égalité) et taux de
réponse ≥ 90 %, sur le test, un seul passage, règles figées avant. Un champ qui passe peut être confié aux règles
(ombre d'abord, revue indépendante).
Aucun coût hors professeur. Conflit d'intérêts déclaré : procédure rédigée par un modèle d'Anthropic ; le professeur
est un modèle d'OpenAI.

Précision avant tout appel (3 h 25) : le professeur peut répondre « pas de seuil » (null). L'exactitude d'un champ
compte comme fausse toute valeur rendue par l'extracteur là où le professeur dit null (faux positif) ; le taux de
réponse se calcule sur les questions où le professeur donne une valeur.

## Amendement 1 (2026-12-02, 3 h 40, avant tout passage de test et avant la rédaction des règles)
L'auteur ne peut pas juger les 30 questions (en anglais, vocabulaire de marché) : « je vais juste me tromper ».
Le contrôle du professeur est confié à un **contrôleur indépendant** : une instance de Claude qui n'a écrit ni ce
préenregistrement ni l'extracteur, et qui ne voit pas les réponses du professeur. Il étiquette les 30 mêmes questions
(seuil, sens, unité, avec les mêmes définitions). Pour chaque champ, si le professeur diffère du contrôleur sur plus de
2 questions sur 30, le contrôleur étiquette **toutes** les questions de test pour ce champ, et ses étiquettes
remplacent celles du professeur comme vérité de ce champ. Conflit déclaré : le contrôleur est un modèle d'Anthropic,
comme l'auteur de l'extracteur ; il ne voit ni l'extracteur ni ses règles.

## Résultat du contrôle sur 30 et amendement 2 (2026-12-02, avant le passage de test)
- Contrôleur indépendant (aveugle) contre professeur sur les 30 questions : écarts **seuil 1/30, sens 12/30, unité
  3/30**. Le professeur range « reach, hit (HIGH), dip to, at least » en « égal ou intervalle » : il est jugé non
  fiable pour le sens et l'unité. Selon l'amendement 1, le contrôleur a étiqueté les 274 questions de test, à
  l'aveugle ; ses étiquettes sont la vérité du **sens** et de l'**unité**
  (`registre/banc-seuils-controleur.json`). Le **seuil** garde la vérité du professeur.
- Amendement 2 (format, avant le test) : quand la vérité d'un seuil est un intervalle [a, b], l'extracteur rend la
  borne basse et il est juste si elle concorde avec a.
- Règles figées dans `lecture_regles.lire_seuil` au commit de cet amendement, écrites sur le développement seul
  (lecture du titre seulement). Sur le développement, contre le professeur : seuil 93 % d'exactitude, 75 % de réponse ;
  unité 96 %, 73 % ; sens non mesurable (vérité du professeur fausse). Une large part des « erreurs » de
  développement sont des seuils inventés par le professeur (0 pour « any », 50 pour une question sans nombre).
  Les notes du contrôleur sur le test ont été lues après le gel des règles ; aucune règle n'a été changée depuis.

## Résultat du passage de test unique (2026-12-02 ; `registre/banc-seuils.json`)
274 questions de test. **Critère non atteint pour les trois champs**, de peu :
| Champ | Exactitude | Réponse | Critère (95 % / 90 %) |
|---|---|---|---|
| seuil (vérité professeur) | 94,4 % | 84,2 % | non |
| sens (vérité contrôleur) | 96,9 % | 86,1 % | non (réponse) |
| unité (vérité contrôleur) | 92,3 % | 93,2 % | non (exactitude) |
Erreurs principales (descriptif, aucune règle modifiée) :
- « no change in Fed interest rates » : la règle écrite au développement rend 0 et « égal » ; le contrôleur dit
  « pas de seuil ». Désaccord de définition, 4 questions, qui pèse sur les trois champs.
- Deux nombres dans le titre (VIX au-dessus de 30 plus de 5 jours ; 3 % de remboursement et 18 mois) : la règle
  prend le premier.
- Prix sans signe monétaire (« over 600k », « WTI > 106.99 ») : unité lue « nombre » au lieu de « monnaie ».
- Abstentions : seuils implicites ou formulés sans comparateur repérable.
**Décision** : ces champs restent au modèle. Pistes pour un banc suivant (préenregistré à part, sur d'autres
questions) : définition du « no change », choix entre deux nombres, actifs cotés sans signe monétaire.

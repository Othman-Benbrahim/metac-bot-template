# Préenregistrement : le temps qui passe sur les questions « avant une date » (révisions du GJP)
2026-12-05, écrit après lecture des noms de colonnes (registre/gjp-schema.json, donnees/gjp-revisions/), AVANT tout
calcul sur les données. Un seul passage.

Décision de l'auteur du 2026-12-05, 7 h 30 (« oui ») : étude 1 sur les révisions du Good Judgment Project (Kabra 2026,
Zenodo 10.5281/zenodo.24846477, v1.1.0, CC0 ; dérivé de GJP Data v1.0). Motif : le bot prévoit une fois puis laisse
sa prévision en place ; il ne sait pas comment une probabilité doit évoluer quand le temps passe sans que l'événement
arrive.

## Question
Sur une question « X arrivera-t-il avant telle date ? » encore ouverte, une règle mécanique qui fait baisser la
probabilité de départ à mesure que l'échéance approche (risque constant dans le temps) prévoit-elle mieux que la même
probabilité laissée telle quelle ?

## Questions retenues (questions.parquet)
- question_type = 0 (ordinaire), n_options = 2, resolved = vrai, q_status = closed ;
- libellé (q_text) contenant « before », « by » suivi d'une date ou d'un mois, ou « prior to » (motif fixé dans le
  script : `\b(before|prior to)\b|\bby\s+(\d|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|the end)`) ;
- options « Yes » et « No » (option_labels) ; probabilité du oui = composante « Yes » de crowd_mean ;
- échéance prévue : date_to_close ; ouverture : open_time ; dernier jour pris : le jour avant cutoff_start_day.

## Jours retenus (crowd_days)
Groupe principal : `all`. Jours où la question est ouverte, n_standing ≥ 10, et fraction écoulée
f = (jour − ouverture) / (échéance prévue − ouverture) comprise entre 0,10 et 0,95.

## Prévisions comparées, chaque jour t
- **H (laissée telle quelle)** : p0, moyenne de la foule au premier jour où n_standing ≥ 10 (fraction f0).
- **D (risque constant)** : p_t = 1 − (1 − p0)^((1 − f) / (1 − f0)) : la chance qu'il reste à l'événement d'arriver
  dans le temps restant, si le risque par jour est resté le même depuis le départ.
- **C (foule du jour)** : crowd_mean du jour t, rapportée comme plafond (ce que des humains qui lisent l'actualité
  font), jamais comme critère.
Score : Brier du oui, (p − issue)², moyenné d'abord sur les jours de chaque question, puis sur les questions (chaque
question pèse 1).

## Critère (un seul)
Écart D − H sur le groupe `all`, intervalle à 90 % par rééchantillonnage des questions (5 000 tirages, graine 20261205).
- Intervalle entièrement sous zéro : la règle D devient une CANDIDATE pour le bot (à tester ensuite sur nos propres
  questions, dans un autre préenregistrement ; rien ne change dans le bot sur ce seul résultat).
- Sinon : pas de règle de décroissance.

## Rapporté sans être jugé
Nombre de questions et de jours ; part de oui ; D − H par tranche de fraction écoulée (0,10-0,25, 0,25-0,50, 0,50-0,75,
0,75-0,95) ; même calcul sur le groupe `superforecasters` (années 2 à 4) ; écarts C − H et C − D (la part du chemin
vers la foule que la règle mécanique fait).

## Limites dites d'avance
- Les questions qui finissent « oui » tôt sortent tôt des données : c'est voulu (le bot ne revoit que des questions
  encore ouvertes), mais les derniers jours sont surtout des questions « non ».
- La règle ne voit pas les processus EN COURS (Palisades : une opération relancée qui se rapproche de sa fin à mesure
  que le temps passe) ; elle vaut pour les événements qui « peuvent arriver n'importe quand ».
- Questions de 2011 à 2015, surtout géopolitiques ; horloge du fichier d'origine sans fuseau.
- Prévisions dépendantes (mêmes prévisionnistes sur beaucoup de questions) : l'intervalle par questions en tient compte
  en partie seulement.
- Aucun modèle de langue ; aucune dépense.

## Correction d'implémentation (2026-12-05, avant le second passage)
Premier passage (serveur, 11 h 15 UTC) : 0 question retenue, donc AUCUN score calculé ni regardé. Cause : le script
cherchait « Yes » et « No » dans `option_labels`, qui contient les lettres (a, b) ; le texte des options est dans
`options` (« (a) Yes (b) No »). Le script lit désormais `options` ; la règle, le critère et tout le reste sont inchangés.
Le second passage est le seul passage qui compte.

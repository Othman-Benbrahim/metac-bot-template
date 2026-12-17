# Bénéfice par action trimestriel (BPA GAAP dilué) : la fourchette annoncée par l'entreprise comme point de départ
(préenregistrement, 2026-12-17)

Validé par l'auteur le 2026-12-17 à 20 h 15 (« Oui »). Né du diagnostic du 17/12 (résultats d'entreprise : −231 sur 5
questions ; BPA mal centrés) et de la demande de l'auteur de chercher des solutions, pas seulement de calibrer.
Mesuré sur l'historique, jamais sur Metaculus.

## Deux bras
- **E1, sans annonce.** BPA du même trimestre l'an dernier, corrigé de la tendance de l'année (Foster, 1977, comme la
  brique du chiffre d'affaires), sur la valeur elle-même (un BPA peut être négatif). Incertitude : quantiles empiriques
  des écarts passés de l'entreprise, 20 derniers trimestres, au moins 12.
- **E2, avec annonce.** Quand le communiqué du trimestre précédent donne une prévision de BPA GAAP dilué pour ce
  trimestre : centre = milieu de la fourchette annoncée (ou le point annoncé) ; largeur = quantiles empiriques de
  (BPA publié − milieu annoncé) de l'entreprise (au moins 8 trimestres antérieurs, sinon ceux de toutes les entreprises,
  toujours antérieurs).

## Données
- BPA publiés : EDGAR (adresse de contact en secret) ; annonces : communiqués de résultats déposés à la SEC (8-K) ;
  texte jamais gardé, seuls les chiffres extraits.
- Extraction par gpt-oss-120b (OVH), consigne fixe ; le code rejette tout chiffre absent tel quel du texte et toute
  annonce non GAAP (« adjusted », « non-GAAP »).
- 75 entreprises déjà collectées (collecte_edgar.py), trimestres de 2018 à 2025 ; chaque prévision n'utilise que ce
  qui était publié avant le jour des résultats. Coût prévu : moins de 2 $.

## Contrôles automatiques (fixés d'avance, appliqués quel que soit le résultat)
1. Aucune donnée postérieure au jour de la prévision.
2. Chaque annonce retenue apparaît en toutes lettres dans le communiqué, avec le mot GAAP.
3. Mêmes trimestres jugés pour E1 et E2.

## Critères
1. E1 sert de secours si, sur l'ensemble, 75 à 85 % des résultats tombent dans son intervalle à 80 % et 55 à 65 % dans
   son intervalle à 60 %.
2. E2 remplace E1 sur les trimestres avec annonce si sa perte « pinball » (centiles 10, 20, 40, 60, 80, 90) est plus
   basse : intervalle à 95 % de l'écart entièrement sous zéro, tirage par blocs d'entreprise.
3. Aucun branchement dans le bot sans décision de l'auteur ; s'il y en a un, la distribution du bot reste scellée à côté.

## Limite connue
Certaines entreprises n'annoncent pas de BPA GAAP (Broadcom : chiffre d'affaires ; Nike : rien) : E2 ne couvre qu'une
partie des questions ; E1 sert pour le reste.

## Précisions techniques (écrites après validation, AVANT toute collecte de communiqués et tout calcul)
- **Valeur publiée = celle du communiqué de résultats** (8-K, point 2.02), comme les questions Metaculus qui se
  résolvent sur le premier chiffre publié ; EDGAR « companyfacts » garde le dépôt le plus récent (chiffres éventuellement
  retraités) et n'a presque jamais le quatrième trimestre en BPA (le 10-K ne donne que l'année). Le BPA publié est donc
  extrait du communiqué avec l'annonce, et la valeur EDGAR, quand elle existe, sert de contrôle : un écart de plus de
  0,02 $ entre les deux exclut le trimestre (contrôle 4, ajouté ici).
- **Jour des résultats** = date de dépôt du 8-K ; une annonce n'est utilisée que pour le trimestre qui suit le
  communiqué qui la contient.
- **« Trimestre suivant »** : l'annonce doit nommer le trimestre suivant (et non l'année entière) ; une annonce annuelle
  n'est pas utilisée.
- **Perte pinball** divisée, par entreprise, par la médiane des |BPA| de ses trimestres antérieurs (sinon les grandes
  valeurs de BPA dominent la moyenne) ; même division pour E1 et E2.
- **Tirage** : 2 000 tirages par blocs d'entreprise ; écart = E2 − E1.
- **Réduction du texte envoyé au modèle** : seuls les paragraphes qui contiennent « per share », « EPS », « outlook »,
  « guidance », « expects » ou « quarter » sont envoyés (coût) ; le reste n'est jamais lu.

## Corrections après relecture indépendante (2026-12-17, 21 h, AVANT toute collecte et tout calcul)
La relecture du code a jugé « pas prêt ». Corrections, sans rien avoir vu des données :
- **Fins de trimestre** prises dans les dates de période (reportDate) des 10-Q et 10-K (API submissions), et non dans
  le chiffre d'affaires d'EDGAR, qui n'a pas le quatrième trimestre pour une trentaine d'entreprises.
- **E1 sans exigence de suite ininterrompue** : il faut x(t−1), x(t−4), x(t−5) et au moins 12 écarts g(s) − g(s−1)
  disponibles parmi les 20 derniers trimestres (un seul communiqué raté ne coupe plus tout l'historique).
- **Contrôle 4 précisé** : un écart avec EDGAR qui correspond à un fractionnement d'actions (rapport 2, 3, 4, 5, 10, 20…
  à 3 % près) n'exclut pas le trimestre ; tout autre écart de plus de 0,02 $ l'exclut.
- **Contrôle 5 (ajouté)** : une prévision dont la fenêtre mélange des BPA d'avant et d'après un fractionnement est
  écartée et comptée.
- **Contrôle 1 réel** : toutes les dates utilisées (trimestres, annonce, écarts passés) sont comparées à la date de
  prévision ; la passe n'est valide que s'il n'y a aucune violation.
- **Extraction** : tirets typographiques et « non GAAP » normalisés avant le contrôle ; signe vérifié (une valeur entre
  parenthèses ou sous « loss » est une perte) ; lignes de tableau gardées entières ; « excluding » n'exclut plus le BPA
  publié ; une phrase qui mêle annonce GAAP et non GAAP reste écartée par prudence (limite : couverture d'E2 réduite).
- **Annonce d'origine** : si un 8-K ultérieur met à jour l'annonce, la première est gardée.
- **Repli commun d'E2** : les écarts des autres entreprises sont ramenés à l'échelle de chaque entreprise (médiane des
  |BPA| connus avant l'annonce), au lieu d'être mélangés en dollars.
- **Fenêtre jugée** : fins de trimestre du 2018-01-01 au 2025-12-31.
- **Passe incomplète** : une ligne coupée par le plafond de coût ou en échec du modèle est reprise au lancement suivant ;
  tant qu'il en reste, le banc rend « PASSE NON VALIDE » et aucun critère n'est lu. Extrait réduit à 8 000 caractères
  pour tenir sous 2 $ ; échecs de la SEC repris (403, 429, 5xx) et comptés.
- **Second passage de relecture (avant toute collecte)** : la passe n'est valide que si la collecte s'est terminée
  (drapeau « terminé » du bilan, communiqués traités = prévus) ; le signe se lit sur le chiffre lui-même (parenthèses ou
  « - » collé), plus sur le mot « loss » ; les annonces de perte extraites en positif sont rejetées ; le coût est
  cumulé d'un lancement à l'autre (plafond 2 $ au total) ; une entreprise dont la liste des dépôts est illisible est
  comptée et nommée dans le bilan ; les écarts propres d'E2 sont pris dans la même base (fractionnements). Limites
  déclarées : le quatrième trimestre n'a pas de contrôle EDGAR ; le contrôle 5 écarte aussi, par prudence, l'année qui
  précède un fractionnement.

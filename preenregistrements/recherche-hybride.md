# Recherche hybride (mots + sens, fusion des rangs) : banc préenregistré

Écrit le 2026-12-07 à 9 h 20 (heure de Paris), AVANT tout code de mesure et tout calcul. Accord de l'auteur à 9 h 07,
après lecture de Gangopadhyay (2026), « Hybrid Lexical and Dense Retrieval with Reciprocal Rank Fusion… » (veille du
7 décembre, n° 7) : recherche par mots et par le sens en parallèle, fusion par les rangs (RRF, k = 60), reclassement
final par un cross-encoder.

## Versions comparées (mêmes requêtes, même index, même fenêtre de dates)
- **Q** : le mode « question » actuel (`recherche_question.chercher_question`, tel qu'en service : filtres durs, somme
  pondérée, briques). Référence principale, puisque les requêtes sont des questions.
- **A** : le mode « mots » actuel (`recherche_index.chercher`). Rapporté, sans critère.
- **B** : le sens seul. Vecteur de la question et de chaque titre (modèle déjà en service,
  `paraphrase-multilingual-MiniLM-L12-v2`), similarité cosinus, espace « actualité ».
- **L** : les mots seuls, en « OU » classé par BM25 (mots de la question hors mots vides). Sert à C ; rapporté.
- **C** : fusion RRF de L et B : score = Σ 1 / (60 + rang), sur les 100 premiers de chacune.
- **D** : C, puis reclassement des 50 premiers par le cross-encoder `Xenova/ms-marco-MiniLM-L-6-v2` (fastembed).
Fenêtre commune : articles datés des 60 jours précédant le banc et pas après l'échéance de la question (règle de Q).

## Requêtes
60 questions tirées au hasard (graine 20261207) parmi les questions Polymarket et Kalshi des jeux ForecastBench du
2026-11-22 et du 2026-12-06 (`registre/forecastbench/`, licence CC BY-SA 4.0), titres distincts. Jamais Metaculus ;
aucune cote (retirée à l'archivage). Le titre de la question est la requête, tel quel.

## Jugement (à l'aveugle)
- Pour chaque question, les 5 premiers résultats de Q, A, B, C, D sont réunis (doublons fusionnés), mélangés, sans
  indication de version.
- Un modèle juge (chaîne `decouverte_ia` : Azure, puis OVH, puis Gemini ; le modèle utilisé est noté) répond pour chaque
  titre : « cet article aide-t-il à prévoir ou trancher cette question ? » oui / non. Titres et sources seulement.
- Usage du juge : ORDONNER nos propres versions entre elles, jamais une note absolue.

## Mesures
- Précision@5 : part de « oui » parmi les 5 premiers résultats (une case vide compte non).
- Succès@5 : au moins un « oui » dans les 5 premiers.
- Intervalles à 95 % par rééchantillonnage apparié des questions (2 000 tirages, graine 20261207).

## Critères (écrits avant le calcul)
1. **C remplace Q** comme recherche du mode « question » si précision@5(C) − précision@5(Q) ≥ 5 points ET borne basse de
   l'intervalle > 0. C remplace aussi A dans le mode « mots » si le même critère vaut contre A.
2. **Le reclassement (D) est ajouté** seulement si D bat C selon le même critère.
3. Sinon : rien ne change en service ; résultat rapporté tel quel ; pas de second passage sur ces mêmes questions.

## Limites déclarées à l'avance
- Juge unique, non étalonné sur des jugements humains : l'auteur juge ensuite un échantillon de 30 titres tirés au hasard
  (accord rapporté, sans changer le verdict).
- Questions de marchés seulement (pas de séries) ; index propre et récent : les sujets anciens ou pointus sont peu couverts.

Un seul passage. Coût prévu : moins de 2 $. Résultat : `registre/banc-recherche-hybride.json`.

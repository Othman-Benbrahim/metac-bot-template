# Essai « mots-clés de la page entière » — préenregistrement

Texte validé par l'auteur le 2026-12-09 à 20 h 34 (« C'est bon »), écrit avant tout code de l'essai.

## Question

Les mots-clés d'un article sont aujourd'hui ceux du titre (plus, pour une partie des documents, ceux de la veille ou de
la carte du brief). Un article dont le sujet n'apparaît pas dans son titre échappe donc à la partie « mots » de la
recherche. Ajouter les mots-clés tirés de la page entière améliore-t-il la recherche hybride actuelle ?

## Extraction

- Méthode : YAKE (statistique, sans modèle de langue), 25 expressions de 1 à 3 mots par article.
- Langue de la page reconnue comme pour les traductions de titres (langdetect, sûr à 95 % au moins ; sinon liste de
  mots vides neutre de YAKE).
- Texte principal de la page tiré par trafilatura. robots.txt respecté (politesse.autorise). Une page par site toutes
  les 2 secondes au plus.
- Le texte de l'article reste en mémoire seulement ; il n'est jamais écrit. Seuls les mots-clés sont gardés, dans une
  colonne séparée `docs.mots_page` (NULL = pas encore vu ; '' = page illisible, refusée ou disparue), et cherchés dans
  un index plein texte séparé `docs_fts_k`. L'index de production `docs_fts` n'est pas touché ; colonne et index
  séparé sont retirables d'une commande.
- Champ : documents de l'espace « actualité » (genres flux, brief, vide) datés du 2026-09-23 au 2026-12-06.

## Mesure

- Les 60 mêmes questions ForecastBench que le banc 1 (banc_recherche_hybride.questions()).
- Deux versions relancées le même jour, dans les conditions du banc 1 (fenêtre de 60 jours avant le 2026-12-07, date
  du banc 1, bornée par l'échéance de la question) :
  - C : recherche hybride actuelle (mots en OU classés BM25 sur titre, mots, titre traduit + sens, fusion RRF) ;
  - CK : la même, avec les mots-clés de la page ajoutés à la partie « mots » ; vecteurs inchangés.
- Même juge à l'aveugle, même consigne que le banc 1, sur l'union mélangée des 5 premiers de C et de CK
  (un appel par question, ~60 appels, moins de 1 $).

## Critères (tous les trois, sinon colonne et index retirés)

1. Précision@5(CK) − précision@5(C) ≥ 5 points, borne basse de l'intervalle à 95 % (rééchantillonnage apparié des
   questions, comme au banc 1) > 0.
2. Au moins 5 questions sans aucun article utile dans les 5 premiers de C en gagnent au moins un avec CK.
3. Au plus 2 questions perdent leur article utile (au moins un utile dans C, aucun dans CK).

Si les trois tiennent : extension des mots-clés de page à tout l'index (décision séparée, avec l'auteur).

## Un seul passage

Extraction relançable jusqu'à ce que toutes les pages du champ aient été vues ; le banc refuse de tourner avant.
Le banc lui-même tourne une fois ; son résultat est enregistré tel quel dans `registre/motscles-pages.json`.

## Limites déclarées

- Mêmes questions que le banc 1 ; mais l'extraction n'est réglée sur aucune d'elles (paramètres fixés ci-dessus).
- Le juge est plus sévère que l'auteur (23 accords sur 30 au contrôle précédent).
- Des pages de septembre peuvent avoir disparu ou être payantes : elles gardent seulement leur titre (compté).

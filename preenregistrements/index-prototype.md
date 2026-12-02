# Prototype d'index propre, sans serveur (préenregistrement, 2026-12-02, 17 h)

Décision de l'auteur (16 h 48 : « d'accord »). Étape 1 du plan `claude/plan-moteur-recherche-autonome-2026-12-02.md`
(projet). Écrit avant toute collecte et tout calcul.

## Index
- **Sources** : sites ouverts du registre (`registre/sources/acces.json`, état « ouvert ») ayant un flux RSS/Atom connu
  (520) ou un plan de site d'actualité (358). Lecture de ces flux et plans seulement (pas des pages), robots.txt
  respecté, une requête par seconde au plus par site, aucun contournement des refus.
- **Contenu gardé** : titre, adresse, date, domaine, langue déclarée. **Jamais le texte ni le résumé** des articles
  (règle de l'auteur). L'index s'accumule d'un passage à l'autre (dédoublonné par adresse).
- **Annotation des titres** (ici, sans coût) : spaCy (`en_core_web_sm`, `fr_core_news_sm`) : lemmes, entités nommées ;
  termes du lexique de lecteur-local (`listes/valides.txt`, lignes « + ») reconnus dans le titre, avec leurs
  compartiments.
- **Recherche** : BM25 sur les lemmes et entités du titre.
  - **A** : requête seule.
  - **B** : requête élargie par les termes du lexique qui partagent un compartiment avec un terme reconnu dans la
    requête (au plus 5 termes ajoutés, poids moitié).

## Requêtes
Titres des questions binaires traitées par le bot depuis le 2026-11-25 (journal), dédoublonnés ; au plus 60, tirés au
hasard (graine 20261209) s'il y en a plus. Tirage fait : **33 questions** (`registre/index-prototype/requetes.json`).
Pour Keenable, seule la ligne « date, titre, adresse » de chaque résultat est gardée, jamais l'extrait.

## Concurrent
Keenable (moteur actuel du bot), même requête, 5 premiers résultats, sans borne de date. Récupéré par le même workflow
que l'index, le même jour.

## Jugement
Un contrôleur indépendant (instance de Claude qui n'a écrit ni l'index ni ce texte) voit, pour chaque question, la
réunion des 5 premiers résultats de A, B et Keenable (titre, domaine, date), mélangés, **sans savoir de quel moteur ils
viennent**, et dit pour chacun : « utile pour prévoir cette question » oui ou non.

## Critère
- **Succès@5** d'un moteur : part des questions où au moins un des 5 premiers résultats est utile.
- **Complémentarité** : part des questions où l'index (A ou B) donne un résultat utile d'un domaine absent des 5
  premiers de Keenable.
- **Le prototype « apporte quelque chose »** si succès@5 (meilleur de A et B) ≥ 0,8 × succès@5 de Keenable, **ou**
  complémentarité ≥ 15 %. Alors étape 2 (serveur Oracle), décision de l'auteur. Sinon, on garde l'index comme
  réserve de titres datés (puits annexe) et on revoit les sources avant d'aller plus loin.
- Secondaire : B contre A (l'élargissement par le lexique aide-t-il ?), succès@5 et précision@5.
Un seul passage de jugement. Limite déclarée : un index fait de flux RSS ne couvre que l'actualité récente (quelques
jours à quelques semaines) ; les questions du bot sont à horizon court, ce qui va dans le même sens.
Conflit d'intérêts : index, requêtes et contrôleur viennent d'un modèle d'Anthropic.

## Résultat du passage unique (2026-12-02, 18 h 25 UTC ; `registre/index-prototype/resultat.json`)
Index : 124 078 titres (2 096 flux et plans lus ; 44 refusés par robots.txt, respectés ; 91 erreurs). 33 questions ;
336 résultats jugés à l'aveugle (175 utiles).
| Moteur | Succès@5 | Précision@5 |
|---|---|---|
| A (index, requête seule) | 48,5 % | 27,9 % |
| B (index, élargi par le lexique) | 45,5 % | 27,3 % |
| Keenable | 100 % | 78,8 % |
**Complémentarité : 45,5 %** (questions où l'index donne un résultat utile d'un domaine absent des 5 premiers de
Keenable). **Critère atteint par la complémentarité** ; le volume et la précision sont loin derrière Keenable, comme
attendu (remarque de l'auteur, 16 h 54 : le premier banc n'est pas significatif sur ce point).
Lecture :
- l'élargissement par le lexique (B) n'aide pas sous cette forme ;
- bruit principal (contrôleur) : correspondances sur une date ou un nombre de la question (« January 1, 2027 »,
  « 540 ») et homonymes ; pages génériques et titres sans contenu ;
- l'index sert sur les sujets très couverts, presque pas sur les sujets pointus.
Réserve : le critère de complémentarité (un domaine différent) est indulgent ; il dit que nos sources ne doublonnent
pas Keenable, pas qu'elles le valent.
Pistes pour la suite (développement, nouveau test préenregistré) : ne pas chercher sur les dates et nombres de la
question ; écarter pages génériques et titres sans contenu ; mesurer la justesse de l'étiquetage par compartiment.

## Version 2 : bruit (2026-12-02, 19 h 45, développement ; décision de l'auteur, 19 h 32)
`index_recherche.IndexV2` : titres vides écartés (adresse en guise de titre, pages génériques, moins de 3 mots) ;
dépêches reprises dédoublonnées (titre normalisé) ; requête sans dates ni nombres (mois, jours, années, entités de
type date, nombre, pourcentage, montant) ; quand la question nomme un acteur, un lieu, une organisation ou un
événement, seuls les titres qui le contiennent sont gardés. 117 052 titres gardés sur 124 078.
Développement sur les 33 questions du premier banc (déjà vues, donc pas une mesure) : parmi les résultats déjà
jugés, 38 % utiles (32 sur 84) contre 28 % pour la version 1 ; 63 résultats nouveaux non jugés.
**Mesure** : sur de nouvelles questions du bot, avec le même banc (préenregistrement à venir avec l'étape 2).

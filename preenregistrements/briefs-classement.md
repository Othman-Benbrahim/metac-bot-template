# Essai « classement contre tour de rôle » (choix des articles des briefs)

Validé par l'auteur le 2026-12-12 à 16 h 46 (« C'est bon »). Suite du bilan de la couche non visible
(claude/bilan-couche-invisible-2026-12-12.md) : l'auteur a refusé de basculer tout de suite (16 h 46) et retenu cette
comparaison.

- Pendant 14 nuits, le téléphone rédige aussi un brief pour les 16 premiers articles du classement, en plus des briefs
  habituels.
- Mesure : la part des briefs reliés à une question ouverte du bot, pour chacune des deux méthodes.
- Critère, fixé d'avance : le classement gagne si sa part est plus haute, avec un intervalle à 95 % au-dessus de 0
  (tirages par nuit).
- Décision : s'il gagne, on bascule, avec la procédure habituelle. Sinon, on garde le tour de rôle.

## Précisions techniques (écrites le 2026-12-12 vers 17 h, avant toute donnée ; elles ne changent pas la procédure)
- Nuits : files du téléphone datées du 2026-12-13 au 2026-12-26 inclus (14 nuits).
- Bras « classement » : chaque nuit, `couches.py` (qui tourne après `brief.py` dans la tâche briefs) prend les
  16 premiers articles de son classement en ombre (articles de la veille, ordre du score), sans ceux déjà rédigés ou
  déjà dans la file, et les met EN TÊTE de la file du téléphone (`briefs/file-telephone.json`), avec la famille
  « classement ». Les articles sans compartiment permis (même règle que la file habituelle) ne peuvent pas être rédigés
  et sortent de la file. La file reste plafonnée à 30 articles (plafond du téléphone) : pendant l'essai, les articles
  « en plus » du tour de rôle passent de 30 à 14 au plus.
- Bras « tour de rôle » : les briefs du serveur de la même nuit (modèle hors « telephone/ », famille hors
  « classement »).
- Brief retenu : ligne du journal `briefs/journal.jsonl` au statut « ok », de jour égal à la nuit.
- « Relié à une question ouverte » : le brief partage au moins un compartiment avec une question ouverte du bot ce
  jour-là (`briefs_questions.questions_ouvertes(jour)` et `dossier_interne.rattachement(titre)`, même règle que
  `briefs_questions.croiser`).
- Part de chaque bras = briefs reliés / briefs retenus, toutes nuits confondues ; δ = part(classement) − part(tour de
  rôle). Intervalle : 2 000 tirages, graine 20261212, nuits tirées avec remise (les briefs d'une nuit restent
  ensemble) ; IC 95 % par percentiles. Gagne si δ > 0 et la borne basse > 0.
- Limite connue : les deux bras n'ont pas le même rédacteur (serveur contre téléphone, Qwen3 14 B) ; les compartiments
  sont choisis par le rédacteur parmi les compartiments permis.
- Programme : mise_au_point/essai_briefs_classement.py ; résultat : registre/briefs-classement.json ; lecture le
  2026-12-27.

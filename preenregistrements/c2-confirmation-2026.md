# Confirmer C2 sur 2026, puis l'afficher sur l'Atlas (préenregistrement)

Écrit le 2026-12-14 vers 6 h 42, avant tout calcul de C2 sur 2026. **Validé par l'auteur le 2026-12-14 à 6 h 43** (« Oui, ensuite ? »).
Suite prévue par preenregistrements/views-candidats.md (« confirmation prospective sur 2026, nouveau
préenregistrement ») : C2 a « tenu la route » face à VIEWS sur 2022-2025 (Brier 0,0290 contre 0,0303, borne haute
+0,0011). Personne n'a encore calculé C2 sur un mois de 2026.

## Ce qui est figé (aucun réglage après coup)
- **Modèle** : C2 tel que défini dans views-candidats.md (gradient boosting HistGradientBoosting, max_iter 300,
  learning_rate 0,05, l2 1,0, graine 0, calibration isotone cv = 3), mêmes variables (violence d'État, voisins compris,
  et total des trois types, mois t et somme 12 mois), même règle d'apprentissage : pour une année Y, cibles connues
  jusqu'à décembre Y−2 (donc jusqu'à décembre 2024 pour 2026).
- **Cible** : au moins 25 morts de violence d'État (UCDP catégorie 1) dans le pays au mois T ; mêmes 126 pays.
- **VIEWS** : la publication dont les données s'arrêtent à T−1, probabilité « dich » pour le mois T (VIEWS reste un
  étalon, jamais une entrée).
- **Mesure** : écart moyen de Brier (C2 − VIEWS) ; intervalle à **95 %** (un seul candidat, plus de correction de
  Bonferroni) par rééchantillonnage des pays, 2 000 tirages, graine 20261214.
- **Verdict** : « tient la route » si la borne haute est sous +0,002 ; « meilleure » si elle est sous 0 ; sinon
  « ne tient pas ». Rapportés à côté, sans verdict : écart avec la persistance, calibration par déciles.

## Partie A — maintenant, sur les chiffres provisoires
- Mois T de janvier à octobre 2026 (derniers chiffres UCDP disponibles).
- Vérité et variables de 2026 : UCDP Candidate (chiffres provisoires mensuels, registre/cartes/ucdp-pays-mois.csv,
  sources « cumul_annee » et « mois »), comme en conditions réelles ; avant 2026, UCDP définitif comme dans le banc.
- Un mois sans publication VIEWS utilisable est retiré, et la liste des mois retirés est publiée avec le résultat.
- Un seul passage.

## Partie B — vers mi-2027, sur les chiffres définitifs (verdict de confirmation)
- Quand l'UCDP publiera la version définitive de 2026 : même calcul, de janvier à décembre 2026, vérité et variables
  définitives. C'est ce verdict qui confirme ou non C2.

## Affichage sur l'Atlas (décidé ici)
- Dès la validation de ce texte : couche « Risque de conflit le mois prochain (modèle en confirmation) » dans le thème
  Conflits. Elle montre la probabilité de C2 pour le premier mois sans chiffres UCDP (aujourd'hui novembre 2026, les
  chiffres provisoires s'arrêtant en octobre), dit que le modèle a égalé VIEWS sur 2022-2025 et qu'il est en
  confirmation, et renvoie à ce texte.
- Partie A « ne tient pas » : la couche est retirée le jour même, et VIEWS est noté meilleur sur 2026.
- Partie B « ne tient pas » : la couche est retirée, et VIEWS est noté meilleur.
- C2 remplace l'ancienne brique en ombre (décision de views-candidats.md) ; l'ancienne brique reste hors de l'Atlas.

## Limites dites d'avance
- Partie A : 10 mois seulement (environ 1 260 pays-mois), donc un intervalle large ; chiffres provisoires, que l'UCDP
  corrigera.
- Partie B reprend les mois de la partie A : elle n'en est pas indépendante. Elle change la vérité (définitive) et
  ajoute novembre et décembre.
- La prévision affichée porte sur un seul mois en avant, comme C2 a été testé ; VIEWS prévoit plus loin.

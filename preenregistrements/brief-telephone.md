# Brief sur le téléphone (préenregistrement)

Écrit le 2026-12-09 à 12 h 20 (heure de Paris). Texte soumis à l'auteur à 12 h 17 ; validé à 12 h 15 sur le principe
puis à 12 h 19 avec un changement : le temps n'est pas un frein tant que le téléphone traite le même volume que les
modèles payants (environ 17 briefs par nuit). Écrit AVANT tout passage, avant de connaître les vitesses des modèles de
8 B et 14 B.

## Question
Un modèle local sur le Honor 100 (llama.cpp, Termux) remplit-il la grille du brief aussi proprement que le modèle
actuel du serveur (relais de brief.py : Mistral Small, Gemini Flash…), une fois les contrôles de brief.py appliqués ?

## Choix du modèle (règle fixée avant le test de vitesse)
Le plus gros modèle Qwen3 Q4_0 mesuré sur le Honor (14 B, sinon 8 B, sinon 4 B) dont le temps estimé par brief
reste sous 25 minutes : 3 000 mots-unités lus à sa vitesse de lecture (pp) plus 350 écrits à sa vitesse d'écriture
(tg), d'après le test de vitesse (llama-bench, 4 cœurs). 17 briefs × 25 minutes tiennent dans une nuit de 8 heures.

## Échantillon
20 articles tirés au sort (graine 20261209) parmi les lignes « ok » de briefs/journal.jsonl des deux dernières nuits
dont la page a été lue (page_lue vrai). mise_au_point/brief_telephone.py prépare un fichier public (adresse, titre, média, compartiments
permis, brief contrôlé du serveur comme référence) ; les compartiments permis sont recalculés par brief.candidats sur le
titre seul (le résumé du flux n'est pas au journal), plus ceux retenus par le serveur ; aucun texte d'article n'est
stocké : le téléphone relit la page en mémoire, robots.txt respecté.

## Méthode
Même consigne (brief.CONSIGNE) et même message utilisateur que brief.traiter, mot pour mot ; mêmes contrôles
(brief.controler : chiffres cherchés dans la source, faits recopiés retirés, compartiments hors liste écartés).
Un seul passage, modèle à température 0,2 comme le serveur.

## Mesures (téléphone contre référence du serveur, mêmes articles)
- grille valide : JSON lisible et au moins un fait retenu après contrôle ;
- part des chiffres « non retrouvés dans la source » parmi les faits chiffrés ;
- nombre de faits retirés pour recopie ;
- temps par brief (lecture de la page exclue).

## Critères (écrits avant)
Le téléphone devient un relais des briefs si les quatre conditions sont réunies :
1. au moins 18 grilles valides sur 20 ;
2. part de chiffres non retrouvés au plus égale à celle du serveur + 5 points ;
3. faits retirés pour recopie : au plus 3 sur les 20 briefs (seuil absolu : le journal du serveur ne garde que les
   faits retenus, pas ceux que le contrôle a retirés ; précision ajoutée à 12 h 40, avant tout passage) ;
4. temps médian sous 25 minutes par brief.
Sinon, rien n'est branché. Les pages devenues illisibles entre le serveur et le téléphone sont retirées des deux côtés
et déclarées.

## Limite déclarée
Contrôles mécaniques seulement : ils ne jugent pas si le brief est bien choisi ou bien écrit. Un juge de la qualité
serait une seconde étape.

## Ajout du 2026-12-09 à 14 h 10 (essai en cours, AUCUN résultat vu)
L'auteur signale que les pages d'Al Jazeera sont « illisibles » depuis le téléphone (6 articles sur 20 ; le serveur
les avait lues). Conformément à la règle ci-dessus, elles sont retirées des deux côtés. Lecture du critère 1 fixée
maintenant : « 18 sur 20 » vaut 90 % des articles lus, arrondi au-dessus (avec 14 articles lus : au moins 13 grilles
valides). Les critères 2 à 4 (part, seuil absolu, médiane) s'appliquent aux articles lus.

## Ajout du 2026-12-09 à 16 h 20 : coupure et reprise
Le passage a été coupé par Android vers l'article 16 (téléphone débranché ; « tueur de processus fantômes » d'Android
désactivé ensuite par ADB à 16 h 12). Articles déjà traités (4, 5, 7, 9, 10, 11, 13, 14, 15, 16 ; 1, 2, 3, 6, 8 et 12
sont les pages illisibles d'Al Jazeera) : leur premier et seul résultat est gardé, relevé sur ~/brief-telephone.txt.
Reprise des articles 17 à 20 seulement (DEPUIS=17), même script, même modèle. Chaque article reste traité une seule fois.

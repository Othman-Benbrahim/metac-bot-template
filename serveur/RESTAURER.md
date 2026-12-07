# Réinstaller le serveur ailleurs (procédure de restauration)

Écrite le 2026-12-06 (plan du second nœud, validé par l'auteur à 21 h 10) : si Oracle devient payant ou ferme le
compte, le serveur se réinstalle chez n'importe quel hébergeur (ou sur une machine à soi) à partir de trois choses
qui existent déjà hors d'Oracle :

| Quoi | Où c'est gardé | Remarque |
|---|---|---|
| Code, tâches, crontab, services | dépôt GitHub `metac-bot-template` | seule source du code |
| Clés et mots de passe | secrets du dépôt GitHub | recopiés sur le serveur par le workflow d'installation |
| Données | dépôt privé Hugging Face (`HF_SAUVEGARDE`), chaque nuit ; copie chez soi (téléphone, à venir) | index de recherche : copie du dimanche |

État : **procédure jamais essayée de bout en bout** (à faire une fois, sur une machine d'essai).

## Ce qu'il faut à la nouvelle machine
- Ubuntu 22.04 ou 24.04, processeur ARM ou Intel (les deux marchent), au moins 2 cœurs et 4 Go de mémoire, 30 Go de
  disque.
- Un utilisateur nommé **`ubuntu`** (c'est le cas par défaut sur les images Ubuntu des hébergeurs) : la crontab
  utilise `/home/ubuntu/alphabet/…`.
- Un accès SSH par clé. Aucun port à ouvrir : le tunnel Cloudflare sort du serveur.

## Étapes
1. **Arrêter l'ancien serveur s'il tourne encore** (pour ne pas avoir deux serveurs qui écrivent) : `crontab -r`, puis
   arrêter la machine.
2. **Créer la nouvelle machine** chez l'hébergeur, avec une clé SSH neuve.
3. **Mettre à jour deux secrets GitHub** du dépôt (Settings → Secrets and variables → Actions) :
   `ORACLE_HOTE` (adresse de la nouvelle machine) et `ORACLE_CLE_SSH` (clé privée correspondante). Les noms restent
   « ORACLE_ » même chez un autre hébergeur.
4. **Lancer le workflow « Serveur Oracle : installer »**. Il installe les outils, Python, le code, les dépendances, et
   recopie tous les secrets du dépôt dans `~/alphabet/secrets/env`.
5. **Remettre les données** (une seule fois, sur la nouvelle machine, par le workflow « Serveur Oracle : lancer une
   tâche » ou en SSH) :
   ```bash
   cd ~ && uv run --with huggingface_hub==0.26.2 huggingface-cli download "$HF_SAUVEGARDE" --repo-type dataset --local-dir sauvegarde
   cp -r sauvegarde/registre sauvegarde/briefs sauvegarde/ecosystemes sauvegarde/donnees sauvegarde/veille ~/alphabet/metac-bot-template/
   mkdir -p ~/alphabet/recherche ~/alphabet/journaux
   cp sauvegarde/serveur/recherche/* ~/alphabet/recherche/
   (cd ~/alphabet/recherche && gunzip -f index.sqlite.gz)
   cp -r sauvegarde/serveur/journaux/* ~/alphabet/journaux/ 2>/dev/null || true
   cp sauvegarde/serveur/etat/* ~/alphabet/ 2>/dev/null || true
   ```
   (`HF_SAUVEGARDE` et `HF_TOKEN` sont dans `~/alphabet/secrets/env` : `source ~/alphabet/secrets/env` d'abord.)
6. **Lancer le workflow « Serveur Oracle : planifier »** : il installe la crontab ; le moteur de recherche et le tunnel
   démarrent dans les 5 minutes (le jeton du tunnel est un secret GitHub : le nom recherche.visiondufutur.com suit
   tout seul, rien à changer chez Cloudflare). changedetection.io (surveillance des pages qui tranchent) s'installe
   aussi tout seul au premier passage (`serveur/surveillance_service.sh`, environ 600 Mo) ; ses pages sont recréées
   par la tâche `surveillance_pages` : rien à restaurer.
7. **Lettres d'information** : le mot de passe entre Cloudflare et le serveur (`lettres-secret.txt`) n'est jamais
   sauvegardé. Sur la page de recherche, onglet « Lettres d'information » → « Afficher le mot de passe pour
   Cloudflare » : le serveur en crée un nouveau ; le copier dans la variable `SECRET` du programme Cloudflare `lettres`.
8. **Vérifier** :
   - `https://recherche.visiondufutur.com/api/etat` répond avec le bon nombre de documents ;
   - la page de recherche affiche des résultats, l'onglet Briques se charge ;
   - le lendemain matin : les tâches de la nuit ont écrit dans le dépôt (commits « (serveur) »), la page Metaculus
     montre la sauvegarde du jour.

## Ce qui est recalculé tout seul (pas besoin de le sauvegarder)
Carnet et catégories des briques, pics d'attention, registre des moments, archives ForecastBench (dans le dépôt),
modèles téléchargés (traduction, vecteurs), données externes (GJP) : refaits par les tâches de la nuit.

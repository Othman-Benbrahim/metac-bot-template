# Hypothèses d'actualité — procédure automatique, validée une fois

Idée de l'auteur (2026-12-11, 16 h 20) : tirer mécaniquement et régulièrement des hypothèses des sujets en pic du
moteur de recherche. Un tableau montre leur état : gris (pas encore testée), rouge (échoue), vert (tient). Un petit
modèle gère cela. Un mécanisme déjà invalidé n'est pas retenu. But : anticiper les questions de Metaculus.
Procédure proposée puis validée par l'auteur le 2026-12-11 à 16 h 23 (« Oui »), avec deux ajouts de l'auteur :
- 16 h 23 : installer le petit modèle sur le serveur. Il sert au début, pour monter les modèles d'hypothèses
  (gabarits). Ensuite, un programme Python les reproduit mécaniquement, sans dépense lourde et à grande échelle.
- 16 h 27 : quand des hypothèses passent la première étape, la page produit chaque semaine un fichier texte des
  hypothèses valables, téléchargeable. Au bout d'un mois, le fichier part en archive, avec un lien numéroté en bas de
  page. Ces fichiers sont envoyés à Claude pour vérification : c'est le passage à la seconde étape.
(Le texte de la procédure validée a été réécrit ici à partir des points validés ; le fond n'a pas changé.)

## La procédure
1. Sujets : les pics d'attention du moteur de recherche (attention.py : moments du calendrier, entités et thèmes de la
   carte qui montent soudain dans l'actualité de nos sources).
2. Rattachement mécanique à la carte : chaque sujet est relié aux compartiments de la carte qui ont une série mesurée.
3. Gabarits : pour chaque type de sujet, un gabarit dit quelles séries réagissent d'habitude, et dans quel sens. Le petit
   modèle écrit un gabarit une seule fois, la première fois qu'un type de sujet arrive. Ensuite, Python l'applique sans
   modèle. Le modèle n'est rappelé que si aucun gabarit ne convient.
4. Mémoire : une hypothèse déjà invalidée (rouge ici, ou relation contestée par les micro-hypothèses) n'est pas retenue.
5. Test : le même moteur que les micro-hypothèses (découverte jusqu'à fin 2022, confirmation depuis 2023,
   Benjamini-Hochberg à 5 %).
6. Tableau hebdomadaire sur le site, gris / rouge / vert, avec l'historique.
7. Première étape franchie = vert. Fichier texte hebdomadaire des verts (ajout de 16 h 27). Seconde étape : vérification
   par Claude, puis le test de deuxième niveau (préenregistré à part, mesure si le lien améliore les prévisions) avant
   tout usage dans le bot. Rien n'entre dans le bot automatiquement.

## Précisions techniques (écrites après la validation, avant tout calcul ; elles ne changent pas la procédure)
- Sujets : les « pics » de ~/alphabet/recherche/attention.json (serveur) ; à défaut, les sujets « en hausse » du dernier
  registre/questions-probables. Au plus 40 sujets par lot, les plus forts rapports d'abord.
- Rattachement : un sujet de type « thème » porte l'identifiant d'un compartiment (theme:<fiche>:<compartiment>) : c'est
  ce compartiment. Pour les autres (moments, entités) : mots du nom et des mots-clés du sujet (4 lettres ou plus, sans
  accents, minuscules, mots génériques écartés) comparés au nom du compartiment, au nom de sa fiche et aux noms de ses
  acteurs ; au moins deux mots communs, ou un sigle commun. Au plus 3 compartiments source par sujet ; seulement ceux qui
  ont une série.
- Clé d'un gabarit : la fiche du compartiment source (ex. « crises-bancaires ») et, pour un moment, sa famille
  (ex. « Banque centrale »). Contenu : au plus 6 compartiments cible pris dans la liste des compartiments à série, avec
  le sens attendu (+, −, ou ? si le sens n'est pas connu). Python vérifie chaque cible (elle doit exister et avoir une
  série) et jette le reste. Gabarits gardés dans registre/hypotheses-actualite/gabarits.json ; jamais réécrits.
- Petit modèle : Qwen3 4B Instruct, quantifié Q4_K_M (environ 2,5 Go), lancé par llama.cpp sur le serveur, température 0,
  réponse en JSON. Pour respecter la règle « pas de fichiers de plusieurs Go sur le serveur », le fichier du modèle est
  téléchargé dans /tmp au début d'un lot qui a besoin de nouveaux gabarits, puis effacé à la fin du lot. Seul le
  programme llama.cpp (quelques dizaines de Mo) reste installé. Au plus 30 nouveaux gabarits par lot ; une clé sans
  gabarit reste en attente (ses hypothèses sont grises).
- Hypothèses : chaque compartiment source × chaque cible de son gabarit. Écartées : même série aux deux bouts, lieux
  incompatibles, même nature (règle meme_nature des micro-hypothèses).
- Mémoire : une paire (source, cible) déjà rouge ici, ou une relation contestée dans registre/micro-hypotheses/
  carte-auto.json, n'est pas retenue. Une paire déjà testée garde sa couleur et sa date ; elle n'est pas retestée.
- Test : micro_hypotheses.tester tel quel (retards 0 à 12 pas, p bilatéral multiplié par 13 à la découverte ; p
  unilatéral à la confirmation ; Benjamini-Hochberg à 5 % sur le lot de la semaine). Vert = tient, et sens trouvé égal
  au sens attendu quand le gabarit en donne un. Rouge = découverte ou confirmation échouée, ou sens contraire. Gris =
  pas testable (séries trop courtes, moins de 24 couples) ou pas encore de gabarit.
- Fichiers : registre/hypotheses-actualite/lot-DATE.json, memoire.json, gabarits.json, et verts-DATE.txt (fichier
  texte de la semaine : chaque hypothèse verte avec sujet, séries, sens, délai, mesures). La page montre le fichier de la
  semaine ; ceux de plus d'un mois passent dans les archives numérotées en bas de page.
- Rythme : un lot par semaine sur le serveur (dimanche, 5 h 17 UTC, après les micro-hypothèses).
- Code : hypotheses_actualite.py ; installation du petit modèle : serveur/petit_modele.sh.

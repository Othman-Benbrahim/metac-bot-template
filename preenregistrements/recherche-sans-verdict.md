# Préenregistrement : recherche sans verdict et ancienneté des faits datés
2026-12-04, écrit avant tout passage de banc_anciennete.py.

Décision de l'auteur du 2026-12-04, 21 h 49 (« je te suis sur les nouvelles pistes »), après la question Palisades
(47010, posté 8 %, résolue oui). Diagnostic tiré du journal du passage 45746625816 (26 nov.) : la recherche Exa avait
le fait clé (« assemblage récupéré le 21 octobre, ce qui permet de reprendre le chargement ») ; le rédacteur de la
synthèse concluait « the question would resolve No », et le raisonnement est resté sur « chargement à l'arrêt »
cinq semaines après l'annonce de la reprise.

## Changements (en service dès leur publication, décision de l'auteur)
1. Consigne du rédacteur de la recherche générale (main.py, _get_research_prompt) : faits avec leur date complète,
   jamais de verdict sur la résolution (la consigne d'origine du gabarit le demandait).
2. alphabet_recherche.sans_verdict : retire, phrase par phrase, toute phrase qui dit comment la question se résoudra
   (« would resolve No », « the answer is Yes ») ; les rappels de critères (« resolves Yes if … ») restent.
3. alphabet_recherche.dater : chaque date complète du texte de recherche reçoit « [N days before today] », avec une
   ligne d'en-tête qui rappelle que la situation à prévoir est celle d'aujourd'hui. Calcul mécanique, aucun modèle.
Les trois agissent sur le texte de recherche, donc sur les bras A et M de la même façon.

## Banc de sécurité (banc_anciennete.py)
Questions : celles du banc jugement_alphabet (309) dont la recherche gelée d'origine n'est pas vide, dans l'ordre de
banc_jugement_alphabet.candidates(), jusqu'au plafond de 3 $ (règle de l'auteur : tests à 2–3 $ au plus ; environ
100 questions attendues). Sur chacune, M de gpt-5-mini deux fois dans le même passage : recherche telle quelle
(« avant ») et recherche transformée par 2 puis 3 (« après »). Le point 1 (consigne) ne peut pas être rejoué sur la
recherche gelée : il est jugé par son effet en service.

## Règle (la charge de la preuve est sur le tort)
- Si « après » est pire que « avant » en perte log, intervalle 90 % par blocs (question) entièrement au-dessus de
  zéro : les points 2 et 3 sont retirés (décision datée de l'auteur).
- Sinon : gardés. Un seul regard, sur l'échantillon que le plafond permet.

## Rapporté sans être jugé
Nombre de questions dont la recherche a reçu au moins une date ; nombre de verdicts retirés (attendu proche de zéro :
la recherche gelée vient des moteurs rétrospectifs, pas du rédacteur de synthèse) ; pertes log moyennes avant/après.

## En service
Suivi des questions du tournoi résolues après le 2026-12-04 : perte log du bras posté, rapportée à part de celles
d'avant ; pas de règle d'arrêt sur ce suivi (échantillon trop petit), seulement un repère.

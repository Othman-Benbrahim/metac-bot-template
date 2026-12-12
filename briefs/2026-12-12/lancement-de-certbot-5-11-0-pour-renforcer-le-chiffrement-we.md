# Lancement de Certbot 5.11.0 pour renforcer le chiffrement web

Source : eff.org (autre) · 2026-12-12 · https://www.eff.org/deeplinks/2026/12/certbot-5110-out-now-strengthens-webs-encryption

## Faits
- La version 5.11.0 de Certbot fait basculer automatiquement la plupart des certificats renouvelés vers la courbe elliptique plus robuste P-384. — 5.11.0 — *relayé (attribué à Electronic Frontier Foundation)*
- Le renouvellement automatisé de la majorité des certificats gérés par l'outil intervient après un intervalle de 60 jours. — 60 — *relayé (attribué à Electronic Frontier Foundation)*
- Le navigateur Google Chrome cessera d'accorder sa confiance à l'algorithme P-256 au sein des chaînes de certification le 15 mars 2027. — March 15, 2027 — *relayé (attribué à Electronic Frontier Foundation)*

## Ce que ça change
Selon l'EFF, cette mise à jour renforce le chiffrement des sites web face à l'obsolescence programmée de P-256 et amorce une transition vers la cryptographie post-quantique.

## Limites
- Le document ne détaille pas les failles précises ayant motivé l'abandon accéléré de l'algorithme P-256.
- La date de disponibilité effective du correctif sur les dépôts des distributions Linux stables reste indéterminée.

*Brief automatique, modèle gemini/gemini-flash-latest ; chiffres contrôlés par le code, pas de prédiction.*

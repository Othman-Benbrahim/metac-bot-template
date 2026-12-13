# Consignes pour Claude (dépôt du bot)

- Au début de chaque séance, lire `decisions.json` : le registre des décisions validées par l'auteur. Tout ce qui est
  « a_faire » ou « en_cours » est à reprendre sans attendre qu'il le redemande.
- À chaque construction ou décision nouvelle, mettre à jour `decisions.json` dans le même commit (état, fait, reste).
- Une décision de l'auteur qui fonctionne s'applique en entier : chaque brique d'un plan validé est construite, ou
  inscrite comme « reste » dans le registre ; jamais laissée en silence.

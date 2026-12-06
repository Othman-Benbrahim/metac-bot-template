// Programme Cloudflare (« Email Worker ») des lettres d'information — 2026-12-06.
// Reçoit chaque courriel adressé à …@lettres.visiondufutur.com (routage des courriels de Cloudflare, règle
// « attrape-tout » du sous-domaine) et le transmet tel quel au serveur par le tunnel existant, en HTTPS.
// Deux variables à régler dans Cloudflare (Paramètres du Worker > Variables et secrets) :
//   SERVEUR = https://recherche.visiondufutur.com      (texte)
//   SECRET  = le mot de passe affiché sur la page de recherche, section Briques > Lettres   (secret chiffré)
// Le serveur ne garde que le sujet, l'expéditeur, la date et les liens ; il refuse une adresse inconnue.
export default {
  async email(message, env, ctx) {
    const brut = await new Response(message.raw).arrayBuffer();
    const r = await fetch(env.SERVEUR.replace(/\/$/, "") + "/api/courriel", {
      method: "POST",
      headers: {
        "Content-Type": "message/rfc822",
        "X-Lettre-Secret": env.SECRET,
        "X-Destinataire": message.to,
      },
      body: brut,
    });
    if (r.status === 404) message.setReject("Adresse inconnue");
    else if (!r.ok) throw new Error("serveur : " + r.status);   // Cloudflare réessaiera plus tard
  },
};

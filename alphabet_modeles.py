"""Suites de modèles et test de disponibilité (0.6.0).

Chaque rôle reçoit une SUITE de modèles, séparés par des virgules, dans une variable du dépôt :

    ALPHABET_LLM            réflexion : plan, taux de base, lecture, bras A
    ALPHABET_PETIT_LLM      tâches légères : résumés, analyse des réponses, modèle du chercheur Exa
    ALPHABET_CONTRADICTEUR  contradicteur, en ombre (facultatif)

Au début d'un passage qui a des questions à traiter, chaque suite est essayée dans l'ordre par un appel minuscule ;
le premier modèle qui rend un JSON correct est gardé pour TOUT le passage : une question n'est jamais lue par deux
codeurs. Le modèle retenu pour chaque rôle est écrit dans chaque ligne du registre.

Avec une passerelle compatible OpenAI (Fantasy AI), les modèles s'écrivent « openai/<identifiant> » et l'adresse de
la passerelle va dans OPENAI_API_BASE (variable ALPHABET_API_BASE du dépôt), la clé dans OPENAI_API_KEY (secret
FANTASY_API_KEY) : litellm les lit lui-même, pour le bot comme pour le chercheur Exa.

0.10.16 : Amazon Bedrock, provisoire (crédits jusqu'au 23 novembre 2026). Les modèles s'écrivent
« bedrock/<identifiant ou profil d'inférence> » (ex. « bedrock/global.anthropic.claude-opus-5-5 ») ; la clé d'API Bedrock
va dans le secret AWS_BEARER_TOKEN_BEDROCK, la région dans la variable AWS_REGION_NAME (us-east-1 par défaut). Placés en
tête de suite, devant les modèles Fantasy : quand la clé est absente, refusée ou les crédits épuisés (échec durable),
le passage retombe sur Fantasy. Changer de modèle, c'est changer de codeur : le score sépare les lignes par modèle.

0.10.100 : Microsoft Azure AI Foundry. Les modèles s'écrivent « azure_ai/<nom du déploiement> » (ex.
« azure_ai/mistral-medium-2505 ») ; la clé va dans le secret AZURE_AI_API_KEY, l'adresse du point d'accès dans le secret
AZURE_AI_API_BASE (litellm les lit lui-même). Plan de transition entre fournisseurs : TRANSITION-FOURNISSEURS.md.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import time

import garde_fournisseurs

def famille_mistral(modele) -> bool:
    """0.10.100 : un modèle Mistral, quel que soit le fournisseur (API Mistral, Azure AI Foundry, Bedrock, OVH…)."""
    return "mistral" in str(modele).lower() or "magistral" in str(modele).lower()


# 0.10.100 (contrainte d'auteur du 2026-11-14 : plusieurs fournisseurs, plusieurs IA) : la version EXACTE du modèle servi
# (« mistral-medium-2508 », et non l'alias « mistral-medium-latest ») est relevée à chaque appel, par un traceur litellm.
# Le lecteur d'une série se définit par le modèle et sa version, pas par le fournisseur : même version ailleurs, même
# série ; autre version, autre lecteur.
SERVIS: dict[str, dict[str, int]] = {}
_TRACEUR = []
# 2026-12-01 (demande de l'auteur : coûts par étape) : appels, jetons et coût estimé par (étape, modèle). L'étape est la
# première fonction du dépôt (hors .venv et hors ce fichier) dans la pile au moment de l'appel ; comptabilité seule,
# aucun effet sur la prévision.
ETAPES: dict[tuple[str, str], dict[str, float]] = {}
_ETAPE_APPEL: dict[str, str] = {}
import threading as _th
_VERROU = _th.Lock()
import contextvars as _cv
_ETAPE_CV: "_cv.ContextVar[str | None]" = _cv.ContextVar("alphabet_etape", default=None)


def _envelopper_async(fonction):
    """Les appels asynchrones de litellm passent par un fil d'exécution à part (pile perdue) : l'étape est lue dans la
    pile de la coroutine appelante, puis transmise par une variable de contexte (copiée par litellm)."""
    async def enveloppe(*a, **k):
        try:
            etape = _etape_appelante()
        except Exception:
            etape = "?"
        jeton = _ETAPE_CV.set(etape)
        try:
            return await fonction(*a, **k)
        finally:
            _ETAPE_CV.reset(jeton)
    enveloppe.__wrapped__ = fonction
    return enveloppe


_ENVELOPPES = {"invoke", "_invoke", "_appeler", "appeler", "llm", "_llm", "_essayer", "essayer", "json_avec_reprise"}


def _etape_appelante() -> str:
    import inspect
    racine = os.path.dirname(os.path.abspath(__file__))
    f = inspect.currentframe()
    vus: list[str] = []
    try:
        while f is not None and not vus:          # la première fonction du dépôt (revue : la seconde est peu fiable)
            fn = os.path.abspath(f.f_code.co_filename)
            if (fn.startswith(racine) and os.sep + ".venv" + os.sep not in fn and "site-packages" not in fn
                    and os.path.basename(fn) != "alphabet_modeles.py"
                    and f.f_code.co_name not in _ENVELOPPES):  # 2026-12-02 : tout tombait sous « alphabet_bot.invoke »
                nom = f"{os.path.splitext(os.path.basename(fn))[0]}.{f.f_code.co_name}"
                if nom not in vus:
                    vus.append(nom)
            f = f.f_back
    finally:
        del f
    return vus[0] if vus else "?"


def installer_traceur() -> None:
    if _TRACEUR:
        return
    try:
        import litellm
        from litellm.integrations.custom_logger import CustomLogger
    except Exception:
        return

    class _Traceur(CustomLogger):
        def _noter(self, kwargs, response_obj):
            demande = f"{kwargs.get('custom_llm_provider') or '?'}/{kwargs.get('model') or '?'}"
            servi = str(getattr(response_obj, "model", None) or "?")
            SERVIS.setdefault(demande, {})
            SERVIS[demande][servi] = SERVIS[demande].get(servi, 0) + 1

        def log_pre_api_call(self, model, messages, kwargs):
            try:
                cid = kwargs.get("litellm_call_id")
                if cid:
                    etape = _ETAPE_CV.get() or _etape_appelante()
                    with _VERROU:
                        _ETAPE_APPEL.setdefault(cid, etape)
            except Exception:
                pass

        def _compter(self, kwargs, response_obj):
            try:
                with _VERROU:
                    etape = _ETAPE_APPEL.pop(kwargs.get("litellm_call_id"), None)
                etape = etape or _ETAPE_CV.get() or "?"
                fournisseur = (kwargs.get("custom_llm_provider")
                               or (kwargs.get("litellm_params") or {}).get("custom_llm_provider") or "?")
                modele = f"{fournisseur}/{kwargs.get('model') or '?'}"
                u = getattr(response_obj, "usage", None)
                cout = kwargs.get("response_cost")
                if cout is None:
                    cout = (kwargs.get("standard_logging_object") or {}).get("response_cost")
                entree = int(getattr(u, "prompt_tokens", 0) or getattr(u, "input_tokens", 0) or 0)
                sortie = int(getattr(u, "completion_tokens", 0) or getattr(u, "output_tokens", 0) or 0)
                with _VERROU:
                    e = ETAPES.setdefault((etape, modele), {"appels": 0, "entree": 0, "sortie": 0, "cout_usd": 0.0})
                    e["appels"] += 1
                    e["entree"] += entree
                    e["sortie"] += sortie
                    e["cout_usd"] += float(cout or 0)
                if fournisseur == "mistral":               # 2026-12-04 : plafond mensuel de l'API Mistral
                    garde_fournisseurs.noter_mistral(garde_fournisseurs.cout_prudent(cout, entree, sortie))
            except Exception:
                pass

        def log_success_event(self, kwargs, response_obj, start_time, end_time):
            self._noter(kwargs, response_obj)
            self._compter(kwargs, response_obj)

        async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
            self._noter(kwargs, response_obj)
            self._compter(kwargs, response_obj)

    t = _Traceur()
    litellm.callbacks = list(getattr(litellm, "callbacks", []) or []) + [t]
    _TRACEUR.append(t)
    try:                                                   # étape des appels asynchrones (comptabilité seule)
        litellm.acompletion = _envelopper_async(litellm.acompletion)
        litellm.aresponses = _envelopper_async(litellm.aresponses)
        import forecasting_tools.ai_models.general_llm as _gl
        for nom in ("acompletion", "aresponses"):
            if hasattr(_gl, nom):
                setattr(_gl, nom, _envelopper_async(getattr(_gl, nom)))
    except Exception:
        pass
    # 2026-12-02 (décision de l'auteur, 15 h 19) : le relevé par étape ne voyait qu'environ la moitié de la dépense
    # comptée par le bot. Tout ce qui s'ajoute au compteur de la bibliothèque est maintenant relevé, par origine :
    # recherche Exa (prix catalogue de la bibliothèque), coût direct d'un modèle, ou appel déjà suivi par le traceur.
    try:
        from forecasting_tools import MonetaryCostManager as _MCM
        _orig = _MCM.increase_current_usage_in_parent_managers.__func__

        def _augmenter(cls, cout, *a, **k):
            try:
                import sys as _sys
                f = _sys._getframe(1)
                fichier = f.f_code.co_filename.replace("\\", "/")
                if fichier.endswith("general_llm.py"):
                    # 2026-12-03 (décision de l'auteur, 10 h 26) : double comptage de forecasting_tools 0.3.5. Après un
                    # appel asynchrone, general_llm ne voit pas encore le coût du rappel litellm (il arrive un instant
                    # plus tard) et ajoute le coût lui-même ; le rappel l'ajoute ensuite une seconde fois. Mesuré :
                    # compteur = 2,00 × la somme des appels (passages du 2 déc., 15 h 14 et 18 h 18) ; reproduit hors
                    # ligne avec une réponse simulée. Cet ajout n'est donc pas compté (le rappel compte l'appel).
                    with _VERROU:
                        DOUBLONS_EVITES["appels"] += 1
                        DOUBLONS_EVITES["cout_usd"] += float(cout or 0)
                    return None
                if fichier.endswith("exa_searcher.py"):
                    origine, modele = "recherche Exa (prix catalogue)", "exa"
                elif fichier.endswith("monetary_cost_manager.py"):
                    origine = None                          # rappel de litellm : déjà relevé par le traceur
                else:
                    origine = "coût direct hors traceur : " + fichier.rsplit("/", 1)[-1].removesuffix(".py")
                    modele = "?"
                if origine and float(cout or 0) > 0:
                    etape = _ETAPE_CV.get() or _etape_appelante()
                    with _VERROU:
                        e = ETAPES.setdefault((f"{origine} ← {etape}", modele),
                                              {"appels": 0, "entree": 0, "sortie": 0, "cout_usd": 0.0})
                        e["appels"] += 1
                        e["cout_usd"] += float(cout)
            except Exception:
                pass
            return _orig(cls, cout, *a, **k)

        _MCM.increase_current_usage_in_parent_managers = classmethod(_augmenter)
    except Exception:
        pass


DOUBLONS_EVITES = {"appels": 0, "cout_usd": 0.0}     # ajouts en double de general_llm écartés (contrôle)


def etapes_et_vider() -> list[dict]:
    """Coûts par étape depuis le dernier relevé, du plus cher au moins cher."""
    with _VERROU:
        out = [{"etape": e, "modele": m, **{k: (round(v, 5) if k == "cout_usd" else int(v)) for k, v in d.items()}}
               for (e, m), d in ETAPES.items()]
        ETAPES.clear()
        _ETAPE_APPEL.clear()
    return sorted(out, key=lambda x: -x["cout_usd"])


def servis_et_vider() -> dict:
    """Modèles servis depuis le dernier relevé : {demandé : {servi : appels}}."""
    out = {k: dict(v) for k, v in SERVIS.items()}
    SERVIS.clear()
    return out


def adapter(modele: str, kw: dict | None = None, env=os.environ, garde: bool = True) -> tuple[str, dict]:
    """0.10.101 : nom de modèle et paramètres litellm selon le fournisseur.

    « azure_ai/<déploiement> » avec un point d'accès Foundry de la forme « …/openai/v1[/responses] » (API OpenAI v1 de
    Microsoft Foundry, 2026) : appelé comme un modèle compatible OpenAI, avec l'adresse et la clé Azure passées
    explicitement (elles ne se mélangent pas avec la passerelle OPENAI_API_BASE). Les modèles de raisonnement (gpt-5,
    o1/o3/o4) n'acceptent que leur température par défaut : `drop_params` retire ce qu'ils refusent."""
    kw = dict(kw or {})
    m = str(modele)
    if garde:                                              # 2026-12-04 : Bedrock et OpenRouter coupés, Mistral plafonné
        garde_fournisseurs.verifier(m, env)
    if m.startswith("azure_ai/") and not (env.get("AZURE_AI_API_BASE") or "").strip():
        raise ValueError("AZURE_AI_API_BASE vide : créer le secret (ou la variable) du dépôt, "
                         "de la forme https://<ressource>.services.ai.azure.com/openai/v1")
    b_ = (env.get("AZURE_AI_API_BASE") or "").strip().rstrip("/")
    if m.startswith("azure_ai/") and "/openai/" not in b_ + "/" and re.search(r"\.(services\.ai|openai)\.azure\.com$", b_):
        b_ += "/openai/v1"                                   # adresse de la ressource donnée seule
    if m.startswith("azure_ai/") and "/openai/" in b_ + "/":
        base = re.sub(r"/(responses|chat/completions)/?$", "", b_)
        dep = m.split("/", 1)[1]
        m = f"openai/{dep}"
        kw.update(base_url=base, api_key=env.get("AZURE_AI_API_KEY"))
    if m.startswith("ovh/"):
        # 2026-12-10 (rappel décidé par l'auteur le 25/11 : bascule Azure → OVH AI Endpoints) : préfixe à part, avec
        # l'adresse et la clé OVH passées explicitement ; il ne se mélange pas avec les modèles Ollama « openai/… », qui
        # passent par la passerelle OPENAI_API_BASE.
        if not (env.get("OVH_AI_ENDPOINTS_ACCESS_TOKEN") or "").strip():
            raise ValueError("OVH_AI_ENDPOINTS_ACCESS_TOKEN vide : créer le secret du dépôt")
        m = "openai/" + m.split("/", 1)[1]
        kw.update(base_url=re.sub(r"/(responses|chat/completions)/?$", "",
                                  (env.get("OVH_AI_ENDPOINTS_BASE") or OVH_BASE).strip().rstrip("/")),
                  api_key=env.get("OVH_AI_ENDPOINTS_ACCESS_TOKEN"))
        if m.rsplit("/", 1)[-1].lower().startswith("gpt-oss"):
            kw.setdefault("reasoning_effort", "low")     # comme pour OpenRouter : sinon le raisonnement mange la réponse
    if m.startswith("anthropic/"):
        # 2026-12-13 : Haiku 5.5 refuse température ≠ 1 et top_p (drop_params les retire) ; raisonnement à effort bas
        kw.pop("top_p", None)
        kw["drop_params"] = True
        kw.setdefault("reasoning_effort", "low")
    nom = m.rsplit("/", 1)[-1].lower()
    if m.startswith("openrouter/") and nom.startswith("gpt-oss"):
        kw.setdefault("reasoning_effort", "low")   # 2026-11-25 : sinon le raisonnement mange la réponse (relais des briefs)
    if re.match(r"(gpt-5|o1|o3|o4)", nom):
        kw["drop_params"] = True
        kw.pop("top_p", None)
    return m, kw


def llm(modele: str, **kw):
    """Un GeneralLlm adapté au fournisseur (voir `adapter`)."""
    from forecasting_tools import GeneralLlm
    m, k = adapter(modele, kw)
    return GeneralLlm(model=m, **k)


ROLES = {"principal": "ALPHABET_LLM", "petit": "ALPHABET_PETIT_LLM", "contradicteur": "ALPHABET_CONTRADICTEUR"}
SONDE = 'Réponds uniquement par cet objet JSON, sans rien d\'autre : {"ok": true}'


def suite(valeur: str | None) -> list[str]:
    return [m.strip() for m in (valeur or "").split(",") if m.strip()]


def json_ok(texte: str) -> bool:
    m = re.search(r"\{.*\}", texte or "", re.S)
    if not m:
        return False
    try:
        return json.loads(m.group(0)).get("ok") is True
    except Exception:
        return False


async def sonder(modele: str, appel=None) -> dict:
    """Un appel minuscule ; rend {modele, disponible, json_ok, secondes, erreur}."""
    debut = time.monotonic()
    try:
        # 0.10.59 : délai imposé par le bot lui-même. Le délai confié à la bibliothèque n'a pas été tenu (banc du
        # 2026-11-13 : 44 minutes bloquées sur la sonde d'un modèle NVIDIA, sans erreur).
        delai = float(os.environ.get("ALPHABET_SONDE_DELAI") or "90")
        if appel is None:
            extra = {"top_p": 1} if famille_mistral(modele) else {}   # Mistral : top_p = 1 à température nulle
            co = llm(modele, temperature=0, timeout=60, allowed_tries=1, **extra).invoke(SONDE)
        else:
            co = appel(modele, SONDE)
        try:
            texte = await asyncio.wait_for(co, delai)
        except asyncio.TimeoutError:
            raise TimeoutError(f"aucune réponse en {delai:.0f} s") from None
        ok = json_ok(texte)
        return {"modele": modele, "disponible": True, "json_ok": ok, "secondes": round(time.monotonic() - debut, 1),
                "erreur": None if ok else f"réponse sans JSON valide : {str(texte)[:120]}"}
    except Exception as e:
        return {"modele": modele, "disponible": False, "json_ok": False,
                "secondes": round(time.monotonic() - debut, 1), "erreur": f"{type(e).__name__}: {e}"[:200]}


PASSAGERE = re.compile(r"at capacity|ServiceUnavailable|\b50[234]\b|RateLimit|Throttling|TooManyRequests|\b429\b|Timeout|timed out|overloaded",
                      re.I)


def passagere(r: dict) -> bool:
    """Une indisponibilité qui passe (saturation, quota par minute, délai) : on peut réessayer plus tard."""
    return bool(r.get("erreur")) and not r.get("disponible") and bool(PASSAGERE.search(r["erreur"]))


# 2026-11-25 (décision d'auteur, 15 h 06) : OpenRouter seulement EN SECOURS, en dernier de chaque suite, quand la clé
# OPENROUTER_API_KEY est présente. Même modèle que le relais des briefs (gpt-oss-120b). ALPHABET_SECOURS_OPENROUTER
# change le modèle ; « 0 » l'éteint. Le contradicteur ne prend jamais le même modèle que le principal retenu.
SECOURS_OPENROUTER = "openrouter/openai/gpt-oss-120b"

# 2026-12-10 (rappel décidé par l'auteur le 25/11 : les crédits Azure expirent vers le 14/12) : OVH AI Endpoints EN
# SECOURS, derrière les modèles de la variable du rôle (donc derrière Azure), quand la clé OVH_AI_ENDPOINTS_ACCESS_TOKEN
# est présente. La bascule se fait seule : le bot sonde chaque modèle de la suite et prend le premier qui répond.
# Contradicteur d'une autre famille que le principal (Mistral). ALPHABET_SECOURS_OVH_<RÔLE> change le modèle ; « 0 »
# l'éteint. Identifiants du catalogue OVH (relevé du 8/12/2026) ; un identifiant faux est simplement sauté à la sonde.
OVH_BASE = "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1"
SECOURS_OVH = {"principal": "ovh/gpt-oss-120b", "petit": "ovh/gpt-oss-120b",
               "contradicteur": "ovh/Mistral-Small-3.2-24B-Instruct-2506"}


# 2026-12-13 (demande de l'auteur, 5 h 41, urgent : la validation du compte OVH peut attendre lundi) : Claude Haiku 5.5
# par l'API Anthropic (crédits payés par l'auteur, secret ANTHROPIC_API_KEY) EN SECOURS TEMPORAIRE, derrière Azure et
# OVH, devant OpenRouter ; principal et petit rôle seulement (le contradicteur reste d'une autre famille).
# ALPHABET_SECOURS_ANTHROPIC change le modèle ; « 0 » l'éteint.
SECOURS_ANTHROPIC = "anthropic/claude-haiku-5-5"
# Prix officiel d'Anthropic (2026-12-13, docs : 0,10 $ et 0,50 $ par million de jetons d'entrée et de sortie, requêtes
# de moins de 100 000 jetons). Le litellm du serveur ne connaissait pas ce modèle et ne comptait pas sa dépense.
PRIX_HAIKU_5_5 = {"input_cost_per_token": 0.10e-6, "output_cost_per_token": 0.50e-6,
                  "litellm_provider": "anthropic", "mode": "chat", "max_input_tokens": 200000, "max_output_tokens": 64000}


def enregistrer_prix(litellm_mod=None) -> bool:
    """Inscrit le prix de Haiku 5.5 dans litellm s'il ne le connaît pas. Rend True si l'inscription a été faite."""
    try:
        lm = litellm_mod or __import__("litellm")
        if any(k in lm.model_cost for k in ("claude-haiku-5-5", "anthropic/claude-haiku-5-5")):
            return False
        lm.register_model({"claude-haiku-5-5": dict(PRIX_HAIKU_5_5), "anthropic/claude-haiku-5-5": dict(PRIX_HAIKU_5_5)})
        return True
    except Exception:
        return False


enregistrer_prix()


def suite_role(role: str, env=os.environ) -> list[str]:
    # 2026-12-04 : les modèles d'un fournisseur coupé (garde_fournisseurs) sont retirés de la suite, sans être sondés.
    s = [m for m in suite(env.get(ROLES[role])) if garde_fournisseurs.autorise(m, env)[0]]
    ovh = (env.get(f"ALPHABET_SECOURS_OVH_{role.upper()}") or SECOURS_OVH[role]).strip()
    # le rôle est configuré (même si tous ses modèles viennent d'être coupés par la garde, ex. plafond Mistral atteint)
    if (suite(env.get(ROLES[role])) and (env.get("OVH_AI_ENDPOINTS_ACCESS_TOKEN") or "").strip() and ovh != "0"
            and ovh not in s and garde_fournisseurs.autorise(ovh, env)[0]):
        s.append(ovh)
    anth = (env.get("ALPHABET_SECOURS_ANTHROPIC") or SECOURS_ANTHROPIC).strip()
    if (role in ("principal", "petit") and suite(env.get(ROLES[role])) and (env.get("ANTHROPIC_API_KEY") or "").strip()
            and anth != "0" and anth not in s and garde_fournisseurs.autorise(anth, env)[0]):
        s.append(anth)
    sec = (env.get("ALPHABET_SECOURS_OPENROUTER") or SECOURS_OPENROUTER).strip()
    if (s and env.get("OPENROUTER_API_KEY") and sec != "0" and sec not in s
            and garde_fournisseurs.autorise(sec, env)[0]):
        s.append(sec)
    return s


async def choisir(env=os.environ, appel=None, attendre=asyncio.sleep) -> tuple[dict, list[dict]]:
    """Premier modèle valide de chaque suite. Le petit rôle retombe sur le principal ; le contradicteur peut manquer.

    0.7.3 : si AUCUN modèle principal ne répond et que tous les échecs sont passagers (modèle saturé, quota par
    minute), la suite principale est ressayée après une attente (ALPHABET_SONDE_TOURS tours, 3 par défaut ; 60 s
    puis 120 s). Un échec durable (modèle inconnu, clé refusée) ne fait pas attendre."""
    choix, essais = {}, []
    tours = max(1, int(env.get("ALPHABET_SONDE_TOURS") or "3"))
    for role, var in ROLES.items():
        choix[role] = None
        for tour in range(tours if role == "principal" else 1):
            if tour:
                await attendre(60 * tour)
            ce_tour = []
            for m in suite_role(role, env):
                if role == "contradicteur" and m == choix.get("principal"):
                    continue   # un contradicteur identique au lecteur ne contredit rien
                r = await sonder(m, appel)
                r["role"] = role
                if tour:
                    r["tour"] = tour + 1
                essais.append(r)
                ce_tour.append(r)
                if r["json_ok"]:
                    choix[role] = m
                    break
            if choix[role] or not ce_tour or not all(passagere(r) for r in ce_tour):
                break
    if choix["petit"] is None:
        choix["petit"] = choix["principal"]
    return choix, essais


def appliquer(choix: dict, env=os.environ) -> None:
    """Remplace chaque suite par le modèle retenu, pour la configuration du bot ; « {petit} » dans
    ALPHABET_CHERCHEUR devient le petit modèle retenu (ex. « smart-searcher/{petit} »)."""
    # 0.7.4 : secours des rôles légers en cours de passage : le reste de la suite légère, puis le principal retenu.
    reste = [m for m in suite_role("petit", env) if m != choix.get("petit")]
    env["ALPHABET_PETIT_SECOURS"] = ",".join(dict.fromkeys(reste + [choix.get("principal") or ""]).keys()).strip(",")
    if choix.get("principal"):
        env["ALPHABET_LLM"] = choix["principal"]
    if choix.get("petit"):
        env["ALPHABET_PETIT_LLM"] = choix["petit"]
    env["ALPHABET_CONTRADICTEUR"] = choix.get("contradicteur") or ""
    if "{petit}" in env.get("ALPHABET_CHERCHEUR", "") and choix.get("petit"):
        env["ALPHABET_CHERCHEUR"] = env["ALPHABET_CHERCHEUR"].replace("{petit}", choix["petit"])
    env["ALPHABET_MODELES"] = json.dumps({**choix, "chercheur": env.get("ALPHABET_CHERCHEUR") or None},
                                         ensure_ascii=False)


def modeles_retenus(env=os.environ) -> dict | None:
    try:
        return json.loads(env["ALPHABET_MODELES"])
    except Exception:
        return None


if __name__ == "__main__":
    c, e = asyncio.run(choisir())
    print(json.dumps({"choix": c, "essais": e}, ensure_ascii=False, indent=2))

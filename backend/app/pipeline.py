"""Chaîne complète : extraction -> schéma -> garde-fous -> textes -> contrôle des textes.
Deux entrées possibles : quelques mots (run) ou une photo d'affiche / de menu / d'étiquette (run_photo)."""
import json
from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel, ValidationError

from .guardrails import (check_texts, dedupe, detect_misleading, enforce_no_invention)
from .llm import Image, LLMClient, LLMResult
from .prompts_loader import load_prompt
from .schemas import Alerte, GenerateRequest, Merchant, Offre, OffrePhoto, Textes

EXTRACT_PROMPT = "extract_v1"
EXTRACT_PHOTO_PROMPT = "extract_photo_v1"
TEXTS_PROMPT = "texts_v1"
PROMPT_VERSION = f"{EXTRACT_PROMPT}+{TEXTS_PROMPT}"
PROMPT_VERSION_PHOTO = f"{EXTRACT_PHOTO_PROMPT}+{TEXTS_PROMPT}"
WEEKDAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


class LLMOutputError(Exception):
    """Le modèle n'a pas renvoyé un JSON conforme au schéma, même après un nouvel essai."""


@dataclass
class PipelineResult:
    offre_brute: Offre          # sortie du modèle, avant garde-fous
    offre: Offre                # après garde-fous
    textes: Textes
    alertes: list[Alerte]
    latency_s: float
    cost_usd: float
    prompt_version: str
    texte_lu: str | None = None  # photo : texte lu sur l'image (référence des garde-fous)


def _extract_json(raw: str) -> str:
    start, end = raw.find("{"), raw.rfind("}")
    return raw[start: end + 1] if start != -1 and end != -1 else raw


def _call_json(llm, system: str, user: str, model_cls: type[BaseModel], image: Image | None = None):
    """Appelle le modèle et valide le schéma ; un seul nouvel essai en cas de JSON invalide."""
    total = [0.0, 0.0]
    last_err = ""
    extra = {"image": image} if image else {}
    for attempt in range(2):
        prompt_user = user if attempt == 0 else (
            user + "\n\nTa réponse précédente n'était pas un JSON valide au format demandé. "
                   "Réponds uniquement par le JSON.")
        r: LLMResult = llm.complete(system=system, user=prompt_user, **extra)
        total[0] += r.latency_s
        total[1] += r.cost_usd
        try:
            return model_cls.model_validate_json(_extract_json(r.text)), total[0], total[1]
        except ValidationError as e:
            last_err = str(e)[:300]
    raise LLMOutputError(f"Sortie du modèle invalide : {last_err}")


def _textes(llm, fiche: dict, offre: Offre):
    return _call_json(
        llm, load_prompt(TEXTS_PROMPT),
        json.dumps({"commerce": fiche, "offre": offre.model_dump(mode="json")}, ensure_ascii=False),
        Textes)


def run(req: GenerateRequest, llm=None, today: date | None = None) -> PipelineResult:
    llm = llm or LLMClient()
    today = today or date.today()
    fiche = req.merchant.model_dump()

    # 1. Extraction JSON + validation du schéma
    offre_brute, lat1, cost1 = _call_json(
        llm, load_prompt(EXTRACT_PROMPT),
        json.dumps({"date_du_jour": today.isoformat(), "jour_semaine": WEEKDAYS[today.weekday()],
                    "commerce": fiche, "demande": req.texte}, ensure_ascii=False),
        Offre)

    # 2. Garde-fous déterministes
    offre, alertes = enforce_no_invention(offre_brute, req.texte, today)
    alertes += detect_misleading(req.texte, offre)

    # 3. Textes FR / AR / derja, rédigés à partir de l'offre contrôlée (pas de la demande brute)
    textes, lat2, cost2 = _textes(llm, fiche, offre)
    alertes += check_texts(textes, offre, req.texte)

    return PipelineResult(offre_brute, offre, textes, dedupe(alertes), lat1 + lat2, cost1 + cost2, PROMPT_VERSION)


def run_photo(merchant: Merchant, image: Image, llm=None, today: date | None = None) -> PipelineResult:
    """Photo -> offre. Le modèle transcrit d'abord le texte de l'image (texte_lu) ; les garde-fous
    vérifient ensuite chaque prix / date / condition par rapport à CE texte lu, pas au dessin."""
    llm = llm or LLMClient()
    today = today or date.today()
    fiche = merchant.model_dump()

    lu, lat1, cost1 = _call_json(
        llm, load_prompt(EXTRACT_PHOTO_PROMPT),
        json.dumps({"date_du_jour": today.isoformat(), "jour_semaine": WEEKDAYS[today.weekday()],
                    "commerce": fiche}, ensure_ascii=False),
        OffrePhoto, image=image)
    texte_lu = (lu.texte_lu or "").strip()
    offre_brute = Offre.model_validate(lu.model_dump(exclude={"texte_lu"}))

    if not texte_lu:  # photo floue, vide ou sans texte : on ne devine rien
        vide = Offre(a_completer=["produits", "prix_ou_remise", "date_debut", "date_fin"])
        alerte = Alerte(code="photo_illisible", message="Aucun texte lisible sur la photo : rien n'a été deviné. "
                                                         "Reprenez la photo ou saisissez l'offre en quelques mots.")
        return PipelineResult(offre_brute, vide, Textes(), [alerte], lat1, cost1, PROMPT_VERSION_PHOTO, "")

    offre, alertes = enforce_no_invention(offre_brute, texte_lu, today)
    alertes += detect_misleading(texte_lu, offre)
    textes, lat2, cost2 = _textes(llm, fiche, offre)
    alertes += check_texts(textes, offre, texte_lu)
    return PipelineResult(offre_brute, offre, textes, dedupe(alertes), lat1 + lat2, cost1 + cost2,
                          PROMPT_VERSION_PHOTO, texte_lu)
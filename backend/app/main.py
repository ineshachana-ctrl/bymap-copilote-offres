from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from . import audit, config, pipeline
from .llm import LLMUnavailable
from .schemas import GenerateRequest, GenerateResponse, Merchant, Meta, ValidateRequest

app = FastAPI(title="Copilote d'offres ByMap")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp"}
PHOTO_MAX_BYTES = 5 * 1024 * 1024


@app.get("/health")
def health():
    return {"status": "ok", "provider": config.LLM_PROVIDER, "model": config.active_model()}


def _response(offer_id: int, res) -> GenerateResponse:
    return GenerateResponse(
        id=offer_id, offre=res.offre, textes=res.textes, alertes=res.alertes, texte_lu=res.texte_lu,
        meta=Meta(model=config.active_model(), prompt_version=res.prompt_version,
                  latency_s=round(res.latency_s, 2), cost_usd=round(res.cost_usd, 6)))


def _save(input_text, merchant, res) -> int:
    return audit.save_generated(
        input_text, merchant.model_dump(), res.prompt_version, config.active_model(),
        res.offre.model_dump(mode="json"), res.textes.model_dump(),
        [a.model_dump() for a in res.alertes], res.latency_s, res.cost_usd)


@app.post("/offers/generate", response_model=GenerateResponse)
def generate(req: GenerateRequest):
    try:
        res = pipeline.run(req)
    except pipeline.LLMOutputError as e:
        raise HTTPException(502, str(e))
    except LLMUnavailable as e:
        raise HTTPException(503, f"Modèle indisponible : {e}")
    return _response(_save(req.texte, req.merchant, res), res)


@app.post("/offers/generate-photo", response_model=GenerateResponse)
def generate_photo(nom: str = Form(...), categorie: str = Form(...), ville: str = Form(...),
                   photo: UploadFile = File(...)):
    """Extension photo -> offre : affiche, menu ou étiquette de prix (JPEG, PNG ou WebP, 5 Mo max)."""
    if photo.content_type not in PHOTO_TYPES:
        raise HTTPException(415, "Format d'image non pris en charge (JPEG, PNG ou WebP)")
    data = photo.file.read(PHOTO_MAX_BYTES + 1)
    if not data:
        raise HTTPException(400, "Fichier vide")
    if len(data) > PHOTO_MAX_BYTES:
        raise HTTPException(413, "Image trop lourde (5 Mo maximum)")
    merchant = Merchant(nom=nom, categorie=categorie, ville=ville)
    try:
        res = pipeline.run_photo(merchant, (data, photo.content_type))
    except pipeline.LLMOutputError as e:
        raise HTTPException(502, str(e))
    except LLMUnavailable as e:
        raise HTTPException(503, f"Modèle indisponible : {e}")
    return _response(_save(f"[photo] {res.texte_lu or 'texte illisible'}", merchant, res), res)


@app.post("/offers/{offer_id}/validate")
def validate(offer_id: int, req: ValidateRequest):
    # Rien n'est « publié » : on enregistre seulement la version validée par le commerçant.
    ok = audit.save_validated(offer_id, req.offre.model_dump(mode="json"), req.textes.model_dump())
    if not ok:
        raise HTTPException(404, "Offre introuvable")
    return {"id": offer_id, "status": "validée"}


@app.post("/offers/{offer_id}/publish")
def publish(offer_id: int):
    # Étape séparée, déclenchée par le commerçant : seule une offre déjà validée peut être publiée.
    res = audit.publish(offer_id)
    if res == "inconnue":
        raise HTTPException(404, "Offre introuvable")
    if res == "non_validee":
        raise HTTPException(409, "Offre non validée : validez-la avant de la publier")
    row = audit.get(offer_id)
    return {"id": offer_id, "status": row["status"], "published_at": row["published_at"]}


@app.get("/offers")
def history():
    return audit.list_all()


@app.get("/offers/{offer_id}")
def get_offer(offer_id: int):
    row = audit.get(offer_id)
    if not row:
        raise HTTPException(404, "Offre introuvable")
    return row
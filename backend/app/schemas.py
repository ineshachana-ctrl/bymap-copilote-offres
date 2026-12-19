"""Schémas Pydantic : l'offre structurée et les objets échangés avec le frontend."""
from datetime import date
from typing import Literal, Optional
from pydantic import BaseModel, Field


class Merchant(BaseModel):
    nom: str
    categorie: str
    ville: str


class Produit(BaseModel):
    nom: str
    quantite: Optional[float] = None


class PrixOuRemise(BaseModel):
    type: Optional[Literal["prix", "pourcentage", "bogo"]] = None
    valeur: Optional[float] = None


class Offre(BaseModel):
    titre: Optional[str] = None
    produits: list[Produit] = Field(default_factory=list)
    prix_ou_remise: PrixOuRemise = Field(default_factory=PrixOuRemise)
    date_debut: Optional[date] = None
    date_fin: Optional[date] = None
    conditions: list[str] = Field(default_factory=list)
    # Champs absents de la demande : jamais inventés, à compléter par le commerçant.
    a_completer: list[str] = Field(default_factory=list)


class OffrePhoto(Offre):
    # Transcription du texte vu sur l'image : sert de référence aux garde-fous.
    texte_lu: str = ""


class Textes(BaseModel):
    fr: str = ""
    ar: str = ""
    derja: str = ""


class Alerte(BaseModel):
    code: str                       # ex : "gratuit_avec_achat", "date_inventee"
    message: str
    extrait: Optional[str] = None   # passage concerné
    champ: Optional[str] = None     # champ de l'offre concerné


class Meta(BaseModel):
    model: str
    prompt_version: str
    latency_s: float
    cost_usd: float


class GenerateRequest(BaseModel):
    merchant: Merchant
    texte: str = Field(min_length=3)


class GenerateResponse(BaseModel):
    id: int
    offre: Offre
    textes: Textes
    alertes: list[Alerte]
    meta: Meta
    texte_lu: Optional[str] = None   # seulement pour une photo


class ValidateRequest(BaseModel):
    offre: Offre
    textes: Textes

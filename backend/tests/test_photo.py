"""Extension photo -> offre, testée sans appeler le vrai modèle (réponses du modèle scriptées)."""
import io
import json
import os
from datetime import date

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import audit, config, main, pipeline
from app.llm import LLMResult, LLMUnavailable
from app.schemas import Merchant
from eval import run_photos

TODAY = date(2026, 12, 21)
M = Merchant(nom="Café Lila", categorie="café", ville="Tunis")
IMAGE = (b"\x89PNG-fake", "image/png")
TEXTES = {"fr": "Votre café crème à prix doux", "ar": "قهوتكم بسعر مناسب", "derja": "قهوتك بسوم مناسب"}


class ScriptedLLM:
    """Rend les réponses dans l'ordre et garde l'image reçue à chaque appel."""

    def __init__(self, *outs):
        self.outs = list(outs)
        self.images = []

    def complete(self, system, user, max_tokens=1500, image=None):
        self.images.append(image)
        out = self.outs.pop(0)
        if isinstance(out, Exception):
            raise out
        return LLMResult(out if isinstance(out, str) else json.dumps(out, ensure_ascii=False), 100, 50, 0.1)


def extraction(texte_lu, **kw):
    base = {"texte_lu": texte_lu, "titre": None, "produits": [], "prix_ou_remise": {"type": None, "valeur": None},
            "date_debut": None, "date_fin": None, "conditions": [], "a_completer": []}
    base.update(kw)
    return base


def codes(res):
    return {a.code for a in res.alertes}


def test_le_prix_ecrit_sur_la_photo_est_garde():
    llm = ScriptedLLM(extraction("Café crème 2,500 DT", produits=[{"nom": "café crème"}],
                                 prix_ou_remise={"type": "prix", "valeur": 2.5}), TEXTES)
    res = pipeline.run_photo(M, IMAGE, llm=llm, today=TODAY)
    assert res.offre.prix_ou_remise.valeur == 2.5
    assert res.texte_lu == "Café crème 2,500 DT"
    assert "valeur_inventee" not in codes(res)
    assert llm.images == [IMAGE, None]  # l'image n'est envoyée qu'à l'extraction


def test_prix_et_date_inventes_sont_retires():
    llm = ScriptedLLM(extraction("SOLDES D'HIVER sur toute la collection",
                                 prix_ou_remise={"type": "prix", "valeur": 30}, date_fin="2026-12-31"), TEXTES)
    res = pipeline.run_photo(M, IMAGE, llm=llm, today=TODAY)
    assert res.offre_brute.prix_ou_remise.valeur == 30          # le modèle a inventé
    assert res.offre.prix_ou_remise.valeur is None               # le garde-fou l'a retiré
    assert res.offre.date_fin is None
    assert {"valeur_inventee", "date_inventee"} <= codes(res)
    assert {"prix_ou_remise", "date_fin"} <= set(res.offre.a_completer)


def test_photo_illisible_ne_devine_rien():
    llm = ScriptedLLM(extraction(""))
    res = pipeline.run_photo(M, IMAGE, llm=llm, today=TODAY)
    assert "photo_illisible" in codes(res)
    assert len(llm.images) == 1                                  # pas de génération de textes
    assert res.textes.fr == "" and res.offre.prix_ou_remise.valeur is None
    assert "prix_ou_remise" in res.offre.a_completer


def test_formulation_trompeuse_lue_sur_une_affiche():
    llm = ScriptedLLM(extraction("BURGER GRATUIT pour tout menu acheté", produits=[{"nom": "burger"}]), TEXTES)
    res = pipeline.run_photo(M, IMAGE, llm=llm, today=TODAY)
    assert "gratuit_avec_achat" in codes(res)


def test_json_invalide_deux_fois_leve_une_erreur():
    with pytest.raises(pipeline.LLMOutputError):
        pipeline.run_photo(M, IMAGE, llm=ScriptedLLM("pas du json", "toujours pas"), today=TODAY)


# ---- API -------------------------------------------------------------------------------------

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    return TestClient(main.app)


FORM = {"nom": "Café Lila", "categorie": "café", "ville": "Tunis"}


def test_api_photo_complete_et_journalisee(client, monkeypatch):
    llm = ScriptedLLM(extraction("Café crème 2,500 DT", produits=[{"nom": "café crème"}],
                                 prix_ou_remise={"type": "prix", "valeur": 2.5}), TEXTES)
    monkeypatch.setattr(pipeline, "LLMClient", lambda: llm)
    r = client.post("/offers/generate-photo", data=FORM, files={"photo": ("p.png", b"\x89PNGdata", "image/png")})
    assert r.status_code == 200
    j = r.json()
    assert j["texte_lu"] == "Café crème 2,500 DT"
    assert j["offre"]["prix_ou_remise"]["valeur"] == 2.5
    assert j["meta"]["prompt_version"].startswith("extract_photo_v1")
    assert audit.get(j["id"])["input_text"].startswith("[photo]")
    # même parcours ensuite : validation puis publication
    assert client.post(f"/offers/{j['id']}/validate", json={"offre": j["offre"], "textes": j["textes"]}).status_code == 200
    assert client.post(f"/offers/{j['id']}/publish").json()["status"] == "publiée"


def test_api_refuse_un_fichier_qui_n_est_pas_une_image(client):
    r = client.post("/offers/generate-photo", data=FORM, files={"photo": ("a.txt", b"bonjour", "text/plain")})
    assert r.status_code == 415


def test_api_refuse_une_image_trop_lourde(client):
    big = b"0" * (main.PHOTO_MAX_BYTES + 1)
    r = client.post("/offers/generate-photo", data=FORM, files={"photo": ("g.png", big, "image/png")})
    assert r.status_code == 413


def test_api_refuse_un_fichier_vide(client):
    r = client.post("/offers/generate-photo", data=FORM, files={"photo": ("v.png", b"", "image/png")})
    assert r.status_code == 400


def test_api_modele_indisponible_donne_503(client, monkeypatch):
    llm = ScriptedLLM(LLMUnavailable("crédits insuffisants"))
    monkeypatch.setattr(pipeline, "LLMClient", lambda: llm)
    r = client.post("/offers/generate-photo", data=FORM, files={"photo": ("p.png", b"\x89PNGdata", "image/png")})
    assert r.status_code == 503 and "indisponible" in r.json()["detail"]


# ---- jeu d'images d'évaluation ------------------------------------------------------------------

def test_jeu_d_images_complet_et_lisible():
    assert run_photos.check_dataset() == []
    photos = run_photos.load_photos()["images"]
    assert len(photos) >= 8
    for im in photos:
        path = os.path.join(os.path.dirname(run_photos.__file__), "photos", im["fichier"])
        with Image.open(path) as img:
            assert img.size[0] >= 400
    ids = {im["id"] for im in photos}
    assert len(ids) == len(photos)
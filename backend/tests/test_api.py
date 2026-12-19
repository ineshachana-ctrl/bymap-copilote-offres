"""Test du parcours complet sans appeler le vrai modèle (LLM simulé)."""
import json

from fastapi.testclient import TestClient

from app import audit, config, main, pipeline
from app.llm import LLMResult


class FakeLLM:
    def __init__(self):
        self.calls = 0

    def complete(self, system, user, max_tokens=1500, image=None):
        self.calls += 1
        if self.calls % 2 == 1:  # extraction
            out = {"titre": "Pizza thon : 2 achetées, 1 offerte", "produits": [{"nom": "pizza thon", "quantite": None}],
                   "prix_ou_remise": {"type": "bogo", "valeur": None}, "date_debut": None, "date_fin": None,
                   "conditions": ["achat de 2 pizzas"], "a_completer": ["date_debut", "date_fin"]}
        else:  # textes
            out = {"fr": "2 achetées, la 3ème offerte", "ar": "اشتروا بيتزتين والثالثة هدية", "derja": "شري زوز والتالتة هدية"}
        return LLMResult(json.dumps(out, ensure_ascii=False), 100, 50, 0.1)


def test_parcours_generation_puis_validation(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    fake = FakeLLM()
    monkeypatch.setattr(pipeline, "LLMClient", lambda: fake)
    client = TestClient(main.app)

    body = {"merchant": {"nom": "Pizzeria", "categorie": "pizzeria", "ville": "Sidi Bouzid"},
            "texte": "pizza thon 2 achetées 1 offerte ce week-end"}
    r = client.post("/offers/generate", json=body)
    assert r.status_code == 200
    data = r.json()
    assert data["offre"]["date_fin"] is None
    assert "date_fin" in data["offre"]["a_completer"]

    # Rien n'est validé tant que le commerçant n'a pas validé
    assert audit.get(data["id"])["status"] == "brouillon"

    v = client.post(f"/offers/{data['id']}/validate", json={"offre": data["offre"], "textes": data["textes"]})
    assert v.status_code == 200
    row = audit.get(data["id"])
    assert row["status"] == "validée"
    assert row["generated_json"] and row["validated_json"]


def test_validation_offre_inconnue(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t2.db"))
    client = TestClient(main.app)
    offre = {"titre": None, "produits": [], "prix_ou_remise": {}, "conditions": [], "a_completer": []}
    r = client.post("/offers/999/validate", json={"offre": offre, "textes": {"fr": "", "ar": "", "derja": ""}})
    assert r.status_code == 404

def test_publication_seulement_apres_validation(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(pipeline, "LLMClient", lambda: FakeLLM())
    client = TestClient(main.app)
    body = {"merchant": {"nom": "Pizzeria", "categorie": "pizzeria", "ville": "Sidi Bouzid"},
            "texte": "pizza thon 2 achetées 1 offerte ce week-end"}
    data = client.post("/offers/generate", json=body).json()

    # Brouillon : la publication est refusée (409), le statut ne change pas.
    r = client.post(f"/offers/{data['id']}/publish")
    assert r.status_code == 409
    assert audit.get(data["id"])["status"] == "brouillon"

    client.post(f"/offers/{data['id']}/validate", json={"offre": data["offre"], "textes": data["textes"]})
    r = client.post(f"/offers/{data['id']}/publish")
    assert r.status_code == 200 and r.json()["status"] == "publiée"
    first = r.json()["published_at"]
    assert first

    # Idempotent : republier ne change pas la date d'origine.
    again = client.post(f"/offers/{data['id']}/publish").json()
    assert again["published_at"] == first

    assert client.post("/offers/999999/publish").status_code == 404

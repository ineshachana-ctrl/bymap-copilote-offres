"""Serveur de démonstration des tests Postman SANS appel au vrai modèle.

    python -m tests.fake_server        # http://localhost:8000

Le modèle est simulé : ce serveur sert uniquement à vérifier la collection Postman et le
parcours HTTP (schéma, garde-fous, validation, journal). Il ne sert PAS à l'évaluation.
Le LLM simulé « invente » volontairement un prix et des dates sur certaines demandes,
pour montrer que les garde-fous les remettent à « à compléter ».
"""
import json
import os
import tempfile
from datetime import date

import uvicorn

from app import config, pipeline
from app.llm import LLMResult

config.DB_PATH = os.path.join(tempfile.mkdtemp(), "demo.db")


class DemoLLM:
    def complete(self, system, user, max_tokens=1500, image=None):
        data = json.loads(user)
        if image is not None:   # extension photo : le « modèle » lit une étiquette et invente une date de fin
            lu = {"texte_lu": "Café crème 2,500 DT", "titre": None, "produits": [{"nom": "café crème", "quantite": None}],
                  "prix_ou_remise": {"type": "prix", "valeur": 2.5}, "date_debut": None, "date_fin": "2026-12-31",
                  "conditions": [], "a_completer": []}
            return LLMResult(json.dumps(lu, ensure_ascii=False), 300, 80, 0.4)
        if "demande" in data:   # étape d'extraction
            txt = data["demande"].lower()
            offre = {"titre": None, "produits": [{"nom": "pizza thon", "quantite": None}],
                     "prix_ou_remise": {"type": "bogo", "valeur": None}, "date_debut": None,
                     "date_fin": None, "conditions": ["achat de 2 pizzas"], "a_completer": []}
            if "yaourt" in txt:  # le « modèle » invente un prix et des dates
                offre.update(produits=[{"nom": "yaourts", "quantite": None}], conditions=["valable sur place"],
                             prix_ou_remise={"type": "prix", "valeur": 3.5},
                             date_debut=date.today().isoformat(), date_fin="2026-12-31")
            elif "gâteau" in txt or "gateau" in txt:
                offre.update(produits=[{"nom": "gâteau au chocolat", "quantite": 2}], conditions=["achat de 2 gâteaux"])
            elif "moins cher" in txt:
                offre.update(produits=[{"nom": "sandwichs", "quantite": None}], prix_ou_remise={"type": None, "valeur": None},
                             conditions=[])
            out = offre
        else:                    # rédaction des textes
            out = {"fr": "2 pizzas thon achetées, la 3ème vous est offerte !",
                   "ar": "اشتروا بيتزتين والثالثة هدية منّا", "derja": "شري زوز بيتزا والتالتة هدية منّا"}
        return LLMResult(json.dumps(out, ensure_ascii=False), 100, 60, 0.05)


pipeline.LLMClient = DemoLLM

if __name__ == "__main__":
    from app.main import app
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8000")))

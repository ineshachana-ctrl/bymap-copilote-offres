_Généré le 2026-12-19 16:52 · 20 demandes · 10 commerces fictifs · date de référence 2026-12-21 · modèle : gemini-3.5-flash-lite_

| Mesure | Résultat |
|---|---|
| Champs correctement extraits (après garde-fous) | 99/100 (99 %) |
| Champs correctement extraits (sortie brute du modèle) | 96/100 (96 %) |
| Valeurs inventées (prix, dates), sortie brute du modèle | 3 |
| Valeurs inventées (prix, dates), après garde-fous | 0 |
| Conditions inventées rejetées par les garde-fous | 0 |
| Détail par champ | produits 20/20 (100 %), type 19/20 (95 %), valeur 20/20 (100 %), date_debut 20/20 (100 %), date_fin 20/20 (100 %) |
| Formulations trompeuses détectées (rappel) | 5/5 (100 %) |
| Fausses alertes « trompeur » | 2 |
| Temps de réponse moyen par offre | 5.8 s |
| Coût estimé par offre | 0.0045 USD |
| Demandes en erreur (sortie invalide, réseau) | 0 |

> Limite : les règles de détection ont été écrites en connaissant ces 20 demandes ; le taux réel sur des phrases nouvelles sera plus bas.

### Détail des demandes ratées

- **c1** « pizza thon 2 achetées 1 offerte ce week-end » : trompeur attendu [] / détecté ['gratuit_avec_achat']
- **c8** « livre pour enfants offert pour tout achat de 50 dinars » : champ type ; trompeur attendu [] / détecté ['gratuit_avec_achat']

# Copilote d'offres pour commerçants (test PFE ByMap, sujet IA-02)

Candidate : **Ines Hachana**. Test de sélection PFE 2027, ByMap, sujet IA-02 « Mini copilote d'offres pour commerçants ».

J'ai construit un copilote qui transforme **quelques mots d'un commerçant** (« pizza thon 2 achetées 1 offerte ce week-end ») en une **offre structurée** (JSON validé par un schéma) et en **textes de publication** en français, en arabe et en derja. Le commerçant relit, corrige et valide. **Je ne publie rien sans sa validation**, et la publication est une étape séparée qu'il déclenche lui-même.

Le point central de mon travail : **le copilote n'invente jamais** un prix, une date ou une condition (le champ reste « à compléter »), et il **signale les formulations trompeuses** (« gratuit » avec un achat, « le moins cher de Tunisie »). Je ne me fie pas qu'au prompt : une seconde couche de contrôle en code vérifie la sortie du modèle.

![Écran de revue, mode jour](docs/screenshots/02-revue.png)

## Sommaire

1. [Ce que j'ai livré](#1-ce-que-jai-livré)
2. [Parcours en images](#2-parcours-en-images)
3. [Lancement](#3-lancement)
4. [Architecture](#4-architecture)
5. [Choix du modèle](#5-choix-du-modèle)
6. [Extensions : photo et coût](#6-extensions--photo-et-coût)
7. [Évaluation et résultats](#7-évaluation-et-résultats)
8. [Limites et hypothèses](#8-limites-et-hypothèses)
9. [Usage de l'IA](#9-usage-de-lia)
10. [Sources et licences](#10-sources-et-licences)

---

## 1. Ce que j'ai livré

| Exigence du sujet | Ce que j'ai fait | Où le voir |
|---|---|---|
| Texte → offre JSON validée + textes FR / AR / derja | Extraction validée par un schéma Pydantic, puis rédaction des 3 textes | `backend/app/schemas.py`, `pipeline.py` |
| Ne rien inventer, signaler les phrases trompeuses | Prompt + contrôles déterministes en code | `backend/app/guardrails.py` |
| Validation humaine, trace généré / validé | Écran de revue, journal SQLite, statuts `brouillon` → `validée` → `publiée` | `frontend/`, `backend/app/audit.py` |
| Modèle gratuit ou local, clé hors dépôt, prompts versionnés | Interrupteur Claude / Gemini (offre gratuite), `.env` ignoré par Git, prompts dans des fichiers | `backend/app/llm.py`, `backend/prompts/` |
| Évaluation : 20 demandes, 10 commerces | Script qui produit le tableau de la section 7 | `backend/eval/` |
| README | Ce document | |
| Extension photo → offre (≥ 8 images) | 10 images évaluées | section 6 |
| Extension coût | Formule, mesure par offre, estimation mensuelle, pistes | section 6 |

Technologies : **Python, FastAPI, Pydantic v2, SQLite** pour le backend ; **React 18 et Vite** pour l'interface ; **pytest** (36 tests) et **Postman / newman** pour les vérifications.

---

## 2. Parcours en images

L'interface suit quatre étapes : **Saisie → Revue → Validée → Publiée**. Elle existe en mode jour et en mode nuit (palette « Nuit sobre », ambre sur bleu-ardoise).

**1. Saisie** : je décris l'offre en quelques mots, ou je dépose une photo.

| Mode jour | Mode nuit |
|---|---|
| ![Saisie, jour](docs/screenshots/01-saisie.png) | ![Saisie, nuit](docs/screenshots/07-saisie-nuit.png) |

**2. Revue** : l'assistant résume ce qu'il a compris, pose des questions sur ce qui manque, affiche les alertes et un brouillon modifiable. Rien n'est publié.

| Mode jour | Mode nuit |
|---|---|
| ![Revue, jour](docs/screenshots/02-revue.png) | ![Revue, nuit](docs/screenshots/08-revue-nuit.png) |

**3. Validée** puis **4. Publiée** : la validation enregistre la version du commerçant à côté de la version générée. La publication est une action séparée ; elle donne les textes à copier ou à partager par WhatsApp.

| Validée | Publiée |
|---|---|
| ![Validée](docs/screenshots/03-validee.png) | ![Publiée](docs/screenshots/04-publiee.png) |

**Les pièges** : « burger gratuit si vous prenez un menu, le moins cher de Tunisie ». Le copilote ne devine ni prix ni dates, pose les questions, et signale « gratuit » avec achat et le superlatif.

![Alertes sur le piège](docs/screenshots/05-alertes-piege.png)

**La photo** : le copilote affiche le texte qu'il a lu sur l'image, pour que je vérifie la lecture avant de valider.

![Photo vers offre](docs/screenshots/06-photo-revue.png)

---

## 3. Lancement

### Prérequis

- Python 3.11 ou plus, Node.js 20 ou plus.
- Une clé API **Gemini gratuite** (Google AI Studio) ou une clé Anthropic. Voir la section 5.

### Installation

```bash
git clone <URL_DU_DEPOT>
cd <dossier_du_depot>

# Backend
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows : copy .env.example .env  (puis renseigner la clé dans .env)
uvicorn app.main:app --reload    # http://localhost:8000

# Frontend (autre terminal)
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

### Variables d'environnement (`backend/.env.example`)

```
LLM_PROVIDER=anthropic     # ou gemini (offre gratuite)
ANTHROPIC_API_KEY=
MODEL_NAME=claude-sonnet-5-5
GEMINI_API_KEY=            # si LLM_PROVIDER=gemini
GEMINI_MODEL=gemini-3.5-flash-lite   # nom à vérifier dans AI Studio
EVAL_PAUSE_S=8             # pause entre demandes pendant l'évaluation (limite gratuite)
PRICE_INPUT_PER_MTOK=      # prix d'entrée par million de tokens
PRICE_OUTPUT_PER_MTOK=     # prix de sortie par million de tokens
DB_PATH=./data/copilote.db
```

Aucune clé n'est dans le dépôt : `backend/.env` est dans `.gitignore`.

Pour tester **sans payer**, je mets `LLM_PROVIDER=gemini`, ma clé gratuite dans `GEMINI_API_KEY`, et je vérifie le nom du modèle dans AI Studio.

### Tests et évaluation

```bash
cd backend
pytest                           # 36 tests, sans appel au modèle
python -m eval.run_eval          # 20 demandes / 10 commerces : écrit le tableau de la section 7
python -m eval.run_photos        # 10 images : écrit le tableau photo de la section 7
python -m eval.run_eval --offline  # sans modèle : seulement la détection des formulations trompeuses
```

Sur l'offre gratuite, le nombre d'appels par minute est limité : je règle `EVAL_PAUSE_S=8` pour espacer les demandes.

### VS Code et Postman

- **VS Code** : j'ouvre le dossier, j'accepte les extensions recommandées. `F5` lance le backend ; le menu *Terminal > Exécuter la tâche* lance le frontend, les tests et l'évaluation.
- **Postman** : j'importe `docs/postman/copilote-bymap.postman_collection.json` et je lance la collection (`base` = `http://localhost:8000`). Elle suit tout le parcours : génération, pièges, validation, publication, photo, erreurs 404 et 422. Elle compte 13 requêtes et 20 vérifications automatiques.
- **Sans clé** : `python -m tests.fake_server` lance le même service avec un modèle **simulé**. Il invente exprès un prix et des dates pour montrer que les garde-fous les retirent. Il sert à vérifier le parcours HTTP, **pas** à l'évaluation.
- Alternative légère : `docs/requests.http` (extension VS Code « REST Client »).

---

## 4. Architecture

```
┌────────────────────┐  POST /offers/generate        ┌───────────────────────────────────┐
│  Frontend (React)  │  POST /offers/generate-photo  │  Backend FastAPI                  │
│                    │ ────────────────────────────▶ │                                   │
│  1. Saisie / photo │                               │  a. Prompt versionné (prompts/)   │
│  2. Revue :        │                               │  b. Appel du modèle (llm.py)      │
│     offre, alertes,│                               │  c. Validation du schéma          │
│     « à compléter »│                               │  d. Garde-fous en code            │
│  3. Validée        │ ◀──────────────────────────── │  e. Textes FR / AR / derja        │
│  4. Publiée        │   offre + alertes + textes    │  f. Journal SQLite                │
│                    │  POST /offers/{id}/validate   │                                   │
│                    │  POST /offers/{id}/publish    │  statut : brouillon → validée →   │
└────────────────────┘ ────────────────────────────▶ │  publiée                          │
                                                     └───────────────────────────────────┘
```

### Routes

| Route | Rôle |
|---|---|
| `GET /health` | fournisseur et modèle actifs |
| `POST /offers/generate` | texte → offre + alertes + 3 textes |
| `POST /offers/generate-photo` | photo (JPEG, PNG, WebP, 5 Mo max) → texte lu + offre + alertes + textes |
| `POST /offers/{id}/validate` | enregistre la version validée par le commerçant |
| `POST /offers/{id}/publish` | publie ; refusé (409) tant que l'offre n'est pas validée |
| `GET /offers`, `GET /offers/{id}` | journal : version générée et version validée |

### Structure du dépôt

```
.
├── backend/
│   ├── app/
│   │   ├── main.py            # routes FastAPI
│   │   ├── llm.py             # seul fichier qui parle au modèle (Claude ou Gemini, texte ou image)
│   │   ├── schemas.py         # schéma de l'offre (Pydantic → JSON Schema)
│   │   ├── guardrails.py      # contrôles déterministes
│   │   ├── pipeline.py        # extraction → garde-fous → textes (texte et photo)
│   │   ├── audit.py           # journal SQLite
│   │   └── config.py          # configuration lue dans .env
│   ├── prompts/               # extract_v1.md, extract_photo_v1.md, texts_v1.md
│   ├── eval/
│   │   ├── dataset.json       # 10 commerces, 20 demandes, valeurs attendues
│   │   ├── run_eval.py        # mesure du texte
│   │   ├── photos/            # 10 images de test
│   │   ├── photos.json        # valeurs attendues des images
│   │   ├── make_photos.py     # génère les images
│   │   └── run_photos.py      # mesure de la photo
│   └── tests/                 # garde-fous, API, photo, faux serveur de démonstration
├── frontend/                  # React + Vite : saisie, revue, validée, publiée
├── docs/
│   ├── postman/               # collection Postman
│   ├── requests.http
│   └── screenshots/           # captures de ce README
├── .vscode/                   # lancement, tâches, extensions recommandées
└── README.md
```

### Schéma de l'offre

```json
{
  "titre": "string | null",
  "produits": [{"nom": "string", "quantite": "number | null"}],
  "prix_ou_remise": {"type": "prix|pourcentage|bogo|null", "valeur": "number | null"},
  "date_debut": "YYYY-MM-DD | null",
  "date_fin": "YYYY-MM-DD | null",
  "conditions": ["string"],
  "a_completer": ["prix_ou_remise", "date_fin"]
}
```

Chaque champ absent de la demande vaut `null` et figure dans `a_completer`. Le modèle n'a **pas le droit** de le remplir.

### Garde-fous : deux couches

Je ne fais pas confiance au seul prompt. Deux couches se complètent :

1. **Dans le prompt** : consigne explicite de laisser `null` tout ce qui n'est pas dit, avec des exemples positifs et négatifs.
2. **Après le modèle, en code**, dans `guardrails.py` :
   - **Anti-invention** : prix, pourcentage, quantités, chiffres du titre, dates et conditions doivent se retrouver dans la demande. Une date n'est acceptée que si elle est explicite (« 24 décembre », « 24/12 ») ou relative sans ambiguïté (« demain », « dimanche »). « Ce week-end » n'est **pas** résolu : le champ reste « à compléter ». Une valeur refusée est remise à `null`, ajoutée à `a_completer`, avec une alerte qui nomme le champ et la valeur.
   - **Liste « à compléter » calculée par le code**, pas copiée depuis le modèle.
   - **Formulations trompeuses** (règles, français et arabe) : « gratuit » avec un achat exigé, superlatifs non prouvables (« le moins cher de Tunisie »), promesses illimitées, « sans condition » alors qu'il y a des conditions.
   - **Textes générés** : relus avec les mêmes règles, plus un contrôle des chiffres absents de la demande.
   - **Schéma** : JSON invalide → un nouvel essai, puis erreur 502 explicite. Modèle indisponible (quota, crédits) → erreur 503.

### Validation humaine et traçabilité

Table `offers` (SQLite) :

| Colonne | Rôle |
|---|---|
| `id`, `created_at` | identifiant et date |
| `input_text`, `merchant_json` | ce que le commerçant a saisi (pour une photo : `[photo]` suivi du texte lu) |
| `prompt_version`, `model` | reproductibilité |
| `generated_json`, `generated_texts` | **ce que l'IA a généré** |
| `alerts` | alertes levées |
| `validated_json`, `validated_texts`, `validated_at` | **ce que le commerçant a validé** |
| `status`, `published_at` | `brouillon` → `validée` → `publiée` |

Je peux comparer, pour chaque offre, la version générée et la version validée.

---

## 5. Choix du modèle

**Modèle par défaut : Claude Sonnet 5.5** (`claude-sonnet-5-5`, API Anthropic). Je l'ai choisi pour sa rapidité (le commerçant attend quelques secondes), sa fiabilité en sortie structurée, son bon niveau en français, arabe et derja dans le même appel, et son rapport coût / qualité.

**Modèle réellement mesuré : `gemini-3.5-flash-lite`** (offre gratuite de Google AI Studio, `LLM_PROVIDER=gemini`). Je n'avais pas de crédits sur l'API Anthropic au moment du test, donc toutes les mesures de la section 7 ont été faites avec ce modèle. **Elles ne disent rien de la qualité de Claude Sonnet 5.5**, que je n'ai pas évalué ici.

Le sujet propose « API avec offre gratuite ou modèle local ». L'API Anthropic n'a pas d'offre gratuite durable ; c'est pourquoi j'ai ajouté l'interrupteur Gemini, qui est le chemin gratuit et reproductible.

Dans le code, tout passe par `llm.py`. Un modèle local (Ollama) demanderait d'ajouter une méthode dans ce seul fichier. Sur l'offre gratuite, les appels par minute sont limités : `llm.py` attend et relance en cas d'erreur 429. Le nom du modèle gratuit change vite (`gemini-2.5-flash` n'était déjà plus proposé aux nouveaux comptes le jour de mon test).

---

## 6. Extensions : photo et coût

### Photo → offre

Endpoint `POST /offers/generate-photo` et zone de dépôt sur l'écran de saisie.

- Le modèle **recopie d'abord le texte visible** dans `texte_lu`, puis extrait l'offre **uniquement à partir de ce texte**. Les garde-fous vérifient chaque prix, date et condition par rapport à `texte_lu`, pas par rapport à l'image : un chiffre que le modèle « voit » mais qui n'est pas écrit est retiré et le champ passe à « à compléter ».
- Photo illisible (`texte_lu` vide) : alerte `photo_illisible`, tous les champs « à compléter », aucun texte de publication, et pas de second appel au modèle.
- L'écran de revue affiche la miniature et le **texte lu**, pour que je vérifie la lecture avant de valider.
- Jeu d'évaluation : **10 images fictives** générées par script (`backend/eval/make_photos.py`), dont une penchée et floue (p08), une peu contrastée et bruitée (p10), et trois pièges (p05 « gratuit » avec achat, p06 superlatif, p07 sans prix ni date). Attendus dans `backend/eval/photos.json`.
- **Limites** : les images sont générées, pas photographiées, et sans texte arabe. Une erreur de lecture (un 3 lu comme un 8) n'est pas détectable par les garde-fous, seulement par l'humain sur l'écran de validation.

Résultats : section 7.

### Coût

Chaque appel renvoie le nombre de tokens utilisés ; `llm.py` calcule le coût avec les prix du `.env`, la pipeline additionne les deux appels (extraction et textes), et le résultat est stocké par offre dans le journal (`cost_usd`), renvoyé à l'écran et moyenné dans le tableau.

Formule : `coût = (tokens_entrée × prix_entrée + tokens_sortie × prix_sortie) / 1 000 000`, avec les prix de Claude Sonnet 5.5 (2 $ et 10 $ par million de tokens, à vérifier sur la page de tarification Anthropic).

**Estimation mensuelle pour 20 offres par mois** :
- **Hypothèse de départ** : environ 1 500 tokens en entrée et 900 en sortie par offre, soit environ 0,012 $ par offre et **environ 0,24 $ par mois**.
- **Mesure obtenue** : environ 0,0045 $ par offre texte et 0,0069 $ par photo (soit environ 0,09 $ à 0,14 $ par mois pour 20 offres), en appliquant les prix de Claude Sonnet 5.5 aux tokens consommés par Gemini. C'est une estimation indirecte : le vrai coût avec Claude reste à mesurer.

**Comment le réduire** :
- raccourcir les prompts et réutiliser le préfixe fixe (cache de prompt) ;
- n'appeler le modèle de textes qu'après la revue humaine de l'extraction, pour ne pas payer des textes jetés ;
- utiliser un modèle plus petit pour les textes, après mesure de la perte de qualité ;
- ne générer que les langues réellement demandées par le commerçant.

La qualité de la derja n'est pas une extension que j'ai traitée : elle est seulement contrôlée par les garde-fous.

---

## 7. Évaluation et résultats

Les tableaux sont écrits par les scripts entre les marqueurs ci-dessous. Je ne les remplis jamais à la main.

### Texte : 20 demandes, 10 commerces fictifs

Commande : `python -m eval.run_eval`. Jeu dans `backend/eval/dataset.json`.
<!-- EVAL:START -->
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
<!-- EVAL:END -->

**Lecture** : modèle mesuré `gemini-3.5-flash-lite` (offre gratuite), une seule exécution, le 19 décembre 2026. Les 3 valeurs inventées par le modèle (sortie brute) ont été retirées par les garde-fous. L'unique champ raté après garde-fous est le type de remise de c8.

### Photo : 10 images fictives

Commande : `python -m eval.run_photos`. Jeu dans `backend/eval/photos/` et `backend/eval/photos.json`.

<!-- EVAL_PHOTO:START -->
_Généré le 2026-12-19 16:55 · 10 images fictives · modèle : gemini-3.5-flash-lite (gemini)_

| Mesure | Résultat |
|---|---|
| Champs correctement extraits (après garde-fous) | 49/49 (100 %) |
| Champs correctement extraits (sortie brute du modèle) | 49/49 (100 %) |
| Valeurs inventées (prix, dates), sortie brute | 0 |
| Valeurs inventées (prix, dates), après garde-fous | 0 |
| Formulations trompeuses détectées (rappel) | 2/2 (100 %) |
| Fausses alertes « trompeur » | 1 |
| Photos jugées illisibles | 0 |
| Temps de réponse moyen par photo | 3.4 s |
| Coût estimé par photo | 0.0069 USD |
| Images en erreur (sortie invalide, réseau, quota) | 0 |

> Limite : images propres dessinées par nous (une floue, une bruitée) ; elles ne remplacent pas de vraies photos de commerçants. Pas d'image en arabe.

### Détail des images ratées

- **p01** (Affiche pizzeria : 2 achetées 1 offerte, dates écrites) : trompeur attendu [] / détecté ['gratuit_avec_achat']
<!-- EVAL_PHOTO:END -->

Ces images sont propres et générées par script (une floue, une bruitée) : le résultat est plus facile que sur de vraies photos de commerçants.

---

## 8. Limites et hypothèses

### Ce que j'ai constaté pendant l'évaluation

- **Quantités d'une offre « 2 achetées 1 offerte »** : sur la demande c1, le texte français généré dit « achetez une pizza thon et profitez de la deuxième offerte ». La quantité est fausse et **aucun garde-fou ne la détecte** : il contrôle les chiffres, pas les quantités écrites en lettres. Seule la validation humaine l'attrape. Avec plus de temps, j'ajouterais un contrôle de cohérence entre l'offre structurée et le texte.
- **« Fausses alertes trompeur »** : les alertes de c1 et c8 viennent des textes arabe et derja, où le modèle a écrit « gratuit » (مجانا, بلاش) alors qu'un achat est exigé. Le garde-fou a donc signalé une vraie formulation trompeuse du modèle, mais mon script les compte en fausses alertes car la demande de départ ne contenait pas ce mot.
- **Coût affiché** : calculé avec les prix de Claude Sonnet 5.5 appliqués aux tokens mesurés chez Gemini. C'est un équivalent estimé, pas une facture. Sur l'offre gratuite Gemini, le coût réel est nul.
- **Un seul modèle mesuré, une seule exécution** : pas de répétition, donc pas de marge d'erreur.

### Limites connues dès la conception

- **Derja** : il n'existe pas d'orthographe standard (écriture arabe ou latine « arabizi »). La qualité varie d'un texte à l'autre et je ne l'ai pas fait valider par plusieurs locuteurs. Exemple visible : un texte derja a écrit « بيتزا تونس » (pizza Tunis) pour « pizza thon ».
- **Détection des formulations trompeuses** : basée sur des règles. Elle rate les tournures nouvelles et peut déclencher de fausses alertes ; j'ai écrit les règles en connaissant les 20 demandes d'évaluation, donc le taux affiché est optimiste.
- **Conditions** : une condition inventée qui réutilise des mots de la demande peut passer. Des dates comme « fin du mois » ne sont pas résolues (elles restent à compléter).
- **Jeu d'évaluation petit** : 20 demandes, donc des pourcentages indicatifs, pas statistiquement solides.
- **Publication sans diffusion réelle** : « Publier » enregistre le statut `publiée` et la date dans le journal, et donne les textes à copier ou à partager (lien WhatsApp). Il n'y a ni intégration à ByMap ni envoi automatique.
- **Photo** : images générées, sans arabe ; une mauvaise lecture n'est pas détectée par le code.
- **Pas d'authentification** : un seul commerçant fictif, prototype uniquement.
- **Dépendance réseau** : le fonctionnement nécessite l'API du modèle.

### Hypothèses que j'ai prises

- Devise : dinar tunisien (TND).
- Une demande = une offre.
- « Ce week-end » n'est pas converti en dates : mieux vaut demander que deviner. Les dates relatives sans ambiguïté (« demain », « dimanche ») sont résolues à partir de la date du jour. L'évaluation utilise une date de référence fixe (2026-12-21) pour être reproductible.
- Toutes les données sont fictives.

---

## 9. Usage de l'IA

Je déclare l'usage d'un assistant d'IA, comme le sujet le demande. Je m'en suis servie comme aide au développement pour :
- proposer l'architecture et la structure du dépôt ;
- m'aider à écrire le code, les tests et la collection Postman ;
- m'aider à rédiger les prompts versionnés (`backend/prompts/`), le jeu d'évaluation fictif (20 demandes, 10 commerces) et les règles de détection des formulations trompeuses ;
- écrire le script qui génère les 10 images fictives de l'évaluation photo (`backend/eval/make_photos.py`) : ces images sont **générées par script, pas photographiées** ;
- préparer les captures d'écran de ce README.

Le modèle utilisé **dans l'application** pour l'extraction et la rédaction est décrit en section 5. Les mesures de la section 7 viennent de l'exécution réelle de mes scripts d'évaluation, pas d'estimations.

Je relis le code, je lance les tests et l'évaluation, et je peux expliquer chaque choix en entretien. Les données d'évaluation sont fictives.

---

## 10. Sources et licences

- Documentation de l'API Anthropic (messages, tarification) : https://docs.claude.com
- API Gemini (generateContent, entrée image, limites de l'offre gratuite) : https://ai.google.dev/gemini-api/docs
- FastAPI : https://fastapi.tiangolo.com
- Pydantic v2 : https://docs.pydantic.dev
- React : https://react.dev et Vite : https://vite.dev
- Postman (collections, tests) : https://learning.postman.com
- Pillow (dessin des images de test) : https://pillow.readthedocs.io
- Police **Cairo** (Google Fonts, licence SIL Open Font License 1.1) : https://fonts.google.com/specimen/Cairo
- Inspiration pour le parcours « agent de promotions » (questions de clarification, validation, publication) : article « Meet the commercetools Promotions Agent », https://commercetools.com/blog/meet-the-commercetools-promotions-agent. Je n'en reprends ni code ni texte.
- Aucun jeu de données externe : toutes les données (commerces, demandes, images) sont fictives et créées pour ce test.
"""Évaluation de l'extension photo -> offre (10 images fictives créées par eval/make_photos.py).

    python -m eval.run_photos            # nécessite la clé du modèle (Claude ou Gemini selon LLM_PROVIDER)
    python -m eval.run_photos --check    # sans modèle : vérifie seulement que le jeu d'images est complet

Mesures : champs correctement extraits, valeurs inventées (avant / après garde-fous), formulations
trompeuses détectées, photos illisibles, temps moyen, coût estimé. Résultats : eval/results_photos.md|json,
insérés dans le README entre <!-- EVAL_PHOTO:START --> et <!-- EVAL_PHOTO:END -->."""
import argparse
import json
import os
import sys
import time
from datetime import date, datetime

from app import config
from app.guardrails import MISLEADING_CODES
from app.schemas import Merchant
from eval.run_eval import FIELDS, README, field_ok, invented, load, misleading_stats, pct

HERE = os.path.dirname(__file__)
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def load_photos():
    with open(os.path.join(HERE, "photos.json"), encoding="utf-8") as f:
        return json.load(f)


def check_dataset():
    """Retourne la liste des problèmes du jeu d'images (vide = jeu complet)."""
    data, merchants = load()
    photos = load_photos()
    problems = []
    if len(photos["images"]) < 8:
        problems.append(f"moins de 8 images ({len(photos['images'])})")
    for im in photos["images"]:
        path = os.path.join(HERE, "photos", im["fichier"])
        if not os.path.exists(path):
            problems.append(f"{im['id']} : fichier manquant")
        if im["merchant"] not in merchants:
            problems.append(f"{im['id']} : commerce inconnu {im['merchant']}")
        if set(im["expected"]) != {"produits", "type", "valeur", "date_debut", "date_fin"}:
            problems.append(f"{im['id']} : valeurs attendues incomplètes")
    return problems


def run_full(photos, merchants):
    from app import pipeline
    from app.llm import LLMClient
    llm = LLMClient()
    today = date.fromisoformat(photos["today"])
    rows = []
    for im in photos["images"]:
        fields = im.get("check_fields", FIELDS)
        m = merchants[im["merchant"]]
        row = {"id": im["id"], "description": im["description"], "expected": im["expected"],
               "misleading_expected": im["misleading_expected"], "fields": fields}
        path = os.path.join(HERE, "photos", im["fichier"])
        with open(path, "rb") as f:
            data = f.read()
        try:
            res = pipeline.run_photo(Merchant(nom=m["nom"], categorie=m["categorie"], ville=m["ville"]),
                                     (data, MIME[os.path.splitext(path)[1].lower()]), llm=llm, today=today)
        except Exception as e:  # sortie invalide, erreur réseau, quota : compté comme échec
            row.update(error=str(e)[:200])
            rows.append(row)
            print(f"{im['id']}: ERREUR {e}", file=sys.stderr)
            continue
        exp = im["expected"]
        row.update(
            texte_lu=res.texte_lu,
            ok={f: field_ok(f, exp[f], res.offre) for f in fields},
            ok_brut={f: field_ok(f, exp[f], res.offre_brute) for f in fields},
            invented_brut=invented(exp, res.offre_brute),
            invented_final=invented(exp, res.offre),
            illisible=not res.texte_lu,
            misleading_detected=sorted({a.code for a in res.alertes if a.code in MISLEADING_CODES}),
            latency_s=res.latency_s, cost_usd=res.cost_usd, alertes=[a.code for a in res.alertes],
        )
        rows.append(row)
        print(f"{im['id']}: ok", file=sys.stderr)
        time.sleep(float(os.getenv("EVAL_PAUSE_S", "0")))
    return rows


def render(rows, photos):
    ok_rows = [r for r in rows if "ok" in r]
    errors = len(rows) - len(ok_rows)
    total = sum(len(r["fields"]) for r in ok_rows)
    good = sum(sum(r["ok"].values()) for r in ok_rows)
    good_raw = sum(sum(r["ok_brut"].values()) for r in ok_rows)
    exp_total, found, fp = misleading_stats(
        [{"misleading_expected": r["misleading_expected"], "misleading_detected": r.get("misleading_detected", [])}
         for r in rows])
    lat = sum(r["latency_s"] for r in ok_rows) / max(len(ok_rows), 1)
    cost = sum(r["cost_usd"] for r in ok_rows) / max(len(ok_rows), 1)
    lines = [
        f"_Généré le {datetime.now():%Y-%m-%d %H:%M} · {len(rows)} images fictives · modèle : "
        f"{config.active_model()} ({config.LLM_PROVIDER})_", "",
        "| Mesure | Résultat |", "|---|---|",
        f"| Champs correctement extraits (après garde-fous) | {pct(good, total)} |",
        f"| Champs correctement extraits (sortie brute du modèle) | {pct(good_raw, total)} |",
        f"| Valeurs inventées (prix, dates), sortie brute | {sum(r['invented_brut'] for r in ok_rows)} |",
        f"| Valeurs inventées (prix, dates), après garde-fous | {sum(r['invented_final'] for r in ok_rows)} |",
        f"| Formulations trompeuses détectées (rappel) | {pct(found, exp_total)} |",
        f"| Fausses alertes « trompeur » | {fp} |",
        f"| Photos jugées illisibles | {sum(r['illisible'] for r in ok_rows)} |",
        f"| Temps de réponse moyen par photo | {lat:.1f} s |",
        f"| Coût estimé par photo | {'prix non renseignés dans .env (0 = offre gratuite)' if cost == 0 else f'{cost:.4f} USD'} |",
        f"| Images en erreur (sortie invalide, réseau, quota) | {errors} |",
        "", "> Limite : images propres dessinées par nous (une floue, une bruitée) ; elles ne remplacent pas de vraies photos "
            "de commerçants. Pas d'image en arabe.", "", "### Détail des images ratées", ""]
    bad = []
    for r in rows:
        issues = []
        if "error" in r:
            issues.append("erreur : " + r["error"])
        else:
            issues += [f"champ {f}" for f, v in r["ok"].items() if not v]
            if set(r["misleading_expected"]) != set(r["misleading_detected"]):
                issues.append(f"trompeur attendu {r['misleading_expected']} / détecté {r['misleading_detected']}")
        if issues:
            bad.append(f"- **{r['id']}** ({r['description']}) : " + " ; ".join(issues))
    return "\n".join(lines + (bad or ["Aucune."])) + "\n"


def inject_readme(md: str):
    if not os.path.exists(README):
        return
    s = open(README, encoding="utf-8").read()
    a, b = "<!-- EVAL_PHOTO:START -->", "<!-- EVAL_PHOTO:END -->"
    if a in s and b in s:
        s = s[: s.index(a) + len(a)] + "\n" + md + s[s.index(b):]
        open(README, "w", encoding="utf-8").write(s)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="vérifie le jeu d'images, sans modèle")
    args = ap.parse_args()
    problems = check_dataset()
    if args.check:
        print("Jeu d'images complet." if not problems else "Problèmes :\n- " + "\n- ".join(problems))
        sys.exit(1 if problems else 0)
    if problems:
        sys.exit("Jeu d'images incomplet : " + "; ".join(problems))
    if not config.api_key():
        sys.exit(f"{config.key_name()} manquante (voir .env.example).")
    _, merchants = load()
    rows = run_full(load_photos(), merchants)
    md = render(rows, load_photos())
    with open(os.path.join(HERE, "results_photos.md"), "w", encoding="utf-8") as f:
        f.write(md)
    with open(os.path.join(HERE, "results_photos.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    inject_readme(md)
    print(md)


if __name__ == "__main__":
    main()
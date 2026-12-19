"""Évaluation du copilote. Usage (depuis backend/) :

    python -m eval.run_eval            # évaluation complète (nécessite la clé API du modèle)
    python -m eval.run_eval --offline  # sans modèle : seulement la détection des formulations trompeuses

Mesures : champs correctement extraits, valeurs inventées (avant / après garde-fous),
formulations trompeuses détectées (rappel / fausses alertes), temps de réponse moyen,
coût estimé par offre. Les résultats sont écrits dans eval/results.md, eval/results.json
et insérés dans le README (entre les marqueurs EVAL:START / EVAL:END).
"""
import argparse
import json
import time
import os
import sys
from datetime import date, datetime

from app import config
from app.guardrails import MISLEADING_CODES, detect_misleading
from app.schemas import GenerateRequest, Merchant

HERE = os.path.dirname(__file__)
README = os.path.join(HERE, "..", "..", "README.md")
FIELDS = ["produits", "type", "valeur", "date_debut", "date_fin"]


def load():
    with open(os.path.join(HERE, "dataset.json"), encoding="utf-8") as f:
        d = json.load(f)
    merchants = {m["id"]: m for m in d["merchants"]}
    return d, merchants


def field_ok(field, expected, offre) -> bool:
    if field == "produits":
        names = " ".join(p.nom.lower() for p in offre.produits)
        return all(e.lower() in names for e in expected)
    got = {"type": offre.prix_ou_remise.type, "valeur": offre.prix_ou_remise.valeur,
           "date_debut": offre.date_debut, "date_fin": offre.date_fin}[field]
    if got is not None and field.startswith("date"):
        got = got.isoformat()
    if field == "valeur" and got is not None and expected is not None:
        return abs(got - expected) < 1e-9
    return got == expected


def invented(expected, offre) -> int:
    """Nombre de valeurs (prix, dates) renseignées alors que la demande n'en contient pas."""
    n = 0
    if expected["valeur"] is None and offre.prix_ou_remise.valeur is not None:
        n += 1
    for f in ("date_debut", "date_fin"):
        if expected[f] is None and getattr(offre, f) is not None:
            n += 1
    return n


def misleading_stats(rows):
    exp_total = found = false_pos = 0
    for r in rows:
        exp, det = set(r["misleading_expected"]), set(r["misleading_detected"])
        exp_total += len(exp)
        found += len(exp & det)
        false_pos += len(det - exp)
    return exp_total, found, false_pos


def run_offline(data, merchants):
    rows = []
    for c in data["cases"]:
        det = {a.code for a in detect_misleading(c["texte"]) if a.code in MISLEADING_CODES}
        rows.append({"id": c["id"], "texte": c["texte"], "misleading_expected": c["misleading_expected"],
                     "misleading_detected": sorted(det)})
    return rows


def run_full(data, merchants):
    from app import pipeline
    from app.llm import LLMClient
    llm = LLMClient()
    today = date.fromisoformat(data["today"])
    rows = []
    for c in data["cases"]:
        req = GenerateRequest(merchant=Merchant(**{k: merchants[c["merchant"]][k] for k in ("nom", "categorie", "ville")}),
                              texte=c["texte"])
        row = {"id": c["id"], "texte": c["texte"], "expected": c["expected"],
               "misleading_expected": c["misleading_expected"]}
        try:
            res = pipeline.run(req, llm=llm, today=today)
        except Exception as e:  # sortie invalide, erreur réseau… : compté comme échec
            row.update(error=str(e)[:200], misleading_detected=[])
            rows.append(row)
            print(f"{c['id']}: ERREUR {e}", file=sys.stderr)
            continue
        exp = c["expected"]
        row.update(
            ok={f: field_ok(f, exp[f], res.offre) for f in FIELDS},
            ok_brut={f: field_ok(f, exp[f], res.offre_brute) for f in FIELDS},
            invented_brut=invented(exp, res.offre_brute),
            invented_final=invented(exp, res.offre),
            rejected_conditions=sum(1 for a in res.alertes if a.code == "condition_inventee"),
            misleading_detected=sorted({a.code for a in res.alertes if a.code in MISLEADING_CODES}),
            latency_s=res.latency_s, cost_usd=res.cost_usd,
            alertes=[a.code for a in res.alertes],
        )
        rows.append(row)
        print(f"{c['id']}: ok", file=sys.stderr)
        time.sleep(float(os.getenv("EVAL_PAUSE_S", "0")))
    return rows


def pct(a, b):
    return "n/a" if b == 0 else f"{a}/{b} ({100 * a / b:.0f} %)"


def render(rows, offline, data):
    exp_total, found, fp = misleading_stats(rows)
    lines = [f"_Généré le {datetime.now():%Y-%m-%d %H:%M} · {len(rows)} demandes · 10 commerces fictifs · "
             f"date de référence {data['today']} · modèle : {config.active_model()}_", ""]
    if offline:
        lines += ["**Mode hors ligne (sans modèle)** : seule la détection des formulations trompeuses est mesurée.", "",
                  "| Mesure | Résultat |", "|---|---|"]
    else:
        ok_rows = [r for r in rows if "ok" in r]
        errors = len(rows) - len(ok_rows)
        total = len(ok_rows) * len(FIELDS)
        good = sum(sum(r["ok"].values()) for r in ok_rows)
        good_raw = sum(sum(r["ok_brut"].values()) for r in ok_rows)
        inv_raw = sum(r["invented_brut"] for r in ok_rows)
        inv_fin = sum(r["invented_final"] for r in ok_rows)
        rej = sum(r["rejected_conditions"] for r in ok_rows)
        lat = sum(r["latency_s"] for r in ok_rows) / max(len(ok_rows), 1)
        cost = sum(r["cost_usd"] for r in ok_rows) / max(len(ok_rows), 1)
        lines += [
            "| Mesure | Résultat |", "|---|---|",
            f"| Champs correctement extraits (après garde-fous) | {pct(good, total)} |",
            f"| Champs correctement extraits (sortie brute du modèle) | {pct(good_raw, total)} |",
            f"| Valeurs inventées (prix, dates), sortie brute du modèle | {inv_raw} |",
            f"| Valeurs inventées (prix, dates), après garde-fous | {inv_fin} |",
            f"| Conditions inventées rejetées par les garde-fous | {rej} |",
        ]
        per_field = ", ".join(f"{f} {pct(sum(r['ok'][f] for r in ok_rows), len(ok_rows))}" for f in FIELDS)
        lines += [f"| Détail par champ | {per_field} |"]
    lines += [
        f"| Formulations trompeuses détectées (rappel) | {pct(found, exp_total)} |",
        f"| Fausses alertes « trompeur » | {fp} |",
    ]
    if not offline:
        lines += [
            f"| Temps de réponse moyen par offre | {lat:.1f} s |",
            f"| Coût estimé par offre | {'prix non renseignés dans .env' if cost == 0 else f'{cost:.4f} USD'} |",
            f"| Demandes en erreur (sortie invalide, réseau) | {errors} |",
        ]
    lines += ["", "> Limite : les règles de détection ont été écrites en connaissant ces 20 demandes ; "
              "le taux réel sur des phrases nouvelles sera plus bas.", "", "### Détail des demandes ratées", ""]
    bad = []
    for r in rows:
        det = set(r["misleading_detected"])
        exp = set(r["misleading_expected"])
        issues = []
        if "ok" in r:
            issues += [f"champ {f}" for f, v in r["ok"].items() if not v]
        if "error" in r:
            issues.append("erreur : " + r["error"])
        if det != exp:
            issues.append(f"trompeur attendu {sorted(exp)} / détecté {sorted(det)}")
        if issues:
            bad.append(f"- **{r['id']}** « {r['texte']} » : " + " ; ".join(issues))
    lines += bad or ["Aucune."]
    return "\n".join(lines) + "\n"


def inject_readme(md: str):
    if not os.path.exists(README):
        return
    s = open(README, encoding="utf-8").read()
    a, b = "<!-- EVAL:START -->", "<!-- EVAL:END -->"
    if a in s and b in s:
        s = s[: s.index(a) + len(a)] + "\n" + md + s[s.index(b):]
        open(README, "w", encoding="utf-8").write(s)


def main():
    if hasattr(sys.stdout, "reconfigure"):  # console Windows : forcer l'UTF-8 (accents, arabe)
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="sans appel au modèle")
    args = ap.parse_args()
    data, merchants = load()
    if not args.offline and not config.api_key():
        sys.exit(f"{config.key_name()} manquante (voir .env.example). Utilisez --offline pour la partie sans modèle.")
    rows = run_offline(data, merchants) if args.offline else run_full(data, merchants)
    md = render(rows, args.offline, data)
    name = "results_offline" if args.offline else "results"
    with open(os.path.join(HERE, f"{name}.md"), "w", encoding="utf-8") as f:
        f.write(md)
    with open(os.path.join(HERE, f"{name}.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    if not args.offline:
        inject_readme(md)
    print(md)


if __name__ == "__main__":
    main()

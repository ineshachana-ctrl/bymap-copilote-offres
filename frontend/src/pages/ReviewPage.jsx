import { useState } from "react";
import Alerts from "../components/Alerts.jsx";
import Clarifications from "../components/Clarifications.jsx";
import OfferForm from "../components/OfferForm.jsx";
import TextsEditor from "../components/TextsEditor.jsx";

const TYPE_LABEL = { prix: "au prix de", pourcentage: "de remise", bogo: "(produit offert)" };

function fmtDate(iso) {
  if (!iso) return null;
  const d = new Date(`${iso}T00:00:00`);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
}

// Résumé en langage simple, construit uniquement à partir de ce qui est renseigné.
function summary(o) {
  const produits = o.produits.map((p) => p.nom).join(", ") || "produit non précisé";
  const r = o.prix_ou_remise;
  let remise = "remise non précisée";
  if (r.type === "bogo") remise = "un produit offert";
  else if (r.type && r.valeur !== null && r.valeur !== undefined) {
    remise = r.type === "prix" ? `${r.valeur} TND` : `${r.valeur} % ${TYPE_LABEL[r.type]}`;
  }
  const debut = fmtDate(o.date_debut), fin = fmtDate(o.date_fin);
  const lignes = [
    ["Produit", produits],
    ["Offre", remise],
    ["Du", debut ?? "à préciser"],
    ["Au", fin ?? "à préciser"],
  ];
  if (o.conditions.length) lignes.push(["Conditions", o.conditions.join(" ; ")]);
  return lignes;
}

export default function ReviewPage({ result, request, photoUrl, onValidate, onBack, loading, error }) {
  const [offre, setOffre] = useState(result.offre);
  const [textes, setTextes] = useState(result.textes);
  const restant = offre.a_completer.length;

  return (
    <div className="grid">
      <div className="col">
        <div className="bubble user">
          {photoUrl && <img className="thumb" src={photoUrl} alt="Photo envoyée" />}
          {request}
        </div>
        {result.texte_lu !== null && result.texte_lu !== undefined && (
          <div className="bubble agent">
            <strong>Texte lu sur la photo</strong>
            <span className="readtext">{result.texte_lu || "Rien de lisible."}</span>
            <span className="muted">Vérifiez que cette lecture est exacte : les contrôles se font par rapport à ce texte.</span>
          </div>
        )}
        <div className="bubble agent">
          <strong>Voici ce que j'ai compris.</strong>
          <dl className="recap">
            {summary(offre).map(([k, v]) => (
              <div key={k} className={v === "à préciser" || v === "remise non précisée" ? "miss" : ""}>
                <dt>{k}</dt><dd>{v}</dd>
              </div>
            ))}
          </dl>
          <span className="muted">Je n'invente jamais un prix, une date ou une condition : ce qui manque vous est demandé.</span>
        </div>
        <Clarifications offre={offre} onChange={setOffre} />
        <Alerts alertes={result.alertes} aCompleter={[]} />
        {error && <div className="error">{error}</div>}
        {restant > 0 && (
          <p className="muted">Il reste {restant} champ{restant > 1 ? "s" : ""} à compléter : {restant > 1 ? "ils resteront vides" : "il restera vide"} si vous validez maintenant.</p>
        )}
        <div className="btns">
          <button className="btn" onClick={onBack}>Modifier la demande</button>
          <button className="btn primary" disabled={loading} onClick={() => onValidate(offre, textes)}>
            {loading ? "Validation…" : "Valider l'offre"}
          </button>
        </div>
      </div>
      <div className="col">
        <div className="statusbar">
          <span className="badge draft">Brouillon</span>
          <span className="muted">Rien n'est publié avant votre validation. La version générée et la version validée sont gardées.</span>
        </div>
        <OfferForm offre={offre} onChange={setOffre} />
        <TextsEditor textes={textes} onChange={setTextes} />
      </div>
    </div>
  );
}
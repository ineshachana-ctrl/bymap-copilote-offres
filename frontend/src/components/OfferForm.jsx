const TYPES = [
  ["", "-"],
  ["prix", "Prix"],
  ["pourcentage", "Pourcentage"],
  ["bogo", "2+1 / offert"],
];

export default function OfferForm({ offre, onChange }) {
  const set = (patch) => onChange({ ...offre, ...patch });
  const todo = (k) => offre.a_completer.includes(k);
  // Un seul changement d'état par saisie : la valeur ET la liste « à compléter » ensemble.
  // (Deux appels set() successifs écrasaient la valeur saisie avec l'ancienne.)
  const setField = (patch, key, filled) => {
    const sans = offre.a_completer.filter((x) => x !== key);
    set({ ...patch, a_completer: filled ? sans : [...sans, key] });
  };
  const remise = offre.prix_ou_remise;

  return (
    <div className="card">
      <h2>Offre structurée (modifiable)</h2>
      <div className="row">
        <span>Titre</span>
        <input value={offre.titre ?? ""} onChange={(e) => set({ titre: e.target.value || null })} />
      </div>
      <div className="row">
        <span>Produits</span>
        <input
          value={offre.produits.map((p) => p.nom).join(", ")}
          onChange={(e) =>
            set({ produits: e.target.value.split(",").map((s) => s.trim()).filter(Boolean).map((nom) => ({ nom, quantite: null })) })
          }
        />
      </div>
      <div className="row">
        <span>Remise</span>
        <div style={{ display: "flex", gap: 8 }}>
          <select
            value={remise.type ?? ""}
            onChange={(e) => { const ty = e.target.value || null; setField({ prix_ou_remise: { ...remise, type: ty } }, "prix_ou_remise", ty === "bogo" || remise.valeur !== null); }}
          >
            {TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <input
            type="number"
            step="any"
            min="0"
            placeholder="valeur"
            className={todo("prix_ou_remise") ? "todo" : ""}
            value={remise.valeur ?? ""}
            onChange={(e) => {
              const v = e.target.value === "" ? null : Number(e.target.value);
              setField({ prix_ou_remise: { ...remise, valeur: v } }, "prix_ou_remise", v !== null || remise.type === "bogo");
            }}
          />
        </div>
      </div>
      {["date_debut", "date_fin"].map((k) => (
        <div className={`row field ${todo(k) ? "todo" : ""}`} key={k}>
          <span>{k === "date_debut" ? "Date de début" : "Date de fin"}</span>
          <input
            type="date"
            value={offre[k] ?? ""}
            onChange={(e) => setField({ [k]: e.target.value || null }, k, !!e.target.value)}
          />
        </div>
      ))}
      <div className="row">
        <span>Conditions</span>
        <input
          value={offre.conditions.join("; ")}
          onChange={(e) => set({ conditions: e.target.value.split(";").map((s) => s.trim()).filter(Boolean) })}
        />
      </div>
    </div>
  );
}
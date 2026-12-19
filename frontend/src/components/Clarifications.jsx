import { useState } from "react";

const TYPES = [
  ["prix", "Un prix (en TND)"],
  ["pourcentage", "Un pourcentage (%)"],
  ["bogo", "Un produit offert (2+1), sans montant"],
];

function Card({ n, total, titre, children, canSubmit, onSubmit }) {
  return (
    <form
      className="qcard"
      onSubmit={(e) => { e.preventDefault(); if (canSubmit) onSubmit(); }}
    >
      <div className="qhead">Question {n} sur {total}</div>
      <div className="qtitle">{titre}</div>
      {children}
      <button className="btn primary small" type="submit" disabled={!canSubmit}>Répondre</button>
    </form>
  );
}

function RemiseQuestion({ n, total, onAnswer }) {
  const [type, setType] = useState("prix");
  const [valeur, setValeur] = useState("");
  const ok = type === "bogo" || (valeur !== "" && Number(valeur) >= 0);
  return (
    <Card n={n} total={total} titre="Quel est le prix ou la remise ? (rien n'a été deviné)"
      canSubmit={ok}
      onSubmit={() => onAnswer({ type, valeur: type === "bogo" || valeur === "" ? null : Number(valeur) })}>
      <select value={type} onChange={(e) => setType(e.target.value)}>
        {TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
      {type !== "bogo" && (
        <input type="number" step="any" min="0" placeholder={type === "prix" ? "ex : 3.5" : "ex : 20"}
          value={valeur} onChange={(e) => setValeur(e.target.value)} />
      )}
    </Card>
  );
}

function DateQuestion({ n, total, titre, onAnswer }) {
  const [v, setV] = useState("");
  return (
    <Card n={n} total={total} titre={titre} canSubmit={!!v} onSubmit={() => onAnswer(v)}>
      <input type="date" value={v} onChange={(e) => setV(e.target.value)} />
    </Card>
  );
}

// Questions de clarification : une carte par champ absent de la demande.
export default function Clarifications({ offre, onChange }) {
  const manquants = ["prix_ou_remise", "date_debut", "date_fin"].filter((k) => offre.a_completer.includes(k));
  const autres = offre.a_completer.filter((k) => !["prix_ou_remise", "date_debut", "date_fin"].includes(k));
  const retire = (k) => offre.a_completer.filter((x) => x !== k);

  const answerRemise = ({ type, valeur }) =>
    onChange({ ...offre, prix_ou_remise: { ...offre.prix_ou_remise, type, valeur }, a_completer: retire("prix_ou_remise") });
  const answerDate = (k) => (v) => onChange({ ...offre, [k]: v, a_completer: retire(k) });

  if (manquants.length === 0 && autres.length === 0) {
    return <div className="bubble agent ok-msg">Tout est renseigné. Relisez le brouillon à droite, puis validez.</div>;
  }
  return (
    <>
      {manquants.map((k, i) => {
        const n = i + 1;
        if (k === "prix_ou_remise") return <RemiseQuestion key={k} n={n} total={manquants.length} onAnswer={answerRemise} />;
        return (
          <DateQuestion key={k} n={n} total={manquants.length}
            titre={k === "date_debut" ? "À partir de quelle date l'offre commence-t-elle ?" : "Jusqu'à quelle date l'offre est-elle valable ?"}
            onAnswer={answerDate(k)} />
        );
      })}
      {autres.length > 0 && (
        <div className="bubble agent">À compléter aussi dans le brouillon : {autres.join(", ")}.</div>
      )}
    </>
  );
}
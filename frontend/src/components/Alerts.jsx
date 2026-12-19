export default function Alerts({ alertes, aCompleter }) {
  return (
    <>
      {aCompleter.length > 0 && (
        <div className="alert warn">
          <strong>À compléter par vous</strong>
          <span>Champs absents de votre demande (rien n'a été inventé) : {aCompleter.join(", ")}.</span>
        </div>
      )}
      {alertes.map((a, i) => (
        <div className="alert danger" key={i}>
          <strong>Formulation à revoir</strong>
          <span>{a.message}{a.extrait ? ` (« ${a.extrait} »)` : ""}</span>
        </div>
      ))}
      {alertes.length === 0 && (
        <div className="alert ok">
          <strong>Formulation vérifiée</strong>
          <span>Aucune formulation trompeuse détectée.</span>
        </div>
      )}
    </>
  );
}

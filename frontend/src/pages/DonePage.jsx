import { useState } from "react";

const LANGS = [
  ["fr", "Français", "ltr"],
  ["ar", "العربية", "rtl"],
  ["derja", "Derja", "rtl"],
];

function TextBlock({ label, dir, text, published }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try { await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1500); } catch { /* presse-papiers indisponible */ }
  }
  return (
    <div className="pubtext">
      <div className="pubhead">
        <span className="lang">{label}</span>
        <span className="pubactions">
          <button className="linkbtn" onClick={copy}>{copied ? "Copié" : "Copier"}</button>
          {published && (
            <a className="linkbtn" href={`https://wa.me/?text=${encodeURIComponent(text)}`} target="_blank" rel="noreferrer">
              Partager sur WhatsApp
            </a>
          )}
        </span>
      </div>
      <div dir={dir} className="pubbody">{text || "—"}</div>
    </div>
  );
}

export default function DonePage({ id, validated, published, onPublish, onNew, loading, error }) {
  const textes = validated?.textes ?? { fr: "", ar: "", derja: "" };
  return (
    <div className="card" style={{ maxWidth: 720 }}>
      <div className="statusbar">
        <span className={`badge ${published ? "pub" : "draft"}`}>{published ? "Publiée" : "Validée"}</span>
        <h2 style={{ margin: 0 }}>Offre n°{id}</h2>
      </div>

      {!published ? (
        <>
          <div style={{ fontSize: 18 }}>Votre offre est validée. Dernière étape : la publication, qui vous appartient.</div>
          <p className="muted">
            Publier enregistre l'offre comme « publiée » dans le journal (avec la date) et vous donne les textes à diffuser.
            Rien n'est envoyé automatiquement à vos clients : c'est vous qui copiez ou partagez les textes.
          </p>
        </>
      ) : (
        <div style={{ fontSize: 18 }}>Offre publiée. Copiez les textes ci-dessous ou partagez-les directement.</div>
      )}

      {LANGS.map(([k, label, dir]) => (
        <TextBlock key={k} label={label} dir={dir} text={textes[k]} published={published} />
      ))}

      {error && <div className="error">{error}</div>}
      <div className="btns">
        {!published && (
          <button className="btn primary" disabled={loading} onClick={onPublish}>
            {loading ? "Publication…" : "Publier l'offre"}
          </button>
        )}
        <button className={`btn ${published ? "primary" : ""}`} onClick={onNew}>Nouvelle offre</button>
      </div>
      <p className="muted">Le journal garde la version générée par l'IA, la version que vous avez validée et la date de publication.</p>
    </div>
  );
}
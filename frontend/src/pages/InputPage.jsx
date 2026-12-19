import { useState } from "react";

const MODELES = [
  "pizza thon 2 achetées 1 offerte ce week-end",
  "20% sur tous les gâteaux jusqu'au 31 décembre",
  "كل جوج صودا و التالتة مجانا",
  "burger gratuit si vous prenez un menu, le moins cher de Tunisie",
];

export default function InputPage({ onGenerate, onGeneratePhoto, loading, error }) {
  const [merchant, setMerchant] = useState({ nom: "Pizzeria Sidi Bou", categorie: "pizzeria", ville: "Sidi Bouzid" });
  const [edit, setEdit] = useState(false);
  const [texte, setTexte] = useState("");
  const [photo, setPhoto] = useState(null);
  const [preview, setPreview] = useState(null);
  const [photoError, setPhotoError] = useState("");
  const choisir = (e) => {
    const f = e.target.files?.[0];
    setPhotoError("");
    if (!f) { setPhoto(null); setPreview(null); return; }
    if (!["image/jpeg", "image/png", "image/webp"].includes(f.type)) { setPhotoError("Format non pris en charge : JPEG, PNG ou WebP."); return; }
    if (f.size > 5 * 1024 * 1024) { setPhotoError("Image trop lourde : 5 Mo maximum."); return; }
    setPhoto(f);
    setPreview(URL.createObjectURL(f));
  };
  const m = (k) => (e) => setMerchant({ ...merchant, [k]: e.target.value });

  return (
    <div className="card" style={{ maxWidth: 680 }}>
      <h2>Décrivez votre offre</h2>
      <div className="merchantline">
        <span>{merchant.nom} · {merchant.categorie} · {merchant.ville}</span>
        <button className="linkbtn" onClick={() => setEdit(!edit)}>{edit ? "Fermer" : "Modifier"}</button>
      </div>
      {edit && (
        <>
          <label>Nom<input value={merchant.nom} onChange={m("nom")} /></label>
          <label>Catégorie<input value={merchant.categorie} onChange={m("categorie")} /></label>
          <label>Ville<input value={merchant.ville} onChange={m("ville")} /></label>
        </>
      )}
      <label>
        En quelques mots, en français, en arabe ou en derja
        <textarea
          placeholder="ex : 2 sodas + 1 eau à 5 DT jusqu'au 31 décembre"
          value={texte}
          onChange={(e) => setTexte(e.target.value)}
        />
      </label>
      <div className="chips" aria-label="Exemples">
        {MODELES.map((t) => (
          <button key={t} className="chip" onClick={() => setTexte(t)}>{t}</button>
        ))}
      </div>
      <div className="photobox">
        <div className="qtitle">Ou une photo (affiche, menu, étiquette de prix)</div>
        <input type="file" accept="image/jpeg,image/png,image/webp" onChange={choisir} aria-label="Choisir une photo" />
        {photoError && <div className="error">{photoError}</div>}
        {preview && (
          <div className="photopreview">
            <img src={preview} alt="Aperçu de la photo choisie" />
            <button className="btn primary small" disabled={loading} onClick={() => onGeneratePhoto(merchant, photo)}>
              {loading ? "Lecture de la photo…" : "Lire la photo"}
            </button>
          </div>
        )}
      </div>
      {error && <div className="error">{error}</div>}
      <div className="btns">
        <button className="btn primary" disabled={loading || texte.trim().length < 3} onClick={() => onGenerate(merchant, texte)}>
          {loading ? "Analyse en cours…" : "Générer l'offre"}
        </button>
      </div>
      <p className="muted">L'assistant pose des questions sur ce qui manque. Rien n'est publié sans votre validation.</p>
    </div>
  );
}
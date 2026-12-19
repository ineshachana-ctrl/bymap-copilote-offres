const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function request(path, options) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) throw new Error(`Erreur ${res.status} : ${await res.text()}`);
  return res.json();
}

export const generateOffer = (merchant, texte) =>
  request("/offers/generate", { method: "POST", body: JSON.stringify({ merchant, texte }) });

export async function generatePhoto(merchant, file) {
  const form = new FormData();
  form.append("nom", merchant.nom);
  form.append("categorie", merchant.categorie);
  form.append("ville", merchant.ville);
  form.append("photo", file);
  const res = await fetch(`${BASE}/offers/generate-photo`, { method: "POST", body: form });
  if (!res.ok) {
    let detail = await res.text();
    try { detail = JSON.parse(detail).detail ?? detail; } catch { /* texte brut */ }
    throw new Error(`Erreur ${res.status} : ${detail}`);
  }
  return res.json();
}

export const validateOffer = (id, offre, textes) =>
  request(`/offers/${id}/validate`, { method: "POST", body: JSON.stringify({ offre, textes }) });

export const publishOffer = (id) => request(`/offers/${id}/publish`, { method: "POST" });

export const listOffers = () => request("/offers");

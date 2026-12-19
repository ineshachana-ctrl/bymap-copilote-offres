import { useState } from "react";
import { generateOffer, generatePhoto, publishOffer, validateOffer } from "./api/client.js";
import ThemeToggle from "./components/ThemeToggle.jsx";
import InputPage from "./pages/InputPage.jsx";
import ReviewPage from "./pages/ReviewPage.jsx";
import DonePage from "./pages/DonePage.jsx";

const STEPS = ["Saisie", "Revue", "Validée", "Publiée"];

export default function App() {
  const [step, setStep] = useState(0);
  const [request, setRequest] = useState("");
  const [merchant, setMerchant] = useState(null);
  const [result, setResult] = useState(null);
  const [validated, setValidated] = useState(null);
  const [photoUrl, setPhotoUrl] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function onGenerate(m, texte) {
    setLoading(true); setError("");
    try {
      setMerchant(m); setRequest(texte);
      setResult(await generateOffer(m, texte));
      setStep(1);
    } catch (e) { setError(e.message); } finally { setLoading(false); }
  }

  async function onGeneratePhoto(m, file) {
    setLoading(true); setError("");
    try {
      setMerchant(m); setRequest(`Photo : ${file.name}`);
      setPhotoUrl(URL.createObjectURL(file));
      setResult(await generatePhoto(m, file));
      setStep(1);
    } catch (e) { setError(e.message); } finally { setLoading(false); }
  }

  async function onValidate(offre, textes) {
    setLoading(true); setError("");
    try {
      await validateOffer(result.id, offre, textes);
      setValidated({ offre, textes });
      setStep(2);
    } catch (e) { setError(e.message); } finally { setLoading(false); }
  }

  async function onPublish() {
    setLoading(true); setError("");
    try {
      await publishOffer(result.id);
      setStep(3);
    } catch (e) { setError(e.message); } finally { setLoading(false); }
  }

  function reset() { setResult(null); setValidated(null); setPhotoUrl(null); setError(""); setStep(0); }

  return (
    <div className="app">
      <header className="header">
        <div className="brand">
          <div className="logo" aria-hidden="true" />
          <h1>Copilote d'offres</h1>
          {merchant && <span>{merchant.nom} · {merchant.ville}</span>}
        </div>
        <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
          <div className="steps">
            {STEPS.map((s, i) => (
              <div key={s} className={`step ${i === step ? "active" : ""}`}>{i + 1} · {s}</div>
            ))}
          </div>
          <ThemeToggle />
        </div>
      </header>

      {step === 0 && <InputPage onGenerate={onGenerate} onGeneratePhoto={onGeneratePhoto} loading={loading} error={error} />}
      {step === 1 && (
        <ReviewPage key={result.id} result={result} request={request} photoUrl={photoUrl}
          onValidate={onValidate} onBack={() => setStep(0)} loading={loading} error={error} />
      )}
      {step >= 2 && (
        <DonePage id={result.id} validated={validated} published={step === 3}
          onPublish={onPublish} onNew={reset} loading={loading} error={error} />
      )}
    </div>
  );
}
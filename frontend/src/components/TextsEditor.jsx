import { useState } from "react";

const LANGS = [
  ["fr", "Français", "ltr"],
  ["ar", "العربية", "rtl"],
  ["derja", "Derja", "rtl"],
];

export default function TextsEditor({ textes, onChange }) {
  const [lang, setLang] = useState("fr");
  const dir = LANGS.find((l) => l[0] === lang)[2];
  return (
    <div className="card">
      <h2>Textes de publication (modifiables)</h2>
      <div className="tabs" role="tablist">
        {LANGS.map(([k, label]) => (
          <button key={k} role="tab" aria-selected={lang === k} className={`tab ${lang === k ? "on" : ""}`} onClick={() => setLang(k)}>
            {label}
          </button>
        ))}
      </div>
      <textarea dir={dir} value={textes[lang]} onChange={(e) => onChange({ ...textes, [lang]: e.target.value })} />
    </div>
  );
}
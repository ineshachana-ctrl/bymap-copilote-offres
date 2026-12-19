"""Seul fichier qui parle au modèle. Changer de fournisseur = ajouter une branche ici."""
import base64
import re
import time
import time
from dataclasses import dataclass

import anthropic
import httpx

from . import config

Image = tuple[bytes, str]  # (octets de l'image, type MIME)


class LLMUnavailable(Exception):
    """Le fournisseur a refusé ou n'a pas répondu (clé, crédits, quota, réseau)."""


@dataclass
class LLMResult:
    text: str
    input_tokens: int
    output_tokens: int
    latency_s: float

    @property
    def cost_usd(self) -> float:
        return (
            self.input_tokens * config.PRICE_INPUT_PER_MTOK
            + self.output_tokens * config.PRICE_OUTPUT_PER_MTOK
        ) / 1_000_000


class LLMClient:
    def __init__(self):
        self.provider = config.LLM_PROVIDER
        if self.provider == "anthropic":
            self._client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
        elif self.provider != "gemini":
            raise ValueError(f"LLM_PROVIDER inconnu : {self.provider!r} (anthropic ou gemini)")

    def complete(self, system: str, user: str, max_tokens: int = 1500, image: Image | None = None) -> LLMResult:
        start = time.perf_counter()
        try:
            text, tin, tout = (self._anthropic if self.provider == "anthropic" else self._gemini)(
                system, user, max_tokens, image)
        except (anthropic.APIError, httpx.HTTPError) as e:
            raise LLMUnavailable(f"{type(e).__name__}: {str(e)[:300]}") from e
        return LLMResult(text, tin, tout, time.perf_counter() - start)

    def _anthropic(self, system, user, max_tokens, image):
        content: list | str = user
        if image:
            data, mime = image
            content = [
                {"type": "image", "source": {"type": "base64", "media_type": mime,
                                             "data": base64.b64encode(data).decode()}},
                {"type": "text", "text": user},
            ]
        resp = self._client.messages.create(
            model=config.MODEL_NAME, max_tokens=max_tokens, system=system,
            messages=[{"role": "user", "content": content}])
        text = "".join(b.text for b in resp.content if b.type == "text")
        return text, resp.usage.input_tokens, resp.usage.output_tokens

    def _gemini(self, system, user, max_tokens, image):
        parts = []
        if image:
            data, mime = image
            parts.append({"inlineData": {"mimeType": mime, "data": base64.b64encode(data).decode()}})
        parts.append({"text": user})
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": 0, "maxOutputTokens": 4096,
                                 "responseMimeType": "application/json"},
        }
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL}:generateContent"
        for essai in range(5):  # l'offre gratuite limite le nombre d'appels par minute : on attend puis on relance
            r = httpx.post(url, json=body, headers={"x-goog-api-key": config.GEMINI_API_KEY}, timeout=90)
            if r.status_code not in (429, 503) or essai == 4:
                break
            m = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', r.text)
            time.sleep(min(float(m.group(1)) + 2 if m else 15 * (essai + 1), 70))
        if r.status_code != 200:
            raise LLMUnavailable(f"Gemini {r.status_code}: {r.text[:300]}")
        j = r.json()
        cands = j.get("candidates") or []
        text = "".join(p.get("text", "") for p in (cands[0].get("content", {}).get("parts", []) if cands else []))
        usage = j.get("usageMetadata", {})
        return text, usage.get("promptTokenCount", 0), usage.get("candidatesTokenCount", 0)
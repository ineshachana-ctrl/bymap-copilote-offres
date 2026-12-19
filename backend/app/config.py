import os
from dotenv import load_dotenv

load_dotenv()

# Fournisseur du modèle : "anthropic" (par défaut, Claude Sonnet 5.5) ou "gemini" (offre gratuite).
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "anthropic").strip().lower()
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
MODEL_NAME = os.getenv("MODEL_NAME", "claude-sonnet-5-5")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
DB_PATH = os.getenv("DB_PATH", "./data/copilote.db")
# Prix en USD par million de tokens, à renseigner depuis la page tarifs officielle (0 pour une offre gratuite).
PRICE_INPUT_PER_MTOK = float(os.getenv("PRICE_INPUT_PER_MTOK") or 0)
PRICE_OUTPUT_PER_MTOK = float(os.getenv("PRICE_OUTPUT_PER_MTOK") or 0)
PROMPTS_DIR = os.path.join(os.path.dirname(__file__), "..", "prompts")


def active_model() -> str:
    return GEMINI_MODEL if LLM_PROVIDER == "gemini" else MODEL_NAME


def api_key() -> str:
    return GEMINI_API_KEY if LLM_PROVIDER == "gemini" else ANTHROPIC_API_KEY


def key_name() -> str:
    return "GEMINI_API_KEY" if LLM_PROVIDER == "gemini" else "ANTHROPIC_API_KEY"
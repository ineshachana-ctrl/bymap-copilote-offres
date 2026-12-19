import os
from . import config


def load_prompt(name: str) -> str:
    """Charge un prompt versionné depuis backend/prompts/ (ex: 'extract_v1')."""
    path = os.path.join(config.PROMPTS_DIR, f"{name}.md")
    with open(path, encoding="utf-8") as f:
        return f.read()

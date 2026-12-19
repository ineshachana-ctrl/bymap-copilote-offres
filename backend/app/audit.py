"""Journal SQLite : ce qui a été généré et ce qui a été validé."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS offers (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL,
  input_text TEXT NOT NULL,
  merchant_json TEXT NOT NULL,
  prompt_version TEXT NOT NULL,
  model TEXT NOT NULL,
  generated_json TEXT,
  generated_texts TEXT,
  alerts TEXT,
  latency_s REAL,
  cost_usd REAL,
  validated_json TEXT,
  validated_texts TEXT,
  validated_at TEXT,
  status TEXT NOT NULL DEFAULT 'brouillon'
);
"""


@contextmanager
def conn():
    os.makedirs(os.path.dirname(config.DB_PATH) or ".", exist_ok=True)
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    cols = {r["name"] for r in c.execute("PRAGMA table_info(offers)")}
    if "published_at" not in cols:  # migration d'un journal créé avant l'étape de publication
        c.execute("ALTER TABLE offers ADD COLUMN published_at TEXT")
    try:
        yield c
        c.commit()
    finally:
        c.close()


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def save_generated(input_text, merchant, prompt_version, model, offre, textes, alertes,
                   latency_s, cost_usd) -> int:
    with conn() as c:
        cur = c.execute(
            "INSERT INTO offers (created_at,input_text,merchant_json,prompt_version,model,"
            "generated_json,generated_texts,alerts,latency_s,cost_usd) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (now(), input_text, json.dumps(merchant, ensure_ascii=False), prompt_version, model,
             json.dumps(offre, ensure_ascii=False), json.dumps(textes, ensure_ascii=False),
             json.dumps(alertes, ensure_ascii=False), latency_s, cost_usd))
        return cur.lastrowid


def save_validated(offer_id: int, offre: dict, textes: dict) -> bool:
    with conn() as c:
        cur = c.execute(
            "UPDATE offers SET validated_json=?, validated_texts=?, validated_at=?, status='validée' "
            "WHERE id=?",
            (json.dumps(offre, ensure_ascii=False), json.dumps(textes, ensure_ascii=False),
             now(), offer_id))
        return cur.rowcount == 1


def get(offer_id: int):
    with conn() as c:
        row = c.execute("SELECT * FROM offers WHERE id=?", (offer_id,)).fetchone()
        return dict(row) if row else None


def list_all():
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM offers ORDER BY id DESC")]

def publish(offer_id: int) -> str:
    """Publication = action explicite du commerçant, possible seulement après validation.
    Retourne « ok », « inconnue » ou « non_validee ». Idempotent : republier garde la date d'origine."""
    with conn() as c:
        row = c.execute("SELECT status FROM offers WHERE id=?", (offer_id,)).fetchone()
        if not row:
            return "inconnue"
        if row["status"] == "publiée":
            return "ok"
        if row["status"] != "validée":
            return "non_validee"
        c.execute("UPDATE offers SET status='publiée', published_at=? WHERE id=?", (now(), offer_id))
        return "ok"

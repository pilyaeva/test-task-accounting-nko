import json
import os
from pathlib import Path

from sqlalchemy import URL


def database_url() -> URL:
    return URL.create(
        "postgresql+psycopg",
        username=os.getenv("POSTGRES_USER", "delonko"),
        password=os.getenv("POSTGRES_PASSWORD", "delonko"),
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "delonko"),
    )


def participant_categories() -> frozenset[str]:
    path = Path(__file__).with_name("categories.json")
    return frozenset(json.loads(path.read_text(encoding="utf-8")))

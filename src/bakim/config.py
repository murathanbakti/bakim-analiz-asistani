import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DB_PATH = ROOT / os.getenv("BAKIM_DB_PATH", "data/processed/bakim_analiz.db")
RAW_DB_PATH = ROOT / "data" / "raw" / "bakim.db"
REFERANS_TARIHI = "2026-06-30"
AGENT_MAX_ADIM = 10

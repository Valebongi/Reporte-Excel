import os
from dotenv import load_dotenv

load_dotenv()

# ── SQL Server (lectura de datos Olympus) ────────────────────────────────────
DB_CONFIG = {
    "server":   os.getenv("DB_SERVER",   "142.93.50.164"),
    "database": os.getenv("DB_NAME",     "OlympusDB"),
    "username": os.getenv("DB_USER",     "GrowthArg"),
    "password": os.getenv("DB_PASSWORD", "3Bh0m18Ru16P"),
    "driver":   os.getenv("DB_DRIVER",   "ODBC Driver 17 for SQL Server"),
}

# ── Google Sheets ────────────────────────────────────────────────────────────
GOOGLE_SHEETS_ID   = os.getenv("GOOGLE_SHEETS_ID", "")
GOOGLE_CREDS_FILE  = os.getenv("GOOGLE_CREDS_FILE", "credentials.json")
UPDATE_INTERVAL_MINUTES = int(os.getenv("UPDATE_INTERVAL_MINUTES", "60"))

MARKETING_SHEET_ID = os.getenv("MARKETING_SHEET_ID", "1inFEy0XbAsNNk2xh62rn02jlDJELGLTYA1qTNM1Qz2U")
MARKETING_TAB_NAME = os.getenv("MARKETING_TAB_NAME", "REP ABR")

# ── PostgreSQL (Railway) ─────────────────────────────────────────────────────
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@db:5432/analytics")

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

ANALYSIS_VERSION = "v2"

SENTIMENTS = ("positive", "negative", "mixed")

BATCH_SIZE = 8

MISMATCH_MIN_RATING = 5

SUMMARY_PROMPT_VERSION = "s2"

DB_PATH = BASE_DIR / "instance" / "quickbite.db"
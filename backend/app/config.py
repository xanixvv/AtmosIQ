
import os
from pathlib import Path
from dotenv import load_dotenv

# Backend directory
BACKEND_DIR = Path(__file__).resolve().parents[1]

# Load API key from backend/.env
load_dotenv(BACKEND_DIR / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
# XKDR API configuration
API_KEY = os.getenv("XKDR_API_KEY")
FIRMS_MAP_KEY = os.getenv("FIRMS_MAP_KEY")
FIRMS_BASE_URL = "https://firms.modaps.eosdis.nasa.gov/api"
XKDR_BASE_URL = "https://airquality.xkdr.org/v1"

# Model and station data paths
MODEL_PATH = BACKEND_DIR / "models" / "weather_xgboost_pm10.joblib"
STATION_FILE = BACKEND_DIR / "data" / "selected_station_coordinates.csv"

# Data freshness thresholds (hours)
FRESH_HOURS = 6
DELAYED_HOURS = 24

# Next.js frontend addresses
ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://atmos-iq-ten.vercel.app",
]
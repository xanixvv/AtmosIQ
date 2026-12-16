
import joblib

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.config import API_KEY, MODEL_PATH, ALLOWED_ORIGINS
from app.services.air_quality import get_stations, fetch_all_latest


app = FastAPI(
    title="AtmosIQ API",
    description="AtmosIQ atmospheric intelligence backend",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

pm10_model = None

try:
    if MODEL_PATH.exists():
        pm10_model = joblib.load(MODEL_PATH)
        print("PM10 forecasting model loaded successfully.")
    else:
        print("PM10 model file not found.")
except Exception as error:
    print("Model loading failed:", error)


@app.get("/")
def root():
    return {
        "name": "AtmosIQ API",
        "message": "AtmosIQ backend is running.",
        "docs": "/docs",
    }


@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "service": "AtmosIQ API",
        "xkdr_configured": bool(API_KEY),
        "pm10_model_loaded": pm10_model is not None,
    }


@app.get("/api/stations")
def stations():
    try:
        station_list = get_stations()
        return {
            "count": len(station_list),
            "stations": station_list,
        }
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to load station information.",
        )


@app.get("/api/air-quality/latest")
def latest_air_quality(
    city: str | None = Query(default=None),
    force_refresh: bool = Query(default=False),
):
    if not API_KEY:
        raise HTTPException(
            status_code=503,
            detail="XKDR API key is not configured.",
        )

    try:
        data = fetch_all_latest(force_refresh=force_refresh)

        if city:
            matches = [
                station
                for station in data["stations"]
                if station["city"].lower() == city.lower()
            ]

            if not matches:
                raise HTTPException(
                    status_code=404,
                    detail=f"City not found: {city}",
                )

            return {
                **data,
                "stations": matches,
                "count": len(matches),
            }

        return data

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve air-quality data.",
        )


@app.get("/api/forecast")
def forecast(
    station_id: str = Query(...),
    pollutant: str = Query(...),
):
    pollutant = pollutant.upper()

    if pollutant not in ["PM10", "PM2.5"]:
        raise HTTPException(
            status_code=400,
            detail="Supported pollutants are PM10 and PM2.5.",
        )

    valid_ids = {
        station["station_id"] for station in get_stations()
    }

    if station_id not in valid_ids:
        raise HTTPException(
            status_code=404,
            detail="Unknown monitoring station.",
        )

    return {
        "status": "not_ready",
        "station_id": station_id,
        "pollutant": pollutant,
        "horizon_hours": 48,
        "message": (
            "Forecast inference is not enabled yet. "
            "Recent hourly pollution history and compatible "
            "weather inputs must first be validated."
        ),
    }

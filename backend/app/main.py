
import joblib
import requests
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from app.services.analytics import build_daily_summaries
from app.config import API_KEY, MODEL_PATH, ALLOWED_ORIGINS
from app.services.air_quality import get_stations, fetch_all_latest
from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo
from app.services.aqi import (
    calculate_sub_index,
    get_aqi_category,
)
from app.services.history import fetch_station_history
from app.services.ml_intelligence import (
    get_model_status,
    get_model_performance,
    get_experiment_inventory,
)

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


@app.get("/api/air-quality/history")
def air_quality_history(
    station_id: str = Query(...),
    pollutant: str = Query(...),
    start: date = Query(...),
    end: date = Query(...),
):
    pollutant = pollutant.upper()

    if pollutant not in ["PM10", "PM2.5"]:
        raise HTTPException(
            status_code=400,
            detail="Supported pollutants are PM10 and PM2.5.",
        )

    if end < start:
        raise HTTPException(
            status_code=400,
            detail="End date must not be before start date.",
        )

    if (end - start).days > 90:
        raise HTTPException(
            status_code=400,
            detail="Maximum historical query range is 90 days.",
        )

    if end > date.today():
        raise HTTPException(
            status_code=400,
            detail="End date cannot be in the future.",
        )

    stations = get_stations()

    station = next(
        (
            item for item in stations
            if item["station_id"] == station_id
        ),
        None,
    )

    if station is None:
        raise HTTPException(
            status_code=404,
            detail="Unknown monitoring station.",
        )

    try:
        observations = fetch_station_history(
            station_id=station_id,
            pollutant=pollutant,
            start_date=start,
            end_date=end,
        )

        return {
            "source": "XKDR",
            "retrieved_at": datetime.now(
                ZoneInfo("Asia/Kolkata")
            ).isoformat(),
            "station": station,
            "pollutant": pollutant,
            "unit": "µg/m³",
            "requested_period": {
                "start": start.isoformat(),
                "end": end.isoformat(),
            },
            "count": len(observations),
            "observations": observations,
        }

    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve historical data from XKDR.",
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to process historical observations.",
        )


@app.get("/api/air-quality/daily")
def daily_air_quality(
    station_id: str = Query(...),
    start: date = Query(...),
    end: date = Query(...),
):
    if end < start:
        raise HTTPException(
            status_code=400,
            detail="End date must not be before start date.",
        )

    if (end - start).days > 90:
        raise HTTPException(
            status_code=400,
            detail="Maximum query range is 90 days.",
        )

    today_ist = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    if end > today_ist:
        raise HTTPException(
            status_code=400,
            detail="End date cannot be in the future.",
        )

    stations = get_stations()

    station = next(
        (
            item for item in stations
            if item["station_id"] == station_id
        ),
        None,
    )

    if station is None:
        raise HTTPException(
            status_code=404,
            detail="Unknown monitoring station.",
        )

    try:
        pm25 = fetch_station_history(
            station_id, "PM2.5", start, end
        )

        pm10 = fetch_station_history(
            station_id, "PM10", start, end
        )

        summaries = build_daily_summaries(
            pm25,
            pm10,
            start,
            end,
        )

        return {
            "source": "XKDR",
            "retrieved_at": datetime.now(
                ZoneInfo("Asia/Kolkata")
            ).isoformat(),
            "station": station,
            "unit": "µg/m³",
            "requested_period": {
                "start": start.isoformat(),
                "end": end.isoformat(),
            },
            "days": len(summaries),
            "daily_summaries": summaries,
            "note": (
                "Daily statistics are calculated from "
                "available hourly observations. "
                "They are pollutant concentrations, not AQI."
            ),
        }

    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve data from XKDR.",
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to calculate daily summaries.",
        )


@app.get("/api/air-quality/aqi")
def air_quality_aqi(
    station_id: str = Query(...),
    start: date = Query(...),
    end: date = Query(...),
):
    if end < start:
        raise HTTPException(
            status_code=400,
            detail="End date must not be before start date.",
        )

    if (end - start).days > 90:
        raise HTTPException(
            status_code=400,
            detail="Maximum query range is 90 days.",
        )

    today_ist = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    if end > today_ist:
        raise HTTPException(
            status_code=400,
            detail="End date cannot be in the future.",
        )

    stations = get_stations()

    station = next(
        (
            item for item in stations
            if item["station_id"] == station_id
        ),
        None,
    )

    if station is None:
        raise HTTPException(
            status_code=404,
            detail="Unknown monitoring station.",
        )

    try:
        pm25 = fetch_station_history(
            station_id, "PM2.5", start, end
        )
        pm10 = fetch_station_history(
            station_id, "PM10", start, end
        )

        summaries = build_daily_summaries(
            pm25, pm10, start, end
        )

        results = []

        for day in summaries:
            pollutant_indices = {}

            for pollutant in ["PM2.5", "PM10"]:
                data = day[pollutant]

                if data["valid_hours"] < 16:
                    pollutant_indices[pollutant] = {
                        "sub_index": None,
                        "status": "insufficient_data",
                        "valid_hours": data["valid_hours"],
                    }
                    continue

                value = data["average"]

                sub_index = calculate_sub_index(
                    pollutant, value
                )

                pollutant_indices[pollutant] = {
                    "average_concentration": value,
                    "sub_index": sub_index,
                    "category": get_aqi_category(
                        sub_index
                    ),
                    "valid_hours": data["valid_hours"],
                    "freshness": data["freshness"],
                }

            results.append({
                "date": day["date"],
                "pollutant_sub_indices": pollutant_indices,
                "overall_aqi": None,
                "overall_aqi_status": (
                    "insufficient_pollutant_coverage"
                ),
            })

        return {
            "source": "XKDR",
            "station": station,
            "unit": "µg/m³",
            "methodology": "CPCB India AQI",
            "requested_period": {
                "start": start.isoformat(),
                "end": end.isoformat(),
            },
            "days": len(results),
            "results": results,
            "note": (
                "Individual PM2.5 and PM10 sub-indices "
                "are calculated where at least 16 hourly "
                "observations are available. Overall AQI "
                "is not reported because three pollutants "
                "are required, including at least one "
                "particulate pollutant."
            ),
        }

    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve data from XKDR.",
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to calculate AQI.",
        )

@app.get("/api/models/status")
def models_status():
    return get_model_status(
        pm10_model_loaded=pm10_model is not None
    )


@app.get("/api/models/performance")
def models_performance():
    return get_model_performance()


@app.get("/api/models/experiments")
def models_experiments():
    return get_experiment_inventory()
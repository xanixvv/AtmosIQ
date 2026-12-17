import logging
import joblib
import requests

from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.config import API_KEY, MODEL_PATH, ALLOWED_ORIGINS

from app.services.analytics import build_daily_summaries
from app.services.air_quality import get_stations, fetch_all_latest
from app.services.aqi import (
    calculate_sub_index,
    get_aqi_category,
    calculate_overall_aqi,
)
from app.services.history import fetch_station_history

from app.services.ml_intelligence import (
    get_model_status,
    get_model_performance,
    get_experiment_inventory,
)

from app.services.forecasting import (
    predict_pm10_48h,
    predict_pm25_48h,
)

from app.services.weather import fetch_weather_for_timestamp
from app.services.firewatch import fetch_fire_detections
from app.services.gemini_chat import generate_atmosiq_reply


# --------------------------------------------------
# LOGGING
# --------------------------------------------------

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("atmosiq")

IST = ZoneInfo("Asia/Kolkata")


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


# --------------------------------------------------
# APPLICATION
# --------------------------------------------------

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


# --------------------------------------------------
# LOAD PM10 MODEL — TEMPORARILY DISABLED FOR DIAGNOSTICS
# --------------------------------------------------

pm10_model = None

logger.warning(
    "PM10 model loading disabled temporarily for crash isolation."
)


# --------------------------------------------------
# SHARED HELPERS
# --------------------------------------------------

SUPPORTED_POLLUTANTS = {"PM2.5", "PM10"}


def get_station_or_404(station_id: str):
    """
    Retrieve a monitoring station by its ID.

    Returns 404 if the station does not exist.
    Returns 502 if station information cannot be retrieved.
    """

    try:
        station_list = get_stations()

    except Exception:
        logger.exception("Unable to retrieve monitoring stations.")

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve monitoring station information.",
        )

    station = next(
        (
            item for item in station_list
            if item["station_id"] == station_id
        ),
        None,
    )

    if station is None:
        raise HTTPException(
            status_code=404,
            detail="Unknown monitoring station.",
        )

    return station


def validate_pollutant(pollutant: str) -> str:
    pollutant = pollutant.upper()

    if pollutant not in SUPPORTED_POLLUTANTS:
        raise HTTPException(
            status_code=400,
            detail="Supported pollutants are PM2.5 and PM10.",
        )

    return pollutant


def validate_date_range(start: date, end: date):
    """
    Validate historical query dates.
    """

    today = datetime.now(IST).date()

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

    if end > today:
        raise HTTPException(
            status_code=400,
            detail="End date cannot be in the future.",
        )


def get_provider_error_response():
    """
    Common response for XKDR historical-data failures.
    """

    return {
        "status": "unavailable",
        "source": "XKDR",
        "reason": "provider_error",
        "message": (
            "Historical air-quality data is temporarily "
            "unavailable from the data provider."
        ),
    }


def forecast_not_ready(
    station_id: str,
    pollutant: str,
    reason: str,
    message: str,
    **extra,
):
    """
    Standard response for forecasts that cannot safely
    be generated.
    """

    return {
        "status": "not_ready",
        "forecast_available": False,
        "station_id": station_id,
        "pollutant": pollutant,
        "horizon_hours": 48,
        "reason": reason,
        "message": message,
        **extra,
    }


# --------------------------------------------------
# ROOT
# --------------------------------------------------

@app.get("/")
def root():
    return {
        "name": "AtmosIQ API",
        "message": "AtmosIQ backend is running.",
        "docs": "/docs",
    }


# --------------------------------------------------
# HEALTH
# --------------------------------------------------

@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "service": "AtmosIQ API",
        "xkdr_configured": bool(API_KEY),
        "pm10_model_loaded": pm10_model is not None,
    }


# --------------------------------------------------
# DIAGNOSTICS (safe to remove once everything works)
# --------------------------------------------------

@app.get("/api/debug/xkdr")
def debug_xkdr():
    """Make one real XKDR request and report exactly what happened."""
    import time as _time
    from app.config import XKDR_BASE_URL, FIRMS_MAP_KEY

    report = {
        "xkdr_key_set": bool(API_KEY),
        "xkdr_key_length": len(API_KEY or ""),
        "firms_key_set": bool(FIRMS_MAP_KEY),
        "xkdr_base_url": XKDR_BASE_URL,
    }

    try:
        station = get_stations()[0]
    except Exception as exc:
        report["stations_error"] = f"{type(exc).__name__}: {exc}"
        return report

    report["station"] = station["station_id"]

    now = datetime.now(IST)
    started = _time.monotonic()

    try:
        response = requests.get(
            f"{XKDR_BASE_URL}/measurements",
            headers={"Authorization": f"Bearer {API_KEY}"},
            params={
                "station": station["station_id"],
                "parameter": "PM2.5",
                "start": (now - timedelta(days=3)).strftime("%Y-%m-%d"),
                "end": (now + timedelta(days=1)).strftime("%Y-%m-%d"),
                "agg": "hourly",
                "format": "csv",
            },
            timeout=(5, 40),
        )
        report["http_status"] = response.status_code
        report["seconds"] = round(_time.monotonic() - started, 2)
        report["response_preview"] = response.text[:300]
    except Exception as exc:
        report["seconds"] = round(_time.monotonic() - started, 2)
        report["error"] = f"{type(exc).__name__}: {exc}"

    # --- NASA FIRMS test (one source, 1 day) ---
    firms = {}
    report["firms_test"] = firms

    if not FIRMS_MAP_KEY:
        firms["error"] = "FIRMS_MAP_KEY is not set on this server."
        return report

    started = _time.monotonic()

    try:
        fire_response = requests.get(
            "https://firms.modaps.eosdis.nasa.gov/api/area/csv/"
            f"{FIRMS_MAP_KEY}/VIIRS_SNPP_NRT/68.1,6.5,97.5,35.7/1",
            timeout=(5, 40),
        )
        firms["http_status"] = fire_response.status_code
        firms["seconds"] = round(_time.monotonic() - started, 2)
        firms["rows"] = max(len(fire_response.text.strip().splitlines()) - 1, 0)
        firms["response_preview"] = fire_response.text[:200].replace(FIRMS_MAP_KEY, "***")
    except Exception as exc:
        firms["seconds"] = round(_time.monotonic() - started, 2)
        firms["error"] = str(f"{type(exc).__name__}: {exc}").replace(FIRMS_MAP_KEY, "***")

    return report


# --------------------------------------------------
# STATIONS
# --------------------------------------------------

@app.get("/api/stations")
def stations():
    try:
        station_list = get_stations()

        return {
            "count": len(station_list),
            "stations": station_list,
        }

    except Exception:
        logger.exception("Unable to load stations.")

        raise HTTPException(
            status_code=500,
            detail="Unable to load station information.",
        )


# --------------------------------------------------
# LATEST AIR QUALITY
# --------------------------------------------------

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

    except requests.RequestException:
        logger.exception("Latest air-quality provider request failed.")

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve air-quality data from XKDR.",
        )

    except Exception:
        logger.exception("Latest air-quality request failed.")

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve air-quality data.",
        )


# --------------------------------------------------
# FORECAST
# --------------------------------------------------

@app.get("/api/forecast")
def forecast(
    station_id: str = Query(...),
    pollutant: str = Query(...),
):
    pollutant = validate_pollutant(pollutant)

    # STEP 1: VALIDATE STATION

    station = get_station_or_404(station_id)

    now = datetime.now(IST)

    # STEP 2: FETCH POLLUTION HISTORY

    try:
        observations = fetch_station_history(
            station_id=station_id,
            pollutant=pollutant,
            start_date=now.date() - timedelta(days=3),
            end_date=now.date(),
        )

    except requests.HTTPError as exc:
        status_code = (
            exc.response.status_code
            if exc.response is not None
            else None
        )

        logger.exception(
            "XKDR history HTTP error: station=%s pollutant=%s status=%s",
            station_id,
            pollutant,
            status_code,
        )

        if status_code is not None and status_code >= 500:
            return forecast_not_ready(
                station_id,
                pollutant,
                "provider_error",
                (
                    "XKDR historical data is temporarily unavailable. "
                    "A forecast cannot be generated until the provider "
                    "returns usable observations."
                ),
                source="XKDR",
                forecast_available=False,
            )

        raise HTTPException(
            status_code=502,
            detail="XKDR pollution-history provider is unavailable.",
        )

    except requests.RequestException:
        logger.exception(
            "XKDR history connection failed: station=%s pollutant=%s",
            station_id,
            pollutant,
        )

        return forecast_not_ready(
            station_id,
            pollutant,
            "provider_connection_error",
            "Unable to connect to the XKDR historical-data provider.",
            source="XKDR",
            forecast_available=False,
        )

    except Exception:
        logger.exception("Unexpected pollution-history failure.")

        raise HTTPException(
            status_code=500,
            detail="Unable to process pollution-history data.",
        )

    # STEP 3: CHECK OBSERVATIONS

    if not observations:
        return forecast_not_ready(
            station_id,
            pollutant,
            "no_observations",
            "No pollution observations are available for forecasting.",
        )

    # STEP 4: VALIDATE OBSERVATIONS AND FRESHNESS

    try:
        observations = sorted(
            observations,
            key=lambda item: item["observed_at"],
        )

        latest = observations[-1]

        latest_time = datetime.fromisoformat(
            latest["observed_at"]
        )

        if latest_time.tzinfo is None:
            latest_time = latest_time.replace(tzinfo=IST)
        else:
            latest_time = latest_time.astimezone(IST)

        age_hours = (
            now - latest_time
        ).total_seconds() / 3600

        if age_hours < 0 or age_hours > 6:
            return forecast_not_ready(
                station_id,
                pollutant,
                "stale_observations",
                (
                    "Forecast unavailable because the latest "
                    "pollution observation is not sufficiently recent."
                ),
                latest_observation=latest_time.isoformat(),
                observation_age_hours=round(age_hours, 2),
            )

    except (KeyError, TypeError, ValueError):
        logger.exception("Invalid pollution observation data.")

        return forecast_not_ready(
            station_id,
            pollutant,
            "invalid_observation_data",
            "Pollution observations could not be validated.",
        )

    # STEP 5: PM2.5 PERSISTENCE FORECAST

    if pollutant == "PM2.5":

        try:
            prediction = predict_pm25_48h(observations)

        except ValueError as error:
            return forecast_not_ready(
                station_id,
                pollutant,
                "invalid_input_data",
                str(error),
            )

        except Exception:
            logger.exception("PM2.5 forecast calculation failed.")

            raise HTTPException(
                status_code=500,
                detail="PM2.5 forecast calculation failed.",
            )

    # STEP 6: PM10 WEATHER-BASED XGBOOST FORECAST

    else:

        if pm10_model is None:
            return forecast_not_ready(
                station_id,
                pollutant,
                "model_unavailable",
                "PM10 forecasting model is not loaded.",
            )

        try:
            weather = fetch_weather_for_timestamp(
                station,
                latest_time,
            )

        except requests.RequestException:
            logger.exception(
                "Open-Meteo request failed for station=%s",
                station_id,
            )

            return forecast_not_ready(
                station_id,
                pollutant,
                "weather_provider_error",
                "Weather data is temporarily unavailable.",
                source="Open-Meteo",
                latest_observation=latest_time.isoformat(),
            )

        if weather is None:
            return forecast_not_ready(
                station_id,
                pollutant,
                "weather_unavailable",
                (
                    "Weather data matching the latest pollution "
                    "observation is unavailable."
                ),
                latest_observation=latest_time.isoformat(),
            )

        try:
            prediction = predict_pm10_48h(
                pm10_model,
                station_id,
                observations,
                weather,
            )

        except ValueError as error:
            return forecast_not_ready(
                station_id,
                pollutant,
                "invalid_input_data",
                str(error),
            )

        except Exception:
            logger.exception("PM10 forecast calculation failed.")

            raise HTTPException(
                status_code=500,
                detail="PM10 forecast calculation failed.",
            )

    # STEP 7: SUCCESS RESPONSE

    return {
        "status": "success",
        "forecast_available": True,
        "source": "XKDR",
        "station": station,
        "pollutant": pollutant,
        "horizon_hours": 48,
        "forecast": prediction,
        "data_quality": {
            "latest_observation": latest_time.isoformat(),
            "observation_age_hours": round(age_hours, 2),
            "observations_available": len(observations),
            "weather_matched": pollutant == "PM10",
        },
    }


# --------------------------------------------------
# HISTORICAL AIR QUALITY
# --------------------------------------------------

@app.get("/api/air-quality/history")
def air_quality_history(
    station_id: str = Query(...),
    pollutant: str = Query(...),
    start: date = Query(...),
    end: date = Query(...),
):
    pollutant = validate_pollutant(pollutant)
    validate_date_range(start, end)

    station = get_station_or_404(station_id)

    try:
        observations = fetch_station_history(
            station_id=station_id,
            pollutant=pollutant,
            start_date=start,
            end_date=end,
        )

        return {
            "source": "XKDR",
            "retrieved_at": datetime.now(IST).isoformat(),
            "station": station,
            "pollutant": pollutant,
            "unit": "µg/m³",
            "requested_period": {
                "start": start.isoformat(),
                "end": end.isoformat(),
            },
            "count": len(observations),
            "observations": observations,
            "data_status": (
                "available" if observations else "no_observations"
            ),
        }

    except requests.RequestException:
        logger.exception("XKDR historical data request failed.")

        raise HTTPException(
            status_code=502,
            detail=get_provider_error_response(),
        )

    except Exception:
        logger.exception("Historical data processing failed.")

        raise HTTPException(
            status_code=500,
            detail="Unable to process historical observations.",
        )


# --------------------------------------------------
# DAILY AIR QUALITY
# --------------------------------------------------

@app.get("/api/air-quality/daily")
def daily_air_quality(
    station_id: str = Query(...),
    start: date = Query(...),
    end: date = Query(...),
):
    validate_date_range(start, end)

    station = get_station_or_404(station_id)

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
            "retrieved_at": datetime.now(IST).isoformat(),
            "station": station,
            "unit": "µg/m³",
            "requested_period": {
                "start": start.isoformat(),
                "end": end.isoformat(),
            },
            "days": len(summaries),
            "daily_summaries": summaries,
            "data_status": (
                "available" if summaries else "no_observations"
            ),
            "note": (
                "Daily statistics are calculated from "
                "available hourly observations. "
                "They are pollutant concentrations, not AQI."
            ),
        }

    except requests.RequestException:
        logger.exception("Daily air-quality data request failed.")

        raise HTTPException(
            status_code=502,
            detail=get_provider_error_response(),
        )

    except Exception:
        logger.exception("Daily summary calculation failed.")

        raise HTTPException(
            status_code=500,
            detail="Unable to calculate daily summaries.",
        )



# --------------------------------------------------
# AQI
# --------------------------------------------------

@app.get("/api/air-quality/aqi")
def air_quality_aqi(
    station_id: str = Query(...),
    start: date = Query(...),
    end: date = Query(...),
):
    validate_date_range(start, end)
    station = get_station_or_404(station_id)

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

        results = []

        for day in summaries:
            pollutant_indices = {}

            for pollutant in ("PM2.5", "PM10"):
                data = day[pollutant]
                value = data["average"]

                if (
                    data["valid_hours"] < 16
                    or value is None
                ):
                    pollutant_indices[pollutant] = {
                        "average_concentration": value,
                        "sub_index": None,
                        "category": None,
                        "status": "insufficient_data",
                        "valid_hours": data["valid_hours"],
                    }
                    continue

                sub_index = calculate_sub_index(
                    pollutant,
                    value,
                )

                pollutant_indices[pollutant] = {
                    "average_concentration": value,
                    "sub_index": sub_index,
                    "category": get_aqi_category(sub_index),
                    "status": "calculated",
                    "valid_hours": data["valid_hours"],
                    "freshness": data["freshness"],
                }

            # CPCB overall AQI requires at least three
            # valid pollutant sub-indices. We currently
            # retrieve only two, so never fabricate an AQI.
            results.append({
                "date": day["date"],
                "pollutant_sub_indices": pollutant_indices,
                "overall_aqi": None,
                "overall_aqi_category": None,
                "overall_aqi_status": (
                    "insufficient_pollutant_coverage"
                ),
                "pollutants_available": [
                    pollutant
                    for pollutant, data in pollutant_indices.items()
                    if data["sub_index"] is not None
                ],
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
                "PM2.5 and PM10 sub-indices are calculated "
                "when at least 16 valid hourly observations "
                "are available. Overall AQI is withheld "
                "until at least three valid pollutant "
                "sub-indices are available."
            ),
        }

    except Exception:
        logger.exception(
            "AQI calculation failed for station %s",
            station_id,
        )
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve AQI history from the provider.",
        )


# --------------------------------------------------
# MODEL INTELLIGENCE
# --------------------------------------------------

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


# --------------------------------------------------
# FIREWATCH DETECTIONS
# --------------------------------------------------

@app.get("/api/firewatch/detections")
def firewatch_detections(
    days: int = Query(default=1, ge=1, le=5),
    radius_km: float = Query(default=100, ge=1, le=250),
):
    try:
        return {
            "status": "success",
            **fetch_fire_detections(days, radius_km),
        }

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        )

    except requests.RequestException:
        logger.exception("NASA FIRMS request failed.")

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve NASA FIRMS data.",
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# --------------------------------------------------
# FIREWATCH SUMMARY
# --------------------------------------------------

@app.get("/api/firewatch/summary")
def firewatch_summary(
    days: int = Query(default=1, ge=1, le=5),
    radius_km: float = Query(default=100, ge=1, le=250),
):
    try:
        data = fetch_fire_detections(days, radius_km)

        return {
            "status": "success",
            "source": data["source"],
            "retrieved_at": data["retrieved_at"],
            "period_days": data["period_days"],
            "total_detections": data["detection_count"],
            "stations": data["stations"],
            "interpretation": data["interpretation"],
        }

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        )

    except requests.RequestException:
        logger.exception("NASA FIRMS summary request failed.")

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve NASA FIRMS data.",
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# --------------------------------------------------
# FIREWATCH CLUSTERS
# --------------------------------------------------

@app.get("/api/firewatch/clusters")
def firewatch_clusters(
    days: int = Query(default=1, ge=1, le=5),
    radius_km: float = Query(default=100, gt=0, le=250),
):
    try:
        result = fetch_fire_detections(
            days=days,
            radius_km=radius_km,
        )

        return {
            "status": result.get("status", "success"),
            "source": result.get("source", "NASA FIRMS"),
            "retrieved_at": result.get("retrieved_at"),
            "period_days": days,
            "cluster_radius_km": result.get(
                "cluster_radius_km", 5.0
            ),
            "cluster_count": result.get("cluster_count", 0),
            "clusters": result.get("clusters", []),
            "interpretation": (
                "Clusters represent geographically grouped satellite "
                "thermal anomalies. They are not independently confirmed fires."
            ),
        }

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        )

    except requests.RequestException:
        logger.exception("NASA FIRMS cluster request failed.")

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve NASA FIRMS data.",
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# --------------------------------------------------
# ATMOSIQ AI CHAT
# --------------------------------------------------

@app.post("/api/chat")
def atmosiq_chat(request: ChatRequest):
    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty.",
        )

    try:
        return generate_atmosiq_reply(message)

    except RuntimeError as error:
        error_message = str(error)

        if "not configured" in error_message.lower():
            raise HTTPException(
                status_code=503,
                detail="AtmosIQ AI is not configured.",
            )

        logger.exception("AtmosIQ AI runtime error.")

        raise HTTPException(
            status_code=502,
            detail="AtmosIQ AI could not generate a response.",
        )

    except Exception:
        logger.exception("AtmosIQ AI unexpected error.")

        raise HTTPException(
            status_code=500,
            detail="Unexpected AtmosIQ AI error.",
        )
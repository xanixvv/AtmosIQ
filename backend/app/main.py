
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
from app.services.aqi import calculate_sub_index, get_aqi_category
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


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

IST = ZoneInfo("Asia/Kolkata")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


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
# LOAD PM10 MODEL
# --------------------------------------------------

pm10_model = None

try:
    if MODEL_PATH.exists():
        pm10_model = joblib.load(MODEL_PATH)
        logger.info("PM10 forecasting model loaded successfully.")
    else:
        logger.warning("PM10 model file not found.")

except Exception:
    logger.exception("PM10 model loading failed.")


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
    pollutant = pollutant.upper()

    if pollutant not in ["PM10", "PM2.5"]:
        raise HTTPException(
            status_code=400,
            detail="Supported pollutants are PM10 and PM2.5.",
        )

    # ----------------------------------------------
    # VALIDATE STATION
    # ----------------------------------------------

    try:
        station_list = get_stations()

    except Exception:
        logger.exception("Unable to retrieve monitoring stations.")

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve monitoring stations.",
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

    now = datetime.now(IST)

    # ----------------------------------------------
    # STEP 1: FETCH POLLUTION HISTORY
    # ----------------------------------------------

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

        if status_code == 500 or (
            status_code is not None and status_code >= 500
        ):
            return {
                "status": "not_ready",
                "station_id": station_id,
                "pollutant": pollutant,
                "horizon_hours": 48,
                "reason": "provider_error",
                "message": (
                    "XKDR historical data is temporarily unavailable. "
                    "A forecast cannot be generated."
                ),
            }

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

        raise HTTPException(
            status_code=502,
            detail="Unable to connect to XKDR historical data provider.",
        )

    except Exception:
        logger.exception(
            "Unexpected pollution-history failure."
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to process pollution-history data.",
        )

    # ----------------------------------------------
    # STEP 2: CHECK OBSERVATIONS
    # ----------------------------------------------

    if not observations:
        return {
            "status": "not_ready",
            "station_id": station_id,
            "pollutant": pollutant,
            "horizon_hours": 48,
            "reason": "no_observations",
            "message": "No recent pollution observations are available.",
        }

    # ----------------------------------------------
    # STEP 3: VALIDATE DATA FRESHNESS
    # ----------------------------------------------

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
            return {
                "status": "not_ready",
                "station_id": station_id,
                "pollutant": pollutant,
                "horizon_hours": 48,
                "reason": "stale_observations",
                "latest_observation": latest_time.isoformat(),
                "observation_age_hours": round(age_hours, 2),
                "message": (
                    "Forecast unavailable because the latest "
                    "pollution observation is not sufficiently recent."
                ),
            }

    except (KeyError, TypeError, ValueError):
        logger.exception("Invalid pollution observation data.")

        return {
            "status": "not_ready",
            "station_id": station_id,
            "pollutant": pollutant,
            "horizon_hours": 48,
            "reason": "invalid_observation_data",
            "message": "Pollution observations could not be validated.",
        }

    # ----------------------------------------------
    # STEP 4: PM2.5 PERSISTENCE FORECAST
    # ----------------------------------------------

    if pollutant == "PM2.5":

        try:
            prediction = predict_pm25_48h(observations)

        except ValueError as error:
            return {
                "status": "not_ready",
                "station_id": station_id,
                "pollutant": pollutant,
                "reason": "invalid_input_data",
                "message": str(error),
            }

        except Exception:
            logger.exception("PM2.5 forecast calculation failed.")

            raise HTTPException(
                status_code=500,
                detail="PM2.5 forecast calculation failed.",
            )

    # ----------------------------------------------
    # STEP 5: PM10 WEATHER-BASED XGBOOST FORECAST
    # ----------------------------------------------

    else:

        if pm10_model is None:
            return {
                "status": "not_ready",
                "station_id": station_id,
                "pollutant": pollutant,
                "reason": "model_unavailable",
                "message": "PM10 forecasting model is not loaded.",
            }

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

            raise HTTPException(
                status_code=502,
                detail="Open-Meteo weather provider is unavailable.",
            )

        if weather is None:
            return {
                "status": "not_ready",
                "station_id": station_id,
                "pollutant": pollutant,
                "reason": "weather_unavailable",
                "latest_observation": latest_time.isoformat(),
                "message": (
                    "Weather data matching the latest pollution "
                    "observation is unavailable."
                ),
            }

        try:
            prediction = predict_pm10_48h(
                pm10_model,
                station_id,
                observations,
                weather,
            )

        except ValueError as error:
            return {
                "status": "not_ready",
                "station_id": station_id,
                "pollutant": pollutant,
                "reason": "invalid_input_data",
                "message": str(error),
            }

        except Exception:
            logger.exception("PM10 forecast calculation failed.")

            raise HTTPException(
                status_code=500,
                detail="PM10 forecast calculation failed.",
            )

    # ----------------------------------------------
    # STEP 6: SUCCESS RESPONSE
    # ----------------------------------------------

    return {
        "status": "success",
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

    if end > datetime.now(IST).date():
        raise HTTPException(
            status_code=400,
            detail="End date cannot be in the future.",
        )

    station = next(
        (
            item for item in get_stations()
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
        }

    except requests.RequestException:
        logger.exception("XKDR historical data request failed.")

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve historical data from XKDR.",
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
    today_ist = datetime.now(IST).date()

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

    if end > today_ist:
        raise HTTPException(
            status_code=400,
            detail="End date cannot be in the future.",
        )

    station = next(
        (
            item for item in get_stations()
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
            "retrieved_at": datetime.now(IST).isoformat(),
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
        logger.exception("Daily air-quality data request failed.")

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve data from XKDR.",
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
    today_ist = datetime.now(IST).date()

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

    if end > today_ist:
        raise HTTPException(
            status_code=400,
            detail="End date cannot be in the future.",
        )

    station = next(
        (
            item for item in get_stations()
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
                    pollutant,
                    value,
                )

                pollutant_indices[pollutant] = {
                    "average_concentration": value,
                    "sub_index": sub_index,
                    "category": get_aqi_category(sub_index),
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
        logger.exception("AQI data request failed.")

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve data from XKDR.",
        )

    except Exception:
        logger.exception("AQI calculation failed.")

        raise HTTPException(
            status_code=500,
            detail="Unable to calculate AQI.",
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

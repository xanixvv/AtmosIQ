
# AtmosIQ Backend API Documentation

## Project Overview

AtmosIQ is an atmospheric intelligence platform built with FastAPI and Next.js.

- Backend: FastAPI
- Frontend: Next.js
- Backend URL: http://localhost:8000
- Frontend URL: http://localhost:3000
- Swagger: http://localhost:8000/docs

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API root |
| GET | `/api/health` | Backend health |
| GET | `/api/stations` | Monitoring stations |
| GET | `/api/air-quality/latest` | Latest pollution data |
| GET | `/api/air-quality/history` | Hourly historical data |
| GET | `/api/air-quality/daily` | Daily summaries |
| GET | `/api/air-quality/aqi` | AQI calculations |
| GET | `/api/forecast` | 48-hour forecast |
| GET | `/api/models/status` | Model status |
| GET | `/api/models/performance` | Model metrics |
| GET | `/api/models/experiments` | Experiment inventory |
| GET | `/api/firewatch/detections` | Satellite detections |
| GET | `/api/firewatch/summary` | Station activity |
| GET | `/api/firewatch/clusters` | Hotspot clusters |

## Forecasting

- PM10: Weather-based XGBoost.
- PM2.5: Persistence baseline.
- Forecast horizon: 48 hours.

Forecasting requires valid historical observations. Stale data must not be presented as a live forecast.

XKDR currently returns HTTP 500 for recent history requests. The frontend should handle HTTP 502 with a clear data-unavailable message.

## Air Quality and AQI

Supported pollutants: PM2.5 and PM10.

AQI calculations use CPCB pollutant breakpoints. The available feed does not guarantee sufficient pollutants for an overall AQI.

## Machine Learning

Available model information:
- Model status
- Offline evaluation metrics
- Experiment inventory

Metrics include MAE, RMSE, R² and WAPE. These are offline evaluation results, not guaranteed live forecast accuracy.

## FireWatch

FireWatch uses NASA FIRMS satellite thermal-anomaly observations.

Available functionality:
- Satellite detections
- Station summaries
- Hotspot clustering

A thermal anomaly is not necessarily a confirmed fire.

## Data Freshness

Possible states:
- `fresh`
- `delayed`
- `stale`
- `unknown`

Always preserve timestamps and freshness indicators. Timestamps use IST.

## Error Handling

| Status | Meaning |
|---|---|
| 200 | Successful request |
| 404 | Resource not found |
| 422 | Invalid parameters |
| 500 | Internal backend error |
| 502 | External provider unavailable |

Never treat missing data as zero pollution.

## CORS

Allowed origins:
- `http://localhost:3000`
- `http://127.0.0.1:3000`

## Start Backend

```powershell
uvicorn app.main:app --reload
```

## Frontend Integration Rules

1. Reuse existing backend APIs.
2. Do not duplicate AQI or forecasting logic.
3. Do not hardcode pollution readings.
4. Preserve timestamps and freshness.
5. Handle stale and unavailable data.
6. Reuse FireWatch detection and cluster results.
7. Coordinate chatbot integration separately.
8. Check `/docs` for exact response schemas.

---

AtmosIQ Backend API Reference  
Version 1.0


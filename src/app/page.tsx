
"use client";

import dynamic from "next/dynamic";
import { useEffect, useMemo, useState } from "react";
import Header from "@/components/Header";

import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  ArrowRight,
  ChevronRight,
  Radio,
  Satellite,
  ShieldCheck,
  Clock3,
  MapPin,
  Eye,
  Flame,
  RefreshCw,
  Database,
} from "lucide-react";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  getLatestAirQuality,
  getFireWatchDetections,
} from "@/lib/atmosiq-api";

const IndiaMap = dynamic(() => import("@/components/IndiaMap"), {
  ssr: false,
  loading: () => (
    <div className="map-loading">
      Preparing the India air-quality map…
    </div>
  ),
});

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";

type Observation = {
  pollutant: string;
  value: number;
  unit: string;
  observed_at: string;
  freshness: "fresh" | "delayed" | "stale" | "unknown";
};

type Station = {
  station_id: string;
  station_name: string;
  city: string;
  state: string;
  latitude: number;
  longitude: number;
  observations: {
    "PM2.5": Observation | null;
    PM10: Observation | null;
  };
};

type HistoryResponse = {
  station: {
    station_id: string;
    station_name: string;
  };
  pollutant: string;
  unit: string;
  count: number;
  observations: {
    observed_at: string;
    value: number;
    freshness: string;
  }[];
};

type FireWatchData = {
  status: string;
  source: string;
  retrieved_at: string;
  period_days: number;
  detection_count: number;
  cluster_count: number;
  detections: {
    latitude: number;
    longitude: number;
    acquired_at: string;
    satellite: string;
    confidence: string;
    frp_mw: number | null;
    nearest_station?: {
      station_id: string;
      station_name: string;
      city: string;
    } | null;
    distance_to_station_km: number | null;
  }[];
  interpretation: string;
};

type ForecastData = {
  status: string;
  station_id?: string;
  pollutant?: string;
  horizon_hours?: number;
  reason?: string;
  message?: string;

  // Nested forecast response used by Human Impact Insights.
  forecast?: {
    pollutant?: string;
    predicted_value?: number;
    unit?: string;
    horizon_hours?: number;
    prediction_for?: string;
    input_timestamp?: string;
    model?: string;
  };

  // Retained for compatibility with flat forecast responses.
  predicted_value?: number;
  unit?: string;
  prediction_for?: string;
  input_timestamp?: string;
  model?: string;
};

type ModelPerformance = {
  status: string;
  results?: {
    pollutant: string;
    model: string;
    test_rows: number;
    MAE: number;
    RMSE: number;
    R2: number;
    WAPE_percent: number;
    Bias: number;
  }[];
  comparisons?: Record<
    string,
    {
      best_by_MAE: string;
      best_by_RMSE: string;
      models_evaluated: number;
      test_rows: number;
    }
  >;
};

type ModelStatus = {
  deployment?: {
    deployed_model_count: number;
    pm10_weather_xgboost_loaded: boolean;
    forecast_inference_ready: boolean;
    forecast_readiness_note: string;
  };
};

type DashboardData = {
  stations: Station[];
  firewatch: FireWatchData | null;
  history: HistoryResponse | null;
  historyError: string | null;
  forecast: ForecastData | null;
  performance: ModelPerformance | null;
  modelStatus: ModelStatus | null;
};

async function apiGet<T>(endpoint: string): Promise<T> {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    cache: "no-store",
  });

  const body = await response.json().catch(() => null);

  if (!response.ok) {
    const detail = body?.detail;

    const message =
      typeof detail === "string"
        ? detail
        : detail?.message ||
          body?.message ||
          `API request failed (${response.status}).`;

    throw new Error(message);
  }

  return body as T;
}

function formatTime(value?: string | null) {
  if (!value) return "Unavailable";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "Unavailable";

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  });
}

function freshnessLabel(value?: string) {
  if (!value) return "Unavailable";

  return value.charAt(0).toUpperCase() + value.slice(1);
}

function Metric({
  label,
  value,
  unit,
  note,
  tone,
}: {
  label: string;
  value: string;
  unit?: string;
  note: string;
  tone: string;
}) {
  return (
    <div className="mini-metric">
      <div className="mini-metric-label">
        <span className={`metric-mark ${tone}`} />
        {label}
      </div>

      <div className="mini-metric-value">
        {value}
        {unit && <small>{unit}</small>}
      </div>

      <div className="mini-metric-note">{note}</div>
    </div>
  );
}

export default function Home() {
  const [data, setData] = useState<DashboardData>({
    stations: [],
    firewatch: null,
    history: null,
    historyError: null,
    forecast: null,
    performance: null,
    modelStatus: null,
  });

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [period, setPeriod] = useState("24");
  const [activeNavigation, setActiveNavigation] = useState("Overview");

    async function loadDashboard(isRefresh = false) {
    if (isRefresh) setRefreshing(true);
    else setLoading(true);

    setError(null);

    try {
      const results = await Promise.allSettled([
        getLatestAirQuality(),
        getFireWatchDetections(1, 100),
        apiGet<ModelPerformance>("/api/models/performance"),
        apiGet<ModelStatus>("/api/models/status"),
      ]);

      const latestResult = results[0];
      const fireResult = results[1];

      // Keep independent dashboard sections visible when one provider fails.
      // An XKDR outage must not hide model evaluation or deployment status.
      const stations =
        latestResult.status === "fulfilled"
          ? latestResult.value.stations
          : [];

      const firewatch =
        fireResult.status === "fulfilled"
          ? fireResult.value
          : null;

      // Choose the station with the newest available PM2.5 reading.
      const chartStation = stations
        .filter(
          (station) =>
            station.observations["PM2.5"] !== null
        )
        .sort(
          (a, b) =>
            new Date(
              b.observations["PM2.5"]!.observed_at
            ).getTime() -
            new Date(
              a.observations["PM2.5"]!.observed_at
            ).getTime()
        )[0];

      let forecast: ForecastData | null = null;

      if (chartStation) {
        try {
          forecast = await apiGet<ForecastData>(
            `/api/forecast?station_id=${encodeURIComponent(
              chartStation.station_id
            )}&pollutant=PM2.5`
          );
        } catch (err) {
          forecast = {
            status: "not_ready",
            reason: "provider_error",
            station_id: chartStation.station_id,
            pollutant: "PM2.5",
            message:
              err instanceof Error
                ? err.message
                : "Forecast provider is temporarily unavailable.",
          };
        }
      } else {
        forecast = {
          status: "not_ready",
          reason: latestResult.status === "rejected"
            ? "provider_error"
            : "no_observations",
          message: latestResult.status === "rejected"
            ? "XKDR station observations are temporarily unavailable. Forecasting will resume when usable observations return."
            : "No PM2.5 station observations are available for forecasting.",
        };
      }

      const chartObservation =
        chartStation?.observations["PM2.5"];

      let history: HistoryResponse | null = null;
      let historyError: string | null = null;

      if (chartStation && chartObservation?.observed_at) {
        const endDate = chartObservation.observed_at.slice(0, 10);

        const startDate = new Date(
          Date.parse(`${endDate}T00:00:00Z`) -
            6 * 24 * 60 * 60 * 1000
        )
          .toISOString()
          .slice(0, 10);

        try {
          history = await apiGet<HistoryResponse>(
            `/api/air-quality/history?station_id=${chartStation.station_id}` +
              `&pollutant=PM2.5&start=${startDate}&end=${endDate}`
          );

          if (!history.observations?.length) {
            historyError =
              "XKDR returned no historical observations for this date range.";
          }
        } catch (err) {
          historyError =
            err instanceof Error
              ? err.message
              : "Historical air-quality data is temporarily unavailable.";
        }
      } else {
        historyError = latestResult.status === "rejected"
          ? "Historical trends are unavailable while XKDR observations cannot be retrieved."
          : "No station observation is available to determine the historical date range.";
      }

      setData({
        stations,
        firewatch,
        history,
        historyError,
        forecast,
        performance:
          results[2].status === "fulfilled"
            ? results[2].value
            : null,
        modelStatus:
          results[3].status === "fulfilled"
            ? results[3].value
            : null,
      });

      if (latestResult.status === "rejected") {
        setError("Live station readings are temporarily unavailable. Other dashboard sections have loaded independently.");
      } else if (fireResult.status === "rejected") {
        setError("Live station readings loaded, but NASA FireWatch is temporarily unavailable.");
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Dashboard data could not be loaded."
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  useEffect(() => {
    loadDashboard();

    const interval = window.setInterval(() => {
      loadDashboard(true);
    }, 5 * 60 * 1000);

    return () => window.clearInterval(interval);
  }, []);

  const stationsWithPM25 = useMemo(
    () =>
      data.stations.filter(
        (station) => station.observations["PM2.5"] !== null
      ),
    [data.stations]
  );

  const pm25Values = stationsWithPM25.map(
    (station) => station.observations["PM2.5"]!.value
  );

  const pm10Values = data.stations
    .filter((station) => station.observations.PM10 !== null)
    .map((station) => station.observations.PM10!.value);

  const meanPM25 = pm25Values.length
    ? pm25Values.reduce((a, b) => a + b, 0) / pm25Values.length
    : null;

  const meanPM10 = pm10Values.length
    ? pm10Values.reduce((a, b) => a + b, 0) / pm10Values.length
    : null;

  const staleCount = data.stations.filter((station) =>
    ["PM2.5", "PM10"].some(
      (pollutant) =>
        station.observations[
          pollutant as "PM2.5" | "PM10"
        ]?.freshness === "stale"
    )
  ).length;

  const chartData = useMemo(() => {
    if (!data.history?.observations) return [];

    const observations = data.history.observations;

    const filtered =
      period === "6"
        ? observations.slice(-6)
        : period === "12"
          ? observations.slice(-12)
          : period === "24"
            ? observations.slice(-24)
            : observations;

    return filtered.map((item) => ({
      time: new Date(item.observed_at).toLocaleTimeString(
        "en-IN",
        {
          hour: "2-digit",
          minute: "2-digit",
          hour12: false,
        }
      ),
      value: item.value,
    }));
  }, [data.history, period]);

  const latestHistoryTime =
    data.history?.observations?.length
      ? data.history.observations[
          data.history.observations.length - 1
        ].observed_at
      : null;

  const detections = data.firewatch?.detections || [];

  const recentDetections = [...detections]
    .sort(
      (a, b) =>
        new Date(b.acquired_at).getTime() -
        new Date(a.acquired_at).getTime()
    )
    .slice(0, 5);

  const performance = data.performance?.results || [];

  const pm25Model = performance.find(
    (item) =>
      item.pollutant.toUpperCase().replace(".", "") === "PM25" &&
      item.model === "Persistence"
  );

  const pm10Model = performance.find(
    (item) =>
      item.pollutant.toUpperCase() === "PM10" &&
      item.model === "Weather XGBoost"
  );

  const forecastValue =
    data.forecast?.forecast?.predicted_value ??
    data.forecast?.predicted_value;

  const forecastReady =
    data.forecast?.status === "success" &&
    typeof forecastValue === "number";

  const newestObservation = data.stations
    .flatMap((station) =>
      [station.observations["PM2.5"], station.observations.PM10]
        .filter((item): item is Observation => item !== null)
    )
    .sort(
      (a, b) =>
        new Date(b.observed_at).getTime() -
        new Date(a.observed_at).getTime()
    )[0];

  function handleNavigation(label: string) {
    if (label === "Human Impact") {
      window.location.href = "/human-impact";
      return;
    }

    const targets: Record<string, string> = {
      Overview: "overview-section",
      "Live air": "station-overview",
      "Station Network": "station-overview",
      Forecast: "forecast-section",
      FireWatch: "firewatch-section",
      Intelligence: "intelligence-section",
      About: "about-section",
    };

    setActiveNavigation(label);

    const target = document.getElementById(
      targets[label] || "overview-section"
    );

    target?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }

  return (
    <main className="atmos-shell">
      <Header
        active={activeNavigation}
        onNavigate={handleNavigation}
      />

      <div className="backdrop-grid" aria-hidden="true" />

      <div className="page-wrap" id="overview-section">
        {/* TOP INFORMATION */}
        <div className="overline-row">
          <div className="crumb">
            <ChevronRight size={12} />
          </div>

          <div className="snapshot">
            <Clock3 size={12} />
            LATEST OBSERVATION ·{" "}
            {formatTime(newestObservation?.observed_at)}
          </div>
        </div>

        {/* HERO */}
        <section className="hero">
          <div className="hero-copy">
            <div className="eyebrow">
              <i />
              THE NATIONAL ATMOSPHERIC PICTURE
              <span className="eyebrow-rule" />
            </div>

            <h1>
              Understand the air.
              <br />
              <em>See what’s coming.</em>
            </h1>

            <p className="hero-description">
              An environmental intelligence platform combining
              ground-based air-quality monitoring, satellite
              thermal-anomaly detection and machine-learning
              forecasting research.
            </p>

            <div className="hero-links">
              <a className="primary-cta" href="#map-section">
                Explore air quality
                <ArrowUpRight size={17} />
              </a>
            </div>
          </div>

          {/* HERO STATUS */}
          <div className="hero-visual">
            <div className="aqi-orbit">
              <div className="orbit orbit-one" />
              <div className="orbit orbit-two" />
              <div className="aqi-glow" />

              <div className="aqi-core">
                <span className="aqi-label">
                  MONITORING STATIONS
                </span>

                <strong>
                  {loading ? "—" : data.stations.length}
                </strong>

                <span className="aqi-status">
                  <i />
                  {loading
                    ? "LOADING"
                    : data.stations.length > 0
                      ? "DATA RECEIVED"
                      : "UNAVAILABLE"}
                </span>

                <small>Ground monitoring network</small>
              </div>

              <span className="orbit-caption caption-top">
                AIR / QUALITY
              </span>

              <span className="orbit-caption caption-bottom">
                OBSERVE · INTERPRET · ANTICIPATE
              </span>
            </div>

            <div className="visual-foot">
              <span>
                <Radio size={13} />
                XKDR DATA SOURCE
              </span>

              <strong>
                {loading
                  ? "LOADING"
                  : data.stations.length > 0
                    ? "OBSERVATIONS RECEIVED"
                    : "DATA UNAVAILABLE"}
              </strong>
            </div>
          </div>
        </section>

        {/* DATA QUALITY NOTICE */}
        <div className="notice">
          <span className="notice-icon">
            <Eye size={15} />
          </span>

          <div>
            <strong>
              {error
                ? "Data retrieval issue"
                : staleCount > 0
                  ? "Historical observations — stale data"
                  : "Observation freshness"}
            </strong>

            <span>
              {error
                ? error
                : staleCount > 0
                  ? `${staleCount} stations contain stale observations. Latest available observation: ${formatTime(newestObservation?.observed_at)}. These are not live air-quality conditions.`
                  : "Observation freshness is reported by the source API. Check individual station timestamps before interpreting readings."}
            </span>
          </div>

          <button
            type="button"
            className="notice-tag"
            onClick={() => loadDashboard(true)}
            disabled={refreshing}
          >
            <RefreshCw size={12} />
            {refreshing ? "REFRESHING" : "REFRESH"}
          </button>
        </div>

        {/* METRICS */}
        <section className="metric-strip">
          <Metric
            label="MEAN PM2.5"
            value={
              loading || meanPM25 === null
                ? "—"
                : meanPM25.toFixed(1)
            }
            unit="µg/m³"
            note={`${stationsWithPM25.length} stations with available readings · not AQI`}
            tone="mint"
          />

          <Metric
            label="MEAN PM10"
            value={
              loading || meanPM10 === null
                ? "—"
                : meanPM10.toFixed(1)
            }
            unit="µg/m³"
            note={`${pm10Values.length} stations with available readings · not AQI`}
            tone="amber"
          />

          <Metric
            label="FIREWATCH DETECTIONS"
            value={
              loading
                ? "—"
                : String(data.firewatch?.detection_count ?? "—")
            }
            note={`${data.firewatch?.cluster_count ?? "—"} geographic clusters · NASA FIRMS`}
            tone="coral"
          />

          <Metric
            label="FORECAST HORIZON"
            value={
              forecastReady
                ? String(
                    data.forecast?.forecast?.horizon_hours ??
                      data.forecast?.horizon_hours ??
                      48
                  )
                : "—"
            }
            unit={forecastReady ? "H" : undefined}
            note={
              forecastReady
                ? "Forecast prediction available"
                : data.forecast?.message ||
                  "Live forecast inference currently unavailable"
            }
            tone="blue"
          />
        </section>

        {/* GEOGRAPHY */}
        <section className="section-heading" id="map-section">
          <div>
            <span className="section-kicker">01 / GEOGRAPHY</span>
            <h2>
              Air, <em>in context.</em>
            </h2>
          </div>

          <p>
            Explore the spatial picture across the country.
            <br />
            Station observations and satellite detections.
          </p>
        </section>

        <section className="map-layout">
          <div className="map-feature panel">
            <div className="panel-head">
              <div>
                <span className="panel-kicker">
                  NATIONAL MONITORING
                </span>
                <h3>India air-quality map</h3>
              </div>

              <span className="panel-counter">
                <span />
                {data.stations.length} MONITORING STATIONS
              </span>
            </div>

            <div className="map-key">
              <span>
                <i className="good" />
                Fresh
              </span>

              <span>
                <i className="moderate" />
                Delayed
              </span>

              <span>
                <i className="poor" />
                Stale
              </span>

              <span>
                <i className="severe" />
                Unavailable
              </span>
            </div>

            <div className="map-stage">
              <IndiaMap />

              <div className="map-stamp">
                <Satellite size={13} />
                INDIA / SPATIAL VIEW
              </div>
            </div>

            <div className="map-bottom">
              <span>
                <MapPin size={12} />
                Interactive monitoring map
              </span>

              <span>
                OpenStreetMap · XKDR · NASA FIRMS
              </span>
            </div>
          </div>

          <aside className="side-stack">
            {/* HISTORICAL TREND */}
            <div className="trend-feature panel">
              <div className="panel-head">
                <div>
                  <span className="panel-kicker">
                    TEMPORAL SIGNAL
                  </span>
                  <h3>PM2.5 historical trend</h3>
                </div>
              </div>

              <div className="trend-number">
                <strong>
                  {typeof chartData[chartData.length - 1]?.value ===
                  "number"
                    ? chartData[
                        chartData.length - 1
                      ].value.toFixed(1)
                    : "—"}
                </strong>

                <span>µg/m³ · PM2.5</span>

                <b>
                  {chartData.length ? "XKDR" : "NO DATA"}
                  <small>historical</small>
                </b>
              </div>

              <div className="periods">
                {[
                  { value: "6", label: "6 OBS" },
                  { value: "12", label: "12 OBS" },
                  { value: "24", label: "24 OBS" },
                  { value: "7D", label: "7D" },
                ].map((item) => (
                  <button
                    key={item.value}
                    type="button"
                    onClick={() => setPeriod(item.value)}
                    className={
                      period === item.value ? "period-on" : ""
                    }
                    aria-pressed={period === item.value}
                  >
                    {item.label}
                  </button>
                ))}
              </div>

              <div className="trend-chart">
                {chartData.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={chartData}>
                      <defs>
                        <linearGradient
                          id="atmosFill"
                          x1="0"
                          y1="0"
                          x2="0"
                          y2="1"
                        >
                          <stop
                            offset="0%"
                            stopColor="#d84002"
                            stopOpacity={0.28}
                          />
                          <stop
                            offset="100%"
                            stopColor="#d84002"
                            stopOpacity={0}
                          />
                        </linearGradient>
                      </defs>

                      <CartesianGrid
                        stroke="rgba(150,150,150,.2)"
                        strokeDasharray="2 5"
                        vertical={false}
                      />

                      <XAxis
                        dataKey="time"
                        tick={{
                          fill: "var(--chart-label, #858b91)",
                          fontSize: 9,
                        }}
                        axisLine={false}
                        tickLine={false}
                      />

                      <YAxis hide />

                      <Tooltip
                        formatter={(value) => [
                          `${Number(value).toFixed(2)} µg/m³`,
                          "PM2.5",
                        ]}
                        contentStyle={{
                          background: "var(--tooltip-bg, #15191d)",
                          border:
                            "1px solid var(--tooltip-border, #41474a)",
                          borderRadius: 8,
                          color: "var(--tooltip-text, #f2f1e9)",
                          fontSize: 11,
                        }}
                      />

                      <Area
                        type="monotone"
                        dataKey="value"
                        stroke="var(--chart-line, #d84002)"
                        strokeWidth={2}
                        fill="url(#atmosFill)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="map-loading">
                    {loading
                      ? "Loading historical observations…"
                      : data.historyError ||
                        "No historical observations available."}
                  </div>
                )}
              </div>

              <div className="chart-note">
                {data.history?.observations?.length
                  ? `XKDR HISTORICAL DATA · LAST OBSERVATION ${formatTime(latestHistoryTime)}`
                  : data.historyError
                    ? "XKDR HISTORICAL DATA · TEMPORARILY UNAVAILABLE"
                    : "HISTORICAL SERIES UNAVAILABLE"}
              </div>
            </div>

                        {/* FORECAST */}
            <div className="forecast-teaser" id="forecast-section">
              <div className="forecast-icon">
                <Activity size={19} />
              </div>

              <div>
                <span>LOOKING AHEAD</span>
                <strong>
                  {forecastReady
                    ? "48-hour forecast"
                    : "Forecast temporarily unavailable"}
                </strong>
                <small>
                  {forecastReady
                    ? `${forecastValue!.toFixed(1)} ${
                        data.forecast?.forecast?.unit ||
                        data.forecast?.unit ||
                        "µg/m³"
                      } · ${
                        data.forecast?.station_id || "Selected station"
                      }`
                    : data.forecast?.message ||
                      "Waiting for usable observations from the data provider."}
                </small>
              </div>

              <ArrowUpRight size={17} />
            </div>
          </aside>
        </section>

        {/* HUMAN IMPACT FEATURE ENTRY */}
        <section className="human-impact-cta" aria-labelledby="human-impact-title">
          <div className="human-impact-cta-copy">
            <span className="section-kicker">02 / PEOPLE, PARTICLES &amp; PUBLIC HEALTH</span>
            <h2 id="human-impact-title">The air around us. <em>The impact within us.</em></h2>
            <p>Go beyond environmental readings. Explore how airborne particles interact with the human body, who may be more vulnerable, and how exposure shapes everyday life.</p>
            <a href="/human-impact" className="human-impact-cta-link">
              Explore Human Impact <ArrowUpRight size={17} />
            </a>
          </div>
          <div className="human-impact-cta-art" aria-hidden="true">
            <span className="impact-orbit impact-orbit-one" />
            <span className="impact-orbit impact-orbit-two" />
            <span className="impact-particle particle-one" />
            <span className="impact-particle particle-two" />
            <span className="impact-particle particle-three" />
            <Activity size={76} strokeWidth={1} />
            <small>FROM PARTICLE<br/>TO PERSON</small>
          </div>
        </section>

        {/* INTELLIGENCE */}
        <section
          className="section-heading lower-heading"
          id="intelligence-section"
        >
          <div>
            <span className="section-kicker">03 / INTELLIGENCE</span>
            <h2>
              Signals worth <em>watching.</em>
            </h2>
          </div>

          <p>
            Actual monitoring-station readings and
            <br />
            satellite thermal-anomaly detections.
          </p>
        </section>

        <section className="lower-grid">
          {/* STATION OVERVIEW */}
          <div className="panel states-panel" id="station-overview">
            <div className="panel-head">
              <div>
                <span className="panel-kicker">
                  GROUND MONITORING
                </span>
                <h3>Monitoring station overview</h3>
              </div>

              <span className="tiny-index">
                {data.stations.length} STATIONS
              </span>
            </div>

            <div className="state-table">
              {data.stations.map((station, i) => {
                const pm25 = station.observations["PM2.5"];
                const freshness = pm25?.freshness;

                return (
                  <div
                    className="state-line"
                    key={station.station_id}
                  >
                    <span className="state-no">
                      {String(i + 1).padStart(2, "0")}
                    </span>

                    <strong>{station.city}</strong>

                    <div className="state-track">
                      <i
                        className={`fill-${
                          freshness === "fresh"
                            ? "green"
                            : freshness === "delayed"
                              ? "yellow"
                              : freshness === "stale"
                                ? "orange"
                                : "red"
                        }`}
                        style={{
                          width: pm25
                            ? `${Math.min(
                                (pm25.value / 150) * 100,
                                100
                              )}%`
                            : "0%",
                        }}
                      />
                    </div>

                    <b>
                      {typeof pm25?.value === "number"
                        ? pm25.value.toFixed(1)
                        : "—"}
                    </b>

                    <span
                      className={`state-tag ${
                        freshness === "fresh"
                          ? "tag-green"
                          : freshness === "delayed"
                            ? "tag-yellow"
                            : freshness === "stale"
                              ? "tag-orange"
                              : "tag-red"
                      }`}
                    >
                      {freshnessLabel(freshness)}
                    </span>
                  </div>
                );
              })}

              {!loading && data.stations.length === 0 && (
                <p>No station data is available.</p>
              )}
            </div>

            <div className="chart-note">
              PM2.5 CONCENTRATION · µg/m³ · NOT AQI · STATION-LEVEL DATA
            </div>
          </div>

          {/* FIREWATCH FEED */}
          <div className="panel events-panel" id="firewatch-section">
            <div className="panel-head">
              <div>
                <span className="panel-kicker">
                  NASA FIRMS / SATELLITE
                </span>
                <h3>FireWatch intelligence</h3>
              </div>

              <span className="event-count">
                {data.firewatch?.detection_count ?? "—"} DETECTIONS
              </span>
            </div>

            <div className="event-list">
              {recentDetections.map((detection, index) => (
                <div
                  className="event-row"
                  key={`${detection.acquired_at}-${index}`}
                >
                  <span className="event-symbol hot">
                    <Flame size={16} />
                  </span>

                  <div className="event-copy">
                    <strong>
                      Satellite thermal anomaly
                    </strong>

                    <span>
                      {detection.nearest_station?.city ||
                        `${detection.latitude.toFixed(2)}, ${detection.longitude.toFixed(2)}`}
                    </span>

                    <small>
                      {detection.satellite} · Confidence:{" "}
                      {detection.confidence}
                      {detection.frp_mw !== null
                        ? ` · FRP ${detection.frp_mw.toFixed(2)} MW`
                        : ""}
                    </small>
                  </div>

                  <time>
                    {formatTime(detection.acquired_at)}
                  </time>
                </div>
              ))}

              {!loading && recentDetections.length === 0 && (
                <p>No satellite detections are available.</p>
              )}
            </div>

            <a className="feed-link" href="#map-section">
              Explore spatial detections
              <ArrowRight size={15} />
            </a>

            <div className="chart-note">
              THERMAL ANOMALIES ARE NOT INDEPENDENTLY CONFIRMED FIRES
            </div>
          </div>
        </section>

        {/* MODEL PERFORMANCE */}
        <section className="section-heading lower-heading">
          <div>
            <span className="section-kicker">04 / MACHINE LEARNING</span>
            <h2>
              Research meets <em>prediction.</em>
            </h2>
          </div>

          <p>
            48-hour forecasting research and
            <br />
            offline final-test evaluation.
          </p>
        </section>

        <section className="lower-grid">
          <div className="panel states-panel">
            <div className="panel-head">
              <div>
                <span className="panel-kicker">
                  MODEL EVALUATION
                </span>
                <h3>Final-test performance</h3>
              </div>

              <span className="tiny-index">48H HORIZON</span>
            </div>

            <div className="state-table">
              {[
                {
                  label: "PM2.5",
                  model: pm25Model,
                  name: "Persistence",
                },
                {
                  label: "PM10",
                  model: pm10Model,
                  name: "Weather XGBoost",
                },
              ].map((item) => (
                <div
                  className="state-line"
                  key={item.label}
                >
                  <span className="state-no">
                    {item.label}
                  </span>

                  <strong>{item.name}</strong>

                  <div className="state-track">
                    <i
                      className="fill-green"
                      style={{
                        width: item.model
                          ? `${Math.min(
                              (item.model.R2 || 0) * 100,
                              100
                            )}%`
                          : "0%",
                      }}
                    />
                  </div>

                  <b>
                    {item.model
                      ? item.model.MAE.toFixed(2)
                      : "—"}
                  </b>

                  <span className="state-tag tag-green">
                    MAE
                  </span>
                </div>
              ))}
            </div>

            <div className="chart-note">
              MAE · µg/m³ · OFFLINE FINAL-TEST METRICS, NOT LIVE ACCURACY
            </div>
          </div>

          <div className="panel events-panel">
            <div className="panel-head">
              <div>
                <span className="panel-kicker">
                  PRODUCTION READINESS
                </span>
                <h3>Deployment status</h3>
              </div>

              <Database size={17} />
            </div>

            <div className="event-list">
              <div className="event-row">
                <span className="event-symbol cool">
                  <ShieldCheck size={16} />
                </span>

                <div className="event-copy">
                  <strong>Deployed model artifacts</strong>
                  <span>
                    {data.modelStatus?.deployment
                      ?.deployed_model_count ?? "—"}{" "}
                    reported
                  </span>
                </div>
              </div>

              <div className="event-row">
                <span className="event-symbol cool">
                  <Activity size={16} />
                </span>

                <div className="event-copy">
                  <strong>PM10 Weather XGBoost</strong>
                  <span>
                    {data.modelStatus?.deployment
                      ?.pm10_weather_xgboost_loaded
                      ? "Model artifact loaded"
                      : "Not confirmed loaded"}
                  </span>
                </div>
              </div>

              <div className="event-row">
                <span className="event-symbol warm">
                  <AlertTriangle size={16} />
                </span>

                <div className="event-copy">
                  <strong>Live forecast inference</strong>
                  <span>
                    {data.modelStatus?.deployment
                      ?.forecast_inference_ready
                      ? "Reported ready"
                      : "Not confirmed production-ready"}
                  </span>
                </div>
              </div>
            </div>

            <div className="chart-note">
              {data.modelStatus?.deployment
                ?.forecast_readiness_note ||
                "Production readiness information unavailable."}
            </div>
          </div>
        </section>

        {/* FOOTER */}
        <footer className="site-footer" id="about-section">
          <span>
            <ShieldCheck size={14} />
            Data provenance matters. Verify before making decisions.
          </span>

          <span>
            ATMOSIQ — BUILT FOR INDIA <b>✳</b>
          </span>
        </footer>
      </div>
    </main>
  );
}

"use client";

import {
  Activity,
  AlertCircle,
  Baby,
  BookOpen,
  HeartPulse,
  HardHat,
  HeartHandshake,
  Leaf,
  ShieldCheck,
  Users,
  Wind,
} from "lucide-react";

type ImpactObservation = {
  value: number;
  unit: string;
  observed_at: string;
  freshness: "fresh" | "delayed" | "stale" | "unknown";
};

type ImpactStation = {
  station_id: string;
  station_name: string;
  city: string;
  state: string;
  observations: {
    "PM2.5": ImpactObservation | null;
    PM10: ImpactObservation | null;
  };
};

type ForecastInsight = {
  status: string;
  station_id?: string;
  pollutant?: string;
  horizon_hours?: number;
  message?: string;
  forecast?: {
    pollutant?: string;
    predicted_value?: number;
    unit?: string;
    horizon_hours?: number;
    prediction_for?: string;
    input_timestamp?: string;
    model?: string;
  };
};

type Props = {
  stations: ImpactStation[];
  loading: boolean;
  forecast: ForecastInsight | null;
};

type Pollutant = "PM2.5" | "PM10";

function latestFor(
  stations: ImpactStation[],
  pollutant: Pollutant
): { observation: ImpactObservation; station: ImpactStation } | null {
  const available = stations.flatMap((station) => {
    const observation = station.observations[pollutant];
    return observation ? [{ observation, station }] : [];
  });

  available.sort(
    (a, b) =>
      new Date(b.observation.observed_at).getTime() -
      new Date(a.observation.observed_at).getTime()
  );

  return available[0] ?? null;
}

function formatTime(value?: string) {
  if (!value) return "time unavailable";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "time unavailable";

  return date.toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Kolkata",
  });
}

function observationContext(
  item: { observation: ImpactObservation; station: ImpactStation } | null,
  loading: boolean
) {
  if (loading) return "Retrieving station observations…";
  if (!item) return "No observation is currently available for this pollutant.";

  const { observation, station } = item;
  const place = [station.city, station.state].filter(Boolean).join(", ");
  return `Latest available: ${observation.value.toFixed(1)} ${observation.unit} · ${place || station.station_name} · ${formatTime(observation.observed_at)} · ${observation.freshness}.`;
}

function freshnessNote(
  item: { observation: ImpactObservation; station: ImpactStation } | null
) {
  if (!item) {
    return "No measurement is available. The explanation below is general educational information, not a statement about current local conditions.";
  }

  if (item.observation.freshness === "stale" || item.observation.freshness === "unknown") {
    return "This is a historical or freshness-unverified observation. It cannot represent current exposure conditions.";
  }

  if (item.observation.freshness === "delayed") {
    return "This observation is delayed. Conditions may have changed since it was recorded.";
  }

  return "This is a recent station observation, not a measurement of any individual's personal exposure.";
}

const impactCards = [
  {
    title: "Respiratory health",
    icon: Wind,
    text: "PM2.5 can penetrate deep into the lungs, while PM10 can irritate the airways. Exposure to particulate pollution can worsen asthma symptoms and contribute to respiratory problems.",
  },
  {
    title: "Cardiovascular health",
    icon: HeartPulse,
    text: "Long-term exposure to fine-particle pollution is associated with increased cardiovascular risk, including effects on the heart and blood vessels.",
  },
  {
    title: "Vulnerable groups",
    icon: HeartHandshake,
    text: "Children, older adults, pregnant women and people with existing heart or lung conditions may be more sensitive to air pollution and may need additional protection.",
  },
  {
    title: "Daily activities",
    icon: Activity,
    text: "Poor air quality can influence outdoor exercise, school activities, commuting and work performed outdoors. Local conditions and official advisories should guide activity decisions.",
  },
];

const audiences = [
  {
    title: "General public",
    icon: Users,
    text: "Use local air-quality updates to make informed choices about outdoor time and follow official public-health advisories.",
  },
  {
    title: "Children and schools",
    icon: Baby,
    text: "Children's developing lungs make air quality relevant to outdoor play, sports and school activity planning.",
  },
  {
    title: "Senior citizens",
    icon: HeartHandshake,
    text: "Older adults may be more sensitive to pollution, particularly when they have existing health conditions.",
  },
  {
    title: "People with existing conditions",
    icon: HeartPulse,
    text: "People with respiratory or cardiovascular conditions should follow their clinician's guidance and relevant public-health alerts.",
  },
  {
    title: "Outdoor workers",
    icon: HardHat,
    text: "Workers with prolonged outdoor exposure may benefit from workplace air-quality procedures and appropriate occupational protections.",
  },
];

const recommendations = [
  "Check air quality before strenuous outdoor activities.",
  "Follow official health advisories during poor-air-quality periods.",
  "Reduce unnecessary outdoor exposure when official guidance recommends it.",
  "Pay attention to people who may be more vulnerable to pollution.",
  "Encourage environmental awareness in schools and communities.",
];

export default function HumanImpactSection({
  stations,
  loading,
  forecast,
}: Props) {
  const pm25 = latestFor(stations, "PM2.5");
  const pm10 = latestFor(stations, "PM10");

  const forecastPrediction = forecast?.forecast;
  const forecastValue = forecastPrediction?.predicted_value;
  const forecastPollutant = forecastPrediction?.pollutant;
  const forecastStation = forecast?.station_id
    ? stations.find((station) => station.station_id === forecast.station_id)
    : undefined;
  const forecastBaseline =
    forecastStation && (forecastPollutant === "PM2.5" || forecastPollutant === "PM10")
      ? forecastStation.observations[forecastPollutant]
      : null;

  let forecastDirection = "";
  if (
    forecast?.status === "success" &&
    typeof forecastValue === "number" &&
    Number.isFinite(forecastValue) &&
    forecastBaseline
  ) {
    const sameInputObservation =
      forecastPrediction?.input_timestamp &&
      new Date(forecastPrediction.input_timestamp).getTime() ===
        new Date(forecastBaseline.observed_at).getTime();

    if (sameInputObservation) {
      const difference = forecastValue - forecastBaseline.value;
      forecastDirection =
        difference > 0
          ? "The 48-hour prediction is higher than the observation used as its baseline."
          : difference < 0
            ? "The 48-hour prediction is lower than the observation used as its baseline."
            : "The 48-hour prediction matches the observation used as its baseline.";
    }
  }

  return (
    <section className="human-impact-section" id="human-impact-section">
      <div className="section-heading lower-heading">
        <div>
          <span className="section-kicker">02 / PEOPLE, PARTICLES &amp; PUBLIC HEALTH</span>
          <h2>The air around us. <em>The impact within us.</em></h2>
        </div>
        <p>
          Follow the journey from airborne particles to human health. Explore the science, the communities that may be more vulnerable, and practical ways to reduce exposure.
        </p>
      </div>

      <div className="human-impact-cards">
        {impactCards.map(({ title, icon: Icon, text }) => (
          <article className="impact-glass-card" key={title}>
            <span className="impact-card-icon"><Icon size={19} /></span>
            <h3>{title}</h3>
            <p>{text}</p>
          </article>
        ))}
      </div>

      <div className="impact-data-panel">
        <div className="impact-subheading">
          <div>
            <span className="panel-kicker">OBSERVATIONS INTO CONTEXT</span>
            <h3>What the available measurements tell us</h3>
          </div>
          <span className="impact-source-label">XKDR · STATION DATA</span>
        </div>

        <div className="impact-reading-grid">
          <article className="impact-reading">
            <div className="impact-reading-top">
              <span>PM2.5 · FINE PARTICLES</span>
              <Wind size={17} />
            </div>
            <strong>
              {loading ? "—" : pm25 ? `${pm25.observation.value.toFixed(1)} ${pm25.observation.unit}` : "Unavailable"}
            </strong>
            <p>{observationContext(pm25, loading)}</p>
            <small>
              Fine particles can reach deep into the lungs. Long-term exposure
              is associated with respiratory and cardiovascular effects.
            </small>
            <div className="impact-freshness">{freshnessNote(pm25)}</div>
          </article>

          <article className="impact-reading">
            <div className="impact-reading-top">
              <span>PM10 · INHALABLE PARTICLES</span>
              <Wind size={17} />
            </div>
            <strong>
              {loading ? "—" : pm10 ? `${pm10.observation.value.toFixed(1)} ${pm10.observation.unit}` : "Unavailable"}
            </strong>
            <p>{observationContext(pm10, loading)}</p>
            <small>
              PM10 includes inhalable particles such as dust and pollen, which
              can irritate the respiratory tract.
            </small>
            <div className="impact-freshness">{freshnessNote(pm10)}</div>
          </article>
        </div>

        <div className="impact-aqi-note">
          <AlertCircle size={17} />
          <p>
            <strong>Overall AQI category:</strong> Not supplied by the current
            latest-observations response. AtmosIQ does not estimate AQI by
            averaging PM2.5 and PM10. CPCB overall AQI requires the prescribed
            pollutant sub-indices and sufficient valid observations.
          </p>
        </div>

        <div className="impact-forecast">
          <div className="impact-reading-top">
            <span>FORECAST CONTEXT</span>
            <Activity size={17} />
          </div>
          {forecast?.status === "success" &&
          typeof forecastValue === "number" &&
          Number.isFinite(forecastValue) ? (
            <>
              <strong>
                {forecastValue.toFixed(1)} {forecastPrediction?.unit || "µg/m³"}
              </strong>
              <p>
                {forecastPollutant || forecast.pollutant || "Pollutant"} ·{" "}
                {forecastPrediction?.horizon_hours || forecast.horizon_hours || 48}-hour
                prediction
                {forecastPrediction?.prediction_for
                  ? ` · target ${formatTime(forecastPrediction.prediction_for)}`
                  : ""}
              </p>
              <small>
                {forecastDirection ||
                  "A prediction is available, but a matching latest station observation was not available for a direction comparison."}
              </small>
              <div className="impact-freshness">
                This is a model estimate at a target horizon, not a continuous
                forecast trajectory or a health-risk score.
                {forecastPrediction?.model
                  ? ` Model: ${forecastPrediction.model.replaceAll("_", " ")}.`
                  : ""}
              </div>
            </>
          ) : (
            <>
              <strong>Forecast unavailable</strong>
              <p>
                {forecast?.message ||
                  "A usable forecast is not currently available from the backend."}
              </p>
              <small>
                Forecasting requires sufficiently recent, complete observations
                and the required model inputs.
              </small>
            </>
          )}
        </div>
      </div>

      <div className="impact-audience">
        <div className="impact-subheading">
          <div>
            <span className="panel-kicker">AWARENESS BY AUDIENCE</span>
            <h3>Who should pay extra attention?</h3>
          </div>
        </div>
        <div className="impact-audience-grid">
          {audiences.map(({ title, icon: Icon, text }) => (
            <article className="impact-audience-item" key={title}>
              <Icon size={18} />
              <div>
                <h4>{title}</h4>
                <p>{text}</p>
              </div>
            </article>
          ))}
        </div>
      </div>

      <div className="impact-actions">
        <div className="impact-actions-heading">
          <span className="panel-kicker">PRACTICAL AWARENESS</span>
          <h3>What can we do?</h3>
          <p>Simple steps that support informed, community-wide decisions.</p>
        </div>
        <ul>
          {recommendations.map((item) => (
            <li key={item}><ShieldCheck size={16} />{item}</li>
          ))}
        </ul>
      </div>

      <p className="impact-disclaimer">
        <BookOpen size={14} />
        Educational information only. This section does not diagnose
        conditions, estimate individual exposure or replace advice from
        qualified health professionals and official public-health authorities.
      </p>
    </section>
  );
}

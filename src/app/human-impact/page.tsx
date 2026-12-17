"use client";

import { useEffect, useState } from "react";
import { ArrowLeft, LoaderCircle } from "lucide-react";
import Header from "@/components/Header";
import HumanImpactSection from "@/components/HumanImpactSection";
import { getLatestAirQuality, type LatestStation } from "@/lib/atmosiq-api";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";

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

export default function HumanImpactPage() {
  const [stations, setStations] = useState<LatestStation[]>([]);
  const [forecast, setForecast] = useState<ForecastInsight | null>(null);
  const [loading, setLoading] = useState(true);
  const [dataNote, setDataNote] = useState("");

  useEffect(() => {
    let active = true;

    async function loadInsights() {
      try {
        const latest = await getLatestAirQuality();
        if (!active) return;
        setStations(latest.stations);

        const selected = latest.stations
          .filter((station) => station.observations["PM2.5"] !== null)
          .sort((a, b) =>
            new Date(b.observations["PM2.5"]!.observed_at).getTime() -
            new Date(a.observations["PM2.5"]!.observed_at).getTime()
          )[0];

        if (!selected) {
          setForecast({
            status: "not_ready",
            message: "No PM2.5 station observation is available to use as a forecast input.",
          });
          return;
        }

        try {
          const response = await fetch(
            `${API_BASE}/api/forecast?station_id=${encodeURIComponent(selected.station_id)}&pollutant=PM2.5`,
            { cache: "no-store" }
          );
          const result = await response.json();
          if (!active) return;
          setForecast(result);
        } catch {
          if (active) {
            setForecast({
              status: "not_ready",
              message: "The forecast service could not be reached.",
            });
          }
        }
      } catch {
        if (active) setDataNote("Station observations could not be retrieved. General educational insights remain available below.");
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadInsights();
    return () => { active = false; };
  }, []);

  function handleNavigation(label: string) {
    if (label === "Human Impact") return;
    const targets: Record<string, string> = {
      Overview: "overview-section",
      "Live air": "station-overview",
      "Station Network": "station-overview",
      Forecast: "forecast-section",
      FireWatch: "firewatch-section",
      Intelligence: "intelligence-section",
      About: "about-section",
    };
    window.location.href = `/#${targets[label] || "overview-section"}`;
  }

  return (
    <main className="atmos-shell human-impact-page">
      <Header active="Human Impact" onNavigate={handleNavigation} />
      <div className="backdrop-grid" aria-hidden="true" />
      <div className="page-wrap human-impact-page-wrap">
        <a href="/" className="human-impact-back"><ArrowLeft size={15} /> Back to dashboard</a>
        <div className="human-impact-page-intro">
          <span className="section-kicker">ATMOSIQ / HUMAN IMPACT INTELLIGENCE</span>
          <h1>From particle <em>to person.</em></h1>
          <p>Air pollution is more than a number on a monitoring dashboard. Explore what the science tells us about exposure, health and the choices that shape everyday life.</p>
        </div>
        {dataNote && <div className="notice"><span>{dataNote}</span></div>}
        <HumanImpactSection stations={stations} loading={loading} forecast={forecast} />
        <div className="human-impact-source-note">
          <strong>Data and interpretation</strong>
          <p>Station readings are attributed to XKDR / CPCB and are displayed with their observation timestamps and freshness. Health information is general education, not an individual diagnosis or exposure estimate.</p>
        </div>
      </div>
    </main>
  );
}

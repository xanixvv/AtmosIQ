
"use client";

import dynamic from "next/dynamic";
import { useState } from "react";
import Header from "@/components/Header";

import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  ArrowRight,
  ChevronRight,
  Cloud,
  Leaf,
  Radio,
  Satellite,
  ShieldCheck,
  Clock3,
  MapPin,
  Eye,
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

const IndiaMap = dynamic(() => import("@/components/IndiaMap"), {
  ssr: false,
  loading: () => (
    <div className="map-loading">
      Preparing the India air-quality map…
    </div>
  ),
});

const trendData = [
  { time: "06", aqi: 112 },
  { time: "08", aqi: 126 },
  { time: "10", aqi: 119 },
  { time: "12", aqi: 143 },
  { time: "14", aqi: 137 },
  { time: "16", aqi: 158 },
  { time: "18", aqi: 151 },
  { time: "20", aqi: 169 },
  { time: "22", aqi: 155 },
];

const states = [
  { name: "Delhi", value: 286, status: "Poor", tone: "red" },
  { name: "Uttar Pradesh", value: 235, status: "Poor", tone: "red" },
  { name: "Rajasthan", value: 211, status: "Poor", tone: "orange" },
  { name: "West Bengal", value: 176, status: "Moderate", tone: "yellow" },
  { name: "Maharashtra", value: 142, status: "Moderate", tone: "yellow" },
  { name: "Karnataka", value: 82, status: "Satisfactory", tone: "green" },
];

const events = [
  {
    title: "Elevated particulate matter",
    place: "Delhi NCR",
    note: "Illustrative pollution warning",
    time: "12m",
    tone: "hot",
    icon: AlertTriangle,
  },
  {
    title: "Air quality deterioration",
    place: "Lucknow, Uttar Pradesh",
    note: "Illustrative forecast warning",
    time: "34m",
    tone: "warm",
    icon: Cloud,
  },
  {
    title: "Atmospheric conditions monitored",
    place: "Mumbai, Maharashtra",
    note: "Demonstration monitoring event",
    time: "1h",
    tone: "cool",
    icon: Leaf,
  },
];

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
  const [period, setPeriod] = useState("24H");

  return (
    <main className="atmos-shell">
      {/* Shared navigation header */}
      <Header active="Overview" onNavigate={() => {}} />

      {/* Background grid */}
      <div className="backdrop-grid" aria-hidden="true" />

      <div className="page-wrap">
        {/* Top information row */}
        <div className="overline-row">
          <div className="crumb">
            <span>ATMOSIQ</span>
            <ChevronRight size={12} />
            INDIA / OVERVIEW
          </div>

          <div className="snapshot">
            <Clock3 size={12} />
            DEMONSTRATION SNAPSHOT · 16 DEC 2026
          </div>
        </div>

        {/* HERO SECTION */}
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
              A clearer view of India’s atmosphere. Monitor air quality,
              explore emerging patterns and investigate the signals behind
              pollution.
            </p>

            <div className="hero-links">
              <a className="primary-cta" href="#map-section">
                Explore air quality
                <ArrowUpRight size={17} />
              </a>

              <span className="hero-index">
                ATMOSIQ / INDIA NETWORK / 001
              </span>
            </div>
          </div>

          {/* Hero AQI visual */}
          <div className="hero-visual">
            <div className="visual-topline">
              <span>01 — NATIONAL INDEX</span>
              <span>INDIA / 2026</span>
            </div>

            <div className="aqi-orbit">
              <div className="orbit orbit-one" />
              <div className="orbit orbit-two" />
              <div className="aqi-glow" />

              <div className="aqi-core">
                <span className="aqi-label">NATIONAL AQI</span>
                <strong>184</strong>
                <span className="aqi-status">
                  <i />
                  MODERATE
                </span>
                <small>Illustrative index</small>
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
                SAMPLE NETWORK STATUS
              </span>
              <strong>DEMO DATA ONLY</strong>
            </div>
          </div>
        </section>

        {/* DEMONSTRATION NOTICE */}
        <div className="notice">
          <span className="notice-icon">
            <Eye size={15} />
          </span>

          <div>
            <strong>Demonstration environment</strong>
            <span>
              All readings, trends and events shown here are simulated sample
              data—not live measurements.
            </span>
          </div>

          <span className="notice-tag">SIMULATED</span>
        </div>

        {/* METRICS */}
        <section className="metric-strip">
          <Metric
            label="AVERAGE PM2.5"
            value="68.4"
            unit="µg/m³"
            note="Simulated national average"
            tone="mint"
          />

          <Metric
            label="PM10"
            value="112"
            unit="µg/m³"
            note="Illustrative concentration"
            tone="amber"
          />

          <Metric
            label="FIREWATCH"
            value="—"
            note="Satellite feed not connected"
            tone="coral"
          />

          <Metric
            label="FORECAST WINDOW"
            value="48"
            unit="H"
            note="Model integration pending"
            tone="blue"
          />
        </section>

        {/* GEOGRAPHY SECTION */}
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
            Station markers are illustrative.
          </p>
        </section>

        <section className="map-layout">
          {/* INDIA MAP */}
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
                LIVE MONITORING STATIONS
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
                Staled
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
                Interactive map
              </span>

              <span>OpenStreetMap · XKDR · Station observations</span>
            </div>
          </div>

          {/* RIGHT-SIDE INTELLIGENCE */}
          <aside className="side-stack">
            {/* TREND CHART */}
            <div className="trend-feature panel">
              <div className="panel-head">
                <div>
                  <span className="panel-kicker">
                    TEMPORAL SIGNAL
                  </span>
                  <h3>Pollution trend</h3>
                </div>

                <span className="tiny-index">FIG. 01</span>
              </div>

              <div className="trend-number">
                <strong>184</strong>
                <span>Sample AQI</span>
                <b>
                  +8.2%
                  <small>illustrative</small>
                </b>
              </div>

              <div className="periods">
                {["6H", "12H", "24H", "7D"].map((p) => (
                  <button
                    key={p}
                    type="button"
                    onClick={() => setPeriod(p)}
                    className={period === p ? "period-on" : ""}
                    aria-pressed={period === p}
                  >
                    {p}
                  </button>
                ))}
              </div>

              <div className="trend-chart">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={trendData}>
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

                    <YAxis hide domain={[0, 220]} />

                    <Tooltip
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
                      dataKey="aqi"
                      stroke="var(--chart-line, #d84002)"
                      strokeWidth={2}
                      fill="url(#atmosFill)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>

              <div className="chart-note">
                SIMULATED VALUES · NOT HISTORICAL OBSERVATIONS
              </div>
            </div>

            {/* FORECAST CARD */}
            <div className="forecast-teaser">
              <div className="forecast-icon">
                <Activity size={19} />
              </div>

              <div>
                <span>LOOKING AHEAD</span>
                <strong>48-hour forecast</strong>
                <small>Forecast model integration pending</small>
              </div>

              <ArrowUpRight size={17} />
            </div>
          </aside>
        </section>

        {/* INTELLIGENCE SECTION */}
        <section
          className="section-heading lower-heading"
          id="intelligence-section"
        >
          <div>
            <span className="section-kicker">02 / INTELLIGENCE</span>
            <h2>
              Signals worth <em>watching.</em>
            </h2>
          </div>

          <p>
            Regional comparisons and monitoring events.
            <br />
            Sample content for interface demonstration.
          </p>
        </section>

        <section className="lower-grid">
          {/* STATE-WISE COMPARISON */}
          <div className="panel states-panel">
            <div className="panel-head">
              <div>
                <span className="panel-kicker">
                  REGIONAL COMPARISON
                </span>
                <h3>State-wise air quality</h3>
              </div>

              <span className="tiny-index">06 REGIONS</span>
            </div>

            <div className="state-table">
              {states.map((state, i) => (
                <div className="state-line" key={state.name}>
                  <span className="state-no">
                    {String(i + 1).padStart(2, "0")}
                  </span>

                  <strong>{state.name}</strong>

                  <div className="state-track">
                    <i
                      className={`fill-${state.tone}`}
                      style={{
                        width: `${(state.value / 350) * 100}%`,
                      }}
                    />
                  </div>

                  <b>{state.value}</b>

                  <span className={`state-tag tag-${state.tone}`}>
                    {state.status}
                  </span>
                </div>
              ))}
            </div>

            <div className="chart-note">
              SAMPLE VALUES · CATEGORY LABELS ARE ILLUSTRATIVE
            </div>
          </div>

          {/* INTELLIGENCE FEED */}
          <div className="panel events-panel">
            <div className="panel-head">
              <div>
                <span className="panel-kicker">MONITORING LOG</span>
                <h3>Intelligence feed</h3>
              </div>

              <span className="event-count">03 EVENTS</span>
            </div>

            <div className="event-list">
              {events.map(
                ({ title, place, note, time, tone, icon: Icon }) => (
                  <div className="event-row" key={title}>
                    <span className={`event-symbol ${tone}`}>
                      <Icon size={16} />
                    </span>

                    <div className="event-copy">
                      <strong>{title}</strong>
                      <span>{place}</span>
                      <small>{note}</small>
                    </div>

                    <time>{time}</time>
                  </div>
                )
              )}
            </div>

            <a className="feed-link" href="#intelligence-section">
              Open intelligence centre
              <ArrowRight size={15} />
            </a>
          </div>
        </section>

        {/* FOOTER */}
        <footer className="site-footer">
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

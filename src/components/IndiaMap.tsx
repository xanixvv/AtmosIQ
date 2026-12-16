
"use client";

import { useEffect, useState } from "react";
import {
  MapContainer,
  TileLayer,
  CircleMarker,
  Popup,
  ZoomControl,
} from "react-leaflet";
import { getLatestAirQuality, type LatestAirQuality, type LatestStation } from "@/lib/atmosiq-api";

function freshnessOf(station: LatestStation) {
  const values = [
    station.observations["PM2.5"],
    station.observations.PM10,
  ].filter(Boolean);

  if (values.length === 0) return "unknown";

  if (values.some((item) => item?.freshness === "fresh")) return "fresh";
  if (values.some((item) => item?.freshness === "delayed")) return "delayed";
  if (values.some((item) => item?.freshness === "stale")) return "stale";

  return "unknown";
}

function getColor(status: string) {
  switch (status) {
    case "fresh":
      return "#34D399";
    case "delayed":
      return "#FBBF24";
    case "stale":
      return "#F87171";
    default:
      return "#94A3B8";
  }
}

function formatTime(value: string) {
  return new Date(value).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function Observation({
  label,
  value,
}: {
  label: string;
  value: LatestStation["observations"]["PM10"];
}) {
  if (!value) {
    return <p>{label}: Unavailable</p>;
  }

  return (
    <div>
      <p>
        <strong>{label}:</strong> {value.value} {value.unit}
      </p>
      <small>
        Observed: {formatTime(value.observed_at)}
      </small>
      <br />
      <small>Freshness: {value.freshness}</small>
    </div>
  );
}

export default function IndiaMap() {
  const [data, setData] = useState<LatestAirQuality | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    async function loadData() {
      try {
        const result = await getLatestAirQuality();

        if (active) {
          setData(result);
          setError("");
        }
      } catch {
        if (active) {
          setError("Unable to load monitoring station data.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadData();

    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="india-map">
      {loading && (
        <div className="map-loading">Loading monitoring stations...</div>
      )}

      {error && (
        <div className="map-loading">
          {error}
          <button
            type="button"
            onClick={() => window.location.reload()}
          >
            Retry
          </button>
        </div>
      )}

      <MapContainer
        center={[22.5, 79]}
        zoom={4}
        minZoom={3}
        maxZoom={9}
        scrollWheelZoom
        zoomControl={false}
        className="h-full w-full"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
        />

        <ZoomControl position="bottomright" />

        {data?.stations.map((station) => {
          const freshness = freshnessOf(station);
          const color = getColor(freshness);

          return (
            <CircleMarker
              key={station.station_id}
              center={[station.latitude, station.longitude]}
              radius={9}
              pathOptions={{
                color,
                fillColor: color,
                fillOpacity: 0.78,
                weight: 2,
              }}
            >
              <Popup>
                <div className="map-popup">
                  <strong>{station.station_name}</strong>
                  <p>{station.city}, {station.state}</p>

                  <Observation
                    label="PM2.5"
                    value={station.observations["PM2.5"]}
                  />

                  <Observation
                    label="PM10"
                    value={station.observations.PM10}
                  />

                  <p>
                    <strong>Data status:</strong> {freshness}
                  </p>
                  <small>Source: XKDR</small>
                </div>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>
    </div>
  );
}

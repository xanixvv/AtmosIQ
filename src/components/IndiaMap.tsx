
"use client";

import { useEffect, useState } from "react";
import {
  MapContainer,
  TileLayer,
  CircleMarker,
  Popup,
  ZoomControl,
} from "react-leaflet";

import {
  getLatestAirQuality,
  getFireWatchDetections,
  type LatestAirQuality,
  type LatestStation,
  type FireWatchResponse,
  type FireDetection,
  type FireCluster,
} from "@/lib/atmosiq-api";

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
    case "fresh": return "#34D399";
    case "delayed": return "#FBBF24";
    case "stale": return "#F87171";
    default: return "#94A3B8";
  }
}

function formatTime(value: string | null) {
  if (!value) return "Unavailable";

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
      <small>Observed: {formatTime(value.observed_at)}</small>
      <br />
      <small>Freshness: {value.freshness}</small>
    </div>
  );
}

function DetectionPopup({ item }: { item: FireDetection }) {
  return (
    <div className="map-popup">
      <strong>Satellite thermal anomaly</strong>
      <p>Satellite: {item.satellite}</p>
      <p>Confidence: {item.confidence}</p>
      <p>FRP: {item.frp_mw ?? "Unavailable"} MW</p>
      <p>Detected: {formatTime(item.acquired_at)}</p>
      <p>
        Nearest station: {item.nearest_station?.station_name ?? "Unknown"}
      </p>
      <p>
        Distance: {item.distance_to_station_km} km
      </p>
      <small>Source: NASA FIRMS</small>
      <p><strong>Potential anomaly, not a confirmed fire.</strong></p>
    </div>
  );
}

function ClusterPopup({ cluster }: { cluster: FireCluster }) {
  return (
    <div className="map-popup">
      <strong>FireWatch hotspot cluster</strong>
      <p>ID: {cluster.cluster_id}</p>
      <p>Detections: {cluster.detection_count}</p>
      <p>Maximum FRP: {cluster.max_frp_mw ?? "Unavailable"} MW</p>
      <p>Mean FRP: {cluster.mean_frp_mw ?? "Unavailable"} MW</p>
      <p>Satellites: {cluster.satellites.join(", ") || "Unknown"}</p>
      <p>First detected: {formatTime(cluster.first_detected)}</p>
      <p>Last detected: {formatTime(cluster.last_detected)}</p>
      <small>NASA FIRMS · Potential thermal anomalies</small>
    </div>
  );
}

export default function IndiaMap() {
  const [data, setData] = useState<LatestAirQuality | null>(null);
  const [fireData, setFireData] = useState<FireWatchResponse | null>(null);

  const [error, setError] = useState("");
  const [fireError, setFireError] = useState("");
  const [loading, setLoading] = useState(true);

  const [showStations, setShowStations] = useState(true);
  const [showClusters, setShowClusters] = useState(true);
  const [showDetections, setShowDetections] = useState(false);

  useEffect(() => {
    let active = true;

    async function loadData() {
      const [airResult, fireResult] = await Promise.allSettled([
        getLatestAirQuality(),
        getFireWatchDetections(1, 100),
      ]);

      if (!active) return;

      if (airResult.status === "fulfilled") {
        setData(airResult.value);
        setError("");
      } else {
        setError("Unable to load air-quality stations.");
      }

      if (fireResult.status === "fulfilled") {
        setFireData(fireResult.value);
        setFireError("");
      } else {
        setFireError("NASA FIRMS data is currently unavailable.");
      }

      setLoading(false);
    }

    void loadData();

    const refresh = window.setInterval(() => {
      void loadData();
    }, 600000);

    return () => {
      active = false;
      window.clearInterval(refresh);
    };
  }, []);

  return (
    <div
      className="india-map"
      style={{ position: "relative", width: "100%", height: "100%" }}
    >
      {loading && (
        <div className="map-loading">
          Loading AtmosIQ monitoring and FireWatch data...
        </div>
      )}

      <div
        style={{
          position: "absolute",
          zIndex: 1000,
          top: 12,
          left: 12,
          display: "flex",
          flexWrap: "wrap",
          gap: 6,
          maxWidth: "85%",
        }}
      >
        {[
          {
            label: "Stations",
            active: showStations,
            toggle: () => setShowStations(!showStations),
          },
          {
            label: "Hotspot clusters",
            active: showClusters,
            toggle: () => setShowClusters(!showClusters),
          },
          {
            label: "Individual detections",
            active: showDetections,
            toggle: () => setShowDetections(!showDetections),
          },
        ].map((item) => (
          <button
            key={item.label}
            type="button"
            onClick={item.toggle}
            aria-pressed={item.active}
            style={{
              padding: "7px 10px",
              borderRadius: 7,
              border: "1px solid #64748b",
              background: item.active ? "#172b35" : "#ffffff",
              color: item.active ? "#ffffff" : "#172b35",
              fontSize: 11,
              fontWeight: 600,
              cursor: "pointer",
              boxShadow: "0 1px 5px #0002",
            }}
          >
            {item.active ? "✓ " : ""}
            {item.label}
          </button>
        ))}
      </div>

      <div
        style={{
          position: "absolute",
          zIndex: 1000,
          top: 58,
          right: 12,
          background: "#ffffff",
          color: "#172b35",
          padding: "8px 11px",
          borderRadius: 7,
          fontSize: 11,
          boxShadow: "0 1px 6px #0002",
        }}
      >
        <strong>
          {fireData
            ? `${fireData.detection_count} detections · ${fireData.cluster_count} clusters`
            : "FireWatch unavailable"}
        </strong>
        {fireData && (
          <div>Retrieved: {formatTime(fireData.retrieved_at)}</div>
        )}
      </div>

      {error && (
        <div className="map-loading">{error}</div>
      )}

      {fireError && (
        <div
          style={{
            position: "absolute",
            zIndex: 1000,
            bottom: 12,
            left: 12,
            background: "#fff7ed",
            color: "#9a3412",
            padding: 8,
            borderRadius: 6,
            fontSize: 11,
          }}
        >
          {fireError}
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
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <ZoomControl position="bottomright" />

        {showStations && data?.stations.map((station) => {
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

                  <p><strong>Data status:</strong> {freshness}</p>
                  <small>Source: XKDR</small>
                </div>
              </Popup>
            </CircleMarker>
          );
        })}

        {showClusters && fireData?.clusters.map((cluster) => (
          <CircleMarker
            key={cluster.cluster_id}
            center={[
              cluster.centroid.latitude,
              cluster.centroid.longitude,
            ]}
            radius={Math.min(10 + cluster.detection_count * 0.35, 22)}
            pathOptions={{
              color: "#b91c1c",
              fillColor: "#ef4444",
              fillOpacity: 0.35,
              weight: 2,
            }}
          >
            <Popup>
              <ClusterPopup cluster={cluster} />
            </Popup>
          </CircleMarker>
        ))}

        {showDetections && fireData?.detections.map((detection, index) => (
          <CircleMarker
            key={`${detection.satellite}-${detection.acquired_at}-${index}`}
            center={[detection.latitude, detection.longitude]}
            radius={5}
            pathOptions={{
              color: "#c2410c",
              fillColor: "#f97316",
              fillOpacity: 0.85,
              weight: 1,
            }}
          >
            <Popup>
              <DetectionPopup item={detection} />
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>

      <div
        style={{
          position: "absolute",
          zIndex: 1000,
          bottom: 12,
          right: 12,
          background: "#ffffff",
          color: "#172b35",
          padding: "8px 10px",
          borderRadius: 7,
          fontSize: 10,
          boxShadow: "0 1px 5px #0002",
        }}
      >
        <div>🟢 Air-quality station</div>
        <div>🔴 FireWatch cluster</div>
        <div>🟠 Individual thermal anomaly</div>
      </div>
    </div>
  );
}


"use client";

import { MapContainer, TileLayer, CircleMarker, Popup, ZoomControl } from "react-leaflet";

const stations = [
  { name: "Delhi", position: [28.6139, 77.2090] as [number, number], aqi: 286 },
  { name: "Mumbai", position: [19.0760, 72.8777] as [number, number], aqi: 142 },
  { name: "Bengaluru", position: [12.9716, 77.5946] as [number, number], aqi: 82 },
  { name: "Kolkata", position: [22.5726, 88.3639] as [number, number], aqi: 176 },
  { name: "Chennai", position: [13.0827, 80.2707] as [number, number], aqi: 94 },
  { name: "Hyderabad", position: [17.3850, 78.4867] as [number, number], aqi: 119 },
  { name: "Jaipur", position: [26.9124, 75.7873] as [number, number], aqi: 211 },
  { name: "Lucknow", position: [26.8467, 80.9462] as [number, number], aqi: 235 },
  { name: "Ahmedabad", position: [23.0225, 72.5714] as [number, number], aqi: 156 },
  { name: "Pune", position: [18.5204, 73.8567] as [number, number], aqi: 103 },
];

function getColor(aqi: number) {
  if (aqi <= 50) return "#34D399";
  if (aqi <= 100) return "#A3E635";
  if (aqi <= 200) return "#FBBF24";
  if (aqi <= 300) return "#FB923C";
  return "#F87171";
}

export default function IndiaMap() {
  return (
    <div className="india-map">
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

        {stations.map((station) => (
          <CircleMarker
            key={station.name}
            center={station.position}
            radius={Math.max(7, Math.min(15, station.aqi / 20))}
            pathOptions={{
              color: getColor(station.aqi),
              fillColor: getColor(station.aqi),
              fillOpacity: 0.72,
              weight: 2,
            }}
          >
            <Popup>
              <div className="map-popup">
                <strong>{station.name}</strong>
                <p>Illustrative AQI: {station.aqi}</p>
                <small>Simulated demonstration data</small>
              </div>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}

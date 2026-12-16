
export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
};

type Observation = {
  pollutant?: string;
  value?: number | null;
  unit?: string;
  observed_at?: string;
  freshness?: string;
  source?: string;
};

type Station = {
  station_id: string;
  station_name: string;
  city: string;
  state: string;
  latitude: number;
  longitude: number;
  observations?: Record<string, Observation | null>;
};

type LatestResponse = {
  source?: string;
  retrieved_at?: string;
  stations?: Station[];
  count?: number;
};

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";

async function getLatestAirQuality(city?: string): Promise<LatestResponse> {
  const path = city
    ? `/api/air-quality/latest?city=${encodeURIComponent(city)}`
    : "/api/air-quality/latest";

  const response = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(`Backend returned HTTP ${response.status}`);
  }

  return (await response.json()) as LatestResponse;
}

function formatObservation(
  pollutant: string,
  observation: Observation | null | undefined
): string {
  if (!observation || observation.value == null) {
    return `${pollutant}: unavailable`;
  }

  return [
    `${pollutant}: ${observation.value} ${observation.unit ?? "µg/m³"}`,
    `Freshness: ${observation.freshness ?? "unknown"}`,
    `Observed: ${observation.observed_at ?? "timestamp unavailable"}`,
  ].join(" | ");
}

function formatStations(stations: Station[]): string {
  if (stations.length === 0) {
    return "No monitoring stations were returned by the backend.";
  }

  return stations.map((station) => {
    const observations = station.observations ?? {};

    return [
      `📍 ${station.station_name}`,
      `Location: ${station.city}, ${station.state}`,
      formatObservation("PM2.5", observations["PM2.5"]),
      formatObservation("PM10", observations["PM10"]),
    ].join("\n");
  }).join("\n\n");
}

export async function generateAtmosIQReply(
  prompt: string
): Promise<string> {
  const question = prompt.toLowerCase();

  try {
    const cities: Record<string, string> = {
      delhi: "Delhi",
      bengaluru: "Bengaluru",
      bangalore: "Bengaluru",
      mumbai: "Mumbai",
      chennai: "Chennai",
      hyderabad: "Hyderabad",
      kolkata: "Kolkata",
      pune: "Pune",
    };

    const matchedCities = [
  ...new Set(
    Object.entries(cities)
      .filter(([keyword]) => question.includes(keyword))
      .map(([, city]) => city)
  ),
];

const responses = matchedCities.length > 0
  ? await Promise.all(
      matchedCities.map((city) => getLatestAirQuality(city))
    )
  : [await getLatestAirQuality()];

const data = responses[0];

const stations = responses.flatMap(
  (response) => response.stations ?? []
);

    if (stations.length === 0) {
      return "The AtmosIQ backend responded, but no monitoring station readings are currently available.";
    }

    return [
      "ATMOSIQ INTELLIGENCE — AIR QUALITY OBSERVATIONS",
      `Data source: ${data.source ?? "Unknown"}`,
      `API retrieved at: ${data.retrieved_at ?? "Unknown"}`,
      `Stations returned: ${stations.length}`,
      "",
      formatStations(stations),
      "",
      "IMPORTANT DATA QUALITY NOTICE:",
      "Check each observation timestamp and freshness label. The returned measurements may be stale and should not be treated as current live conditions.",
      "",
      "These are monitoring-station pollutant concentrations, not AQI values.",
    ].join("\n");
  } catch (error) {
    return [
      "I couldn't retrieve air-quality observations from the AtmosIQ backend.",
      error instanceof Error ? error.message : "Unknown error",
      "",
      "Please check that the FastAPI backend is running and accessible.",
    ].join("\n");
  }
}


const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";

export interface Station {
  station_id: string;
  station_name: string;
  city: string;
  state: string;
  latitude: number;
  longitude: number;
}

export interface StationsResponse {
  count: number;
  stations: Station[];
}

export interface Observation {
  pollutant: string;
  value: number;
  unit: string;
  observed_at: string;
  freshness: "fresh" | "delayed" | "stale" | "unknown";
  records_returned: number;
  source: string;
}

export interface LatestStation extends Station {
  observations: {
    "PM2.5": Observation | null;
    PM10: Observation | null;
  };
}

export interface LatestAirQuality {
  source: string;
  retrieved_at: string;
  stations: LatestStation[];
  count: number;
}

async function fetchAPI<T>(endpoint: string): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(`API request failed: ${response.status}`);
  }

  return response.json() as Promise<T>;
}

export function getStations(): Promise<StationsResponse> {
  return fetchAPI<StationsResponse>("/api/stations");
}

export function getLatestAirQuality(): Promise<LatestAirQuality> {
  return fetchAPI<LatestAirQuality>("/api/air-quality/latest");
}

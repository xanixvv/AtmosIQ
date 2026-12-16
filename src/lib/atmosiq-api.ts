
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

export interface FireDetection {
  latitude: number;
  longitude: number;
  acquired_at: string;
  acquisition_date_utc: string;
  satellite: string;
  instrument: string;
  confidence: string;
  frp_mw: number | null;
  brightness: number | null;
  daynight: string | null;
  source: string;
  detection_type: string;
  nearest_station: {
    station_id: string;
    station_name: string;
    city: string;
  };
  distance_to_station_km: number;
}

export interface FireCluster {
  cluster_id: string;
  detection_count: number;
  centroid: {
    latitude: number;
    longitude: number;
  };
  max_frp_mw: number | null;
  mean_frp_mw: number | null;
  satellites: string[];
  confidence_distribution: Record<string, number>;
  first_detected: string | null;
  last_detected: string | null;
  nearest_station_ids: string[];
}

export interface FireWatchResponse {
  status: string;
  source: string;
  retrieved_at: string;
  period_days: number;
  station_radius_km: number;
  detection_count: number;
  cluster_count: number;
  detections: FireDetection[];
  clusters: FireCluster[];
  interpretation: string;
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

export function getFireWatchDetections(
  days = 1,
  radiusKm = 100
): Promise<FireWatchResponse> {
  return fetchAPI<FireWatchResponse>(
    `/api/firewatch/detections?days=${days}&radius_km=${radiusKm}`
  );
}

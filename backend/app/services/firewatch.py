from datetime import datetime, timezone
from io import StringIO
from math import asin, cos, floor, radians, sin, sqrt
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from app.config import FIRMS_MAP_KEY, FIRMS_BASE_URL
from app.services.air_quality import get_stations
import copy
import threading
import time

IST = ZoneInfo("Asia/Kolkata")

# India bounding box: west, south, east, north.
INDIA_BBOX = "68.1,6.5,97.5,35.7"

FIRMS_SOURCES = [
    "VIIRS_NOAA20_NRT",
    "VIIRS_NOAA21_NRT",
    "VIIRS_SNPP_NRT",
]

REQUIRED_COLUMNS = {
    "latitude",
    "longitude",
    "acq_date",
    "acq_time",
    "satellite",
    "instrument",
    "confidence",
    "frp",
}


def _distance_km(lat1, lon1, lat2, lon2):
    """Calculate great-circle distance using the haversine formula."""

    earth_radius_km = 6371.0

    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)

    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1))
        * cos(radians(lat2))
        * sin(dlon / 2) ** 2
    )

    return 2 * earth_radius_km * asin(sqrt(a))


def _parse_detection(row, source):
    """Normalize one NASA FIRMS CSV row."""

    latitude = float(row["latitude"])
    longitude = float(row["longitude"])

    if not (-90 <= latitude <= 90):
        return None

    if not (-180 <= longitude <= 180):
        return None

    date_text = str(row["acq_date"])
    time_text = str(row["acq_time"]).zfill(4)

    acquisition_time = datetime.strptime(
        date_text + time_text,
        "%Y-%m-%d%H%M",
    ).replace(tzinfo=timezone.utc)

    acquisition_time = acquisition_time.astimezone(IST)

    frp = pd.to_numeric(row["frp"], errors="coerce")

    return {
        "latitude": latitude,
        "longitude": longitude,
        "acquired_at": acquisition_time.isoformat(),
        "acquisition_date_utc": date_text,
        "satellite": str(row["satellite"]),
        "instrument": str(row["instrument"]),
        "confidence": str(row["confidence"]),
        "frp_mw": float(frp) if pd.notna(frp) else None,
        "brightness": (
            float(row["bright_ti4"])
            if pd.notna(row.get("bright_ti4"))
            else None
        ),
        "daynight": (
            str(row["daynight"])
            if row.get("daynight") is not None
            else None
        ),
        "source": source,
        "detection_type": "satellite_thermal_anomaly",
    }


KEEP_COLUMNS = REQUIRED_COLUMNS | {"bright_ti4", "daynight"}


def _fetch_source(source, days, bounds=None):
    url = (
        f"{FIRMS_BASE_URL}/area/csv/"
        f"{FIRMS_MAP_KEY}/{source}/{INDIA_BBOX}/{days}"
    )

    response = requests.get(url, timeout=(5, 30))
    response.raise_for_status()

    if not response.text.strip():
        return []

    # A bad or missing MAP_KEY returns a plain-text message, not a CSV.
    # Raise it so the API reports the problem instead of showing "0 detections".
    if "latitude" not in response.text[:500].lower():
        raise RuntimeError(
            "NASA FIRMS returned an unexpected response: "
            + response.text[:150].strip()
        )

    df = pd.read_csv(
        StringIO(response.text),
        usecols=lambda column: column in KEEP_COLUMNS,
    )

    if df.empty:
        return []

    missing = REQUIRED_COLUMNS.difference(df.columns)

    if missing:
        raise ValueError(
            f"Unexpected FIRMS response for {source}; "
            f"missing columns: {sorted(missing)}"
        )

    # Drop detections far from every station before any per-row work.
    if bounds is not None:
        south, north, west, east = bounds
        df = df[
            df["latitude"].between(south, north)
            & df["longitude"].between(west, east)
        ]

    detections = []

    for row in df.to_dict("records"):
        try:
            detection = _parse_detection(row, source)

            if detection is not None:
                detections.append(detection)

        except (ValueError, TypeError, KeyError):
            continue

    return detections


def _station_bounds(stations, radius_km):
    """Bounding box (south, north, west, east) around all stations."""
    lat_margin = radius_km / 111.0 + 0.1
    lats = [float(st["latitude"]) for st in stations]
    lons = [float(st["longitude"]) for st in stations]
    # Widest longitude margin occurs at the lowest latitude.
    lon_margin = radius_km / (111.0 * max(cos(radians(min(abs(x) for x in lats))), 0.2)) + 0.1

    return (
        min(lats) - lat_margin,
        max(lats) + lat_margin,
        min(lons) - lon_margin,
        max(lons) + lon_margin,
    )


def _fetch_fire_detections_uncached(days=1, radius_km=100):
    """Fetch India-wide VIIRS detections and retain those near AtmosIQ stations."""

    if not FIRMS_MAP_KEY:
        raise RuntimeError("FIRMS_MAP_KEY is not configured.")

    if not 1 <= days <= 5:
        raise ValueError("Days must be between 1 and 5.")

    if not 1 <= radius_km <= 250:
        raise ValueError("Radius must be between 1 and 250 km.")

    stations = get_stations()
    bounds = _station_bounds(stations, radius_km)
    all_detections = []
    source_status = {}

    # A temporary outage in one satellite feed must not discard
    # successful detections from the other feeds.
    for source in FIRMS_SOURCES:
        try:
            source_rows = _fetch_source(source, days)
            source_status[source] = {
                "status": "success",
                "rows": len(source_rows),
            }
            all_detections.extend(source_rows)
        except Exception as exc:
            source_status[source] = {
                "status": "unavailable",
                "error": f"{type(exc).__name__}: {exc}",
            }

    if not any(
        status["status"] == "success"
        for status in source_status.values()
    ):
        raise RuntimeError(
            "All NASA FIRMS satellite feeds are currently unavailable."
        )

    south, north, west, east = bounds
    all_detections = [
        item for item in all_detections
        if south <= item["latitude"] <= north
        and west <= item["longitude"] <= east
    ]

    # Remove duplicate detections across feeds.
    unique = {}

    for detection in all_detections:
        key = (
            round(detection["latitude"], 4),
            round(detection["longitude"], 4),
            detection["acquired_at"],
            detection["satellite"],
        )
        unique[key] = detection

    detections = []

    for detection in unique.values():
        nearest_station = None
        nearest_distance = float("inf")

        for station in stations:
            distance = _distance_km(
                detection["latitude"],
                detection["longitude"],
                station["latitude"],
                station["longitude"],
            )

            if distance < nearest_distance:
                nearest_distance = distance
                nearest_station = station

        if nearest_distance <= radius_km:
            detections.append({
                **detection,
                "nearest_station": {
                    "station_id": nearest_station["station_id"],
                    "station_name": nearest_station["station_name"],
                    "city": nearest_station["city"],
                },
                "distance_to_station_km": round(
                    nearest_distance, 2
                ),
            })

    detections.sort(
        key=lambda item: item["acquired_at"],
        reverse=True,
    )

    station_summary = []

    for station in stations:
        station_detections = [
            item for item in detections
            if item["nearest_station"]["station_id"]
            == station["station_id"]
        ]

        station_summary.append({
            "station_id": station["station_id"],
            "station_name": station["station_name"],
            "city": station["city"],
            "detection_count": len(station_detections),
            "nearest_detection_km": (
                min(
                    item["distance_to_station_km"]
                    for item in station_detections
                )
                if station_detections
                else None
            ),
        })

    return {
        "source": "NASA FIRMS",
        "retrieved_at": datetime.now(IST).isoformat(),
        "satellite_sources": FIRMS_SOURCES,
        "source_status": source_status,
        "available_satellite_sources": [
            source for source, status in source_status.items()
            if status["status"] == "success"
        ],
        "period_days": days,
        "station_radius_km": radius_km,
        "detection_count": len(detections),
        "stations": station_summary,
        "detections": detections,
        "interpretation": (
            "Satellite thermal-anomaly detections are not "
            "independently confirmed fires. They do not establish "
            "fire cause, land use, or crop-residue burning."
        ),
    }

# FireWatch cache: 10 minutes
_CACHE_TTL_SECONDS = 600
_FIREWATCH_CACHE = {}
_FIREWATCH_CACHE_LOCK = threading.Lock()
_FIREWATCH_FETCH_LOCK = threading.Lock()


def _parse_detection_time(value):
    """Parse a detection timestamp into an aware datetime."""
    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed
    except (TypeError, ValueError):
        return None


def cluster_hotspots(detections, cluster_radius_km=5.0):
    """
    Group nearby satellite thermal anomalies.

    Detections must be spatially close and within 24 hours
    of one another. These are hotspot clusters, not confirmed fires.
    """
    if cluster_radius_km <= 0:
        raise ValueError("cluster_radius_km must be positive")

    valid = []

    for detection in detections:
        try:
            lat = float(detection["latitude"])
            lon = float(detection["longitude"])

            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                continue

            item = dict(detection)
            item["_lat"] = lat
            item["_lon"] = lon
            item["_time"] = _parse_detection_time(
                item.get("acquired_at")
            )
            valid.append(item)

        except (KeyError, TypeError, ValueError):
            continue

    # Spatial hash on 3D unit-sphere coordinates. This limits distance
    # checks to nearby grid cells instead of comparing every pair (O(n²)).
    parent = list(range(len(valid)))

    def find(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(a, b):
        root_a = find(a)
        root_b = find(b)
        if root_a != root_b:
            parent[root_b] = root_a

    earth_radius_km = 6371.0
    cell_size = 2 * sin(cluster_radius_km / (2 * earth_radius_km))

    def xyz(item):
        lat = radians(item["_lat"])
        lon = radians(item["_lon"])
        return (
            cos(lat) * cos(lon),
            cos(lat) * sin(lon),
            sin(lat),
        )

    buckets = {}

    for index, item in enumerate(valid):
        point = xyz(item)
        cell = tuple(floor(value / cell_size) for value in point)
        time_value = item["_time"]

        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    neighbor = (cell[0] + dx, cell[1] + dy, cell[2] + dz)
                    for other_index in buckets.get(neighbor, ()):
                        other = valid[other_index]
                        other_time = other["_time"]

                        if time_value and other_time:
                            if abs((time_value - other_time).total_seconds()) > 86400:
                                continue

                        distance = _distance_km(
                            item["_lat"], item["_lon"],
                            other["_lat"], other["_lon"],
                        )
                        if distance <= cluster_radius_km:
                            union(index, other_index)

        buckets.setdefault(cell, []).append(index)

    groups = {}

    for index, detection in enumerate(valid):
        root = find(index)
        groups.setdefault(root, []).append(detection)

    clusters = []

    for number, members in enumerate(groups.values(), start=1):
        latitudes = [item["_lat"] for item in members]
        longitudes = [item["_lon"] for item in members]

        frp_values = []

        for item in members:
            try:
                raw_value = item.get("frp_mw")

                if raw_value is None:
                    raw_value = item.get("frp")

                if raw_value is not None:
                    value = float(raw_value)

                    if value >= 0:
                        frp_values.append(value)

            except (TypeError, ValueError):
                continue

        times = [
            item["_time"]
            for item in members
            if item["_time"] is not None
        ]

        satellites = sorted({
            str(item.get("satellite"))
            for item in members
            if item.get("satellite")
        })

        confidence = {}

        for item in members:
            label = str(item.get("confidence", "unknown")).lower()
            confidence[label] = confidence.get(label, 0) + 1

        station_ids = [
            (item.get("nearest_station") or {}).get("station_id")
            or item.get("nearest_station_id")
            or item.get("station_id")
            for item in members
        ]

        station_ids = [value for value in station_ids if value]

        cluster = {
            "cluster_id": f"hotspot-{number:03d}",
            "detection_count": len(members),
            "centroid": {
                "latitude": round(sum(latitudes) / len(latitudes), 6),
                "longitude": round(sum(longitudes) / len(longitudes), 6),
            },
            "max_frp_mw": round(max(frp_values), 2) if frp_values else None,
            "mean_frp_mw": (
                round(sum(frp_values) / len(frp_values), 2)
                if frp_values else None
            ),
            "satellites": satellites,
            "confidence_distribution": confidence,
            "first_detected": min(times).isoformat() if times else None,
            "last_detected": max(times).isoformat() if times else None,
            "nearest_station_ids": sorted(set(station_ids)),
        }

        clusters.append(cluster)

    clusters.sort(
        key=lambda item: item["detection_count"],
        reverse=True,
    )

    return clusters


def _get_cached(cache_key):
    with _FIREWATCH_CACHE_LOCK:
        cached = _FIREWATCH_CACHE.get(cache_key)

        if cached and time.monotonic() - cached["timestamp"] < _CACHE_TTL_SECONDS:
            return copy.deepcopy(cached["data"])

    return None


def fetch_fire_detections(days=1, radius_km=100):
    """
    Cached FireWatch entry point.
    Returns raw detections and derived hotspot clusters.
    """
    cache_key = (int(days), float(radius_km))

    hit = _get_cached(cache_key)
    if hit is not None:
        return hit

    # Single-flight: concurrent callers wait for one download.
    with _FIREWATCH_FETCH_LOCK:
        hit = _get_cached(cache_key)
        if hit is not None:
            return hit

        result = _fetch_fire_detections_uncached(
            days=days,
            radius_km=radius_km,
        )

        detections = result.get("detections", [])

        result["clusters"] = cluster_hotspots(detections)
        result["cluster_count"] = len(result["clusters"])
        result["station_activity"] = build_station_activity(
            detections,
            result["clusters"],
        )
        result["cluster_radius_km"] = 5.0
        result["cache_ttl_seconds"] = _CACHE_TTL_SECONDS

        with _FIREWATCH_CACHE_LOCK:
            _FIREWATCH_CACHE[cache_key] = {
                "timestamp": time.monotonic(),
                "data": copy.deepcopy(result),
            }

        return result


def build_station_activity(detections, clusters):
    """Build hotspot proximity indicators for every monitoring station."""
    stations = get_stations()
    activity = []

    for station in stations:
        station_id = station["station_id"]
        station_lat = float(station["latitude"])
        station_lon = float(station["longitude"])

        station_detections = [
            detection
            for detection in detections
            if (detection.get("nearest_station") or {}).get("station_id")
            == station_id
        ]

        station_clusters = [
            cluster
            for cluster in clusters
            if station_id in cluster.get("nearest_station_ids", [])
        ]

        cluster_distances = []

        for cluster in clusters:
            centroid = cluster.get("centroid", {})

            try:
                distance = _distance_km(
                    station_lat,
                    station_lon,
                    float(centroid["latitude"]),
                    float(centroid["longitude"]),
                )
                cluster_distances.append(distance)
            except (KeyError, TypeError, ValueError):
                continue

        frp_values = []

        for detection in station_detections:
            try:
                raw_frp = detection.get("frp_mw")
                if raw_frp is None:
                    raw_frp = detection.get("frp")
                frp = float(raw_frp)
                if frp >= 0:
                    frp_values.append(frp)
            except (TypeError, ValueError):
                continue

        activity.append({
            "station_id": station_id,
            "station_name": station.get("station_name"),
            "city": station.get("city"),
            "detection_count": len(station_detections),
            "cluster_count": len(station_clusters),
            "nearest_cluster_distance_km": (
                round(min(cluster_distances), 2)
                if cluster_distances else None
            ),
            "max_frp_mw": (
                round(max(frp_values), 2)
                if frp_values else None
            ),
            "mean_frp_mw": (
                round(sum(frp_values) / len(frp_values), 2)
                if frp_values else None
            ),
        })

    return activity
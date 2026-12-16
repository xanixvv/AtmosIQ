
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 20

results = []

def record(name, status, message=""):
    results.append((name, status, message))
    label = f"[{status}]"
    suffix = f" | {message}" if message else ""
    print(f"{label:<8} {name:<27}{suffix}")


def check_endpoint(name, path):
    try:
        response = requests.get(
            f"{BASE_URL}{path}",
            timeout=TIMEOUT,
        )
        if response.status_code == 200:
            record(name, "PASS", "HTTP 200")
        else:
            record(name, "FAIL", f"HTTP {response.status_code}")
    except requests.RequestException as exc:
        record(name, "FAIL", str(exc))


def check_forecast():
    try:
        response = requests.get(
            f"{BASE_URL}/api/forecast",
            params={
                "station_id": "site_162",
                "pollutant": "PM10",
            },
            timeout=TIMEOUT,
        )

        try:
            payload = response.json()
        except ValueError:
            payload = {}

        detail = str(payload.get("detail", ""))

        if response.status_code == 200:
            forecast_status = payload.get("status", "")

            if forecast_status == "not_ready":
                record("Forecast", "WARN", "Valid response; forecast unavailable")
            else:
                record("Forecast", "PASS", "HTTP 200")

        elif (
            response.status_code == 502
            and "XKDR pollution-history provider is unavailable" in detail
        ):
            record(
                "Forecast",
                "WARN",
                "XKDR upstream unavailable; forecast cannot be generated",
            )
        else:
            record(
                "Forecast",
                "FAIL",
                f"HTTP {response.status_code} | {detail or response.text[:150]}",
            )

    except requests.RequestException as exc:
        record("Forecast", "FAIL", str(exc))


def main():
    print("=" * 65)
    print("              ATMOSIQ BACKEND SMOKE TEST")
    print("=" * 65)
    print("Started:", datetime.now(ZoneInfo("Asia/Kolkata")).isoformat())
    print("Backend:", BASE_URL)
    print("-" * 65)

    endpoints = [
        ("API Root", "/"),
        ("Health", "/api/health"),
        ("Stations", "/api/stations"),
        ("Latest Air Quality", "/api/air-quality/latest"),
    ]

    for name, path in endpoints:
        check_endpoint(name, path)

    check_forecast()

    remaining_endpoints = [
        ("Model Status", "/api/models/status"),
        ("Model Performance", "/api/models/performance"),
        ("Model Experiments", "/api/models/experiments"),
        ("FireWatch Detections", "/api/firewatch/detections"),
        ("FireWatch Summary", "/api/firewatch/summary"),
        ("FireWatch Clusters", "/api/firewatch/clusters"),
    ]

    for name, path in remaining_endpoints:
        check_endpoint(name, path)

    passed = sum(status == "PASS" for _, status, _ in results)
    warnings = sum(status == "WARN" for _, status, _ in results)
    failed = sum(status == "FAIL" for _, status, _ in results)

    print("-" * 65)
    print(f"PASSED:   {passed}")
    print(f"WARNINGS: {warnings}")
    print(f"FAILED:   {failed}")
    print(f"TOTAL:    {len(results)}")
    print("=" * 65)

    if failed:
        print("Some endpoints need attention.")
        sys.exit(1)
    elif warnings:
        print("Backend checks passed with external-data warnings.")
        sys.exit(0)
    else:
        print("All backend checks passed.")
        sys.exit(0)


if __name__ == "__main__":
    main()

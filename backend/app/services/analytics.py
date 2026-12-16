
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def build_daily_summaries(
    pm25_observations,
    pm10_observations,
    start_date: date,
    end_date: date,
):
    """Build daily summaries using unique, valid hourly observations."""

    daily_data = {}

    current_date = start_date

    while current_date <= end_date:
        daily_data[current_date.isoformat()] = {
            "date": current_date.isoformat(),
            "PM2.5": {},
            "PM10": {},
        }
        current_date += timedelta(days=1)

    def add_observations(observations, pollutant):
        for observation in observations:
            timestamp = datetime.fromisoformat(
                observation["observed_at"]
            )

            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=IST)
            else:
                timestamp = timestamp.astimezone(IST)

            day = timestamp.date().isoformat()

            if day not in daily_data:
                continue

            value = observation.get("value")

            if value is None:
                continue

            value = float(value)

            if value < 0:
                continue

            # Count each hourly period only once.
            hour_key = timestamp.replace(
                minute=0,
                second=0,
                microsecond=0,
            )

            daily_data[day][pollutant][hour_key] = {
                "value": value,
                "freshness": observation.get(
                    "freshness", "unknown"
                ),
                "observed_at": timestamp,
            }

    add_observations(pm25_observations, "PM2.5")
    add_observations(pm10_observations, "PM10")

    summaries = []

    for day in daily_data.values():
        summary = {"date": day["date"]}

        for pollutant in ["PM2.5", "PM10"]:
            records = list(
                day[pollutant].values()
            )

            values = [
                item["value"] for item in records
            ]

            count = len(values)

            latest_record = (
                max(
                    records,
                    key=lambda item: item["observed_at"],
                )
                if records else None
            )

            summary[pollutant] = {
                "average": (
                    round(sum(values) / count, 2)
                    if count else None
                ),
                "minimum": (
                    round(min(values), 2)
                    if count else None
                ),
                "maximum": (
                    round(max(values), 2)
                    if count else None
                ),
                "valid_hours": count,
                "completeness_percent": round(
                    count / 24 * 100, 2
                ),
                "freshness": (
                    latest_record["freshness"]
                    if latest_record else "no_data"
                ),
            }

        summaries.append(summary)

    return summaries

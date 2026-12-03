"""Get high impact USD events from the ForexFactory weekly calendar."""
import json
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

CALENDAR_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
NY_TZ = ZoneInfo("America/New_York")
LOCAL_TZ = ZoneInfo("America/Argentina/Buenos_Aires")  # UTC-3

def fetch_events() -> list[dict]:
    """Download the weekly calendar and return it as a list of events."""
    request = urllib.request.Request(
        CALENDAR_URL, headers={"User-Agent": "Mozilla/5.0"}
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as error:
        raise SystemExit(f"Could not download the calendar: {error}") from None

def is_high_impact_usd(event: dict) -> bool:
    """True for USD events marked as high impact."""
    return event.get("country") == "USD" and event.get("impact") == "High"

def events_for_day(events: list[dict], day: date) -> list[dict]:
    """Return the high impact USD events of one New York day."""
    result = []
    for event in events:
        if not is_high_impact_usd(event):
            continue
            # The feed gives ISO dates with an offset, so we can convert them
        when = datetime.fromisoformat(event["date"]).astimezone(NY_TZ)
        if when.date() != day:
            continue
        result.append(
            {
                "time_ny": when.strftime("%H:%M"),
                "time_local": when.astimezone(LOCAL_TZ).strftime("%H:%M"),
                "title": event.get("title", ""),
                "forecast": event.get("forecast", ""),
                "previous": event.get("previous", ""),
            }
        )
    return sorted(result, key=lambda item: item["time_ny"]) # Sort by NY time.

def main() -> None:
    events = fetch_events()
    today = datetime.now(NY_TZ).date()
    output = {
        "today": events_for_day(events, today),
        "tomorrow": events_for_day(events, today + timedelta(days=1)),
    }
    print(json.dumps(output, ensure_ascii=False,indent=2))

if __name__ == "__main__":
    main()

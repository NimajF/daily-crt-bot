"""Get high impact USD events from the ForexFactory weekly calendar."""
import json
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

# Only this week exists. There is no feed for next week (it returns 404).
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


def event_day(event: dict) -> date:
    """NY date of an event. The feed gives ISO dates with an offset."""
    return datetime.fromisoformat(event["date"]).astimezone(NY_TZ).date()


def is_high_impact_usd(event: dict) -> bool:
    """True for USD events marked as high impact."""
    return event.get("country") == "USD" and event.get("impact") == "High"


def events_for_day(events: list[dict], day: date) -> list[dict]:
    """Return the high impact USD events of one New York day."""
    result = []
    for event in events:
        if not is_high_impact_usd(event):
            continue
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
    return sorted(result, key=lambda item: item["time_ny"])  # Sort by NY time.


def next_trading_day(day: date) -> date:
    """The next weekday. Friday and Saturday -> Monday."""
    following = day + timedelta(days=1)
    while following.weekday() >= 5:  # 5 = Saturday, 6 = Sunday
        following += timedelta(days=1)
    return following


def feed_week(events: list[dict]) -> tuple[date, date]:
    """First and last day (Sunday to Saturday) of the week in the feed."""
    first = min(event_day(e) for e in events)
    # weekday(): Monday = 0 ... Sunday = 6. Go back to the Sunday.
    sunday = first - timedelta(days=(first.weekday() + 1) % 7)
    return sunday, sunday + timedelta(days=6)


def day_report(events: list[dict], day: date) -> dict:
    """Events of one day, and whether the feed covers that day at all.

    If 'available' is false, an empty list does not mean "no news":
    the day is just not in this week's feed (for example Monday, seen on Friday).
    """
    start, end = feed_week(events)
    available = start <= day <= end
    return {
        "date": day.isoformat(),
        "available": available,
        "events": events_for_day(events, day) if available else [],
    }


def week_report(events: list[dict], today: date) -> list[dict]:
    """Monday to Friday of the next trading day's week. On Sunday: the coming week."""
    first = next_trading_day(today)
    monday = first - timedelta(days=first.weekday())
    return [day_report(events, monday + timedelta(days=i)) for i in range(5)]


def main() -> None:
    events = fetch_events()
    today = datetime.now(NY_TZ).date()
    output = {
        "today": day_report(events, today),
        "next_day": day_report(events, next_trading_day(today)),
    }
    if "week" in sys.argv[1:]:
        output["week"] = week_report(events, today)
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

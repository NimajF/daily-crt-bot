"""Download hourly candles from Yahoo Finance."""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, asdict
from datetime import date, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo

from config import load_env_file

NY_TZ = ZoneInfo("America/New_York")
CHART_URL = (
    "https://query1.finance.yahoo.com/v8/finance/chart/"
    "{symbol}?interval={interval}&range={period}"
)

# Short names we use in the bot -> Yahoo symbols
SYMBOLS = {
    "NQ": "NQ=F",
    "BTC": "BTC-USD",
    "DXY": "DX-Y.NYB",
    "GOLD": "GC=F",
}
# Where each trading day starts -> (hour, timezone)
DAY_START = {
    "NQ": (18, NY_TZ),
    "DXY": (18, NY_TZ),
    "GOLD": (18, NY_TZ),
    "BTC": (0, timezone.utc),  # alternative if it does not match your chart (0, NY_TZ)
}

@dataclass(frozen=True) # Immutable data class for one candle.
class Candle:
    """One candle. 'time' is the start of the candle, in New York time."""

    time: datetime
    open: float
    high: float
    low: float
    close: float

def fetch_candles(symbol: str, interval: str = "1h", period: str = "15d") -> list[Candle]:
    """Download candles for one Yahoo symbol, oldest first."""
    url = CHART_URL.format(
        # safe="" also encodes characters like "=" in "NQ=F"
        symbol=urllib.parse.quote(symbol, safe=""),
        interval=interval,
        period=period,
    )
    # Yahoo rejects requests without a browser-like User-Agent
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as error:
        raise SystemExit(f"Could not download {symbol}: {error}") from None

    try:
        result = data["chart"]["result"][0]
        timestamps = result["timestamp"]
        quote = result["indicators"]["quote"][0]
    except (KeyError, IndexError, TypeError):
        raise SystemExit(f"Unexpected data for {symbol}") from None

    candles = []
    # Loop and zip the lists of timestamps and OHLC values.
    for timestamp, open_price, high, low, close in zip(
        timestamps, quote["open"], quote["high"], quote["low"], quote["close"]
    ):
        time = datetime.fromtimestamp(timestamp, tz=NY_TZ)
        # Yahoo adds a live price point at the current time, skip it
        if time.minute != 0 or time.second != 0:
            continue

        # Skip candles with missing values
        if None in (open_price, high, low, close):
            continue
        candles.append(
            Candle(
                time=time,
                open=open_price,
                high=high,
                low=low,
                close=close,
            )
        )
    return candles

@dataclass(frozen=True)
class Day:
    """One trading day. 'day' is the date on which the day ends."""

    day: date
    open: float
    high: float
    low: float
    close: float

@dataclass(frozen=True)
class Levels:
    """Key levels, using the last completed day as 'previous day'."""

    pdh: float
    pdl: float
    eq: float  # middle of the previous day range
    pwh: float | None  # previous week high (None if we have no data)
    pwl: float | None
    cwh: float | None  # current week high, closed days only (None if none yet)
    cwl: float | None
    adr5: float  # average daily range of the last 5 days


def group_by_day(candles: list[Candle], start_hour: int, day_tz: tzinfo) -> list[Day]:
    """Group candles into trading days, oldest first.

    A day starts at 'start_hour' in 'day_tz' and is named after the date
    on which it ends. Example, with start_hour=18, the Sunday 18:00
    candle belongs to Monday.
    """

    shift = timedelta(hours=(24 - start_hour) % 24)
    groups: dict[date, list[Candle]] = {}
    for candle in candles:
        label = (candle.time.astimezone(day_tz) + shift).date()
        groups.setdefault(label, []).append(candle)

    days = []
    for label in sorted(groups):
        group = groups[label]
        days.append(
            Day(
                day=label,
                open=group[0].open,
                high=max(c.high for c in group),
                low=min(c.low for c in group),
                close=group[-1].close,
            )
        )
    return days


def week_key(day: date) -> tuple[int, int]:
    """(year, week number) of a date, to compare weeks."""
    year, week, _ = day.isocalendar()
    return year, week

def compute_levels(completed: list[Day], today: date) -> Levels:
    """Compute levels. The last item of 'completed' is the previous day.

    'today' is the trading day in progress. The previous week is the week
    before it. Example: on Monday morning the previous day is Friday, and
    the previous week is the one that ended on Friday.
    """
    previous = completed[-1]
    last_five = completed[-5:]
    adr5 = sum(d.high - d.low for d in last_five) / len(last_five)

    # Previous week = the closest week before the week of 'today'
    earlier = [d for d in completed if week_key(d.day) < week_key(today)]
    pwh = pwl = None
    if earlier:
        last_week = [d for d in earlier if week_key(d.day) == week_key(earlier[-1].day)]
        pwh = round(max(d.high for d in last_week), 2)
        pwl = round(min(d.low for d in last_week), 2)

    # Current week = closed days in the week of 'today'
    this_week = [d for d in completed if week_key(d.day) == week_key(today)]
    cwh = round(max(d.high for d in this_week), 2) if this_week else None
    cwl = round(min(d.low for d in this_week), 2) if this_week else None

    return Levels(
        pdh=round(previous.high, 2),
        pdl=round(previous.low, 2),
        eq=round((previous.high + previous.low) / 2, 2),
        pwh=pwh,
        pwl=pwl,
        cwh=cwh,
        cwl=cwl,
        adr5=round(adr5, 2),
    )


# Hours with no trading before the new day starts.
# CME and ICE pause from 17:00 to 18:00 NY. BTC never stops.
DAILY_BREAK = {"NQ": 1, "DXY": 1, "GOLD": 1}


def day_close(day: Day, start_hour: int, day_tz: tzinfo, break_hours: int) -> datetime:
    """When a trading day closes.

    Example: the NQ day of Tuesday starts Monday 18:00
    and closes Tuesday 17:00 (18:00 minus 1 hour of break).
    """
    midnight = datetime.combine(day.day, datetime.min.time(), tzinfo=day_tz)
    # With start_hour=0 the day ends at midnight of the next date
    end_hour = start_hour if start_hour > 0 else 24
    return midnight + timedelta(hours=end_hour - break_hours)


def completed_days(
    days: list[Day], start_hour: int, day_tz: tzinfo, break_hours: int, now: datetime
) -> list[Day]:
    """Only the days that are already closed at 'now'."""
    return [d for d in days if day_close(d, start_hour, day_tz, break_hours) <= now]

def in_break(candle: Candle, start_hour: int, day_tz: tzinfo, break_hours: int) -> bool:
    """True if the candle is inside the daily break (no real trading).

    Example: with start_hour=18 and break_hours=1, the 17:00 candle is in the break.
    """
    hours_before_start = (start_hour - candle.time.astimezone(day_tz).hour) % 24
    return 0 < hours_before_start <= break_hours


# CRT timeframes -> block length in hours
CRT_TIMEFRAMES = {"D": 24, "12H": 12, "8H": 8, "4H": 4}


@dataclass(frozen=True)
class Bar:
    """A block of candles (for example 4 hours). 'start' is its first hour."""

    start: datetime
    open: float
    high: float
    low: float
    close: float


@dataclass(frozen=True)
class Crt:
    """Result of comparing two bars. The range is the older bar (c1)."""

    state: str  # sweep_high, sweep_low, sweep_both, inside, break_up, break_down
    bias: str  # bullish, bearish or neutral
    range_low: float
    range_high: float
    target: float | None  # None if no target is defined


def group_by_block(candles: list[Candle], start_hour: int, day_tz: tzinfo, block_hours: int) -> list[Bar]:
    """Group candles into blocks of 'block_hours' hours, oldest first.

    Blocks are counted from the start of the trading day. With start_hour=18
    the 4 hour blocks start at 18, 22, 02, 06, 10 and 14.
    """

    groups: dict[datetime, list[Candle]] = {}
    for candle in candles:
        local = candle.time.astimezone(day_tz)
        hours_into_day = (local.hour - start_hour) % 24
        block_start = local.replace(minute=0, second=0, microsecond=0) - timedelta(
            hours=hours_into_day % block_hours
        )
        groups.setdefault(block_start, []).append(candle)
    bars = []
    for start in sorted(groups):
        group = groups[start]
        bars.append(
            Bar(
                start=start,
                open=group[0].open,
                high=max(c.high for c in group),
                low=min(c.low for c in group),
                close=group[-1].close,
            )
        )
    return bars


def bar_close(bar: Bar, block_hours: int, start_hour: int, day_tz: tzinfo, break_hours: int) -> datetime:
    """When a bar closes.

    The last bar of each day closes early, at the daily break.
    Example: the NQ 4H bar of 14:00 closes at 17:00, not 18:00.
    """
    end = bar.start + timedelta(hours=block_hours)
    # Ends when the next day starts -> it is the last bar of the day
    if end.astimezone(day_tz).hour == start_hour:
        end -= timedelta(hours=break_hours)
    return end


def classify_crt(c1: Bar, c2: Bar) -> Crt:
    """Compare the last completed bar (c2) with the bar before it (c1).

    c1 is the range. c2 can sweep the high or the low of c1 and then
    close back inside the range. The target is the other side of c1.
    """
    low = round(c1.low, 2)
    high = round(c1.high, 2)
    swept_high = c2.high > c1.high
    swept_low = c2.low < c1.low
    closed_inside = c1.low <= c2.close <= c1.high

    if closed_inside:
        if swept_high and swept_low:
            return Crt("sweep_both", "neutral", low, high, None)
        if swept_high:
            return Crt("sweep_high", "bearish", low, high, low)
        if swept_low:
            return Crt("sweep_low", "bullish", low, high, high)
        return Crt("inside", "neutral", low, high, None)

    # Closed outside the range -> no CRT, the price is breaking out
    if c2.close > c1.high:
        return Crt("break_up", "bullish", low, high, None)
    return Crt("break_down", "bearish", low, high, None)


def crt_by_timeframe(
    candles: list[Candle], start_hour: int, day_tz: tzinfo, break_hours: int, now: datetime
) -> dict[str, Crt]:
    """CRT result for each timeframe in CRT_TIMEFRAMES."""
    result = {}
    for label, hours in CRT_TIMEFRAMES.items():
        bars = group_by_block(candles, start_hour, day_tz, hours)
        # Same rule as the days. Only bars that are already closed
        completed = [b for b in bars if bar_close(b, hours, start_hour, day_tz, break_hours) <= now]
        if len(completed) >= 2:
            result[label] = classify_crt(completed[-2], completed[-1])
    return result


# Sessions in NY time -> (start hour, end hour). End hour not included.
# NY starts at 08:00 to include the 08:30 news. With 1h candles we cannot
# start at 09:30. "day" is the whole trading day, 18:00 to 17:00 NY.
SESSIONS = {"asia": (19, 0), "london": (2, 5), "ny": (8, 16), "day": (18, 17)}


def session_day(now: datetime) -> date:
    """NY date of the trading day in progress. It starts at 18:00 NY.

    Example: Monday 20:00 NY -> Tuesday. Tuesday 09:00 NY -> Tuesday.
    """
    return (now.astimezone(NY_TZ) + timedelta(hours=6)).date()


@dataclass(frozen=True)
class SessionRange:
    """High and low of one session."""

    high: float
    low: float
    complete: bool  # False if the session is still in progress


def session_range(candles: list[Candle], name: str, end_day: date, now: datetime) -> SessionRange | None:
    """High and low of a session that ends on 'end_day' (NY date).

    Example: for Asia and end_day=Thursday, the window is
    Wednesday 19:00 to Thursday 00:00.
    """
    start_hour, end_hour = SESSIONS[name]
    midnight = datetime.combine(end_day, datetime.min.time(), tzinfo=NY_TZ)
    end = midnight + timedelta(hours=end_hour)
    start = end - timedelta(hours=(end_hour - start_hour) % 24)

    group = [c for c in candles if start <= c.time < end]
    if not group:
        return None
    return SessionRange(
        high=round(max(c.high for c in group), 2),
        low=round(min(c.low for c in group), 2),
        complete=end <= now,
    )


@dataclass(frozen=True)
class Sweep:
    """What a session did against a high and a low."""

    swept_high: bool  # went above the high
    swept_low: bool  # went below the low


def check_sweep(session: SessionRange | None, high: float, low: float) -> Sweep | None:
    """Did the session go above 'high' or below 'low'?"""
    if session is None:
        return None
    return Sweep(
        swept_high=session.high > high,
        swept_low=session.low < low,
    )


def to_dict(obj) -> dict | None:
    """asdict() that also accepts None (for JSON)."""
    return asdict(obj) if obj is not None else None


def sweep_of(session: SessionRange | None, other: SessionRange | None) -> dict | None:
    """Did 'session' go above or below the range of 'other'?"""
    if other is None:
        return None
    return to_dict(check_sweep(session, other.high, other.low))


def build_sessions(candles: list[Candle], completed: list[Day], now: datetime) -> dict:
    """Asia, London and NY of the trading day in progress, and what they swept.

    The sessions are compared with the last closed day before them. In "pre"
    mode that is the previous day. In "close" mode it is the day before it,
    because the day that just closed contains the sessions.
    """
    today = session_day(now)
    asia = session_range(candles, "asia", today, now)
    london = session_range(candles, "london", today, now)
    ny = session_range(candles, "ny", today, now)
    whole_day = session_range(candles, "day", today, now)
    before = [d for d in completed if d.day < today]
    ref = before[-1] if before else None
    ref_range = SessionRange(round(ref.high, 2), round(ref.low, 2), True) if ref else None
    return {
        "day": today.isoformat(),
        "asia": to_dict(asia),
        "london": to_dict(london),
        "ny": to_dict(ny),
        "whole_day": to_dict(whole_day),
        "ref_day": {"day": ref.day.isoformat(), "high": ref_range.high, "low": ref_range.low} if ref else None,
        "asia_vs_ref_day": sweep_of(asia, ref_range),
        "london_vs_ref_day": sweep_of(london, ref_range),
        "london_vs_asia": sweep_of(london, asia),
        "ny_vs_ref_day": sweep_of(ny, ref_range),
        "ny_vs_asia": sweep_of(ny, asia),
        "ny_vs_london": sweep_of(ny, london),
        "whole_day_vs_ref_day": sweep_of(whole_day, ref_range),
    }


def describe_day(completed: list[Day]) -> dict:
    """OHLC, range and % change of the last closed day."""
    day = completed[-1]
    result = {
        "day": day.day.isoformat(),
        "open": round(day.open, 2),
        "high": round(day.high, 2),
        "low": round(day.low, 2),
        "close": round(day.close, 2),
        "range": round(day.high - day.low, 2),
        "change_pct": None,  # None if we have no day before it
    }
    if len(completed) >= 2:
        before = completed[-2].close
        result["change_pct"] = round((day.close - before) / before * 100, 2)
    return result


def describe_current_day(days: list[Day], completed: list[Day], price: float) -> dict | None:
    """Day in progress: its open and the % change from the last closed day.

    Needed for BTC, whose day closes at 00:00 UTC: at 17:15 NY its
    previous_day is still yesterday, so previous_day.change_pct is not today.
    """
    open_days = [d for d in days if not completed or d.day > completed[-1].day]
    if not open_days:
        return None
    day = open_days[-1]
    base = completed[-1].close if completed else day.open
    return {
        "day": day.day.isoformat(),
        "open": round(day.open, 2),
        "change_pct": round((price - base) / base * 100, 2),
    }


def build_analysis(price: float, levels: dict, sessions: dict) -> dict:
    """Numbers the writer needs. Liquidity map, nearest untouched levels, ADR used.

    A level is "swept" when something traded past it after it formed.
    EQ is not liquidity, it is only a reference, so it is never a target.
    """
    day = sessions["whole_day"]
    asia, london, ny = sessions["asia"], sessions["london"], sessions["ny"]

    def later_exceeds(kind: str, value: float, later: list) -> bool:
        return any(s and (s[kind] > value if kind == "high" else s[kind] < value) for s in later)

    entries = []  # (name, kind, value, swept)
    for name, kind in (("pdh", "high"), ("pwh", "high"), ("cwh", "high"),
                       ("pdl", "low"), ("pwl", "low"), ("cwl", "low")):
        value = levels.get(name)
        if value is not None:
            swept = bool(day) and (day[kind] > value if kind == "high" else day[kind] < value)
            entries.append((name, kind, value, swept))
    for kind in ("high", "low"):
        if asia:
            entries.append((f"asia_{kind}", kind, asia[kind], later_exceeds(kind, asia[kind], [london, ny])))
        if london:
            entries.append((f"london_{kind}", kind, london[kind], later_exceeds(kind, london[kind], [ny])))
        if ny:
            entries.append((f"ny_{kind}", kind, ny[kind], False))

    liquidity = [
        {
            "name": n,
            "kind": k,
            "price": v,
            "swept": swept,
            "distance": round(abs(v - price), 2),
            "distance_pct": round(abs(v - price) / price * 100, 2),
        }
        for n, k, v, swept in sorted(entries, key=lambda e: e[2], reverse=True)
    ]
    untouched = [e for e in liquidity if not e["swept"]]
    above = [e for e in untouched if e["price"] > price]
    below = [e for e in untouched if e["price"] < price]
    day_range = round(day["high"] - day["low"], 2) if day else None
    adr = levels["adr5"]
    return {
        "price_vs_eq": "above" if price > levels["eq"] else "below",
        "distance_to_eq": round(abs(price - levels["eq"]), 2),
        "day_range": day_range,
        "adr_used_pct": round(day_range / adr * 100) if day_range is not None and adr else None,
        "nearest_untouched_above": min(above, key=lambda e: e["price"]) if above else None,
        "nearest_untouched_below": max(below, key=lambda e: e["price"]) if below else None,
        "liquidity": liquidity,
    }


def describe_week(days: list[Day], price: float, today: date) -> dict | None:
    """The week before 'today', for the Sunday briefing: OHLC, changes and weekly CRT.

    It uses every day of that week, also the BTC Sunday that is still open.
    """
    weeks: dict[tuple[int, int], list[Day]] = {}
    for d in days:
        if week_key(d.day) < week_key(today):
            weeks.setdefault(week_key(d.day), []).append(d)
    if not weeks:
        return None

    groups = [weeks[key] for key in sorted(weeks)]
    bars = [
        Bar(
            start=datetime.combine(group[0].day, datetime.min.time(), tzinfo=NY_TZ),
            open=group[0].open,
            high=max(d.high for d in group),
            low=min(d.low for d in group),
            close=group[-1].close,
        )
        for group in groups
    ]
    last = bars[-1]
    weekdays = [d for d in groups[-1] if d.day.weekday() < 5]
    result = {
        "from": groups[-1][0].day.isoformat(),
        "to": groups[-1][-1].day.isoformat(),
        "open": round(last.open, 2),
        "high": round(last.high, 2),
        "low": round(last.low, 2),
        "close": round(last.close, 2),
        "range": round(last.high - last.low, 2),
        "change_pct": None,  # against the close of the week before
        "weekend_change_pct": None,  # price against the Friday close (opening gap)
        "crt": None,  # weekly CRT
    }
    if weekdays:
        friday = weekdays[-1].close
        result["weekend_change_pct"] = round((price - friday) / friday * 100, 2)
    if len(bars) >= 2:
        before = bars[-2].close
        result["change_pct"] = round((last.close - before) / before * 100, 2)
        result["crt"] = asdict(classify_crt(bars[-2], last))
    return result


def build_asset(name: str, symbol: str, now: datetime, weekly: bool = False) -> dict:
    """All the data for one asset, ready to turn into JSON."""
    start_hour, day_tz = DAY_START.get(name, (18, NY_TZ))
    break_hours = DAILY_BREAK.get(name, 0)
    # The weekly view needs more history: two full weeks and the one in progress
    candles = fetch_candles(symbol, period="1mo" if weekly else "15d")
    # Yahoo sometimes adds a flat candle inside the break (seen on DXY on Sunday)
    candles = [c for c in candles if not in_break(c, start_hour, day_tz, break_hours)]
    days = group_by_day(candles, start_hour, day_tz)
    completed = completed_days(days, start_hour, day_tz, break_hours, now)
    crt = crt_by_timeframe(candles, start_hour, day_tz, break_hours, now)
    last = candles[-1]
    price = round(last.close, 2)
    levels = asdict(compute_levels(completed, session_day(now)))
    sessions = build_sessions(candles, completed, now)
    week = None
    if weekly:
        # On a weekend "last week" is the one that just ended, also before Sunday 18:00
        today = session_day(now)
        if today.weekday() >= 5:
            today += timedelta(days=7 - today.weekday())
        week = describe_week(days, price, today)
    if week:
        # Same previous week everywhere (for BTC it includes its open Sunday)
        levels["pwh"], levels["pwl"] = week["high"], week["low"]
        levels["cwh"] = levels["cwl"] = None
    result = {
        "previous_day": describe_day(completed),
        "current_day": describe_current_day(days, completed, price),
        "price": price,
        "price_time": last.time.isoformat(),
        "levels": levels,
        "crt": {label: asdict(result) for label, result in crt.items()},
        "sessions": sessions,
        "analysis": build_analysis(price, levels, sessions),
    }
    if weekly:
        result["week"] = week
    return result


LANGUAGES = {"es", "en"}


def briefing_language() -> str:
    """Message language from BRIEFING_LANG. Spanish if missing or unknown."""
    load_env_file()
    language = os.environ.get("BRIEFING_LANG", "").strip().lower()
    return language if language in LANGUAGES else "es"


def main() -> None:
    # "pre", "close", "week" or "now". The clock decides which days and bars are closed.
    # Only "week" adds data: the "week" block of each asset.
    mode = sys.argv[1] if len(sys.argv) > 1 else "pre"
    # One clock for all assets, so they all use the same moment
    now = datetime.now(timezone.utc)
    assets = {}
    for name, symbol in SYMBOLS.items():
        # If one asset fails, keep the others. The message says "no data".
        try:
            assets[name] = build_asset(name, symbol, now, weekly=mode == "week")
        except SystemExit as error:
            assets[name] = {"error": str(error)}
    report = {
        "mode": mode,
        "language": briefing_language(),
        "generated_at": now.astimezone(NY_TZ).isoformat(),
        "assets": assets,
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

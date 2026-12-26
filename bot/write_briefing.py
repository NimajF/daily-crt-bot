"""Write the market briefing with Claude, check it, and send it to Telegram.

Usage:
    python bot/write_briefing.py pre --dry-run     # show the messages, send nothing
    python bot/write_briefing.py close             # write and send
    python bot/write_briefing.py week              # Sunday: the week ahead
    python bot/write_briefing.py now --dry-run     # quick read of the market, any time

The data scripts in tools/ stay free of any AI. Only this file calls the API.
"""
import argparse
import itertools
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import anthropic  # noqa: E402
from config import load_env_file  # noqa: E402
from send_telegram import MAX_MESSAGE_LENGTH, send_message  # noqa: E402

MODEL = "claude-opus-5-6"
EFFORT = "medium"  # low | medium | high. Opus 5.6 default is medium.
PRICE_PER_MTOK = {"input": 4.0, "output": 20.0}  # USD, for the cost line only
NY_TZ = ZoneInfo("America/New_York")

# mode -> (task prompt, expected NY time as (hour, minute), weekdays it runs on)
# Monday is 0. Time and weekdays are None for "any time".
MODES = {
    "pre": (ROOT / "prompts" / "pre-ny.md", (9, 0), range(5)),
    "close": (ROOT / "prompts" / "close.md", (17, 15), range(5)),
    "week": (ROOT / "prompts" / "week.md", (18, 15), (6,)),  # Sunday, after the open
    "now": (ROOT / "prompts" / "now.md", None, None),  # on demand, no clock check
}
MAX_MINUTES_OFF = 90  # run time vs. the expected time, unless --force
ALLOWED_TAG = re.compile(r"</?(?:b|i|code)>")
DATE_START = re.compile(r"\d{4}-\d{2}-\d{2}")
NUMBER = re.compile(r"(?<![\w.,])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")


def run_json(script: str, *args: str) -> dict:
    """Run a script in tools/ and parse its JSON output."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools" / script), *args],
        capture_output=True, text=True, encoding="utf-8",
    )
    if result.returncode != 0:
        raise SystemExit(f"{script} failed: {result.stderr.strip() or result.stdout.strip()}")
    return json.loads(result.stdout)


def check_clock(mode: str, force: bool, dry_run: bool) -> None:
    """Stop a real send when it is far from the usual time: the data would be stale."""
    _, expected_time, weekdays = MODES[mode]
    if expected_time is None:
        return
    now = datetime.now(NY_TZ)
    hour, minute = expected_time
    expected = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    off = abs((now - expected).total_seconds()) / 60
    if now.weekday() in weekdays and off <= MAX_MINUTES_OFF:
        return
    days = "Sunday" if mode == "week" else "Mon to Fri"
    note = f"It is {now:%a %H:%M} NY, the '{mode}' briefing is made for {days} {hour:02d}:{minute:02d} NY."
    if dry_run or force:
        print(f"Warning: {note}", file=sys.stderr)
    else:
        raise SystemExit(f"{note} Use --force to send anyway.")


def numbers_in(value) -> list[float]:
    """Every number in a JSON value, including numbers inside strings."""
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, (int, float)):
        return [float(value)]
    if isinstance(value, str):
        if DATE_START.match(value):  # dates and times are not prices
            return []
        return [float(m.replace(",", "")) for m in NUMBER.findall(value)]
    items = value.values() if isinstance(value, dict) else value
    return [n for item in items for n in numbers_in(item)]


def known_numbers(market: dict, calendar: dict) -> list[float]:
    """Numbers a message may use. The data, and the difference of two prices of one asset."""
    known = set(numbers_in(calendar))
    for asset in market["assets"].values():
        values = sorted(set(numbers_in(asset)))
        known.update(values)
        price = asset.get("price")
        if price:
            # Only prices (levels), so a distance plus a level cannot pass as a new price
            levels = [v for v in values if 0.5 * price <= v <= 1.5 * price]
            known.update(abs(a - b) for a, b in itertools.combinations(levels, 2))
    return sorted(known)


def unknown_prices(text: str, known: list[float]) -> list[str]:
    """Numbers of 100 or more that are not in the data (rounded to their own precision)."""
    found = []
    clean = ALLOWED_TAG.sub("", text)
    for match in NUMBER.finditer(clean):
        raw = match.group()
        if clean[match.end():match.end() + 1] == "%":
            continue
        value = float(raw.replace(",", ""))
        if value < 100:
            continue
        decimals = len(raw.split(".")[1]) if "." in raw else 0
        tolerance = 0.5 * 10 ** -decimals + 1e-9
        if not any(abs(value - k) <= tolerance for k in known):
            found.append(raw)
    return found


def validate(messages, known: list[float]) -> list[str]:
    """Problems that must not reach Telegram. Empty list means all good."""
    problems = []
    if not isinstance(messages, list) or not messages or not all(isinstance(m, str) for m in messages):
        return ["The reply must be a non-empty JSON list of strings."]
    for number, text in enumerate(messages, start=1):
        if len(text) > MAX_MESSAGE_LENGTH:
            problems.append(f"Message {number} is {len(text)} characters (max {MAX_MESSAGE_LENGTH}).")
        stripped = ALLOWED_TAG.sub("", text)
        for char in "<>&":
            if char in stripped:
                problems.append(f"Message {number} has the character {char!r}. Use words, and only <b>, <i>, <code>.")
        if text.count("<b>") != text.count("</b>") or text.count("<i>") != text.count("</i>"):
            problems.append(f"Message {number} has an unclosed <b> or <i> tag.")
        if "**" in text:
            problems.append(f"Message {number} uses Markdown (**). Use <b>.")
        bad = unknown_prices(text, known)
        if bad:
            problems.append(f"Message {number} has numbers that are not in the data: {', '.join(bad)}.")
    return problems


def parse_reply(text: str):
    """The reply should be a JSON list. Tolerate text or a code fence around it."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("["), text.rfind("]")
        if start == -1 or end <= start:
            return None
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            return None


def ask(client: anthropic.Anthropic, system: str, turns: list[dict], usage: dict) -> str:
    """One call to the API. Returns the text of the reply."""
    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=16000,
            thinking={"type": "adaptive"},
            output_config={"effort": EFFORT},
            system=system,
            messages=turns,
        )
    except anthropic.AuthenticationError:
        raise SystemExit("Invalid ANTHROPIC_API_KEY.") from None
    except anthropic.APIStatusError as error:
        raise SystemExit(f"Anthropic API error {error.status_code}: {error.message}") from None
    except anthropic.APIConnectionError:
        raise SystemExit("Network error talking to the Anthropic API.") from None
    usage["input"] += response.usage.input_tokens
    usage["output"] += response.usage.output_tokens
    if response.stop_reason in ("refusal", "max_tokens"):
        raise SystemExit(f"The model stopped early: {response.stop_reason}.")
    return "".join(block.text for block in response.content if block.type == "text").strip()


def write_messages(mode: str) -> list[str]:
    market = run_json("market_data.py", mode)
    try:
        calendar = run_json("econ_calendar.py", *(["week"] if mode == "week" else []))
    except SystemExit as error:
        calendar = {"error": f"calendar unavailable: {error}"}
    known = known_numbers(market, calendar)

    system = (ROOT / "prompts" / "rules.md").read_text(encoding="utf-8")
    task = MODES[mode][0].read_text(encoding="utf-8")
    request = (
        f"{task}\n\n# DATA (already fetched: do not run anything)\n\n"
        f"## market_data.py {mode}\n```json\n{json.dumps(market, indent=1)}\n```\n\n"
        f"## econ_calendar.py\n```json\n{json.dumps(calendar, indent=1)}\n```\n\n"
        "Reply with the JSON list of messages and nothing else."
    )
    turns = [{"role": "user", "content": request}]
    client = anthropic.Anthropic()
    usage = {"input": 0, "output": 0}

    for attempt in (1, 2):
        reply = ask(client, system, turns, usage)
        messages = parse_reply(reply)
        problems = validate(messages, known)
        if not problems:
            break
        if attempt == 2:
            raise SystemExit("The messages did not pass the checks:\n- " + "\n- ".join(problems))
        # One retry. Show the model what was wrong.
        turns += [
            {"role": "assistant", "content": reply},
            {"role": "user", "content": "Fix these problems and reply again with the full JSON list:\n- " + "\n- ".join(problems)},
        ]

    cost = usage["input"] * PRICE_PER_MTOK["input"] / 1e6 + usage["output"] * PRICE_PER_MTOK["output"] / 1e6
    print(f"Tokens in/out: {usage['input']}/{usage['output']} (about ${cost:.3f})", file=sys.stderr)
    return messages


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("--dry-run", action="store_true", help="show the messages, do not send")
    parser.add_argument("--force", action="store_true", help="send even if the time is not the usual one")
    args = parser.parse_args()

    load_env_file()
    check_clock(args.mode, args.force, args.dry_run)
    messages = write_messages(args.mode)

    out = ROOT / "out" / "messages.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(messages, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.dry_run:
        for text in messages:
            print(f"\n{text}\n{'-' * 40}")
        print(f"\nDry run: {len(messages)} message(s) written to {out}, nothing sent.")
        return
    for text in messages:
        send_message(text)
    print(f"Sent {len(messages)} message(s).")


if __name__ == "__main__":
    main()

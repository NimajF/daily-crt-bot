"""Send one or more messages to Telegram."""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

from config import get_required, load_env_file

API_URL = "https://api.telegram.org/bot{token}/sendMessage"
MAX_MESSAGE_LENGTH = 4096 # Telegram limit for one message.

def send_message(text: str) -> None:
    """Send one text message (HTML allowed) to the configured chat."""
    if len(text) > MAX_MESSAGE_LENGTH:
        raise ValueError(f"Message too long: {len(text)} characters")

    token = get_required("TELEGRAM_BOT_TOKEN")
    chat_id = get_required("TELEGRAM_CHAT_ID")

    body = json.dumps(
        {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    ).encode("utf-8")
    request = urllib.request.Request(
        API_URL.format(token=token),
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            response.read()
    except urllib.error.HTTPError as error:
        # Dont print the URL, it contains the bot token.
        detail = error.read().decode("utf-8", errors="replace")
        raise SystemExit(f"Telegram error {error.code}: {detail}") from None
    except urllib.error.URLError as error:
        raise SystemExit(f"Network error: {error.reason}") from None

USAGE = (
    'Usage: python send_telegram.py "message 1" "message 2"\n'
    "   or: python send_telegram.py --file messages.json  (a JSON list of strings)"
)


def read_messages(args: list[str]) -> list[str]:
    """Messages from the command line, or from a JSON file with --file."""
    if args[:1] != ["--file"]:
        return args
    if len(args) != 2:
        raise SystemExit(USAGE)
    try:
        messages = json.loads(Path(args[1]).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SystemExit(f"Could not read {args[1]}: {error}") from None
    if not isinstance(messages, list) or not all(isinstance(m, str) for m in messages):
        raise SystemExit(f"{args[1]} must be a JSON list of strings")
    return messages


def main() -> None:
    load_env_file()
    messages = read_messages(sys.argv[1:])
    if not messages:
        raise SystemExit(USAGE)
    # Check all of them first, so we never send only half of a briefing.
    for number, text in enumerate(messages, start=1):
        if len(text) > MAX_MESSAGE_LENGTH:
            raise SystemExit(f"Message {number} is too long: {len(text)} characters")
    for text in messages:
        send_message(text=text)
    print(f"Sent {len(messages)} message(s).")

if __name__ == "__main__":
    main()

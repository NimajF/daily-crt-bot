"""Send one or more messages to Telegram."""
import json 
import sys
import urllib.error
import urllib.request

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

def main() -> None:
    load_env_file()
    messages = sys.argv[1:] # Get messages from command line arguments.
    if not messages:
        raise SystemExit('Usage: python send_telegram.py "message 1" "message 2"')
    for text in messages:
        send_message(text=text)
    print(f"Sent {len(messages)} message(s).")

if __name__ == "__main__":
    main()

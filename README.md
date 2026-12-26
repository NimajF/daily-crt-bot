# 📈 Telegram Trading Bot

A personal bot that sends the user a short market briefing on Telegram: twice a day from Monday to Friday, and once on Sunday.

Covers **NQ · BTC · DXY · Gold**.

## What you get

- **17:15 NY (close):** how the day closed, key levels, scenarios for the next session.
- **09:00 NY (pre-open):** what Asia and London did, and the plan for the NY open.
- **Sunday 18:15 NY (week ahead):** last week, the opening, the week's scenarios and Monday/Tuesday.

Both include the day's high-impact news. Short messages, easy to scan.

## How it works

Scripts pull real market data and calculate the levels. An AI agent then turns those numbers into a readable message. **The AI never invents prices.**

```
Market data  →  Scripts (levels, CRT, news)  →  AI writes the message  →  Telegram
```

Read-only: it never places trades or touches any account.

## Status

🚧 Work in progress. The data tools and the Telegram sender work. The AI writing and the automatic schedule are next.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env   # add your Telegram bot token and chat ID
```

---

_Personal project. Not financial advice._

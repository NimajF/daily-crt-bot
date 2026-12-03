# 📈 Telegram Trading Bot

A personal bot that sends the user a short market briefing on Telegram, twice a day.

Covers **NQ · BTC · DXY · Gold**.

## What you get

| When (New York) | Briefing |
|---|---|
| **17:15**, after the close | How the day closed, key levels, and what to expect for Asia, London and the NY open |
| **09:00**, before the open | What Asia and London did, where price sits vs. key levels, and the plan for the NY open |

Both come with the day's high-impact news. Messages are short and easy to scan.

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
*Personal project. Not financial advice.*

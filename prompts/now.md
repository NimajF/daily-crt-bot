# Now -> quick read of the market (on demand, any time)

The user asks for a quick read of how the market looks **right now**. It is not tied to a
session or a time of day. Follow the rules, the method and the style in `prompts/rules.md`.
Data: `market_data.py now` and `econ_calendar.py`.

## What the data means now

- `generated_at` is the moment of the read (NY time). Say it in the title.
- `price` is the last 1h candle, so it can be up to an hour old. Do not claim it is live.
- `previous_day` is the last **closed** day. `sessions` are the trading day in progress
  (it starts at 18:00 NY): some sessions may be `null` or `complete: false`. Use only what
  exists and say "in progress" for open ones.
- Use `analysis`: `nearest_untouched_above` / `below`, `adr_used_pct`, `price_vs_eq`.
- News: `today` events still ahead of `generated_at`, and `next_day` only if today has
  nothing left. Give NY time and local time.

## Per asset (NQ, BTC, Gold, DXY), 3 lines each

1. Emoji + asset, price, where it is (above/below EQ, % of ADR used).
2. What it is doing: which liquidity was taken (session sweeps, `swept`) and the closest
   untouched level above and below, with the distance.
3. Most likely next move and its invalidation level. Add the opposite case only if the
   data really points both ways.

CRT: mention it only when D and 12H agree or clearly disagree with the move.

## Message

**One single message**, about 15 lines, no sections:

- Title: "⚡ <b>Now · {dd/mm} {HH:MM} NY</b>"
- The 4 assets, 3 lines each, separated by a blank line. The first line of each starts
  with the emoji and the asset name in bold.
- Blank line, then one line: do DXY, Gold, NQ and BTC confirm or contradict each other.
- One line: the next news with its time (or "no news").
- Blank line, then the not-financial-advice line, in italics.

Reply with a JSON list that has one string.

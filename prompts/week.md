# Week ahead -> Sunday (18:15 NY)

Write the Sunday briefing, following the rules, the method and the style in
`prompts/rules.md`. The futures have just opened (18:00 NY) and Asia starts at 19:00. It
answers, in this order:

- How did last week end, and how did this week open?
- What is most likely for the whole week?
- What is most likely for Monday's NY, and what comes after (Tuesday)?

## 1. Data

```
python tools/market_data.py week
python tools/econ_calendar.py week
```

What each part means at this time:

- `week` is **last week**: `open`, `high`, `low`, `close`, `range`, `change_pct` and `crt`
  (the weekly CRT, last week against the one before). `weekend_change_pct` is the price
  against Friday's close: the opening gap for NQ, Gold and DXY, the weekend move for BTC.
- `levels.pwh` / `pwl` are last week's high and low. `cwh` / `cwl` are `null`.
- `previous_day` is the last closed day. For BTC it is **Saturday**: do not call it Friday,
  use `week` and `sessions`.
- `sessions.day` is Monday. Only `whole_day` has data (the first candle since 18:00):
  `asia`, `london` and `ny` have not started.
- The day has just started: **do not** talk about `adr_used_pct` or `day_range`.
- `price` comes from a market that has just opened, with little volume. A gap or a sweep
  there is an early signal, not a confirmation.
- News: `week` in the calendar is Monday to Friday. A day with `available: false` is not
  published yet: it does not mean there is no news. An empty week can be a holiday week:
  do not claim one that the data does not show.

## 2. Analysis (per asset, before writing)

1. **Last week:** direction, how it closed inside its range, what the weekly CRT says.
2. **Opening:** gap or weekend move, and whether it already took a level.
3. **Liquidity for the week:** PWH/PWL, Friday's high/low (PDH/PDL) and EQ. Which levels
   are untouched and which one is closest?
4. **Bias:** weekly CRT and D for the week, 12H, 8H and 4H for the timing. If the week and
   the day disagree, say so.
5. **Scenarios:**
   - **Week:** one likely and one alternative: which side gets taken first and where price
     would go after that.
   - **Asia / London tonight:** range, or a run for liquidity? Which side?
   - **Monday NY:** the most likely move, and what would change it.
   - **Tuesday:** what opens up if Monday goes the likely way. It is further away, so keep
     it short and conditional.
6. **Across assets:** does DXY confirm or contradict Gold, NQ and BTC?

## 3. Messages (in this order)

1. **Overview**, laid out like the overview example in `prompts/rules.md`: title
   "🗓 <b>Week ahead · {Monday dd/mm}</b>", one line with the general tone, one line per
   asset with last week's change and the opening (e.g. "🟦 NQ week -1.2% · open +0.1%",
   from `week.change_pct` and `week.weekend_change_pct`), one line on whether they confirm
   each other, then the week's news: one line per event with day, NY time and local time.
2. **NQ**, 3. **BTC**, 4. **Gold**, 5. **DXY**: one message per asset, with a blank line
   between sections:
   - Title "{emoji} <b>{asset} · Week {Monday dd/mm}</b>" and one line with the price and
     the opening.
   - "📊 <b>Last week</b>": range and how it closed, 2 lines.
   - "💧 <b>Liquidity this week</b>"
   - "🕯 <b>CRT</b>": W and D, plus 12H only if it adds something.
   - "🔮 <b>Week scenarios</b>": likely and alternative.
   - "🌏 <b>Asia/London</b>", "🗽 <b>NY Monday</b>" and "➡️ <b>Tuesday</b>", one or two
     lines each, with a blank line between them.
   - The invalidation line (4H close, as in the rules).

These messages can be a bit longer than usual: up to about 24 lines of text.

## 4. Send

Follow the "Sending" section of `CLAUDE.md`. When done, reply with one line: how many
messages were sent, or the error.

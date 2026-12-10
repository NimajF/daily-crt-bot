# Send 2 -> Pre NY (09:00 NY)

Write and send the briefing before the NY open, following the rules, the method and the
style in `prompts/rules.md`. Since yesterday's close, Asia, London and the 08:30 news have already
happened, so the focus is **what changed** and **what to expect at the open**.

## 1. Data

```
python tools/market_data.py pre
python tools/econ_calendar.py
```

What each part means at this time:

- `previous_day` is **yesterday** (closed). `levels.pdh` / `pdl` / `eq` are today's PDH,
  PDL and EQ.
- `sessions` is today:
  - `asia` and `london` are closed.
  - `ny` is open (`complete: false`): it only has the candles since 08:00, which include
    the reaction to the 08:30 news.
  - `whole_day` is the day so far, since 18:00 yesterday. It also covers the gaps between
    sessions, for example 05:00 to 08:00.
- `*_vs_ref_day` says whether each session swept the PDH or the PDL. `london_vs_asia` says
  whether London swept the Asia range.
- News: use `today`.
  - For **08:30** events the feed has no actual result. If you have web search, look it up
    (actual vs expected). If not, only describe how price reacted in `ny`. Never invent
    the result.
  - Events **after 09:00** (10:00, 14:00 FOMC, etc.) matter most for the scenario.

## 2. Analysis (per asset, before writing)

1. **Overnight summary:**
   - What did Asia do (range), and what did London do (did it sweep Asia, the PDH or the PDL)?
   - Did anything happen outside the sessions? Check `whole_day_vs_ref_day`.
   - How did it react to the 08:30 news?
2. **Where price is:** above or below the EQ, and close to which level. How much of the ADR
   has the day already covered (`whole_day` high minus low, against `adr5`)?
3. **Liquidity map:** which levels are still untouched above and below (PDH/PDL, PWH/PWL,
   current week high/low, Asia and London highs/lows), and which one is the most likely
   target for the open.
4. **Bias:** CRT D, 12H, 8H and 4H. Do they agree with what London did?
5. **Scenarios for the NY open (09:30):** one likely and one alternative, each with its
   invalidation. If there is news after 09:30, place it in the scenario (e.g. "range until
   the 10:00 ISM").
6. **Across assets:** does DXY confirm or contradict Gold, NQ and BTC?

## 3. Messages (in this order)

1. **Overview**, laid out like the overview example in `prompts/rules.md`: title
   "☀️ <b>Pre NY · {day dd/mm}</b>", one line with the general tone, one short line per
   asset with where it stands (e.g. "🟦 NQ above EQ, London swept the PDH"), the 08:30 news (with its result, if
   you have it) and the rest of today's news, one event per line with NY time and local
   time.
2. **NQ**, 3. **BTC**, 4. **Gold**, 5. **DXY**: one message per asset, sections in this
   order, with a blank line between them:
   - Title "{emoji} <b>{asset} · Pre NY {day dd/mm}</b>" and one line with the price and
     where it is (e.g. "26,850 · below EQ, 32 pts above the PDL").
   - "🌏 <b>Asia / London</b>": 1 or 2 lines with ranges and sweeps.
   - "💧 <b>Liquidity</b>", "🕯 <b>CRT</b>" and "🔮 <b>NY scenarios</b>", as in the
     asset example in `prompts/rules.md` (likely and alternative, then a blank line, then
     the invalidation).

## 4. Send

Follow the "Sending" section of `CLAUDE.md`. When done, reply with one line: how many
messages were sent, or the error.

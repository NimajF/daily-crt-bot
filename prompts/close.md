# Send 1 -> Close (17:15 NY)

Write and send the close briefing, following the rules, the method and the style in
`prompts/rules.md`. It answers three questions:

- What did NY do today, and how did the day close?
- What is most likely for Asia and London?
- What to expect for tomorrow's NY open?

## 1. Data

```
python tools/market_data.py close
python tools/econ_calendar.py
```

What each part means at this time:

- `previous_day` is **the day that just closed** (today), except for BTC (see `prompts/rules.md`).
- `levels.pdh` / `levels.pdl` / `levels.eq` are today's high, low and middle. **Tomorrow
  they will be the PDH and the PDL**, so call them that in the scenarios.
- **On Friday** the scenario is for Monday, and for Monday the previous week is this week:
  Monday's PWH and PWL will be `cwh` and `cwl`. Call them that.
- `sessions` are today's sessions, all closed: `asia`, `london`, `ny` and `whole_day`.
  `ref_day` is yesterday, and the sweeps (`*_vs_ref_day`) are against yesterday's high and low.
- `crt.D` compares today (c2) with yesterday (c1).
- News: use `next_day` (tomorrow). On Friday `next_day` is Monday, and it will most likely
  come with `available: false`.

## 2. Analysis (per asset, before writing)

1. **NY summary:** did it sweep the high or low of Asia, London or yesterday? Did it close
   back inside, or expand? How did the day close against its open, the EQ and the ADR?
2. **Liquidity map for tomorrow:** the levels above and below the current price. Which ones
   are untouched and which are already taken? Which one is closest?
3. **Bias:** CRT D and 12H. Do they agree with what NY did? Do 8H and 4H disagree?
4. **Scenarios:**
   - **Asia / London:** range, or a run for liquidity? Which side?
   - **Tomorrow's NY open:** one likely scenario and one alternative, each with its
     invalidation level. If there is strong news tomorrow, say how it changes the scenario.
5. **Across assets:** does DXY confirm or contradict Gold, NQ and BTC?

## 3. Messages (in this order)

1. **Overview**, as in the overview example in `prompts/rules.md`: title
   "🌙 <b>Close · {day dd/mm}</b>", one line with the general tone of the day, the day's
   change of each asset on its own line (`previous_day.change_pct`; for BTC
   `current_day.change_pct`), one line on whether they confirm each other, and
   tomorrow's news with NY time and local time, one event per line (e.g. "📅 10:00 NY /
   12:00 ARG · ISM Services"). If there is no news, or the calendar is not published yet,
   say it in one line.
2. **NQ**, 3. **BTC**, 4. **Gold**, 5. **DXY**: one message per asset, in the format of the
   asset example in `prompts/rules.md`. In the scenarios section, split "🌏 Asia/London" and
   "🗽 NY tomorrow", with a blank line between them.

## 4. Send

Follow the "Sending" section of `CLAUDE.md`. When done, reply with one line: how many
messages were sent, or the error.

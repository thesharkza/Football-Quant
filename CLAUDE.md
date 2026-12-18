# Football-Quant: rules for future changes

## One-verdict summary (verdict.py), required for every new system

The top of the analysis card holds one summary box ("📌 บทสรุป"). It reads every system and warning for the match and gives one answer (bet / skip / check the price first) with reasons. The owner asked for this on 16 Dec 2026, and asked that every future system be added to it.

When you add a new system, filter, router, grade, or warning to the analysis card:

1. Add a source function to `verdict.SOURCES` that returns `{"name", "role", "m", "note"}`.
   - `role="compare"` by default. The system then shows as agree/disagree but doesn't change the decision.
   - Only change the decision rule (`decide()`) when the owner asks for it. Write the new rule down before seeing forward results, bump `VERD_VER`, and start a new `VERD_FROM` so the forward count stays honest.
2. If the new item questions whether the data is correct (misread price, swapped teams, critical sanity issue), add it to `_data_problems()` / `_book_flag()`. The verdict then becomes "ตรวจราคาก่อนแทง".
3. If a system's forward test fails, keep it as `compare` and say so in its `note`.
4. Price indicators that don't pick a side (for example per-book movement `move_agree` or price spread `dispersion`) go in `verdict.indicators()`. They are shown as "ตัวชี้วัดราคา (ดูเทียบ)" with their own forward counter per value (`IND_NEED`), and they don't change the answer until the owner approves a rule.

## Match-by-match learning (review.py)

After each settled match, `review.review()` separates decision quality from luck. Decision quality comes from the closing price (CLV) of the summary's bet; luck is the result against the line. `_review_chapter` shows the counts, and the settle page shows the review card. The score-vs-market residual (`score_ind`) is a verdict indicator. Systems added later show up in the review automatically, because it reads `verdict.decide()` sources.

## AI analysis button (askai.py)

Matches where the verdict says bet get a "🤖 AI วิเคราะห์" button (admin only) on the analysis card and in the settle dialog. One Gemini call with Google Search (`askai.MODEL_AI`, owner chose `gemini-3.8-flash`) searches for team news, lineups, schedule, motivation, form and news behind price moves, then decides: bet the verdict side, bet the other side of the same market, or skip. `askai.context()` sends everything on the card as data.

- Facts without a source are dropped. The button works once per match and only before kickoff, so the search can't see the result.
- The result is stored in `rec["ai"]` and shown in the verdict as source "AI วิเคราะห์" with `role="compare"`. It does not change the verdict.
- Pre-registered forward test (`askai.stats`, from `AI_FROM`): AI bets reach 100, profit at best price > 0, mean CLV > 0. AI-agrees vs AI-disagrees on verdict bets is shown for reference only.
- When a new system has its own forward counter, add one line for it in `askai._sec_systems()` so the AI sees it.

## Other conventions

- Reply to the owner in Thai.
- Prices and CLV come first. Decisions are based on reasoning and price, not win-rate statistics. Write the pass criteria down before forward counting starts, and don't move the goalposts later.
- Bookmakers that are hard to read are excluded in `football_quant_v58.EXCLUDE_BOOKS`.

## Score and price API (livescore.py, apiodds.py)

- One key in Streamlit Secrets `THSCORE_API_KEY`: an api.isportsapi.com key (English names, tried first) or a thscore.info key (Thai names). Never commit keys.
- `livescore.py` fetches FT/HT scores (settle dialog, FH tab). The API allows about 1 call per minute; calls are paced and cached.
- Call quota: the trial plan allows 200 calls/day (`livescore.CALLS`, `DAY_LIMIT`). Buttons stop at `MANUAL_STOP`; the background worker stops at `apiodds.BG_BUDGET`. Any new API use must go through `livescore._get_paced` so it is counted.
- `apiodds.py` runs a background thread that stores pre-kickoff prices into `api_odds.json` (never history): one snapshot when a match is first matched (within 6 h of kickoff), then about 12, 7 and 2 minutes before kickoff. A simulated day with 51 matches used about 75 calls. `apply()` turns the last snapshot before kickoff into the closing price with `q.set_clv` when no CLV exists. If the API line is far from the analysis line (`mismatch`) or `clv_check` complains, it waits for the user to confirm in the CLV panel.
- The server loads new code without restarting, so a running background thread keeps its old loop. Bump `apiodds.AO_VER` whenever you change the background loop or its timing; the old thread then exits.
- iSports handicap sign is the opposite of `line_c` (positive = home gives); `apiodds.parse` flips it.
- API vs image closing-price test (`apiodds.compare`, shown in the ราคา tab), pre-registered on 19 Dec 2026 to decide whether to buy the paid plan. Counts HDP/OU picks kicking off from `AOC_FROM`. Verdict after `AOC_NEED`=30 pairs (image close with per-book prices + API close). Pass requires all of: API close captured ≥ 80% of matches; consensus close line equals the image line ≥ 90%; median water difference ≤ 0.03; mean |CLV difference| ≤ 1.5 points. Don't change these numbers.

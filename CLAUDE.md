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

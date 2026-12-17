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

## Ask-the-system chat (askai.py)

The analysis card and the settle dialog have a "💬 ถามระบบเกี่ยวกับคู่นี้" chat (admin only). `askai.context()` turns everything on the card into text and sends it to Gemini with the user's question. The AI only explains; it never changes the pick or the verdict, and the chat is not saved to history.

- Systems added to `verdict.SOURCES` appear in the chat automatically.
- When a new system has its own forward counter, add one line for it in `askai._sec_systems()`.
- If the AI should ever give its own bet/skip answer, add it to `verdict.SOURCES` as `compare` with a pre-registered forward counter first.

## Other conventions

- Reply to the owner in Thai.
- Prices and CLV come first. Decisions are based on reasoning and price, not win-rate statistics. Write the pass criteria down before forward counting starts, and don't move the goalposts later.
- Bookmakers that are hard to read are excluded in `football_quant_v58.EXCLUDE_BOOKS`.

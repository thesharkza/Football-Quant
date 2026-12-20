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

## Passed-systems gate and paper mode (gate.py)

On 19 Dec 2026 the owner asked to treat every system as paper bets until one passes, because no analysis system beat the close (main system: 857 bets, CLV at best price −0.85%, z −4.1).

- The stats tab starts with "🏁 ระบบที่ผ่านเกณฑ์": every system in one table, judged only by pre-registered criteria.
- Analysis systems without their own criteria: every `verdict` source, plus the main system on API data (`src="api"`). They are counted forward from `GATE_FROM` 19 Dec 2026, using only bets with CLV at best price (`clv_best`) on the same market and side. Pass after `GATE_NEED` 60 bets: mean ≥ `GATE_CLV` +1.0% and z ≥ `GATE_Z` 2. Reaching 60 without meeting both = fail. Back-data is shown for reference only. Don't change these numbers.
- Systems with their own criteria keep them: the verdict (`verdict.stats`), AI (`askai.stats`), ④ ⑤ ⑦.
- While nothing passes, `gate.paper_note()` puts a 🧻 paper-mode notice on every non-skip verdict box and at the top of the analysis tab. Once a system passes, the notice names it instead. `decide()` is unchanged, so forward counts continue.
- New systems: they appear automatically if added to `verdict.SOURCES`; a test with its own counter needs a row in `gate.table()`.

## Match-by-match learning (review.py)

After each settled match, `review.review()` separates decision quality from luck. Decision quality comes from the closing price (CLV) of the summary's bet; luck is the result against the line. `_review_chapter` shows the counts, and the settle page shows the review card. The score-vs-market residual (`score_ind`) is a verdict indicator. Systems added later show up in the review automatically, because it reads `verdict.decide()` sources.

## AI analysis button (askai.py)

Matches where the verdict says bet get a "🤖 AI วิเคราะห์" button (admin only) on the analysis card and in the settle dialog. One Gemini call with Google Search (`askai.MODEL_AI`, owner chose `gemini-3.8-flash`) searches for team news, lineups, schedule, motivation, form and news behind price moves, then decides: bet the verdict side, bet the other side of the same market, or skip. `askai.context()` sends everything on the card as data.

- Verdicts "ตรวจราคาก่อนแทง" (`act="check"`, a side exists but data checks flagged) also get the button (`askai.AI_ACTS`, owner asked 19 Dec 2026). The prompt lists the checks and tells the AI to skip if they likely make the price/side wrong; `rec["ai"]["v_act"]` records which. The AI test criteria are unchanged.
- Facts without a source are dropped. The button works once per match and only before kickoff, so the search can't see the result.
- The result is stored in `rec["ai"]` and shown in the verdict as source "AI วิเคราะห์" with `role="compare"`. It does not change the verdict.
- Pre-registered forward test (`askai.stats`, from `AI_FROM`): AI bets reach 100, profit at best price > 0, mean CLV > 0. AI-agrees vs AI-disagrees on verdict bets is shown for reference only.
- When a new system has its own forward counter, add one line for it in `askai._sec_systems()` so the AI sees it.
- API team data (`apiteam.py`, 18 Dec 2026): when the button is pressed, `askai.run` first fetches iSports `analysis` (H2H, last 8 matches per team with closing handicap/O-U, next fixtures; once per match) and `lineups` (only within `AT_LU_WIN`=90 min of kickoff). It is stored compactly in `rec["api_team"]` and sent to the AI as its own section. A failed fetch never blocks the AI. `rec["ai"]["api"]` records whether the AI had this data.

## Other conventions

- Reply to the owner in Thai.
- Prices and CLV come first. Decisions are based on reasoning and price, not win-rate statistics. Write the pass criteria down before forward counting starts, and don't move the goalposts later.
- Bookmakers that are hard to read are excluded in `football_quant_v58.EXCLUDE_BOOKS`.

## Score and price API (livescore.py, apiodds.py)

- One key in Streamlit Secrets `THSCORE_API_KEY`: an api.isportsapi.com key (English names, tried first) or a thscore.info key (Thai names). Never commit keys.
- `livescore.py` fetches FT/HT scores (settle dialog, FH tab). The API allows about 1 call per minute; calls are paced and cached.
- Score matching fix (19 Dec 2026, owner reported NK Istra 1961 v NK Osijek getting another match's score):
  - Croatian prefixes (nk/hnk/gnk/znk) are dropped when comparing names.
  - Auto-pick by name also needs each team ≥ `LS_TEAM_MIN`.
  - The settle dialog calls `candidates(wide=True)`: when nothing matches within ±4 h, it also looks ±1 day (up to 2 more calls) for a clear name match, marked `_dshift` and shown with a ⏰ warning. This catches a kickoff saved one day off at analysis.
  - Without a confident match the dialog preselects nothing.
  - A shared-word boost was tried and rejected: city words such as Dubai or Luanda caused false matches.
- Kickoff a day early (19 Dec 2026, owner reported auto CLV missing): late-night analyses (20:47–23:58) for after-midnight matches got the previous day's date from research (e.g. analysed 18 Dec 23:38 → "18 Dec 00:00"), so `apiodds` saw the kickoff as past and never matched or closed them (18 records). `rank.day_fix`: kickoff ≥ 12 h before `created` but within −1..+12 h after adding a day → add a day. `rank.kickoff` applies it on read (old records), and `kickoff_features` stores the fixed value (`kickoff_src="dayfix"`). `closing_queue` uses `rank.kickoff`.
- Team names with accents or special hyphens (U+2011 in "Hay Al‑Amir Hasan") are folded to ASCII before comparing (`livescore._ascii`); Thai is detected by Thai characters, not by "not ASCII".
- Call quota: the trial plan allows 200 calls/day (`livescore.CALLS`, `DAY_LIMIT`). Buttons stop at `MANUAL_STOP`; the background worker stops at `apiodds.BG_BUDGET`. Any new API use must go through `livescore._get_paced` so it is counted.
- `apiodds.py` runs a background thread that stores pre-kickoff prices into `api_odds.json` (never history): one snapshot when a match is first matched (within 6 h of kickoff), then about 12, 7 and 2 minutes before kickoff. A simulated day with 51 matches used about 75 calls. `apply()` turns the last snapshot before kickoff into the closing price with `q.set_clv` when no CLV exists. If the API line is far from the analysis line (`mismatch`) or `clv_check` complains, it waits for the user to confirm in the CLV panel.
- The server loads new code without restarting, so a running background thread keeps its old loop. Bump `apiodds.AO_VER` whenever you change the background loop or its timing; the old thread then exits.
- iSports handicap sign is the opposite of `line_c` (positive = home gives); `apiodds.parse` flips it.
- API vs image closing-price test (`apiodds.compare`, shown in the ราคา tab), pre-registered on 19 Dec 2026 to decide whether to buy the paid plan. Counts HDP/OU picks kicking off from `AOC_FROM`. Verdict after `AOC_NEED`=30 pairs (image close with per-book prices + API close). Pass requires all of: API close captured ≥ 80% of matches; consensus close line equals the image line ≥ 90%; median water difference ≤ 0.03; mean |CLV difference| ≤ 1.5 points. Don't change these numbers.
- API trial tests (ราคา tab, "🧪 ทดลอง API"), all pre-registered on 19 Dec 2026 to decide whether to buy the paid plan. Don't change their numbers:
  - ② analysis-time prices (`apiodds.compare_ana`): the background thread matches a new analysis at once and stores one API snapshot (`rec["api_ana"]`). Pass after 30 records: snapshot for ≥ 80% of analyses; main handicap line and main O/U line each equal the API consensus ≥ 90%; median water difference ≤ 0.03. Pass means team name can replace images at analysis.
  - ③ half-time prices (`apiodds.compare_fh`): after kickoff, a qualifying `fhalf` record without a user price gets the API half-time close (`fh["src"]="api"`). Pass after 15 records that also have a user price: API close for ≥ 80% of qualifying matches; same line ≥ 90%; median over-water difference ≤ 0.03.
  - ④ outlier scanner (`apiscan.py`): flags a book whose water beats the consensus fair price by ≥ 3% (≤ 8 matches/day) and tracks it to the close. Pass after 40 flags whose close stays on the same line: mean CLV ≥ +1.0% and z ≥ 2. Finished flags go to `store.state["api_scan"]`. Flags are shown in the price tab only; they don't change any pick.
  - ⑤ sharp price moves (`apimove.py`, 18 Dec 2026, "ทาง ก"): `odds/main/changes` only returns the last ~30 s, so instead each `odds/main` fetch is compared with the previous one (≤ 3 h apart). A strong move = consensus line changes ≥ 0.25, or same line and fair probability changes ≥ `MV_P` 5 pts (≥ 4 books). One flag per match per market. Shown in the price tab ("📈 ราคาขยับแรงตอนนี้"); our analysed matches show whether the move is for/against the system pick. No extra API calls: a close is recorded only if a fetch happens ≤ 15 min before kickoff. Follow-the-move test, counted from 19 Dec: bet the side the market moved to at the best price at that line, seen 1–12 h before kickoff. Pass after 60 flags whose close stays on the same line: mean CLV ≥ +1.0% and z ≥ 2. Finished flags go to `store.state["api_move"]`.
  - ⑥ parallel analysis with API prices (`apipar.py`, 18 Dec 2026, owner asked to start a new API-price dataset and keep the image one): every record analysed from `PAR_FROM` that has `rec["api_ana"]` is re-analysed (`validate_match` + `analyze_match` + verdict) with all prices from the API snapshot and everything else from the original card. Stored in `rec["api_par"]`; the card and its picks don't change. Snapshots now include 1X2 (`apiodds.SNAP_KEYS`); older ones without it use the image 1X2 (`x12_img`). Both versions are measured against the same API close. Pass after 60 settled pairs: same verdict (act + market) ≥ 80%, and mean CLV of API-verdict bets ≥ image-verdict bets − 0.5 points.
  - Actual results for ④ and ⑤ (`apiresult.py`, 18 Dec 2026, owner asked): 150 min after kickoff the background thread reads that day's schedule (one cached call, `AR_TTL` 1 h, stops at `SCAN_BUDGET`) and stores the final score in each flag (`res`; "void" if postponed/cancelled, "none" after 8 h). Profit = the flagged side at the flagged line and water (outlier water for ④, best price when seen for ⑤). Shown under both "now" tables (all recent flags) and in the ④/⑤ expanders. For reference only: the pass criteria stay CLV. ⑤ counts at most `MV_DAY_MAX` 30 flags per day in seen order (set before counting began, keeps state small).
  - ⑦ price-flow theory (`apiflow.py`, 19 Dec 2026, the owner's theory; all API matches, counted from `FL_FROM` 19 Dec, the day it was deployed). Base is the opening price (mode of the books' opening lines, median opening water). Decide once per match per market at the first `odds/main` fetch 30–90 min before kickoff, using the path of consensus snapshots stored from 8 h before kickoff.
    - O/U rule v1 (no longer counted): main side = over. Up + over water ≥ 0.01 lower than at open → over. Up + water ≥ 0.01 higher → under. Otherwise skip.
    - HDP rule v2 (`FL_HDP_RV`=2, set by the owner on 19 Dec 2026 after the v1 mapping bet the wrong side on FC Phoenix v San Juan Jabloteh). Main side = the team giving at the open; "up" = deeper; an open of 0 counts as up toward the side the line moved to.
      - Deeper + giver's water ≥ 0.01 lower than at open → giver.
      - Deeper + giver's water not lower but ≤ `FL_HDP_WMAX` 0.90 → giver.
      - Deeper + water not lower and > 0.90 → skip.
      - Shallower steadily → the team receiving; stalled/bounced → skip.
      - Only HDP flags with `rv`=2 count, so the HDP count restarted when v2 was deployed.
    - O/U rule v2 (`FL_OU_RV`=2, set by the owner on 19 Dec 2026; only `rv`=2 O/U flags count, so the O/U count restarted). Main side = over; "up" = line higher than open; compare the over water at decision with the open.
      - Up + water ≥ 0.01 higher than open → under only if water ≥ `FL_OU_WMAX` 0.90; below 0.90 → over (`up_high` / `up_high90`).
      - Up + water ≥ 0.01 lower than open → over only if water < 0.90; 0.90 or more → under (`up_low` / `up_low90`).
      - Exactly 0.90 counts as "under" (owner's choice). Water within 0.01 of open → skip. Down and flat rules unchanged.
    - Rule v3 for both markets (`FL_HDP_RV` = `FL_OU_RV` = 3, set by the owner on 20 Dec 2026; both counts restart, v2 flags are not counted):
      - Fewer than `FL_MIN_BOOKS` 6 books in the market's consensus at decision → skip (`fewbooks`, "price moves little").
      - A bet from the v2 rules needs the other market to confirm by line only (consensus line now vs that market's opening line, `cross_check`): HDP up (giver deeper) → O/U line higher; HDP down → O/U line lower; O/U up → HDP giver deeper; O/U down → HDP moves toward the receiver.
      - Other market flat (`cross_flat`), moving the other way (`cross_against`) or missing (`cross_none`) → skip. Flags store `x_open`/`x_now`, shown as "อีกตลาด".
    - Down → bet the other side only if the line never bounced and is still moving down vs a reference snapshot about 3 h earlier (2–4 h). Bounced, stalled or no reference → skip. Line unchanged → no bet.
    - Bet at the best price on the consensus line. No daily cap: `FL_DAY_MAX` = None (owner asked 19 Dec 2026; it was 30 per market per day, and the earlier days never reached it). Each flag is about 0.4 KB in synced state, so watch the state size.
    - For counted flags without a close, the background thread makes one extra fetch ≤ 12 min before kickoff (only below `SCAN_BUDGET`). A simulated day added about 11 calls.
    - Pass, per market, after 60 flags whose close stays on the same line: mean CLV ≥ +1.0% and z ≥ 2. Per-rule numbers and actual results are for reference only. Finished flags go to `store.state["api_flow"]`; open ones are mirrored in `api_open`.
    - Missing-data fix (20 Dec 2026, owner saw gaps): `FL.keep` now also keeps counted flags that never got a close (`noclose`, shown as "ไม่มีราคาปิด"; excluded from CLV stats). Completed days get one summary in `state["api_flow_skip"]` (bets + skips by reason per market, last 60 days), shown under the ⑦ table. `apiodds.AO_SCAN_GAP` 90 → 50 min so every match has a fetch inside the 60-min decision window (about +13 calls/day, still stops at `SCAN_BUDGET`; `AO_VER` 15). Matches kicking off while the scanner is over budget can still be missed.
    - The ⑦ expander ends with "📋 ไม้ทั้งหมด" (`app.api_flow_all`, owner asked 20 Dec 2026): every flag in `state["api_flow"]` plus local ones (`FL.all_flags`), filters (market, kickoff day, counted only, rule), a results/CLV summary line and two CSV downloads: the main one has exactly the table columns (owner asked: "like in the app"), the second (`FL.export_row`) has numbers in separate columns (win/loss, profit, split score).
    - Backtest on 2,029 image records (open vs analysis-time price, results only) did not support it: up + lower water → over was −19.9% ROI over 107 bets.
  - ⑧ sharp book leads (`apisharp.py`, 19 Dec 2026, owner asked after a backtest: single-book moves from images did worse than the consensus; Sbobet looked good in 25 API records but no better than the consensus). Counted from `SH_FROM` 19 Dec, separately for Sbobet (31) and Pinnacle (47):
    - On each `odds/main` fetch, compare the book with its own previous fetch (≤ `SH_MAX_GAP` 180 min). A strong move = line change ≥ 0.25, or same line and its vig-free probability change ≥ `SH_P` 3 pts.
    - The market hasn't followed: the consensus of the other books (≥ `SH_MIN_BOOKS` 4, sharp books excluded) has the same line as last fetch and moved < `SH_LAG` 1.5 pts toward that side.
    - Bet the side the sharp book moved to, at the best price on the consensus line, seen 1–12 h before kickoff. One flag per match per market per book; at most `SH_DAY_MAX` 30 per book per day.
    - Close = last fetch ≤ 15 min before kickoff (consensus of all books). Like ⑦, one extra fetch ≤ `SH_CLOSE_FETCH` 12 min before kickoff when a counted flag has no close (below `SCAN_BUDGET`).
    - Pass, per book, after 60 flags whose close stays on the same line: mean CLV ≥ +1.0% and z ≥ 2. Line moves and actual results are for reference only. Don't change these numbers.
    - Finished flags go to `store.state["api_sharp"]`; open ones are mirrored in `api_open` (`sharp`, `sharp_day`). Shown in the price tab (summary row + "⑧" expander), in `gate.table()` and in `askai._sec_systems` (which now takes `state`).
- Open ④/⑤ flags survive reboots (18 Dec 2026, owner asked): `apiodds.apply` mirrors flags that haven't kicked off (all ④, counted ⑤ only, without `close`) and the daily counters into `state["api_open"]`, which syncs to the sheet. Only changes when a flag is added or kicks off. When `api_odds.json` lacks a flag, `restore_open` adds it back (never overwrites), plus kept flags in `api_scan`/`api_move` still waiting for a result (≤ `AR_GIVEUP` h after kickoff).
- History collector (`apihist.py`, 18 Dec 2026): the API has no historical odds, but `analysis` for an upcoming match returns H2H plus each team's last 20 matches with open/close handicap, 1X2 and O/U (one book). The background thread calls it on spare quota: lowest priority, ≤ `HIST_MAX` 40/day, ≥ 15 min apart, only while the day's calls are below `HIST_STOP` 135, and never within 20 min of one of our kickoffs. Leagues we analyse come first, then teams not yet collected. Unique past matches go to local `api_hist.json` and, via `sheet_views`, to Google Sheets as one tab per collection day ("API ย้อนหลัง YYYY-MM-DD"). Code.gs clears and rewrites a tab each time, so a day's tab is resent only when it has more matches than last sent (`state["api_hist_sent"]`), today's at most every 2 h; a file lost after reboot therefore never overwrites a tab. After a reboot (local file has fewer matches than the sent total), the app calls Code.gs action `pull_views` (prefix "API ย้อนหลัง ") once per server and merges the tabs back (`apihist.restore`); the tabs carry `ts`/`leagueId`/`homeId`/`awayId` columns for this. The owner adds `pull_views` to their Apps Script themselves (Code.gs stays out of the repo); without it the price tab says so. The price tab also has a CSV download. Handicap is stored in our home perspective. For ideas only, never a substitute for pre-registered forward tests.
- Quota leak fix (19 Dec 2026, owner saw "More than 200 trials today" before 14:00):
  - `fetch_day` remembers a failed date for `LS_FAIL_TTL` 10 min, so callers don't retry every minute.
  - When the API answers "trials"/"try again tomorrow", `livescore.quota_out()` stops every call for `LS_OUT_WAIT` 1 h, then allows one probe. The API's day boundary in Thai time is unknown.
  - Every call is counted by purpose in `livescore.CALLS_BY` (label from `_get_paced`; dates = "ตารางแข่ง", history collector = "คลังย้อนหลัง"), saved in `api_odds.json` `calls_by`, and shown by `app.quota_line()` in the price tab, the API auto panel and advanced settings.
  - `apiodds.cycle`: a matched record missing from `odds/main` counts in `db["miss"]`; after `AO_MISS_MAX` 2 misses it no longer triggers first/analysis-time fetches. The old code refetched every 3 min for an hour.
  - The end-of-cycle merge removes only map entries this cycle expired (`AO_KEEP`), so entries apiauto wrote mid-cycle survive.
  - Two keys with automatic switching (19 Dec 2026, owner asked): Secrets `THSCORE_API_KEY` (main) and `THSCORE_API_KEY_2` (backup); `app._ls_key()` passes both to `livescore.set_keys` on each page load (memory only).
    - Calls are counted per key in `CALLS_K` by SHA-256 fingerprint (never the key); `CALLS` is the total. `api_odds.json` keeps `calls_k`, so counts survive a reboot.
    - `_get_paced` replaces `api_key` in every URL with `active_key()`: the first key below `SWITCH_AT` 185 (= `BG_BUDGET`) that the API hasn't reported out. If none, it uses the least-used key not reported out.
    - A quota message marks that key out for `LS_OUT_WAIT` and retries the same request with the next key. `quota_out()` is true only when every key is out.
    - `calls_today()` is the active key's count, so every budget (`SCAN_BUDGET`, `HIST_STOP`, `AA_STOP`, `BG_BUDGET`) starts again on the backup key.
    - A successful advanced-settings probe (`_isp_get`, counted as "ตรวจสิทธิ์") clears that key's out mark. `quota_line()` shows each key's count and the active key (▶).
- Quota priority: our records first (`BG_BUDGET` 185, raised from 150 on 19 Dec 2026 for auto analysis), scanner-only calls stop at `SCAN_BUDGET` 120, new auto analyses stop at `apiauto.AA_STOP` 175. A simulated day (51 records plus the scanner) used about 97 calls.
- Auto analysis from the API instead of images (`apiauto.py`, 19 Dec 2026, owner chose "replace images"; owner picks matches; ≤ `AA_DAY_MAX` 60 per schedule day; analysed `AA_WIN` 1–3 h before kickoff, or right away down to `AA_LATE` 10 min if ticked late):
  - Analysis tab, "⚡ วิเคราะห์จาก API": load the next 24 h schedule (shared cache), filter by league/name/books, tick matches → queue in local `api_auto.json`, mirrored in `state["api_auto_q"]` and restored after reboot.
  - Its own background thread (`AA_VER`; bump it when the loop changes) analyses due items: prices from `apiodds.LAST_SNAPS` if ≤ `AA_SNAP_AGE` 15 min old, else one `odds/main` fetch; form/venue form/venue goal averages/H2H from one `analysis` call; rank from the schedule; context and team news from the usual Gemini research. Needs ≥ `AA_MIN_BOOKS` 3 handicap books, else retries every 20 min. Gemini settings come from the last admin page load (`ensure(..., get_opts())`).
  - The record is a normal record (verdict, CLV, review all apply) with `rec["src"]="api"`, `rec["api_auto"]`, `rec["ls"]`, `rec["api_team"]` (the AI button reuses it) and the API kickoff. `apiodds` map/odds are prefilled, so closing prices need no name matching.
  - `src="api"` records are excluded from the image-vs-API tests ①, ② and ⑥ (nothing to compare).
  - `Store.save` now keeps records another thread wrote after this Store loaded (`_keep_new`, created ≥ load time), so a page save can't erase an auto-analysed record.
  - Concurrent saves (19 Dec 2026, owner saw `FileNotFoundError ... history.json.tmp` in the auto queue): every atomic write uses a unique temp name (`football_quant_v58.tmp_name`: pid + thread id) in `Store._write`, `apiodds.save`, `apiauto.save` and `apihist.save`, and `Store.save` holds the process-wide `SAVE_LOCK` around `_keep_new` + writes. A 6-thread test kept 180/180 records (old code: errors and 30/180).

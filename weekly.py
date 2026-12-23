"""🗓️ AI ทบทวนรายสัปดาห์ (ค่าเริ่มต้น ④ ⑦ ⑬ ⑫ · เลือกระบบได้จากสถิติทั้งหมด state["weekly_sel"]) (22 ธ.ค. 2026 เจ้าของขอ: ให้ gemini-4-neon วิเคราะห์ย้อนหลังทุกสัปดาห์ หาสาเหตุแพ้ชนะ และสรุปผล)

· ทุกวันจันทร์หลัง WK_HOUR (เวลาไทย) เธรด aiauto สรุป "สัปดาห์ที่แล้ว" (จันทร์-อาทิตย์ ตามเวลาเตะ) ครั้งเดียว
· ไม้ = ไม้ที่นับของกฎรุ่นปัจจุบันที่เตะแล้ว: ④ state["api_scan"] · ⑦ state["api_flow"] · ⑬ state["api_trend"] · ⑫ state["fh_auto"]
· ตัวเลขทั้งหมดคำนวณในแอป (facts: ผลรวม + แยกตามกฎ/ตลาด/ขนาดน้ำ/ทิศราคาปิด/CLV×ผล/ลีก + รายการไม้)
  Gemini (โมเดล model_sum = MODEL_SUM ไม่ค้นเว็บ) อ่านแล้วแยก "ฝีมือ" (CLV) ออกจาก "ดวง" (ผลสกอร์) และหารูปแบบ
· ข้อเสนอของ AI เป็นสมมติฐานเท่านั้น: ห้ามเปลี่ยนกฎ/เกณฑ์ของระบบที่ลงทะเบียนไว้ (ต้องเจ้าของสั่ง + ตั้งเกณฑ์ใหม่ก่อนนับ)
· ไฟล์ weekly_sum.json -> state["weekly_sum"] (WK_KEEP สัปดาห์ · ซิงก์ชีต + แท็บ "สรุปรายสัปดาห์") · restore หลังรีบูต
· ส่งเข้า Telegram ด้วยถ้าตั้งค่าบอทไว้ (telebot) · ดูอย่างเดียว ไม่เปลี่ยนไม้หรือการนับใด ๆ
"""
import json
import math
import os
import statistics as _st
import threading
from datetime import datetime, timedelta

import football_quant_v58 as q

WK_FILE = "weekly_sum.json"
MODEL_SUM = "gemini-4-neon"       # เฉพาะวิเคราะห์สรุปผล (🗓️ รายสัปดาห์ + 🔬 ตามสั่ง) · 23 ธ.ค. 2026 เจ้าของกำหนด · ปรับได้ที่ตั้งค่าขั้นสูง
WK_HOUR = 9                       # วันจันทร์หลังเวลานี้ (เวลาไทย) สรุปสัปดาห์ที่แล้ว
WK_KEEP = 12                      # สัปดาห์ที่เก็บใน state/ชีต
WK_TRIES = 2                      # Gemini ล้มกี่ครั้งแล้วใช้สรุปแบบตาราง
WK_TEXT_MAX = 7000                # ตัวอักษร (state ซิงก์ขึ้นชีต)
WK_RETRY_MIN = 30                 # นาทีระหว่างการลอง Gemini ใหม่
WK_ROWS_MAX = 250                 # ไม้ต่อระบบที่ส่งให้ AI (ที่เหลือมีในผลรวม/การแยกกลุ่ม)
SHEET_TAB = "สรุปรายสัปดาห์"

_LOCK = globals().get("_LOCK") or threading.Lock()


def _now():
    return datetime.strptime(q.now_th("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M")


def load(data_dir):
    try:
        with open(os.path.join(data_dir, WK_FILE), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.setdefault("weeks", {})
    d.setdefault("tries", {})
    return d


def save(data_dir, d):
    p = os.path.join(data_dir, WK_FILE)
    tmp = q.tmp_name(p)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, p)


def week_of(day):
    """วันที่ใด ๆ -> วันจันทร์ของสัปดาห์นั้น (YYYY-MM-DD)"""
    d = datetime.strptime(str(day)[:10], "%Y-%m-%d")
    return (d - timedelta(days=d.weekday())).strftime("%Y-%m-%d")


def week_end(wk):
    return (datetime.strptime(wk, "%Y-%m-%d") + timedelta(days=6)).strftime("%Y-%m-%d")


# ----------------------------------------------------------------------------- ระบบที่เลือกได้ (22 ธ.ค. 2026 เจ้าของขอ: เลือกหลายรายการจากสถิติทั้งหมด)
def _calc(xs):
    n = len(xs)
    mean = sum(xs) / n if n else None
    sd = _st.pstdev(xs) if n > 1 else None
    z = mean / (sd / math.sqrt(n)) if n > 1 and sd else None
    return {"n": n, "mean": None if mean is None else round(mean, 4), "z": None if z is None else round(z, 2)}


def _flag_sys():
    """ระบบที่เก็บเป็นไม้ใน state: key -> (ชื่อ, คีย์ state, นับไหม(f), (ตลาด, เรต)(f) หรือ None = ⑫, ป้ายกฎ(f))"""
    import apiflow as FL
    import apimove as MV
    import apiresult as AR
    import apiscan as SC
    import apisharp as SH
    import apitrend as TR
    import apivalue as VL
    import fhauto as FA
    out = {
        "scan": ("④ ราคาหลุดทั้งตลาด", "api_scan", SC.counted, AR.line_scan, lambda f: "ราคาหลุด ≥ 4% + เรตขยับทางเรา"),
        "move": ("⑤ ตามราคาขยับแรง", "api_move", MV.counted, AR.line_move, lambda f: "ตามฝั่งที่ราคาขยับแรง"),
        "flow": ("⑦ ทฤษฎีราคาไหล", "api_flow", FL.counted, FL.line_flow, lambda f: FL.RULE_TH.get(f.get("rule"), f.get("rule"))),
        "trend": ("⑬ ราคาไหลต่อเนื่อง", "api_trend", TR.counted, TR.line_of, lambda f: TR.RULE_TH.get(f.get("rule"), f.get("rule"))),
        "value": ("⑨ Sbobet ดีกว่าราคายุติธรรม Pinnacle", "api_value", VL.counted, VL.line_value, lambda f: "น้ำ Sbobet ≥ ราคายุติธรรม +2%"),
        "value365": ("⑨b Bet365 ดีกว่าราคายุติธรรม Pinnacle", "api_value365", VL.counted, VL.line_value, lambda f: "น้ำ Bet365 ≥ ราคายุติธรรม +2%"),
        "fh": ("⑫ สูงครึ่งแรกอัตโนมัติ", "fh_auto", FA.counted, None, lambda f: "สูงครึ่งแรก: เส้นไม่ลง + น้ำสูงลด/น้ำต่ำขึ้น"),
    }
    for b, bn in SH.SH_BOOKS.items():
        out["sharp" + b] = (f"⑧ เจ้าคมนำตลาด · {bn}", "api_sharp", (lambda f, b=b: SH.counted(f) and str(f.get("book")) == b),
                            SH.line_sharp, lambda f: "เจ้าคมขยับก่อน ตลาดยังไม่ตาม")
    return out


COMPACT = {"news_news": "⑩ ราคาขยับ + มีข่าวหนุน", "news_none": "⑩ ราคาขยับ + ไม่มีข่าว", "dir": "⑪ AI ทายทิศราคาปิด"}
REC_MAIN, REC_VERD = "ระบบหลัก · วิเคราะห์จาก API", "📌 บทสรุป"
DEFAULT_SEL = ["scan", "flow", "trend", "fh"]


def options(history=None):
    """ระบบทั้งหมดที่เลือกได้ -> {key: ชื่อ} (ระบบไม้จาก API · ⑩ ⑪ · ระบบวิเคราะห์ในบทสรุปทุกตัวที่เคยมีไม้)"""
    out = {k: v[0] for k, v in _flag_sys().items()}
    out.update(COMPACT)
    out["r:" + REC_VERD] = REC_VERD
    out["r:" + REC_MAIN] = REC_MAIN
    try:
        import gate as G
        for nm in list(G.systems(history or [])) + list(G.SKIP_SRC):   # + กฎกรอบ CLV 🟩/🟨/🧭 และ AI วิเคราะห์ (แถวของตัวเองใน 🏁)
            out.setdefault("r:" + nm, nm)
    except Exception:  # noqa
        pass
    return out


def sel_of(state):
    v = (state or {}).get("weekly_sel")
    return list(v) if v else list(DEFAULT_SEL)


def _side(kind, side, half=False):
    if half:
        return "สูงครึ่งแรก"
    if kind == "hdp":
        return "เจ้าบ้าน" if side == "a" else "ทีมเยือน"
    return "สูง" if side == "a" else "ต่ำ"


def _wbucket(w):
    if w is None:
        return "-"
    return "< 0.85" if w < 0.85 else "0.85-0.95" if w < 0.95 else "0.95-1.05" if w < 1.05 else "≥ 1.05"


def _res(hv, w):
    r = sum(hv) / len(hv)
    return ("W" if r > 0 else "D" if r == 0 else "L"), round(q.profit(hv, w), 3)


def _flag_row(key, f, spec):
    import apiresult as AR
    import fhauto as FA
    _, _, _, line_fn, rule_fn = spec
    cl = f.get("close") or {}
    op = f.get("open") or [None]
    res = pf = None
    if isinstance(f.get("res"), list):
        try:
            b = FA.bet(f) if line_fn is None else AR.bet(f, line_fn(f))
        except Exception:  # noqa
            b = None
        if b:
            res, pf = ("W" if sum(b[0]) / len(b[0]) > 0 else "D" if sum(b[0]) == 0 else "L"), round(b[1], 3)
    half = line_fn is None
    r = {"ko": str(f.get("ko"))[5:16], "match": f.get("name"), "league": f.get("league"),
         "market": "ครึ่งแรก สูง/ต่ำ" if half else ("แฮนดิแคป" if f.get("kind") == "hdp" else "สูง/ต่ำ"),
         "bet": _side(f.get("kind"), f.get("side"), half), "line_home_view": f.get("line"),
         "open_line": op[0] if isinstance(op, list) and op else None, "water": f.get("w"), "rule": rule_fn(f),
         "score": f.get("res"), "result": res, "profit": pf, "ft": f.get("ft") if half else None}
    if not half:
        r["clv"] = cl.get("clv")
        r["close_line"] = cl.get("line")
        r["close_moved"] = {"for": "ตามเรา", "against": "สวนเรา"}.get(cl.get("dir"), cl.get("dir"))
        if not cl:
            r["close_note"] = "ไม่มีราคาปิด"
    for k_, n_ in (("ev", "edge_vs_fair"), ("steps", "steps"), ("lead", "minutes_before_ko")):
        if f.get(k_) is not None:
            r[n_] = f[k_]
    if f.get("w_open") is not None:
        r["water_open_now"] = [f.get("w_open"), f.get("w_now")]
    if half:
        r["open_over_under_water"] = op[1:3] if isinstance(op, list) and len(op) >= 3 else None
        r["close_over_under_water"] = [f.get("w"), f.get("wu")]
    return {k: v for k, v in r.items() if v is not None}


def _rows_flag(key, spec, state, wk, end):
    _, skey, counted, _, _ = spec
    fl = [f for f in (state.get(skey) or []) if counted(f) and wk <= str(f.get("ko", ""))[:10] <= end]
    fl.sort(key=lambda f: f.get("ko", ""))
    return [_flag_row(key, f, spec) for f in fl]


def _rows_compact(key, state, wk, end):
    out = []
    if key == "dir":
        for x in state.get("ai_dir_done") or []:
            ko = str(x[5] or "")
            if not (wk <= ko[:10] <= end):
                continue
            kind = str(x[0]).split("|")[-1]
            out.append({k: v for k, v in {"ko": ko[5:16], "match": x[6] if len(x) > 6 else None,
                                          "market": "แฮนดิแคป" if kind == "hdp" else "สูง/ต่ำ", "bet": x[1], "clv": x[2],
                                          "direction_hit": x[4]}.items() if v is not None})
    else:
        lab = key.split("_", 1)[1]
        for x in state.get("ai_news_done") or []:
            seen = str(x[3] if len(x) > 3 else "")
            if x[1] != lab or not (wk <= seen[:10] <= end):
                continue
            out.append({"seen": seen[5:16], "unit": str(x[0]), "label": x[1], "clv": x[2]})
    return out


def _rows_rec(names, history, wk, end):
    """ระบบวิเคราะห์จากระเบียน (src=api, เตะในสัปดาห์) -> {ชื่อ: [แถว]} · CLV ราคาดีสุด (gate.clv_best) + ผลที่ราคาดีสุด"""
    import blend as B
    import gate as G
    import rank
    import verdict as V
    out = {n: [] for n in names}
    for r in history:
        if r.get("src") != "api" or r.get("status") not in ("pending", "settled"):
            continue
        ko = rank.kickoff(r)
        if not ko or not (wk <= ko.strftime("%Y-%m-%d") <= end):
            continue
        try:
            d = V.decide(r)
        except Exception:  # noqa
            continue
        picks = {}
        if d.get("act") == "bet" and d.get("m"):
            picks[REC_VERD] = d["m"]
        pk = r.get("pick") or {}
        if not pk.get("skip") and pk.get("market"):
            picks[REC_MAIN] = pk["market"]
        for s in d.get("sources") or []:
            if s.get("name") and s.get("m"):
                picks.setdefault(s["name"], s["m"])
        fe = r.get("features") or {}
        for nm in names:
            m = picks.get(nm)
            if not m:
                continue
            row = {"ko": ko.strftime("%m-%d %H:%M"), "match": f'{fe.get("home", "")} v {fe.get("away", "")}',
                   "league": fe.get("league") or "", "market": str(m), "clv": G.clv_best(r, m)}
            if r.get("status") == "settled" and r.get("score"):
                try:
                    it = B._item_best(r, m, q.settle_all(r, *r["score"]))
                except Exception:  # noqa
                    it = None
                if it:
                    row["water"] = it[1]
                    row["result"], row["profit"] = _res(it[0], it[1])
                row["score"] = r.get("score")
            out[nm].append({k: v for k, v in row.items() if v is not None})
    return out


def _agg(rows):
    done = [r for r in rows if r.get("result")]
    clv = [r["clv"] for r in rows if r.get("clv") is not None]
    out = {"bets": len(rows), "settled": len(done), "W": sum(r["result"] == "W" for r in done),
           "D": sum(r["result"] == "D" for r in done), "L": sum(r["result"] == "L" for r in done),
           "profit": round(sum(r["profit"] for r in done), 2), "roi": round(sum(r["profit"] for r in done) / len(done), 4) if done else None,
           "clv": _calc(clv), "no_result": len(rows) - len(done)}
    hits = [r["direction_hit"] for r in rows if r.get("direction_hit") is not None]
    if hits:
        out["direction_hit"] = [sum(1 for h in hits if h), len(hits)]
    return out


def _split(rows, key):
    g = {}
    for r in rows:
        g.setdefault(str(key(r)), []).append(r)
    return {k: _agg(v) for k, v in sorted(g.items(), key=lambda x: -len(x[1]))}


def _splits(rows):
    sp = {"by_market": _split(rows, lambda r: r.get("market") or "-")}
    if any("rule" in r for r in rows):
        sp["by_rule"] = _split(rows, lambda r: r.get("rule") or "-")
    if any("water" in r for r in rows):
        sp["by_water"] = _split(rows, lambda r: _wbucket(r.get("water")))
    if any(r.get("league") for r in rows):
        sp["by_league_top"] = dict(list(_split(rows, lambda r: r.get("league") or "-").items())[:6])
    if any(len(r.get("ko", "")) >= 8 for r in rows):
        sp["by_kickoff_hour"] = _split(rows, lambda r: (r["ko"][6:8] + ":00") if len(r.get("ko", "")) >= 8 else "-")
    if any("close_moved" in r or "close_note" in r for r in rows):
        sp["by_close_move"] = _split(rows, lambda r: r.get("close_moved") or r.get("close_note") or "-")
    cr = [r for r in rows if r.get("result") and r.get("clv") is not None]
    if cr:
        sp["clv_sign_x_result"] = _split(cr, lambda r: ("CLV+" if r["clv"] > 0 else "CLV-") + " / " + r["result"])
    if any("steps" in r for r in rows):
        sp["by_steps"] = _split(rows, lambda r: "1 ช่วง" if (r.get("steps") or 1) <= 1 else "≥ 2 ช่วง")
    return sp


def _gate_rows(history, state):
    """สถานะการทดสอบสะสมของทุกระบบในตาราง 🏁 (ชื่อ -> สถานะ/ไม้/CLV/z)"""
    try:
        import gate as G
        return {x["name"]: {"status": x["status"], "n": x["n"], "need": x["need"],
                            "mean_clv": None if x["mean"] is None else round(x["mean"], 4),
                            "z": None if x["z"] is None else round(x["z"], 2)} for x in G.table(q.stat_history(history, state), state)}
    except Exception:  # noqa
        return {}


def facts(state, wk, now=None, sel=None, history=None, end=None):
    """ไม้ที่เตะระหว่าง wk..end (YYYY-MM-DD รวมปลาย) · end ว่าง = ทั้งสัปดาห์ของ wk"""
    now = now or _now()
    end = end or week_end(wk)
    sel = list(sel or sel_of(state))
    opts = options(history)
    fs = _flag_sys()
    rec_names = [k[2:] for k in sel if k.startswith("r:")]
    rec_rows = _rows_rec(rec_names, history or [], wk, end) if rec_names else {}
    cap = max(40, 1500 // max(1, len(sel)))
    gate_rows = _gate_rows(history or [], state)
    out = {"week": f"{wk} ถึง {end}", "made": now.strftime("%Y-%m-%d %H:%M"), "systems": {}}
    for k in sel:
        name = opts.get(k) or (k[2:] if k.startswith("r:") else k)
        if k in fs:
            rows = _rows_flag(k, fs[k], state, wk, end)
        elif k in COMPACT:
            rows = _rows_compact(k, state, wk, end)
        elif k.startswith("r:"):
            rows = rec_rows.get(k[2:], [])
        else:
            continue
        cum = next((v for g, v in gate_rows.items() if g == name or g.startswith(name)), None)
        out["systems"][name] = {"total": _agg(rows), "splits": _splits(rows), "cumulative_test": cum,
                                "rows": rows[:cap], "rows_cut": max(0, len(rows) - cap)}
    try:
        import gate as G
        out["paper"] = not ((G.STATE or {}).get("passed"))
    except Exception:  # noqa
        out["paper"] = True
    return out


# ----------------------------------------------------------------------------- ข้อความ
PROMPT = """คุณคือนักวิเคราะห์ราคาฟุตบอลของแอปนี้ (เน้นราคาและ CLV ไม่ใช่อัตราชนะ)
ทบทวนไม้ช่วง {week} ของ {k} ระบบที่เจ้าของเลือก: {names}
จากข้อมูล JSON ด้านล่างเท่านั้น (ไม่มีการค้นเว็บ)

ความหมายข้อมูล:
- clv = ราคาที่ได้เทียบราคายุติธรรมตอนปิด (0.012 = +1.2%) · บวก = ได้ราคาดีกว่าตลาดตอนปิด = การตัดสินใจดี ไม่ว่าผลจะแพ้หรือชนะ
- result W/D/L และ profit (หน่วย) = ผลสกอร์จริง ซึ่งมีดวงปนอยู่มาก · line_home_view = เรตมุมเจ้าบ้าน (ลบ = เจ้าบ้านต่อ)
- close_moved ตามเรา/สวนเรา = เรตปิดขยับไปทางฝั่งที่แทงหรือไม่ · ⑫ ไม่มี CLV เพราะแทงที่ราคาปิดอยู่แล้ว วัดด้วยกำไรอย่างเดียว
- ⑪ direction_hit = AI ทายทิศราคาปิดถูกไหม · ⑩ label = มีข่าวหนุน/ไม่มีข่าว (หน่วย = คู่+ตลาด+ฝั่ง) ไม่มีผลสกอร์
- ระบบวิเคราะห์จากระเบียน (บทสรุป/ระบบหลัก/แหล่งในบทสรุป/กฎกรอบ CLV): clv = CLV ที่ราคาดีสุด, profit = ที่ราคาดีสุด, market = ตลาด/ฝั่งที่ระบบเลือก
- rows_cut = จำนวนไม้ที่ตัดออกจากรายการ (ยังอยู่ใน total/splits)
- cumulative_test = สถานะการทดสอบสะสมตามเกณฑ์ที่ลงทะเบียนไว้ล่วงหน้า · splits = ตัวเลขที่แอปแยกกลุ่มให้แล้ว

สิ่งที่ต้องทำ:
1. แยก "ฝีมือ" ออกจาก "ดวง" ของแต่ละระบบ: ไม้ที่ชนะเพราะ CLV ดีจริง vs ชนะทั้งที่ CLV ติดลบ (ดวง) และกลับกัน
2. หาสาเหตุของแพ้/ชนะจากรูปแบบในข้อมูล: กฎย่อย ตลาด ระดับน้ำ ทิศราคาปิด จำนวนช่วงที่ไหล ลีก เวลาเตะ ขนาดเรต
   ยกตัวอย่างคู่จริงจากรายการได้ 2-3 คู่ต่อระบบ
3. บอกขนาดตัวอย่างทุกครั้ง · กลุ่มที่มีน้อยกว่า 10 ไม้ให้เขียนว่า "ตัวอย่างน้อย ยังสรุปไม่ได้"
4. สรุปว่าแต่ละระบบสัปดาห์นี้ดี/แย่เพราะอะไร และอยู่ตรงไหนของการทดสอบสะสม
5. ข้อสังเกตที่ควรจับตา ให้เขียนเป็น "สมมติฐาน" ที่ต้องทดสอบล่วงหน้าแยกต่างหากเท่านั้น

กติกา:
- ใช้ตัวเลขจาก splits/total ก่อน ถ้านับเองจาก rows ให้เขียนว่า "(นับจากรายการ)" · ห้ามเดาข้อมูลที่ไม่มี
- ห้ามแนะนำให้เปลี่ยนกฎหรือเกณฑ์ผ่านของระบบที่กำลังทดสอบ · ห้ามแนะนำให้แทงคู่ไหน
- ถ้า paper เป็น true ให้เตือนสั้น ๆ ว่ายังไม่มีระบบผ่านเกณฑ์ ทุกไม้ยังเป็นไม้กระดาษ
- ระบบที่ไม่มีไม้ในสัปดาห์นี้ ให้เขียนบรรทัดเดียวว่าไม่มีไม้
- ภาษาไทย ไม่เกิน {words} คำ ข้อความธรรมดา ใช้หัวข้อ:
  📊 ภาพรวมสัปดาห์ / หัวข้อละระบบตามชื่อในข้อมูล / 🧪 สมมติฐานที่ควรทดสอบ / ⚠️ ข้อควรระวัง

ข้อมูล:
{data}
"""


def _pct(x):
    return "-" if x is None else f"{x:+.2%}"


def plain(f):
    """สรุปแบบตาราง (ไม่ใช้ AI)"""
    L = [f'🗓️ ช่วง {f["week"]}']
    for name, s in f["systems"].items():
        t = s["total"]
        if not t["bets"]:
            L.append(f"{name}: ไม่มีไม้")
            continue
        line = f'{name}: {t["bets"]} ไม้' + (f' · จบ {t["settled"]} (ได้ {t["W"]} เสมอ {t["D"]} เสีย {t["L"]}) · กำไร {t["profit"]:+.2f} หน่วย'
                                             + (f' (ROI {t["roi"]:+.1%})' if t["roi"] is not None else "") if t["settled"] else "")
        if t.get("direction_hit"):
            line += f' · ทายทิศถูก {t["direction_hit"][0]}/{t["direction_hit"][1]}'
        if t["clv"]["n"]:
            line += f' · CLV {_pct(t["clv"]["mean"])} ({t["clv"]["n"]} ไม้' + (f', z {t["clv"]["z"]:+.1f}' if t["clv"]["z"] is not None else "") + ")"
        L.append(line)
        for k, v in (s["splits"].get("by_rule") or {}).items():
            L.append(f'   · {k}: {v["bets"]} ไม้ กำไร {v["profit"]:+.2f}' + (f' CLV {_pct(v["clv"]["mean"])}' if v["clv"]["n"] else ""))
    L.append("🧻 ยังไม่มีระบบผ่านเกณฑ์ ทุกไม้ยังเป็นไม้กระดาษ" if f.get("paper") else "")
    return "\n".join(x for x in L if x)


def _prompt(f):
    names = list(f["systems"])
    return PROMPT.format(week=f["week"], k=len(names), names=", ".join(names), words=min(1500, 400 + 120 * len(names)),
                         data=json.dumps(f, ensure_ascii=False))


def gemini_text(f, opts):
    """-> (ข้อความ, โมเดล) · Gemini ผิดพลาด -> RuntimeError (q._post_json ใช้ sys.exit ซึ่ง except Exception จับไม่ได้)"""
    try:
        return _gemini_text(f, opts)
    except SystemExit as e:
        raise RuntimeError(str(e) or "Gemini ผิดพลาด") from None


WK_MAX_OUT = 32768                # โมเดลคิดก่อนตอบ (thinking) ใช้โควตาคำตอบด้วย · 8192 เดิมหมดก่อนได้ข้อความ (23 ธ.ค. 2026)
WK_THINK_RETRY = 4096             # ลองใหม่ด้วยงบคิดจำกัด ถ้าครั้งแรกตอบว่าง


def _ask(model, key, prompt, think=None):
    """-> (ข้อความ, เหตุผลถ้าว่าง)"""
    cfg = {"maxOutputTokens": WK_MAX_OUT, "temperature": 0.2}
    if think is not None:
        cfg["thinkingConfig"] = {"thinkingBudget": think}
    data = q._post_json(q.GEMINI_URL.format(model=model), {"content-type": "application/json", "x-goog-api-key": key},
                        {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": cfg}, tries=2)
    cand = (data.get("candidates") or [{}])[0]
    text = "".join(pt.get("text", "") for pt in (cand.get("content") or {}).get("parts", []) if not pt.get("thought")).strip()
    if text:
        return text, None
    fb = (data.get("promptFeedback") or {}).get("blockReason")
    us = data.get("usageMetadata") or {}
    why = [f"finishReason={cand.get('finishReason') or '-'}"]
    if fb:
        why.append(f"blockReason={fb}")
    if us:
        why.append(f"thoughts={us.get('thoughtsTokenCount', '-')} out={us.get('candidatesTokenCount', '-')} in={us.get('promptTokenCount', '-')}")
    return None, " ".join(why)


def _gemini_text(f, opts):
    model = opts.get("model_sum") or MODEL_SUM
    prompt = _prompt(f)
    text, why = _ask(model, opts["api_key"], prompt)
    if not text and "blockReason" not in (why or ""):
        try:                                            # คิดนานจนหมดโควตาคำตอบ -> ลองอีกครั้งโดยจำกัดงบคิด
            text, why2 = _ask(model, opts["api_key"], prompt, think=WK_THINK_RETRY)
            why = why2 and f"{why} · ลองใหม่: {why2}"
        except SystemExit as e:
            why = f"{why} · ลองใหม่ไม่สำเร็จ: {str(e)[:120]}"
    if not text:
        raise RuntimeError(f"Gemini ตอบกลับว่าง ({why})")
    return text[:WK_TEXT_MAX], model


def make(state, wk, opts, now=None, force_plain=False, sel=None, history=None):
    """-> {"at", "ai", "model", "text", "plain", "partial", "n", "sys"}"""
    now = now or _now()
    f = facts(state, wk, now, sel, history)
    txt, ai, model = None, False, None
    n = sum(s["total"]["bets"] for s in f["systems"].values())
    if n and not force_plain and (opts or {}).get("api_key"):
        txt, model = gemini_text(f, opts)
        ai = bool(txt)
    return {"at": f["made"], "ai": ai, "model": model if ai else None, "text": txt or "", "plain": plain(f)[:WK_TEXT_MAX],
            "partial": now.strftime("%Y-%m-%d") <= week_end(wk), "n": n, "sys": list(f["systems"])}


# ----------------------------------------------------------------------------- 🔬 วิเคราะห์ตามสั่ง (22 ธ.ค. 2026 เจ้าของขอ: เลือกระบบกี่อันก็ได้ ให้ AI วิเคราะห์ แล้วส่ง Telegram/อีเมล)
RP_KEEP = 5                       # รายงานล่าสุดที่เก็บใน state["ai_reports"]
RP_FROM = "2026-12-14"            # ช่วง "ทั้งหมด" เริ่มวันนี้ (ยุคราคา API)
_MAIL = globals().get("_MAIL") or {}


def report(state, start, end, opts, sel, history=None, now=None, force_plain=False, on_step=None):
    """-> {"at", "from", "to", "sys", "ai", "model", "text", "plain", "n"}
    on_step(ขั้น, ข้อความ): "data" กำลังดึงข้อมูล · "ai" ส่งให้ AI · "sum" สรุปผล (หน้าเว็บใช้แสดงสถานะ)"""
    step = on_step or (lambda *a: None)
    now = now or _now()
    step("data", f"กำลังดึงข้อมูล {len(sel or [])} ระบบ ({start} ถึง {end})")
    f = facts(state, start, now, sel, history, end=end)
    n = sum(s["total"]["bets"] for s in f["systems"].values())
    txt, model, err = None, None, None
    if n and not force_plain and (opts or {}).get("api_key"):
        step("ai", f"ส่งข้อมูล {n} ไม้ ({len(json.dumps(f, ensure_ascii=False)) // 1000} พันตัวอักษร) ให้ AI กำลังวิเคราะห์")
        try:
            txt, model = gemini_text(f, opts)
            if not txt:
                err = "Gemini ตอบกลับว่าง"
        except Exception as e:  # noqa
            err = str(e)[:300]
    elif n and not (opts or {}).get("api_key") and not force_plain:
        err = "ไม่มี Gemini API key"
    step("sum", "กำลังสรุปผล" + (" (AI ไม่สำเร็จ ใช้ตารางแทน)" if err else "" if txt else " (ไม่มีไม้ ใช้ตาราง)"))
    return {"at": f["made"], "from": start, "to": end, "sys": list(f["systems"]), "ai": bool(txt), "model": model if txt else None,
            "text": txt or "", "plain": plain(f)[:WK_TEXT_MAX], "n": n, "err": err}


def put_report(state, it):
    rs = [it] + list(state.get("ai_reports") or [])
    state["ai_reports"] = rs[:RP_KEEP]


def _body(it):
    head = f'🔬 AI วิเคราะห์ระบบที่เลือก · {it["from"]} ถึง {it["to"]} · {it["n"]} ไม้\n' + " · ".join(it.get("sys") or []) + "\n"
    if it.get("err"):
        head += f'⚠️ AI ไม่สำเร็จ ({it["err"][:200]}) · ส่งสรุปแบบตารางแทน\n'
    head += "\n"
    return head + (it.get("text") or it.get("plain") or "")


def send_telegram(it):
    """-> (ส่งได้กี่แชท, ข้อความผิดพลาด)"""
    import telebot as TB
    if not TB.ready():
        return 0, "ยังไม่ได้ตั้งค่าบอท Telegram"
    msg, ok = _body(it), 0
    for i in range(0, len(msg), 3900):
        ok = TB.send(msg[i:i + 3900])
    return ok, (TB.STATUS.get("err") if not ok else None)


def set_mail(user, password, to=None, host=None, port=None):
    """จาก Streamlit Secrets ทุกครั้งที่โหลดหน้า (เก็บในหน่วยความจำเท่านั้น)"""
    _MAIL.clear()
    if user and password:
        _MAIL.update({"user": str(user).strip(), "pw": str(password).replace(" ", ""), "to": [x.strip() for x in str(to or user).split(",") if x.strip()],
                      "host": host or "smtp.gmail.com", "port": int(port or 465)})


def mail_ready():
    return bool(_MAIL.get("user") and _MAIL.get("pw") and _MAIL.get("to"))


def send_email(it):
    """-> (สำเร็จ, ข้อความผิดพลาด)"""
    if not mail_ready():
        return False, "ยังไม่ได้ตั้งค่าอีเมล (Secrets SMTP_USER / SMTP_PASSWORD)"
    import smtplib
    import ssl
    from email.mime.text import MIMEText
    m = MIMEText(_body(it), "plain", "utf-8")
    m["Subject"] = f'🔬 Football-Quant · AI วิเคราะห์ {it["from"]} ถึง {it["to"]}'
    m["From"], m["To"] = _MAIL["user"], ", ".join(_MAIL["to"])
    try:
        if _MAIL["port"] == 465:
            with smtplib.SMTP_SSL(_MAIL["host"], 465, context=ssl.create_default_context(), timeout=30) as sv:
                sv.login(_MAIL["user"], _MAIL["pw"])
                sv.sendmail(_MAIL["user"], _MAIL["to"], m.as_string())
        else:
            with smtplib.SMTP(_MAIL["host"], _MAIL["port"], timeout=30) as sv:
                sv.starttls(context=ssl.create_default_context())
                sv.login(_MAIL["user"], _MAIL["pw"])
                sv.sendmail(_MAIL["user"], _MAIL["to"], m.as_string())
        return True, None
    except Exception as e:  # noqa
        return False, f"{type(e).__name__}: {str(e)[:160]}"


def due_week(now):
    """-> วันจันทร์ของสัปดาห์ที่แล้ว ถ้าถึงเวลาสรุป (จันทร์หลัง WK_HOUR หรือวันถัด ๆ ไป)"""
    if now.weekday() == 0 and now.hour < WK_HOUR:
        return None
    return week_of((now - timedelta(days=7)).strftime("%Y-%m-%d"))


def _telegram(wk, it):
    try:
        import telebot as TB
        if not TB.ready():
            return
        body = it.get("text") or it.get("plain") or ""
        head = f"🗓️ AI ทบทวนรายสัปดาห์ · {wk} ถึง {week_end(wk)}\n" + (" · ".join(it.get("sys") or []) + "\n\n")
        msg = head + body
        for i in range(0, len(msg), 3900):
            TB.send(msg[i:i + 3900])
    except Exception:  # noqa
        pass


def step(data_dir, opts, now=None):
    """เธรด aiauto เรียกทุกรอบ -> สัปดาห์ที่เพิ่งสรุป หรือ None"""
    now = now or _now()
    wk = due_week(now)
    if not wk:
        return None
    with _LOCK:
        d = load(data_dir)
    old = d["weeks"].get(wk)
    if old and not old.get("partial"):
        return None
    st = q.Store(data_dir)
    so = (st.state.get("weekly_sum") or {}).get(wk)
    if so and not so.get("partial"):                    # ทำไปแล้วก่อนรีบูต
        return None
    last_t = d.get("try_at", {}).get(wk)
    if last_t and now < datetime.strptime(last_t, "%Y-%m-%d %H:%M") + timedelta(minutes=WK_RETRY_MIN):
        return None
    tries = d["tries"].get(wk, 0) + 1
    it = None
    try:
        hist = st.history
        it = make(st.state, wk, opts, now, force_plain=tries > WK_TRIES, history=hist)
        if it["n"] and not it["ai"] and tries <= WK_TRIES:
            it = None                                   # Gemini ไม่ตอบ -> ลองใหม่รอบหน้า
    except Exception:  # noqa
        if tries >= WK_TRIES:
            it = make(st.state, wk, None, now, force_plain=True, history=st.history)
    with _LOCK:
        dd = load(data_dir)
        dd["tries"][wk] = tries
        dd.setdefault("try_at", {})[wk] = now.strftime("%Y-%m-%d %H:%M")
        if it is not None:
            dd["weeks"][wk] = it
            for k in sorted(dd["weeks"])[:-WK_KEEP]:
                dd["weeks"].pop(k)
            dd["tries"] = {k: v for k, v in dd["tries"].items() if k >= wk}
            dd["try_at"] = {k: v for k, v in dd["try_at"].items() if k > wk}
        save(data_dir, dd)
    if it is None:
        return None
    _telegram(wk, it)
    return wk


def put(state, data_dir, wk, it):
    """ปุ่มในหน้าเว็บ: เก็บผลลงไฟล์ + state"""
    state.setdefault("weekly_sum", {})[wk] = it
    with _LOCK:
        d = load(data_dir)
        d["weeks"][wk] = it
        save(data_dir, d)


def mirror(state, data_dir):
    """ไฟล์ -> state["weekly_sum"] (ใหม่กว่าหรือยังไม่มี) -> True ถ้าเปลี่ยน"""
    with _LOCK:
        d = load(data_dir)
    s = state.setdefault("weekly_sum", {})
    ch = False
    for k, v in d["weeks"].items():
        if k not in s or (s[k].get("at", "") < v.get("at", "")):
            s[k] = v
            ch = True
    for k in sorted(s)[:-WK_KEEP]:
        s.pop(k)
        ch = True
    return ch


def restore(state, data_dir):
    """หลังรีบูต: state -> ไฟล์ (ไม่สรุปซ้ำ)"""
    s = state.get("weekly_sum") or {}
    if not s:
        return
    with _LOCK:
        d = load(data_dir)
        add = {k: v for k, v in s.items() if k not in d["weeks"] or d["weeks"][k].get("at", "") < v.get("at", "")}
        if add:
            d["weeks"].update(add)
            save(data_dir, d)


def sheet_view(state):
    rows = [["สัปดาห์ (จันทร์)", "ถึง", "สร้างเมื่อ", "ผู้เขียน", "สรุป", "ตัวเลข (ไม่ใช้ AI)"]]
    for k in sorted(state.get("weekly_sum") or {}, reverse=True):
        v = state["weekly_sum"][k]
        rows.append([k, week_end(k), v.get("at", ""), (v.get("model") or "Gemini") if v.get("ai") else "ตาราง",
                     v.get("text") or v.get("plain", ""), v.get("plain", "")])
    return {SHEET_TAB: rows} if len(rows) > 1 else {}


_LOADED_AT = __import__("time").time()

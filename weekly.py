"""🗓️ AI ทบทวนรายสัปดาห์ ④ ⑦ ⑬ ⑫ (22 ธ.ค. 2026 เจ้าของขอ: ให้ gemini-4-neon วิเคราะห์ย้อนหลังทุกสัปดาห์ หาสาเหตุแพ้ชนะ และสรุปผล)

· ทุกวันจันทร์หลัง WK_HOUR (เวลาไทย) เธรด aiauto สรุป "สัปดาห์ที่แล้ว" (จันทร์-อาทิตย์ ตามเวลาเตะ) ครั้งเดียว
· ไม้ = ไม้ที่นับของกฎรุ่นปัจจุบันที่เตะแล้ว: ④ state["api_scan"] · ⑦ state["api_flow"] · ⑬ state["api_trend"] · ⑫ state["fh_auto"]
· ตัวเลขทั้งหมดคำนวณในแอป (facts: ผลรวม + แยกตามกฎ/ตลาด/ขนาดน้ำ/ทิศราคาปิด/CLV×ผล/ลีก + รายการไม้)
  Gemini (โมเดล model_ai ที่บันทึกไว้ ไม่ค้นเว็บ) อ่านแล้วแยก "ฝีมือ" (CLV) ออกจาก "ดวง" (ผลสกอร์) และหารูปแบบ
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
WK_HOUR = 9                       # วันจันทร์หลังเวลานี้ (เวลาไทย) สรุปสัปดาห์ที่แล้ว
WK_KEEP = 12                      # สัปดาห์ที่เก็บใน state/ชีต
WK_TRIES = 2                      # Gemini ล้มกี่ครั้งแล้วใช้สรุปแบบตาราง
WK_TEXT_MAX = 7000                # ตัวอักษร (state ซิงก์ขึ้นชีต)
WK_RETRY_MIN = 30                 # นาทีระหว่างการลอง Gemini ใหม่
WK_ROWS_MAX = 250                 # ไม้ต่อระบบที่ส่งให้ AI (ที่เหลือมีในผลรวม/การแยกกลุ่ม)
SHEET_TAB = "สรุปรายสัปดาห์"
SYS = (("scan", "④ ราคาหลุด", "api_scan"), ("flow", "⑦ ทฤษฎีราคาไหล", "api_flow"),
       ("trend", "⑬ ราคาไหลต่อเนื่อง", "api_trend"), ("fh", "⑫ สูงครึ่งแรกอัตโนมัติ", "fh_auto"))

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


# ----------------------------------------------------------------------------- facts
def _calc(xs):
    n = len(xs)
    mean = sum(xs) / n if n else None
    sd = _st.pstdev(xs) if n > 1 else None
    z = mean / (sd / math.sqrt(n)) if n > 1 and sd else None
    return {"n": n, "mean": None if mean is None else round(mean, 4), "z": None if z is None else round(z, 2)}


def _mods():
    import apiflow as FL
    import apiscan as SC
    import apitrend as TR
    import fhauto as FA
    return SC, FL, TR, FA


def _outcome(sys_, f):
    """-> (ผล "W"/"D"/"L", กำไรต่อหน่วย) หรือ (None, None) ถ้ายังไม่มีผล/ยกเลิก"""
    import apiresult as AR
    SC, FL, TR, FA = _mods()
    if not isinstance(f.get("res"), list):
        return None, None
    try:
        if sys_ == "fh":
            b = FA.bet(f)
        else:
            b = AR.bet(f, {"scan": AR.line_scan, "flow": FL.line_flow, "trend": TR.line_of}[sys_](f))
    except Exception:  # noqa
        b = None
    if not b:
        return None, None
    hv, p = b
    r = sum(hv) / len(hv)
    return ("W" if r > 0 else "D" if r == 0 else "L"), round(p, 3)


def _counted(sys_, f):
    SC, FL, TR, FA = _mods()
    return {"scan": SC.counted, "flow": FL.counted, "trend": TR.counted, "fh": FA.counted}[sys_](f)


def _rule(sys_, f):
    SC, FL, TR, FA = _mods()
    if sys_ == "flow":
        return FL.RULE_TH.get(f.get("rule"), f.get("rule"))
    if sys_ == "trend":
        return TR.RULE_TH.get(f.get("rule"), f.get("rule"))
    if sys_ == "scan":
        return "ราคาหลุด ≥ 4% + เรตขยับทางเรา"
    return "สูงครึ่งแรก: เส้นไม่ลง + น้ำสูงลด/น้ำต่ำขึ้น"


def _side(sys_, f):
    if sys_ == "fh":
        return "สูงครึ่งแรก"
    if f.get("kind") == "hdp":
        return "เจ้าบ้าน" if f.get("side") == "a" else "ทีมเยือน"
    return "สูง" if f.get("side") == "a" else "ต่ำ"


def _wbucket(w):
    if w is None:
        return "-"
    return "< 0.85" if w < 0.85 else "0.85-0.95" if w < 0.95 else "0.95-1.05" if w < 1.05 else "≥ 1.05"


def _row(sys_, f):
    cl = f.get("close") or {}
    res, pf = _outcome(sys_, f)
    op = f.get("open") or [None]
    r = {"ko": str(f.get("ko"))[5:16], "match": f.get("name"), "league": f.get("league"),
         "market": "ครึ่งแรก สูง/ต่ำ" if sys_ == "fh" else ("แฮนดิแคป" if f.get("kind") == "hdp" else "สูง/ต่ำ"),
         "bet": _side(sys_, f), "line_home_view": f.get("line"), "open_line": op[0] if op else None, "water": f.get("w"),
         "rule": _rule(sys_, f), "score": f.get("res") if isinstance(f.get("res"), list) else f.get("res"),
         "result": res, "profit": pf}
    if sys_ != "fh":
        r["clv"] = cl.get("clv")
        r["close_line"] = cl.get("line")
        r["close_moved"] = {"for": "ตามเรา", "against": "สวนเรา"}.get(cl.get("dir"), cl.get("dir"))
        if not cl:
            r["close_note"] = "ไม่มีราคาปิด"
    if sys_ == "scan":
        r["edge_vs_fair"] = f.get("ev")
    if sys_ == "trend":
        r["steps"] = f.get("steps")
        r["water_open_now"] = [f.get("w_open"), f.get("w_now")]
    if sys_ == "flow":
        r["water_open_now"] = [f.get("w_open"), f.get("w_now")]
    if sys_ == "fh":
        r["open_over_under_water"] = op[1:3] if len(op) >= 3 else None
        r["close_over_under_water"] = [f.get("w"), f.get("wu")]
        r["ft"] = f.get("ft")
    return {k: v for k, v in r.items() if v is not None}


def _agg(rows):
    done = [r for r in rows if r.get("result")]
    clv = [r["clv"] for r in rows if r.get("clv") is not None]
    return {"bets": len(rows), "settled": len(done), "W": sum(r["result"] == "W" for r in done),
            "D": sum(r["result"] == "D" for r in done), "L": sum(r["result"] == "L" for r in done),
            "profit": round(sum(r["profit"] for r in done), 2), "roi": round(sum(r["profit"] for r in done) / len(done), 4) if done else None,
            "clv": _calc(clv), "no_result": len(rows) - len(done)}


def _split(rows, key):
    g = {}
    for r in rows:
        g.setdefault(str(key(r)), []).append(r)
    return {k: _agg(v) for k, v in sorted(g.items(), key=lambda x: -len(x[1]))}


def _cum(sys_, state):
    """สถิติสะสมตามเกณฑ์ที่ลงทะเบียนไว้ (ไว้ให้ AI รู้ว่าระบบอยู่ตรงไหนของการทดสอบ)"""
    SC, FL, TR, FA = _mods()
    try:
        if sys_ == "scan":
            s = SC.stats(state.get("api_scan") or [])
            return {"verdict": s.get("verdict"), "n": s.get("n"), "mean_clv": s.get("mean"), "z": s.get("z")}
        if sys_ == "flow":
            s = FL.stats(state.get("api_flow") or [])
            return {k: {"verdict": s[k].get("verdict"), "n": s[k].get("n"), "mean_clv": s[k].get("mean"), "z": s[k].get("z")}
                    for k in ("hdp", "ou") if k in s}
        if sys_ == "trend":
            s = TR.stats(state.get("api_trend") or [])
            return {k: {"verdict": s[k]["verdict"], "n": s[k]["n"], "mean_clv": s[k]["mean"], "z": None if s[k]["z"] is None else round(s[k]["z"], 2)}
                    for k in ("hdp", "ou")}
        s = FA.stats(state.get("fh_auto") or [])
        return {"verdict": s["verdict"], "n": s["n"], "profit": round(s["profit"], 2), "z": s["z"]}
    except Exception as e:  # noqa
        return {"err": f"{type(e).__name__}"}


def facts(state, wk, now=None):
    now = now or _now()
    end = week_end(wk)
    out = {"week": f"{wk} ถึง {end}", "made": now.strftime("%Y-%m-%d %H:%M"), "systems": {}}
    for sys_, name, key in SYS:
        fl = [f for f in (state.get(key) or []) if _counted(sys_, f) and wk <= str(f.get("ko", ""))[:10] <= end]
        fl.sort(key=lambda f: f.get("ko", ""))
        rows = [_row(sys_, f) for f in fl]
        sp = {"by_market": _split(rows, lambda r: r["market"]), "by_rule": _split(rows, lambda r: r["rule"]),
              "by_water": _split(rows, lambda r: _wbucket(r.get("water"))),
              "by_league_top": dict(list(_split(rows, lambda r: r.get("league") or "-").items())[:6]),
              "by_kickoff_hour": _split(rows, lambda r: (r["ko"][6:8] + ":00") if len(r["ko"]) >= 8 else "-")}
        if sys_ != "fh":
            sp["by_close_move"] = _split(rows, lambda r: r.get("close_moved") or r.get("close_note") or "-")
            sp["clv_sign_x_result"] = _split([r for r in rows if r.get("result") and r.get("clv") is not None],
                                             lambda r: ("CLV+" if r["clv"] > 0 else "CLV-") + " / " + r["result"])
        if sys_ == "trend":
            sp["by_steps"] = _split(rows, lambda r: "1 ช่วง" if (r.get("steps") or 1) <= 1 else "≥ 2 ช่วง")
        out["systems"][name] = {"total": _agg(rows), "splits": sp, "cumulative_test": _cum(sys_, state),
                                "rows": rows[:WK_ROWS_MAX], "rows_cut": max(0, len(rows) - WK_ROWS_MAX)}
    try:
        import gate as G
        out["paper"] = not ((G.STATE or {}).get("passed"))
    except Exception:  # noqa
        out["paper"] = True
    return out


# ----------------------------------------------------------------------------- ข้อความ
PROMPT = """คุณคือนักวิเคราะห์ราคาฟุตบอลของแอปนี้ (เน้นราคาและ CLV ไม่ใช่อัตราชนะ)
ทบทวนไม้ของสัปดาห์ {week} ของ 4 ระบบ: ④ ราคาหลุด, ⑦ ทฤษฎีราคาไหล, ⑬ ราคาไหลต่อเนื่อง, ⑫ สูงครึ่งแรกอัตโนมัติ
จากข้อมูล JSON ด้านล่างเท่านั้น (ไม่มีการค้นเว็บ)

ความหมายข้อมูล:
- clv = ราคาที่ได้เทียบราคายุติธรรมตอนปิด (0.012 = +1.2%) · บวก = ได้ราคาดีกว่าตลาดตอนปิด = การตัดสินใจดี ไม่ว่าผลจะแพ้หรือชนะ
- result W/D/L และ profit (หน่วย) = ผลสกอร์จริง ซึ่งมีดวงปนอยู่มาก · line_home_view = เรตมุมเจ้าบ้าน (ลบ = เจ้าบ้านต่อ)
- close_moved ตามเรา/สวนเรา = เรตปิดขยับไปทางฝั่งที่แทงหรือไม่ · ⑫ ไม่มี CLV เพราะแทงที่ราคาปิดอยู่แล้ว วัดด้วยกำไรอย่างเดียว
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
- ภาษาไทย ไม่เกิน 700 คำ ข้อความธรรมดา ใช้หัวข้อ:
  📊 ภาพรวมสัปดาห์ / 🔎 ④ / 🌊 ⑦ / 🌊 ⑬ / 🤖 ⑫ / 🧪 สมมติฐานที่ควรทดสอบ / ⚠️ ข้อควรระวัง

ข้อมูล:
{data}
"""


def _pct(x):
    return "-" if x is None else f"{x:+.2%}"


def plain(f):
    """สรุปแบบตาราง (ไม่ใช้ AI)"""
    L = [f'🗓️ สัปดาห์ {f["week"]}']
    for name, s in f["systems"].items():
        t = s["total"]
        if not t["bets"]:
            L.append(f"{name}: ไม่มีไม้")
            continue
        line = (f'{name}: {t["bets"]} ไม้ · จบ {t["settled"]} (ได้ {t["W"]} เสมอ {t["D"]} เสีย {t["L"]}) · กำไร {t["profit"]:+.2f} หน่วย'
                + (f' (ROI {t["roi"]:+.1%})' if t["roi"] is not None else ""))
        if t["clv"]["n"]:
            line += f' · CLV {_pct(t["clv"]["mean"])} ({t["clv"]["n"]} ไม้' + (f', z {t["clv"]["z"]:+.1f}' if t["clv"]["z"] is not None else "") + ")"
        L.append(line)
        for k, v in s["splits"]["by_rule"].items():
            L.append(f'   · {k}: {v["bets"]} ไม้ กำไร {v["profit"]:+.2f}' + (f' CLV {_pct(v["clv"]["mean"])}' if v["clv"]["n"] else ""))
    L.append("🧻 ยังไม่มีระบบผ่านเกณฑ์ ทุกไม้ยังเป็นไม้กระดาษ" if f.get("paper") else "")
    return "\n".join(x for x in L if x)


def gemini_text(f, opts):
    import askai as A
    model = opts.get("model_ai") or A.MODEL_AI
    data = q._post_json(q.GEMINI_URL.format(model=model), {"content-type": "application/json", "x-goog-api-key": opts["api_key"]},
                        {"contents": [{"role": "user", "parts": [{"text": PROMPT.format(week=f["week"], data=json.dumps(f, ensure_ascii=False))}]}],
                         "generationConfig": {"maxOutputTokens": 8192, "temperature": 0.2}}, tries=2)
    cand = (data.get("candidates") or [{}])[0]
    text = "".join(pt.get("text", "") for pt in (cand.get("content") or {}).get("parts", []) if not pt.get("thought")).strip()
    return (text[:WK_TEXT_MAX] if text else None), model


def make(state, wk, opts, now=None, force_plain=False):
    """-> {"at", "ai", "model", "text", "plain", "partial", "n"}"""
    now = now or _now()
    f = facts(state, wk, now)
    txt, ai, model = None, False, None
    n = sum(s["total"]["bets"] for s in f["systems"].values())
    if n and not force_plain and (opts or {}).get("api_key"):
        txt, model = gemini_text(f, opts)
        ai = bool(txt)
    return {"at": f["made"], "ai": ai, "model": model if ai else None, "text": txt or "", "plain": plain(f)[:WK_TEXT_MAX],
            "partial": now.strftime("%Y-%m-%d") <= week_end(wk), "n": n}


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
        head = f"🗓️ AI ทบทวนรายสัปดาห์ ④ ⑦ ⑬ ⑫ · {wk} ถึง {week_end(wk)}\n\n"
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
        it = make(st.state, wk, opts, now, force_plain=tries > WK_TRIES)
        if it["n"] and not it["ai"] and tries <= WK_TRIES:
            it = None                                   # Gemini ไม่ตอบ -> ลองใหม่รอบหน้า
    except Exception:  # noqa
        if tries >= WK_TRIES:
            it = make(st.state, wk, None, now, force_plain=True)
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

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
WK_TEXT_MAX = 20000               # ตัวอักษร รายสัปดาห์ (state ซิงก์ขึ้นชีต · เก็บ 12 สัปดาห์) · เดิม 7000 ตัดข้อความหลายระบบกลางประโยค (23 ธ.ค. 2026)
RP_TEXT_MAX = 40000               # ตัวอักษร รายงาน 🔬 (เก็บ 5 ฉบับ)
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
    import fh05 as F5
    import fhauto as FA
    out = {
        "scan": ("④ ราคาหลุดทั้งตลาด", "api_scan", SC.counted, AR.line_scan, lambda f: "ดีกว่าราคายุติธรรม Pinnacle ≥ 2%"),
        "move": ("⑤ ตามราคาขยับแรง", "api_move", MV.counted, AR.line_move, lambda f: "ตามฝั่งที่ราคาขยับแรง"),
        "flow": ("⑦ ทฤษฎีราคาไหล", "api_flow", FL.counted, FL.line_flow, lambda f: FL.RULE_TH.get(f.get("rule"), f.get("rule"))),
        "trend": ("⑬ ราคาไหลต่อเนื่อง", "api_trend", TR.counted, TR.line_of, lambda f: TR.RULE_TH.get(f.get("rule"), f.get("rule"))),
        "value": ("⑨ Sbobet ดีกว่าราคายุติธรรม Pinnacle", "api_value", VL.counted, VL.line_value, lambda f: "น้ำ Sbobet ≥ ราคายุติธรรม +2%"),
        "value365": ("⑨b Bet365 ดีกว่าราคายุติธรรม Pinnacle", "api_value365", VL.counted, VL.line_value, lambda f: "น้ำ Bet365 ≥ ราคายุติธรรม +2%"),
        "fh": ("⑫ สูงครึ่งแรกอัตโนมัติ", "fh_auto", FA.counted, None,
               lambda f: "สูงครึ่งแรก v3 (ราคาเปิด = ราคาแรกสุด): เส้นไม่ลง + น้ำสูงลด/น้ำต่ำขึ้น + แฮนดิแคปครึ่งแรกน้ำฝั่งต่อลด/ฝั่งรองขึ้น"),
        "fhb": ("⑫b สูงครึ่งแรก ต่อ ≥ 1.5 + สูง ≥ 3.5", "fh_auto", (lambda f: FA.counted(f, "b")), None,
                lambda f: "สูงครึ่งแรก: ราคาปิดเต็มเวลา ทีมต่อ ≥ 1.5 และสูง/ต่ำ ≥ 3.5"),
        "fh05": ("⑭ สูงครึ่งแรก 0.5 ราคาดีกว่ายุติธรรม", "fh05", F5.counted, None,
                 lambda f: f'สูงครึ่งแรก 0.5: ราคาดีสุด ≥ ยุติธรรม +3% (เรตเต็มเวลา {f.get("ftl")})'),
        "fh05u": (F5.SIDES["u"]["name"], "fh05u", F5.counted, None,
                  lambda f: f'ต่ำครึ่งแรก 0.5: ราคาดีสุด ≥ ยุติธรรม +3% (เรตเต็มเวลา {f.get("ftl")})'),
        "fh05p": (F5.SIDES["po"]["name"], "fh05p", F5.counted, None,
                  lambda f: f'สูงครึ่งแรก 0.5: ราคาดีสุด ≥ ยุติธรรม Pinnacle +3% (ตามตาราง ⑭ {f.get("evt")})'),
        "fh05pu": (F5.SIDES["pu"]["name"], "fh05pu", F5.counted, None,
                   lambda f: f'ต่ำครึ่งแรก 0.5: ราคาดีสุด ≥ ยุติธรรม Pinnacle +3% (ตามตาราง ⑭ {f.get("evt")})'),
        "fh1": ("⑫ v1 กฎเดิม (ไม่นับแล้ว)", "fh_auto", (lambda f: FA.counted(f, 1)), None,
                lambda f: "สูงครึ่งแรก v1: เส้นไม่ลง + น้ำสูงลด/น้ำต่ำขึ้น"),
        "fh2": ("⑫ v2 กฎเดิม (ไม่นับแล้ว)", "fh_auto", (lambda f: FA.counted(f, 2)), None,
                lambda f: "สูงครึ่งแรก v2: ราคาเปิด = ราคาแรกที่เห็นใน 12 ชม. · เงื่อนไขเหมือน v3"),
    }
    import shadow as SV
    for k, (nm, sk, src, _) in SV.SETS.items():         # ⑤w ⑤n ⑬n ⑤r ตัวนับคู่ขนาน (23 ธ.ค. 2026)
        if src == "move_rev":                            # ⑤r: ไม้ ⑤ กลับด้าน (SV.src_rows)
            out[k] = (nm, (lambda st, k=k: SV.src_rows(k, st)), (lambda f, k=k: SV.counted(k, f)), AR.line_move,
                      lambda f: "สวนฝั่งที่ราคาขยับแรง")
            continue
        if src == "sharp":                               # ⑧p: บรรทัด/เหตุผลแบบ ⑧
            b = (None, None, None, SH.line_sharp, lambda f: "เจ้าคมขยับก่อน ตลาดยังไม่ตาม · น้ำ ≥ ยุติธรรม Pinnacle")
        else:
            b = out[src]
        out[k] = (nm, sk, (lambda f, k=k: SV.counted(k, f)), b[3], b[4])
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
        return "ต่ำครึ่งแรก" if side == "b" else "สูงครึ่งแรก"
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
            if f.get("kind") == "ouh05":                 # ⑭ ⑭u ครึ่งแรก 0.5 (สูง/ต่ำ)
                import fh05 as F5
                b = F5.bet(f)
            else:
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
        try:                                            # 📐 กำไรคาดหวังจากราคาปิด (closeval · ใช้ได้แม้เรตปิดเปลี่ยน)
            import closeval as CV
            v = CV.value(f, line_fn)
            if v is not None and v[0] is not None:
                r["close_ev"] = round(v[0], 4)
                if v[1] == "step":
                    r["close_steps_for_us"] = v[2]
        except Exception:  # noqa
            pass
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
    try:
        ln = f.get("line") if half else line_fn(f)[1]
    except Exception:  # noqa
        ln = None
    r.update({"_mid": f.get("mid"), "_ko": str(f.get("ko") or ""), "_kind": "fh" if half else f.get("kind"),
              "_side": f.get("side"), "_line": ln, "_nk": f'{f.get("mid")}|{f.get("kind")}|{f.get("side")}'})
    return {k: v for k, v in r.items() if v is not None}


def _rows_flag(key, spec, state, wk, end):
    _, skey, counted, _, _ = spec
    src = skey(state) if callable(skey) else (state.get(skey) or [])
    fl = [f for f in src if counted(f) and wk <= str(f.get("ko", ""))[:10] <= end]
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
            mk = str(m)
            kind = "hdp" if mk.startswith("HDP") else "ou" if mk.startswith("OU") else None
            row.update({"_mid": (r.get("api_auto") or {}).get("mid") or (r.get("ls") or {}).get("mid"),
                        "_ko": ko.strftime("%Y-%m-%d %H:%M"), "_kind": kind,
                        "_side": "a" if mk.endswith(("HOME", "OVER")) else "b",
                        "_line": fe.get("line_c") if kind == "hdp" else fe.get("ou_c") if kind == "ou" else None,
                        "_news": _rec_news(r)})
            out[nm].append({k: v for k, v in row.items() if v is not None})
    return out


def _rec_news(r):
    """ข่าว/บริบทที่แอปเก็บไว้แล้วของระเบียน (🏷️ เหตุผลราคาปิด · 🤖 AI ก่อนเตะ) -> dict สั้น ๆ หรือ None"""
    out = {}
    wc = r.get("why_close") or {}
    if wc.get("cat"):
        out["close_reason"] = wc["cat"]
        if wc.get("summary"):
            out["close_reason_note"] = str(wc["summary"])[:160]
    ai = r.get("ai") or {}
    if ai.get("decision"):
        out["ai_pre_match"] = ai.get("decision") + (f' {ai.get("market")}' if ai.get("market") else "")
        if ai.get("reason"):
            out["ai_reason"] = str(ai["reason"])[:160]
    return out or None


# ------------------------------------------------------------- เหตุผลไม้แพ้ (23 ธ.ค. 2026 เจ้าของขอ: ดูว่าแพ้เพราะอะไร ไม่ใช่ CLV อย่างเดียว)
RP_EV_FETCH = 4                   # วันตารางแข่งที่ปุ่ม 🔬 ดึงเพิ่มได้ต่อครั้ง (ที่เหลือใช้แคช) · เบื้องหลังรายสัปดาห์ไม่ดึงเพิ่ม
CAUSE_RED = "ใบแดงฝั่งเรา"
CAUSE_LATE = "เสียประตูท้ายเกม (นาที 75 ยังไม่แพ้เส้น)"
CAUSE_FLIP = "พลิกครึ่งหลัง (พักครึ่งยังไม่แพ้เส้น)"
CAUSE_BIG = "แพ้ขาด (ห่างเส้นเกิน 1 ลูก)"
CAUSE_NEAR = "แพ้เฉียด (ห่างเส้นไม่เกิน 1 ลูก)"
CAUSE_NONE = "ไม่มีข้อมูลในสนาม"


def _pdt(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None


def _sched(rows, fetch=0):
    """matchId -> แถวตารางแข่ง (สกอร์ครึ่งแรก ใบแดง ใบเหลือง เตะมุม) จากแคชของ livescore · ดึงเพิ่มได้ไม่เกิน fetch วัน"""
    try:
        import apiresult as AR
        import livescore as LS
    except Exception:  # noqa
        return {}
    days = set()
    for r in rows:
        ko = _pdt(r.get("_ko"))
        if ko and r.get("_mid") and r.get("result"):
            days.add(AR._sched_day(ko))
    out = {}
    for d in sorted(days, reverse=True):
        hit = LS._CACHE.get(d)
        ms = hit[1] if hit else None
        if ms is None and fetch > 0:
            fetch -= 1
            try:
                k = LS.active_key()
                if k and not LS.quota_out() and LS.calls_today() < LS.cap(LS.MANUAL_STOP):
                    with LS.priority():
                        ms = LS.fetch_day(d, k)
            except Exception:  # noqa
                ms = None
        for m in ms or []:
            out[str(m.get("matchId"))] = m
    return out


def _pair(m, a, b):
    va, vb = m.get(a), m.get(b)
    if va is None and vb is None:
        return None
    try:
        return [int(va or 0), int(vb or 0)]
    except (TypeError, ValueError):
        return None


def _margin(kind, side, line, sc):
    """ระยะห่างจากเส้นในมุมของฝั่งที่แทง (บวก = ชนะเส้น) · None ถ้าคำนวณไม่ได้"""
    if line is None or not isinstance(sc, list) or len(sc) != 2 or None in sc:
        return None
    hg, ag = sc
    if kind == "hdp":
        return (hg - ag + line) if side == "a" else (ag - hg - line)
    if kind == "ou":
        return (hg + ag - line) if side == "a" else (line - hg - ag)
    if kind == "fh":                              # ⑫ สูงครึ่งแรก: sc = สกอร์ครึ่งแรก
        return hg + ag - line
    return None


def _ctx(r, m, news, e=None):
    """แถวไม้ + แถวตารางแข่ง (+ เหตุการณ์ API-Football e) -> (ctx, tags, สาเหตุหลัก) · tags = ข้อเท็จจริงที่แอปนับเอง"""
    import afevents as AFE
    import livescore as LS
    kind, side, line = r.get("_kind"), r.get("_side"), r.get("_line")
    ctx, tags = {}, []
    if m is not None:
        if LS.ht_ready(m):
            ctx["ht"] = LS.ht(m)
        for k_, a, b in (("red", "homeRed", "awayRed"), ("yellow", "homeYellow", "awayYellow"), ("corner", "homeCorner", "awayCorner")):
            v = _pair(m, a, b)
            if v is not None:
                ctx[k_] = v
    if e:                                                # นาทีประตู/ใบแดง/xG จาก API-Football (24 ธ.ค. 2026)
        if e.get("g") is not None:
            ctx["goals"] = [AFE.mtxt(*g) for g in e["g"]]
            if not ctx.get("ht"):
                ctx["ht"] = AFE.score_at(e, 45)
        if e.get("r") is not None:
            ctx["red"] = [sum(1 for x in e["r"] if x[2] == "h"), sum(1 for x in e["r"] if x[2] == "a")]
            if e["r"]:
                ctx["red_min"] = [AFE.mtxt(*x) for x in e["r"]]
        for k_ in ("xg", "sog", "shots"):
            if e.get(k_):
                ctx[k_] = e[k_]
    mg = _margin(kind, side, line, r.get("score"))
    mh = _margin(kind, side, line, ctx.get("ht")) if kind == "hdp" else None   # สูง/ต่ำ: พักครึ่งเทียบเส้นเต็มเกมไม่มีความหมาย
    red = ctx.get("red") if kind != "fh" else None       # ⑫ ครึ่งแรก: ใบแดงจากตารางเป็นของทั้งเกม ไม่รู้ว่าเกิดครึ่งไหน
    if kind == "fh" and e and e.get("r"):
        if any(x[0] <= 45 for x in e["r"]):
            tags.append("ใบแดงครึ่งแรก")
    m75 = None
    if e and kind in ("hdp", "ou") and mg is not None and mg < 0:
        m75 = _margin(kind, side, line, AFE.score_at(e, AFE.LATE_MIN))
        if m75 is not None:
            ctx["m75_vs_line"] = round(m75, 2)
            if m75 >= 0:
                tags.append(CAUSE_LATE)
    xg = ctx.get("xg")
    if xg and kind == "hdp":
        d_ = (xg[0] - xg[1]) if side == "a" else (xg[1] - xg[0])
        if d_ >= 0.5:
            tags.append("xG ฝั่งเราดีกว่า (แพ้เพราะโชค)")
        elif d_ <= -0.5:
            tags.append("xG ฝั่งเราแย่กว่า (เกมเป็นของอีกฝั่ง)")
    elif xg and kind == "ou" and line is not None:
        tot = xg[0] + xg[1]
        if side == "a" and tot >= line:
            tags.append("xG รวมถึงเส้นแต่ประตูไม่มา")
        elif side == "b" and tot < line:
            tags.append("xG รวมต่ำกว่าเส้นแต่ประตูมา")
    ours = opp = 0
    if red:
        if kind == "hdp":
            ours, opp = (red[0], red[1]) if side == "a" else (red[1], red[0])
            if ours:
                tags.append(CAUSE_RED)
            if opp:
                tags.append("ใบแดงฝั่งตรงข้าม")
        elif sum(red):
            tags.append("มีใบแดงในเกม")
    if mh is not None:
        ctx["ht_vs_line"] = round(mh, 2)
        tags.append("พักครึ่งนำเส้น" if mh > 0 else "พักครึ่งเท่าเส้น" if mh == 0 else "พักครึ่งแพ้เส้นแล้ว")
    if mg is not None:
        ctx["ft_vs_line"] = round(mg, 2)
    ht, ft = ctx.get("ht"), r.get("score")
    if kind == "ou" and ht and isinstance(ft, list) and len(ft) == 2 and None not in ft:
        g1, g2 = sum(ht), sum(ft) - sum(ht)
        ctx["goals_1st_2nd"] = [g1, g2]
        if side == "b" and g2 > g1:
            tags.append("ประตูมาครึ่งหลังมากกว่า")
        if side == "a" and g1 == 0:
            tags.append("ครึ่งแรกไม่มีประตู")
    if r.get("clv") is not None and r["clv"] < 0 or r.get("close_moved") == "สวนเรา":
        tags.append("ราคาปิดสวน/ได้ราคาแย่กว่าปิด")
    nl = news.get(r.get("_nk")) if news else None
    if nl:
        ctx["news_label"] = nl
        tags.append({"news": "⑩ มีข่าวหนุนฝั่งที่ราคาไหล", "none": "⑩ ไม่มีข่าวหนุน"}.get(nl, "⑩ ข่าวไม่ชัด"))
    rn = r.get("_news") or {}
    if rn.get("close_reason"):
        tags.append("🏷️ " + str(rn["close_reason"]))
    if not ctx.get("ht") and not ctx.get("red"):
        cause = CAUSE_NONE
    elif kind == "hdp" and ours:
        cause = CAUSE_RED
    elif m75 is not None and m75 >= 0:
        cause = CAUSE_LATE
    elif mh is not None and mh >= 0 and kind != "fh":
        cause = CAUSE_FLIP
    elif mg is not None and mg < -1:                 # -1.25 ขึ้นไป = เกิน 1 ลูก (23 ธ.ค. 2026: เดิม ≤ -1.5 ทำให้ -1.25 ไปอยู่แพ้เฉียด)
        cause = CAUSE_BIG
    elif mg is not None:
        cause = CAUSE_NEAR
    else:
        cause = CAUSE_NONE
    return ctx, tags, cause


def _news_map(state):
    """"คู่|ตลาด|ฝั่ง" -> ป้าย ⑩ (news/none/unclear) จากที่เปิดอยู่และที่ปิดแล้ว"""
    out = {}
    for k, v in ((state or {}).get("ai_news") or {}).items():
        if v:
            out[k] = v[0]
    for x in (state or {}).get("ai_news_done") or []:
        if x:
            out[str(x[0])] = x[1]
    return out


def _events(rows, fetch=True):
    """เหตุการณ์ API-Football ของทุกไม้ที่มีผล (ไม้แพ้ก่อน) -> {รหัสคู่: ข้อมูล} · ดึงเพิ่มไม่เกิน afevents.EV_CALLS ครั้ง"""
    try:
        import afevents as AFE
        import afodds as AFO
        m2f = AFE.m2f_map()
        rs = sorted((r for r in rows if r.get("profit") is not None and r.get("_mid") is not None), key=lambda r: r["profit"] >= 0)
        fmap = {}
        for r in rs:
            f = AFE.fid_of(r["_mid"], m2f)
            if f:
                fmap.setdefault(str(r["_mid"]), f)
        got = AFE.get(list(fmap.values()), AFO.key() if fetch else None)
        return {mid: got[f] for mid, f in fmap.items() if f in got}
    except Exception:  # noqa
        return {}


def _add_loss(rows, sched, news, evs=None):
    """ใส่ ctx/loss_tags/loss_cause ในไม้แพ้ (profit < 0) · นับป้ายเดียวกันในไม้ชนะไว้เทียบ -> splits ส่วนเพิ่ม"""
    lost, tag_l, tag_w = [], {}, {}
    for r in rows:
        if r.get("profit") is None or r.get("_kind") is None:
            continue
        m = sched.get(str(r.get("_mid"))) if r.get("_mid") is not None else None
        ctx, tags, cause = _ctx(r, m, news, (evs or {}).get(str(r.get("_mid"))))
        if r["profit"] < 0:
            r["loss_cause"] = cause
            if ctx:
                r["ctx"] = ctx
            if tags:
                r["loss_tags"] = tags
            if r.get("_news"):
                r["news"] = r["_news"]
            lost.append(r)
            for t in tags:
                a = tag_l.setdefault(t, [0, 0.0])
                a[0] += 1
                a[1] += r["profit"]
        elif r["profit"] > 0:
            for t in tags:
                tag_w[t] = tag_w.get(t, 0) + 1
    if not lost:
        return {}
    tg = {t: {"losses": v[0], "loss_units": round(v[1], 2), "same_tag_in_wins": tag_w.get(t, 0)}
          for t, v in sorted(tag_l.items(), key=lambda x: -x[1][0])}
    return {"loss_cause": _split(lost, lambda r: r.get("loss_cause")), "loss_tags": tg,
            "loss_with_match_data": [sum(1 for r in lost if r.get("loss_cause") != CAUSE_NONE), len(lost)]}


def _cum(gate_rows, name):
    """แถว 🏁 ของระบบ: ชื่อตรง/ขึ้นต้นด้วยชื่อ · ไม่เจอ = แถวรายตลาดที่ขึ้นต้นด้วยหมายเลขเดียวกัน (⑦ ชื่อใน 🏁 ต่างจากในรายการ)
    หลายแถว (แยกตลาด) -> {ตลาด: สถานะ}"""
    hit = {g: v for g, v in gate_rows.items() if g == name or g.startswith(name + " ")}
    if not hit and name[:1] in "④⑤⑥⑦⑧⑨⑩⑪⑫⑬":
        tok = name.split()[0]
        hit = {g: v for g, v in gate_rows.items() if g.split()[0] == tok and " · " in g}
    if not hit:
        return None
    if len(hit) == 1:
        return next(iter(hit.values()))
    return {g.rsplit(" · ", 1)[1].replace(" (API)", "").strip(): v for g, v in hit.items()}


def _clean(rows):
    return [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]


def _agg(rows):
    done = [r for r in rows if r.get("result")]
    clv = [r["clv"] for r in rows if r.get("clv") is not None]
    out = {"bets": len(rows), "settled": len(done), "W": sum(r["result"] == "W" for r in done),
           "D": sum(r["result"] == "D" for r in done), "L": sum(r["result"] == "L" for r in done),
           "profit": round(sum(r["profit"] for r in done), 2), "roi": round(sum(r["profit"] for r in done) / len(done), 4) if done else None,
           "clv": _calc(clv), "no_result": len(rows) - len(done)}
    ev = [r["close_ev"] for r in rows if r.get("close_ev") is not None]
    if ev:                                              # 📐 รวมไม้ที่ราคาปิดเปลี่ยนเรต (ดูประกอบ)
        out["expected_roi_from_close"] = {"n": len(ev), "mean": round(sum(ev) / len(ev), 4)}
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


def facts(state, wk, now=None, sel=None, history=None, end=None, ev_fetch=0):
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
    built = []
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
        built.append((name, rows))
    allr = [r for _, rows in built for r in rows if r.get("profit") is not None and r["profit"] < 0]
    sched = _sched(allr, ev_fetch) if allr else {}
    evs = _events([r for _, rows in built for r in rows])
    news = _news_map(state)
    for name, rows in built:
        cum = _cum(gate_rows, name)
        sp = _splits(rows)
        try:
            sp.update(_add_loss(rows, sched, news, evs))
        except Exception:  # noqa
            pass
        lost = [r for r in rows if r.get("loss_cause")]
        keep = lost + [r for r in rows if not r.get("loss_cause")]       # ไม้แพ้มาก่อน ไม่ให้ถูกตัดทิ้ง
        keep = sorted(keep[:cap], key=lambda r: r.get("_ko") or r.get("ko") or "")
        out["systems"][name] = {"total": _agg(rows), "splits": sp, "cumulative_test": cum,
                                "rows": _clean(keep), "rows_cut": max(0, len(rows) - cap)}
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
- close_ev / expected_roi_from_close (📐) = กำไรคาดหวังจากราคาปิด: เรตเดิมใช้ CLV · เรตเปลี่ยนใช้ค่าเฉลี่ยจากคลังย้อนหลัง ~17,700 นัดตามจำนวนช่วงที่ขยับเข้า/สวน (close_steps_for_us) · ใช้แยกฝีมือกับดวงได้แม้ไม้ที่เรตเปลี่ยน · ดูประกอบ ไม่ใช่เกณฑ์
- ⑪ direction_hit = AI ทายทิศราคาปิดถูกไหม · ⑩ label = มีข่าวหนุน/ไม่มีข่าว (หน่วย = คู่+ตลาด+ฝั่ง) ไม่มีผลสกอร์
- ระบบวิเคราะห์จากระเบียน (บทสรุป/ระบบหลัก/แหล่งในบทสรุป/กฎกรอบ CLV): clv = CLV ที่ราคาดีสุด, profit = ที่ราคาดีสุด, market = ตลาด/ฝั่งที่ระบบเลือก
- rows_cut = จำนวนไม้ที่ตัดออกจากรายการ (ยังอยู่ใน total/splits)
- cumulative_test = สถานะการทดสอบสะสมตามเกณฑ์ที่ลงทะเบียนไว้ล่วงหน้า · splits = ตัวเลขที่แอปแยกกลุ่มให้แล้ว
- ไม้แพ้ (profit < 0) มีข้อมูลในสนามเพิ่ม: ctx.ht = สกอร์พักครึ่ง (เจ้าบ้าน-เยือน), ctx.red/yellow/corner = ใบแดง/ใบเหลือง/เตะมุม (เจ้าบ้าน-เยือน),
  ctx.ht_vs_line / ft_vs_line = ห่างจากเส้นในมุมฝั่งที่แทง ตอนพักครึ่ง/จบเกม (บวก = ชนะเส้น, -1.5 = แพ้เส้น 1.5 ลูก)
  cumulative_test แยกตลาดได้ (คีย์เป็นชื่อตลาด เช่น แฮนดิแคป และ สูง/ต่ำ) ให้รายงานทุกตลาด
  ctx.goals = นาทีที่ยิงประตูและฝั่ง (เช่น 88'+2 เยือน · ไม่มีช่องนี้ = ไม่รู้นาที ห้ามอ้างนาที) · ctx.red_min = นาทีใบแดง
  ctx.m75_vs_line = ห่างจากเส้นตอนนาที 75 · ctx.xg / sog / shots = xG, ยิงตรงกรอบ, ยิงทั้งหมด (เจ้าบ้าน-เยือน)
  loss_cause = สาเหตุหลักที่แอปจัดให้ตามลำดับ: ใบแดงฝั่งเรา > เสียประตูท้ายเกม (นาที 75 ยังไม่แพ้เส้น) > พลิกครึ่งหลัง > แพ้ขาด (ห่างเส้นเกิน 1 ลูก) > แพ้เฉียด (ไม่เกิน 1 ลูก) (ไม่มีข้อมูล = ไม่มีข้อมูลในสนาม)
  loss_tags = ข้อเท็จจริงทุกข้อของไม้นั้น · news = เหตุผลราคาปิดขยับ (🏷️) และความเห็น AI ก่อนเตะที่แอปเก็บไว้ · ctx.news_label = ป้ายข่าว ⑩
  splits.loss_cause / loss_tags = แอปนับให้แล้ว (same_tag_in_wins = ป้ายเดียวกันเกิดในไม้ชนะกี่ไม้ ไว้เทียบว่าเป็นเหตุจริงหรือเกิดทั่วไป)
  อ้างนาทีได้เฉพาะไม้ที่มี ctx.goals / ctx.red_min · xG สูงแต่แพ้ = โชค ไม่ใช่เหตุผลให้แก้ระบบ

สิ่งที่ต้องทำ:
1. ไม้แพ้แพ้เพราะอะไร (หัวข้อหลัก): ใช้ loss_cause, loss_tags, ctx, news ของแต่ละไม้ แบ่งเป็น 3 กลุ่ม พร้อมจำนวนไม้และหน่วยที่เสีย
   ก. เหตุในสนามที่ควบคุมไม่ได้: ใบแดงฝั่งเรา, เสียประตูท้ายเกมทั้งที่นาที 75 ยังไม่แพ้เส้น, พลิกครึ่งหลังทั้งที่พักครึ่งยังไม่แพ้เส้น, xG ฝั่งเราดีกว่าแต่แพ้, แพ้เฉียดห่างเส้นไม่เกิน 1 ลูก = เป็นเรื่องปกติ ไม่ต้องแก้ระบบ
   ข. อ่านเกมผิด: แพ้ขาดตั้งแต่ครึ่งแรกโดยไม่มีใบแดง, ข่าว/ตัวจริง/เหตุผลราคาปิดชี้ไปฝั่งตรงข้าม = เหตุผลที่เลือกฝั่งอาจผิด
   ค. เข้าราคาช้า/ราคาแย่: CLV ติดลบหรือราคาปิดสวน
   ไม้หนึ่งอยู่ได้หลายกลุ่ม ให้บอกว่ากลุ่มไหนเด่น และเทียบกับ same_tag_in_wins ก่อนสรุปว่าป้ายไหนเป็นสาเหตุจริง
   ยกตัวอย่างคู่จริง 2-3 คู่ต่อระบบ พร้อมสกอร์พักครึ่ง/จบ และข้อเท็จจริงที่มี
2. แยก "ฝีมือ" ออกจาก "ดวง": ชนะเพราะ CLV ดีจริง vs ชนะทั้งที่ CLV ติดลบ และกลับกัน (ใช้ประกอบ ไม่ใช่ข้อเดียวที่ตัดสิน)
3. รูปแบบอื่นในข้อมูล: กฎย่อย ตลาด ระดับน้ำ ทิศราคาปิด จำนวนช่วงที่ไหล ลีก เวลาเตะ ขนาดเรต
4. บอกขนาดตัวอย่างทุกครั้ง · กลุ่มที่มีน้อยกว่า 10 ไม้ให้เขียนว่า "ตัวอย่างน้อย ยังสรุปไม่ได้"
5. สรุปว่าแต่ละระบบช่วงนี้ดี/แย่เพราะอะไร และอยู่ตรงไหนของการทดสอบสะสม
6. ข้อสังเกตที่ควรจับตา ให้เขียนเป็น "สมมติฐาน" ที่ต้องทดสอบล่วงหน้าแยกต่างหากเท่านั้น

กติกา:
- ใช้ตัวเลขจาก splits/total ก่อน ถ้านับเองจาก rows ให้เขียนว่า "(นับจากรายการ)" · ห้ามเดาข้อมูลที่ไม่มี
- ห้ามแนะนำให้เปลี่ยนกฎหรือเกณฑ์ผ่านของระบบที่กำลังทดสอบ · ห้ามแนะนำให้แทงคู่ไหน
- ไม่ต้องเขียนเรื่องไม้กระดาษ/ยังไม่มีระบบผ่านเกณฑ์ (เจ้าของสั่ง 24 ธ.ค. 2026)
- ระบบที่ไม่มีไม้ในสัปดาห์นี้ ให้เขียนบรรทัดเดียวว่าไม่มีไม้
- ภาษาไทย ไม่เกิน {words} คำ ข้อความธรรมดา ใช้หัวข้อ:
  📊 ภาพรวม / หัวข้อละระบบตามชื่อในข้อมูล (เริ่มด้วย "ไม้แพ้แพ้เพราะอะไร") / 🧪 สมมติฐานที่ควรทดสอบ / ⚠️ ข้อควรระวัง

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
        lc = s["splits"].get("loss_cause") or {}
        if lc:
            L.append("   ไม้แพ้แพ้เพราะ: " + " · ".join(f'{k} {v["bets"]} ไม้ ({v["profit"]:+.2f})' for k, v in lc.items()))
    return "\n".join(x for x in L if x)


PART_NOTE = """
หมายเหตุสำคัญ: นี่คือส่วนที่ {i} จาก {n} ของรายงานหลายระบบ (แอปส่งให้วิเคราะห์ทีละระบบเพื่อให้ครบทุกระบบ)
เขียนเฉพาะหัวข้อของระบบนี้ เริ่มบรรทัดแรกด้วยชื่อระบบ แล้วตามด้วยเนื้อหาข้อ 1-6 ของระบบนี้ (สมมติฐานใส่ท้ายหัวข้อของระบบนี้)
ไม่ต้องเขียน 📊 ภาพรวม และ ⚠️ ข้อควรระวัง (แอปใส่ให้เอง) · ระบบอื่นที่เลือกพร้อมกัน (ไว้เทียบเท่านั้น): {others}
"""
RP_ONE_CALL = 2                   # เลือกไม่เกินเท่านี้ = AI ครั้งเดียว · มากกว่า = AI ทีละระบบ (23 ธ.ค. 2026: เลือกหลายระบบแล้วรายงานไม่ครบ)
RP_PART_WORDS = 900


def _prompt(f):
    names = list(f["systems"])
    pt = f.get("_part")
    words = RP_PART_WORDS if pt else min(1800, 600 + 150 * len(names))
    data = {k: v for k, v in f.items() if not k.startswith("_")}
    txt = PROMPT.format(week=f["week"], k=len(names), names=", ".join(names), words=words, data=json.dumps(data, ensure_ascii=False))
    if pt:
        txt = txt.replace("\nข้อมูล:\n", PART_NOTE.format(**pt) + "\nข้อมูล:\n", 1)
    return txt


def _overview(f):
    """📊 ภาพรวมจากตัวเลขของแอป (โหมดทีละระบบ)"""
    L = ["📊 ภาพรวม (ตัวเลขจากแอป)"]
    for name, s in f["systems"].items():
        t = s["total"]
        if not t["bets"]:
            L.append(f"· {name}: ไม่มีไม้")
            continue
        x = f'· {name}: {t["bets"]} ไม้'
        if t["settled"]:
            x += f' · ได้ {t["W"]} เสมอ {t["D"]} เสีย {t["L"]} · กำไร {t["profit"]:+.2f} หน่วย'
        if t["clv"]["n"]:
            x += f' · CLV {_pct(t["clv"]["mean"])} ({t["clv"]["n"]} ไม้' + (f', z {t["clv"]["z"]:+.1f}' if t["clv"]["z"] is not None else "") + ")"
        cum = s.get("cumulative_test") or {}
        if cum.get("status"):
            x += f' · สะสม {cum["status"]} {cum.get("n")}/{cum.get("need")}'
        elif cum:
            x += " · สะสม " + " / ".join(f'{k} {v.get("status")} {v.get("n")}/{v.get("need")}' for k, v in cum.items() if isinstance(v, dict))
        L.append(x)
    return "\n".join(L)


def ai_text(f, opts, step=None):
    """-> (ข้อความ, โมเดล, ข้อผิดพลาดบางส่วน) · ≤ RP_ONE_CALL ระบบ = ครั้งเดียว · มากกว่า = ทีละระบบแล้วต่อกัน
    ทุกส่วนผิดพลาด -> RuntimeError"""
    step = step or (lambda *a: None)
    names = list(f["systems"])
    if len(names) <= RP_ONE_CALL:
        t, m = gemini_text(f, opts)
        return t, m, None
    parts, errs, model, good = [], [], None, 0
    with_bets = [n for n in names if f["systems"][n]["total"]["bets"]]
    for i, nm in enumerate(names, 1):
        sub = dict(f, systems={nm: f["systems"][nm]})
        if not f["systems"][nm]["total"]["bets"]:
            parts.append(f"{nm}\nไม่มีไม้ในช่วงนี้")
            continue
        step("ai", f"AI กำลังวิเคราะห์ระบบที่ {with_bets.index(nm) + 1}/{len(with_bets)}: {nm}")
        sub["_part"] = {"i": i, "n": len(names), "others": ", ".join(x for x in names if x != nm)}
        try:
            t, model = gemini_text(sub, opts)
            parts.append(t.strip())
            good += 1
        except Exception as e:  # noqa
            errs.append(f"{nm}: {str(e)[:120]}")
            body = "\n".join(x for x in plain(sub).split("\n")[1:] if not x.startswith("🧻"))
            parts.append(f"{nm}\n⚠️ AI ไม่สำเร็จ ใช้ตารางแทน\n{body}")
    if not good:
        raise RuntimeError("AI ไม่สำเร็จทุกระบบ: " + " | ".join(errs)[:280])
    tail = "⚠️ ข้อควรระวัง\n" + \
        "ข้อสังเกตทั้งหมดเป็นสมมติฐานที่ต้องลงทะเบียนทดสอบล่วงหน้าแยกต่างหาก ห้ามเปลี่ยนกฎหรือเกณฑ์ของระบบที่กำลังทดสอบ"
    sep = "\n\n" + "─" * 12 + "\n\n"
    return _overview(f) + sep + sep.join(parts) + sep + tail, model, ("; ".join(errs) if errs else None)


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
                        {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": cfg}, tries=2,
                        retry_timeout=False)          # หมดเวลา = คิดเงินแล้ว ไม่ยิงซ้ำ (24 ธ.ค. 2026)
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
    return text, model


def _cap(text, n):
    """ตัดที่ท้ายย่อหน้าก่อนถึง n ตัวอักษร + บอกว่าตัด"""
    if not text or len(text) <= n:
        return text
    cut = text.rfind("\n", 0, n - 60)
    return text[:cut if cut > n // 2 else n - 60].rstrip() + "\n\n…(ข้อความยาวเกิน ตัดส่วนท้ายออก)"


def make(state, wk, opts, now=None, force_plain=False, sel=None, history=None):
    """-> {"at", "ai", "model", "text", "plain", "partial", "n", "sys"}"""
    now = now or _now()
    f = facts(state, wk, now, sel, history)
    txt, ai, model = None, False, None
    n = sum(s["total"]["bets"] for s in f["systems"].values())
    if n and not force_plain and (opts or {}).get("api_key"):
        with q.gem_tag("🗓️ ทบทวนรายสัปดาห์"):
            txt, model, _ = ai_text(f, opts)
        ai = bool(txt)
    return {"at": f["made"], "ai": ai, "model": model if ai else None, "text": _cap(txt, WK_TEXT_MAX) or "", "plain": plain(f)[:WK_TEXT_MAX],
            "partial": now.strftime("%Y-%m-%d") <= week_end(wk), "n": n, "sys": list(f["systems"])}


# ----------------------------------------------------------------------------- 🔬 วิเคราะห์ตามสั่ง (22 ธ.ค. 2026 เจ้าของขอ: เลือกระบบกี่อันก็ได้ ให้ AI วิเคราะห์ แล้วส่ง Telegram/อีเมล)
RP_KEEP = 2                       # รายงานล่าสุดที่เก็บใน state["ai_reports"] (1 ม.ค. 2027: 5 -> 2 ลดขนาด state ที่ส่งขึ้นชีต)
RP_FROM = "2026-12-14"            # ช่วง "ทั้งหมด" เริ่มวันนี้ (ยุคราคา API)
_MAIL = globals().get("_MAIL") or {}


def report(state, start, end, opts, sel, history=None, now=None, force_plain=False, on_step=None):
    """-> {"at", "from", "to", "sys", "ai", "model", "text", "plain", "n"}
    on_step(ขั้น, ข้อความ): "data" กำลังดึงข้อมูล · "ai" ส่งให้ AI · "sum" สรุปผล (หน้าเว็บใช้แสดงสถานะ)"""
    step = on_step or (lambda *a: None)
    now = now or _now()
    step("data", f"กำลังดึงข้อมูล {len(sel or [])} ระบบ ({start} ถึง {end})")
    f = facts(state, start, now, sel, history, end=end, ev_fetch=RP_EV_FETCH)
    n = sum(s["total"]["bets"] for s in f["systems"].values())
    txt, model, err = None, None, None
    if n and not force_plain and (opts or {}).get("api_key"):
        step("ai", f"ส่งข้อมูล {n} ไม้ ({len(json.dumps(f, ensure_ascii=False)) // 1000} พันตัวอักษร) ให้ AI กำลังวิเคราะห์")
        try:
            with q.gem_tag("🔬 วิเคราะห์ตามสั่ง"):
                txt, model, part_err = ai_text(f, opts, step)
            if not txt:
                err = "Gemini ตอบกลับว่าง"
            elif part_err:
                err = "AI ไม่สำเร็จบางระบบ (ใช้ตารางแทนเฉพาะระบบนั้น): " + part_err
        except Exception as e:  # noqa
            err = str(e)[:300]
    elif n and not (opts or {}).get("api_key") and not force_plain:
        err = "ไม่มี Gemini API key"
    step("sum", "กำลังสรุปผล" + (" (AI ไม่สำเร็จ ใช้ตารางแทน)" if err else "" if txt else " (ไม่มีไม้ ใช้ตาราง)"))
    return {"at": f["made"], "from": start, "to": end, "sys": list(f["systems"]), "ai": bool(txt), "model": model if txt else None,
            "text": _cap(txt, RP_TEXT_MAX) or "", "plain": plain(f)[:WK_TEXT_MAX], "n": n, "err": err}


def put_report(state, it):
    rs = [it] + list(state.get("ai_reports") or [])
    state["ai_reports"] = rs[:RP_KEEP]


def del_reports(state, idx=None):
    """ลบผล 🔬 ตามลำดับที่เลือก (None = ลบทั้งหมด) -> จำนวนที่ลบ · ai_reports เขียนจากหน้าเว็บเท่านั้น ลบแล้วไม่ถูกเติมกลับ"""
    rs = list(state.get("ai_reports") or [])
    keep = [] if idx is None else [r for j, r in enumerate(rs) if j not in set(idx)]
    state["ai_reports"] = keep
    return len(rs) - len(keep)


def _tg_text(title, rng, sysn, body, err=None, has_text=True):
    """หัวข้อรายงานสำหรับ Telegram (24 ธ.ค. 2026 เจ้าของ: แยกส่วนให้ชัด) · เนื้อหา markdown -> ข้อความล้วน"""
    import telebot as TB
    head = [title, TB.LINE, f"📅 {rng}"] + ([f"🧩 ระบบ: {' · '.join(sysn)}"] if sysn else [])
    if err:
        head.append(f"⚠️ {err[:300]}" if has_text else f"⚠️ AI ไม่สำเร็จ ({err[:200]}) · ส่งสรุปแบบตารางแทน")
    return "\n".join(head + [TB.LINE, ""]) + TB.plain_md(body)


def _body(it):
    return _tg_text("🔬 AI วิเคราะห์ระบบที่เลือก", f'{it["from"]} ถึง {it["to"]} · {it["n"]} ไม้', it.get("sys") or [],
                    it.get("text") or it.get("plain") or "", it.get("err"), bool(it.get("text")))


def _chunks(msg, n):
    """แบ่งข้อความที่ขึ้นบรรทัดใหม่ (ไม่ตัดกลางประโยค) ชิ้นละไม่เกิน n ตัวอักษร"""
    out, cur = [], ""
    for line in msg.split("\n"):
        while len(line) > n:
            if cur:
                out.append(cur)
                cur = ""
            out.append(line[:n])
            line = line[n:]
        if len(cur) + len(line) + 1 > n:
            out.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        out.append(cur)
    return [x for x in out if x.strip()]


def send_telegram(it):
    """-> (ส่งได้กี่แชท, ข้อความผิดพลาด)"""
    import telebot as TB
    if not TB.ready():
        return 0, "ยังไม่ได้ตั้งค่าบอท Telegram"
    msg, ok = _body(it), 0
    for part in _chunks(msg, 3900):
        ok = TB.send(part)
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
        msg = _tg_text("🗓️ AI ทบทวนรายสัปดาห์", f"{wk} ถึง {week_end(wk)}", it.get("sys") or [],
                       it.get("text") or it.get("plain") or "")
        for part in _chunks(msg, 3900):
            TB.send(part)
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

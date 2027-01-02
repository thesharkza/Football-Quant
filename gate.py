"""ระบบที่ผ่านเกณฑ์ + โหมดไม้กระดาษ (เริ่ม 19 ธ.ค. 2026 · ผู้ใช้สั่ง "ทำตามนี้เลย")
ที่มา: ไม้ของระบบวิเคราะห์ทุกตัวยังไม่ชนะราคาปิด (ระบบหลัก 857 ไม้ CLV ที่ราคาดีสุด −0.85% z −4.1)
-> ทุกระบบเป็น "ไม้กระดาษ" (เก็บข้อมูลต่อ ไม่แนะนำลงเงินจริง) จนกว่าจะมีระบบผ่านเกณฑ์ที่เขียนไว้ล่วงหน้า

เกณฑ์ (เขียนไว้ก่อนเริ่มนับ 19 ธ.ค. 2026 ห้ามขยับ):
- ระบบวิเคราะห์ที่ยังไม่มีเกณฑ์ของตัวเอง (ทุกระบบในบทสรุป + ระบบหลักจากข้อมูล API): นับไปข้างหน้าตั้งแต่ GATE_FROM
  เฉพาะไม้ที่วัด CLV ที่ราคาดีสุดได้ (clv_best ของตลาด/ฝั่งเดียวกับระบบ) · ผ่านเมื่อครบ GATE_NEED ไม้ และ CLV เฉลี่ย ≥ GATE_CLV และ z ≥ GATE_Z
  ครบแล้วไม่ถึง = ไม่ผ่าน · ตัวเลขย้อนหลังทั้งหมดแสดงไว้ดูประกอบ ไม่ใช้ตัดสิน
- ระบบที่มีเกณฑ์ของตัวเองอยู่แล้ว ใช้เกณฑ์เดิม: บทสรุป (verdict.stats), AI (askai.stats), ④ ⑤ ⑦ (CLV ≥ +1.0% z ≥ 2 ตามจำนวนของแต่ละอัน)
- ไม่มีระบบไหนผ่าน -> โหมดไม้กระดาษ (ป้ายเตือนบนบทสรุปทุกใบ) · มีระบบผ่าน -> บอกว่าระบบไหนผ่าน ให้ใช้ไม้ของระบบนั้น"""

from pmark import pm as _pm
import math
import statistics as _st

import football_quant_v58 as q

GATE_VER = 1
GATE_FROM = "2026-12-19 00:00"
GATE_NEED = 60
GATE_CLV = 0.010
GATE_Z = 2.0
LT_STEP = 100    # ด่านผลจริงระยะยาว (30 ธ.ค. 2026 เจ้าของเลือก · ลงทะเบียนก่อนมีระบบผ่าน ห้ามแก้)
LT_Z = -2.0      # ทุก 100 ไม้หลังผ่าน: z กำไรจริง ≤ −2 -> ⛔ หยุดใช้
LT_NEED = 1000   # ครบ 1,000 ไม้หลังผ่าน: ROI > 0 -> ✅ ยืนยันระยะยาว · ไม่ถึง -> ⛔
SKIP_SRC = ("AI วิเคราะห์", "กรอบเขียวไม่มี ⚠️ ไม้เหมือนกัน", "กรอบเหลือง ⚠️ ทุกระบบ ไม้เหมือนกัน (สวน)", "กรอบเหลือง ✅ 1 เสียง (ตาม ✅)", "กรอบเขียว ⚠️ 1 เสียง (สวน ⚠️)", "กรอบ 🧭 ระบบหลัก ✅ (ตาม)", "กรอบ 🧭 ระบบหลัก ⚠️ (สวน)")   # มีแถวของตัวเอง (เกณฑ์ askai / greenflow)
STATE = globals().get("STATE") or {}   # app ตั้งค่าทุกครั้งที่รันหน้า: {"passed": [...], "n_sys": int}


def _calc(xs):
    n = len(xs)
    if not n:
        return 0, None, None
    m = sum(xs) / n
    sd = _st.pstdev(xs) if n > 1 else 0
    return n, m, (m / (sd / math.sqrt(n)) if sd else None)


def clv_best(r, m):
    """CLV ที่ราคาดีสุดของไม้ m ในระเบียนนี้ (ตลาด/ฝั่งเดียวกับที่มีราคาปิด) หรือ None"""
    if not m:
        return None
    pm = (r.get("pick") or {}).get("market")
    c = None
    if m == pm:
        c = r.get("clv") or {}
        if q.clv_suspect(r):
            return None
    else:
        a = r.get("clv_alt") or {}
        if a.get("m") == m:
            c = a
    if not c or c.get("clv") is None:
        return None
    v = c.get("clv_best", c.get("clv"))
    return float(v) if v is not None else None


def _status(n, mean, z):
    if n < GATE_NEED:
        return "wait"
    return "pass" if (mean is not None and mean >= GATE_CLV and z is not None and z >= GATE_Z) else "fail"


def _sys_calc(history):
    """ระบบวิเคราะห์ทุกตัวในบทสรุป + ระบบหลักจากข้อมูล API -> {ชื่อ: {"fwd": [...], "all": [...]}}"""
    import verdict as V
    out = {}
    for r in history:
        if r.get("status") not in ("pending", "settled") or not (r.get("clv") or r.get("clv_alt")):
            continue
        fwd = str(r.get("created") or "") >= GATE_FROM
        try:
            d = V.decide(r)
        except Exception:  # noqa
            continue
        seen = set()
        for s in d.get("sources") or []:
            nm = s.get("name")
            if not nm or nm in seen or nm in SKIP_SRC or not s.get("m"):
                continue
            seen.add(nm)
            v = clv_best(r, s["m"])
            if v is None:
                continue
            a = out.setdefault(nm, {"fwd": [], "all": []})
            a["all"].append(v)
            if fwd:
                a["fwd"].append(v)
        if r.get("src") == "api" and not (r.get("pick") or {}).get("skip"):
            v = clv_best(r, (r.get("pick") or {}).get("market"))
            if v is not None:
                a = out.setdefault("ระบบหลัก · วิเคราะห์จาก API", {"fwd": [], "all": []})
                a["all"].append(v)
                if fwd:
                    a["fwd"].append(v)
    return out


def _gen_bet(f):
    """ไม้ราคา (hdp/ou) -> (halves, กำไร) หรือ None · เรต = f["line"] หรือ f["to"][0] (⑤)"""
    import apiresult as AR
    if f.get("kind") == "x12":                          # ④x 1X2 ไม่มีเรต
        try:
            return AR.bet(f, ("x12", None))
        except Exception:  # noqa
            return None
    L = f.get("line") if f.get("line") is not None else (f.get("to") or [None])[0]
    if L is None or f.get("kind") not in ("hdp", "ou", "hdph", "ouh", "o05"):
        return None
    try:
        return AR.bet(f, (f["kind"], L))
    except Exception:  # noqa
        return None


def _clv_of(f):
    c = f.get("close")
    return c.get("clv") if isinstance(c, dict) else f.get("clv")


def res_of(rows, bet=None):
    """ผลจริง (แพ้ชนะ) ของไม้ทั้งหมดที่จบแล้ว -> {"n", "w", "d", "l", "profit", "roi", "z"} หรือ None"""
    bet = bet or _gen_bet
    ps, w, d, l_ = [], 0, 0, 0
    for f in rows or []:
        b = bet(f)
        if not b:
            continue
        hv, p = b
        r = sum(hv) / len(hv)
        ps.append(p)
        w += r > 0
        d += r == 0
        l_ += r < 0
    if not ps:
        return None
    n, m, z = _calc(ps)
    return {"n": n, "w": w, "d": d, "l": l_, "profit": sum(ps), "roi": m, "z": z}


def long_term(rows, need, bet=None, judged=None):
    """ด่านระยะยาว (ใช้เมื่อผ่านเกณฑ์แล้วเท่านั้น): จุดผ่าน = ไม้ที่ need ที่ใช้ตัดสิน (เรียงตามเวลา)
    ไม้หลังจุดผ่านที่มีผล ตรวจทุก LT_STEP ไม้: z กำไร ≤ LT_Z -> stop · ครบ LT_NEED: ROI > 0 -> ok ไม่ถึง -> stop
    -> {"n", "profit", "roi", "z", "st": "run"/"ok"/"stop", "at"} หรือ None"""
    bet = bet or _gen_bet
    judged = judged or (lambda f: _clv_of(f) is not None)
    rs = sorted(rows or [], key=lambda f: str(f.get("at") or f.get("ko") or ""))
    k = 0
    for i, f in enumerate(rs):
        if judged(f):
            k += 1
            if k >= need:
                break
    if k < need:
        return None
    ps = [b[1] for b in (bet(f) for f in rs[i + 1:]) if b]
    st, at = "run", None
    for c in range(LT_STEP, len(ps) + 1, LT_STEP):
        _, m, z = _calc(ps[:c])
        if z is not None and z <= LT_Z:
            st, at = "stop", c
            break
        if c >= LT_NEED:
            st, at = ("ok" if m > 0 else "stop"), c
            break
    n, m, z = _calc(ps)
    return {"n": n, "profit": sum(ps), "roi": m, "z": z, "st": st, "at": at}


def _finish(x):
    """เติมผลจริง + ด่านระยะยาวให้แถว 🏁 แล้วลบคีย์ภายใน"""
    rows, bet, jd = x.pop("_rows", None), x.pop("_bet", None), x.pop("_judged", None)
    if rows is None:
        return x
    x["res"] = res_of(rows, bet)
    if x["status"] == "pass":
        lt = long_term(rows, x["need"], bet, jd)
        x["lt"] = lt
        if lt and lt["st"] == "stop":
            x["status"] = "stop"
    return x


def systems(history):
    return q._hist_memo("gate_sys", history, lambda: _sys_calc(history), (GATE_VER, 1))


# 🗄️ ระบบไหลราคาที่เลิกใช้ (เจ้าของสั่ง 1 ม.ค. 2027 "merge แล้วเริ่มทำเลยครับ" หลังข้อมูลชี้ว่าทายทิศจากการไหลของราคาไม่มีข้อได้เปรียบ:
#  ⑤ −3.3% และ ⑤r ฝั่งตรงข้ามก็ −4.9% · ⑮ 16 ชุดติดลบทุกชุด) · ยังนับเบื้องหลัง (ตัวกรอง ⑤p ⑦p ⑧p ⑬p อ่านไม้จากระบบพวกนี้)
#  · ตาราง 🏁 แยกไปไว้ใน expander "ระบบที่เลิกใช้" · เกณฑ์ไม่เปลี่ยน · ⑮ หยุดสร้างไม้ใหม่ (perbook.PB_STOP)
RETIRED = {"⑤", "⑤n", "⑤w", "⑤r", "⑦", "⑧", "⑬", "⑬n", "⑮"}
# 🗄️ ระบบที่ไม่มีวันได้ไม้ใหม่ (เจ้าของสั่ง 1 ม.ค. 2027 "ทำทั้ง 4 ข้อเลยครับ"): ⑨ ⑨b หยุดนับ 23 ธ.ค. · ⑩ อ่านไม้ ⑤/⑧ และงาน Gemini ปิด ·
#  ⑪ ใช้คิว ⚡ ที่ปิดไปกับโหมดการ์ด · ⑭ ⑭p 6 วัน 0 ไม้ (ราคาฝั่งสูงไม่เคยได้เปรียบถึง 3%) · แถว "ระบบวิเคราะห์" ทั้งหมดเมื่อปิดโหมดการ์ด
#  · ย้ายไป expander เดียวกัน · ยังนับตามเดิม (ถ้ามีไม้) · เกณฑ์ไม่เปลี่ยน
STOPPED = {"⑨", "⑨b", "⑩", "⑪", "⑭", "⑭p"}


def retire_of(x, card_off=True):
    """-> "flow" (ระบบไหลราคาที่เลิกใช้) / "card" (ระบบวิเคราะห์ในโหมดการ์ดที่ปิดแล้ว) / "stop" (ไม่มีไม้ใหม่) / "" (ตารางหลัก)"""
    t = str(x.get("name", "")).split(" ")[0]
    if t in RETIRED:
        return "flow"
    if card_off and x.get("kind") == "ระบบวิเคราะห์":
        return "card"
    return "stop" if t in STOPPED else ""


def table(history, state):
    """-> [{"name", "kind", "crit", "n", "need", "mean", "z", "status", "ref"}] เรียงผ่าน > รอ > ไม่ผ่าน"""
    rows = []
    for nm, a in systems(history).items():
        n, m, z = _calc(a["fwd"])
        na, ma, za = _calc(a["all"])
        rows.append({"name": nm, "kind": "ระบบวิเคราะห์", "crit": f"≥{GATE_NEED} ไม้ · CLV ราคาดีสุด ≥ {GATE_CLV:+.1%} · z ≥ {GATE_Z:g}",
                     "n": n, "need": GATE_NEED, "mean": m, "z": z, "status": _status(n, m, z),
                     "ref": f"ย้อนหลัง {na} ไม้ · {ma:+.2%} · z {za:+.1f}" if na and ma is not None and za is not None else
                            (f"ย้อนหลัง {na} ไม้" if na else "")})
    try:                                               # บทสรุป: เกณฑ์เดิมของ verdict.py
        import verdict as V
        vs = V.stats(history)
        F, cf = vs["fwd"], vs["clv_fwd"]
        rows.append({"name": "📌 บทสรุป (เกณฑ์ของตัวเอง)", "kind": "ระบบวิเคราะห์",
                     "crit": f"≥{V.VERD_NEED} ไม้ · กำไร > 0 · CLV > 0", "n": F["n"], "need": V.VERD_NEED, "mean": cf[1], "z": None,
                     "status": {"pending": "wait"}.get(vs["verdict"], vs["verdict"]),
                     "ref": f'กำไร {_pm(F["profit"], 1)} หน่วย' + (f" · CLV {cf[0]} ไม้" if cf[0] else "")})
    except Exception:  # noqa
        pass
    try:                                               # กรอบ 🧭 CLV อัตโนมัติ 2 กฎ (greenflow.py · นับตั้งแต่เวลาของแต่ละกฎ)
        import greenflow as GF
        gs = GF.stats(history)
        for k, ru in GF.RULES.items():
            g = gs[k]
            rows.append({"name": ru["name"], "kind": "ระบบวิเคราะห์",
                         "crit": f"≥{GF.GF_NEED} ไม้ · CLV ราคาดีสุด ≥ {GF.GF_CLV:+.1%} · z ≥ {GF.GF_Z:g}", "n": g["n"], "need": GF.GF_NEED,
                         "mean": g["mean"], "z": g["z"], "status": _status(g["n"], g["mean"], g["z"]),
                         "ref": ru["ref"] + (f' · ไปข้างหน้า กำไร {_pm(g["profit"], 1)} หน่วย ({g["settled"]} ไม้)' if g["settled"] else "")})
    except Exception:  # noqa
        pass
    try:                                               # AI: เกณฑ์เดิมของ askai.py
        import askai as AI
        s = AI.stats(history)
        S, c = s["own"], s["clv"]
        rows.append({"name": "🤖 AI วิเคราะห์ (ไม้ที่ AI แทง)", "kind": "ระบบวิเคราะห์", "crit": f"≥{AI.AI_NEED} ไม้ · กำไร > 0 · CLV > 0",
                     "n": S["n"], "need": AI.AI_NEED, "mean": c[1], "z": None,
                     "status": "pass" if s["pass"] else ("wait" if S["n"] < AI.AI_NEED else "fail"),
                     "ref": f'กำไร {_pm(S["profit"], 1)} หน่วย · รอผล {s["pending"]}'})
    except Exception:  # noqa
        pass
    api = []
    try:
        import apiscan as SC
        r = SC.stats(state.get("api_scan") or [])
        try:                                           # 29 ธ.ค. 2026: ดูประกอบ แยกไม้ที่ Pinnacle ขยับจริง
            _n, _m, _z = SC.mzn(SC.pin_split(r["rows"])[0][2])
            if _n:
                r = dict(r, ref=f"Pinnacle ขยับจริง {_n} ไม้ · CLV {_m:+.2%}" + (f" · z {_z:+.1f}" if _z is not None else ""))
        except Exception:  # noqa
            pass
        api.append(("④ ราคาหลุดทั้งตลาด (API)", SC.AS_NEED, r))
    except Exception:  # noqa
        pass
    try:                                               # ④h ราคาหลุดครึ่งแรก (31 ธ.ค. 2026 · ตัวนับแยก)
        import apiscan as SC
        api.append(("④h ราคาหลุดครึ่งแรก (API)", SC.AS_NEED, SC.stats(state.get("api_scan_h") or [], half=True)))
        api.append(("④x ราคาหลุดตลาด 1X2 (API)", SC.AS_NEED, SC.stats(state.get("api_scan_x") or [], x=True)))
        api.append(("④o ราคาหลุดครึ่งแรก 0.5 (API)", SC.AS_NEED, SC.stats(state.get("api_scan_o") or [], o=True)))
    except Exception:  # noqa
        pass
    try:
        import apimove as MV
        r = MV.stats(state.get("api_move") or [])
        api.append(("⑤ ตามราคาขยับแรง (API)", MV.MV_NEED, r))
    except Exception:  # noqa
        pass
    try:
        import apiflow as FL
        r = FL.stats(state.get("api_flow") or [])
        api.append(("⑦ ราคาไหล · แฮนดิแคป (API)", FL.FL_NEED, r["hdp"]))
        api.append(("⑦ ราคาไหล · สูง/ต่ำ (API)", FL.FL_NEED, r["ou"]))
    except Exception:  # noqa
        pass
    try:
        import apitrend as TR
        r = TR.stats(state.get("api_trend") or [])
        api.append(("⑬ ราคาไหลต่อเนื่อง · แฮนดิแคป (API)", TR.TR_NEED, r["hdp"]))
        api.append(("⑬ ราคาไหลต่อเนื่อง · สูง/ต่ำ (API)", TR.TR_NEED, r["ou"]))
    except Exception:  # noqa
        pass
    try:                                                   # ⑤w ⑤n ⑬n ตัวนับคู่ขนาน กรองระดับน้ำ (23 ธ.ค. 2026)
        import shadow as SV
        api.extend(SV.gate_rows(state))
    except Exception:  # noqa
        pass
    try:
        import apisharp as SH
        r = SH.stats(state.get("api_sharp") or [])
        for b in SH.SH_BOOKS:
            api.append((f"⑧ เจ้าคมนำตลาด · {SH.SH_BOOKS[b]} (API)", SH.SH_NEED, r[b]))
    except Exception:  # noqa
        pass
    try:
        import apivalue as VL
        api.append(("⑨ Sbobet ดีกว่าราคายุติธรรม Pinnacle (API)", VL.VAL_NEED, VL.stats(state.get("api_value") or [])))
        api.append(("⑨b Bet365 ดีกว่าราคายุติธรรม Pinnacle (API)", VL.VAL_NEED, VL.stats(state.get("api_value365") or [], "Bet365")))
    except Exception:  # noqa
        pass
    try:
        import aiauto as AIA
        r = AIA.stats(state)
        api.append(("⑩ ราคาขยับ + มีข่าวหนุน (API + Gemini)", AIA.AIN_NEED, r["news"]))
        api.append(("⑩ ราคาขยับ + ไม่มีข่าว (API + Gemini)", AIA.AIN_NEED, r["none"]))
    except Exception:  # noqa
        pass
    try:
        import aidir as AID
        api.append(("⑪ AI ทายทิศราคาปิด (API + Gemini)", AID.AID_NEED, AID.stats(state)["all"]))
    except Exception:  # noqa
        pass
    try:                                               # ⑫ สูงครึ่งแรกอัตโนมัติ: เกณฑ์ของตัวเอง (กำไร > 0 · z ≥ 2)
        import fhauto as FA
        r = FA.stats(state.get("fh_auto") or [])
        v = r["verdict"]
        rows.append({"name": "⑫ สูงครึ่งแรกอัตโนมัติ (API)", "kind": "ราคาจาก API", "crit": f"≥{FA.FHA_NEED} ไม้ · กำไร > 0 · z ≥ {FA.FHA_Z:g}",
                     "n": r["n"], "need": FA.FHA_NEED, "mean": None, "z": r["z"],
                     "status": "pass" if v.startswith("ผ่าน") else ("fail" if v.startswith("ไม่ผ่าน") else "wait"),
                     "ref": f'กำไร {_pm(r["profit"], 2)} หน่วย' if r["n"] else "",
                     "_rows": r["rows"], "_bet": FA.bet, "_judged": lambda f: FA.bet(f) is not None})
        r = FA.stats(state.get("fh_auto") or [], "b")           # ⑫b ต่อ ≥ 1.5 + สูง ≥ 3.5 (23 ธ.ค. 2026)
        v = r["verdict"]
        rows.append({"name": "⑫b สูงครึ่งแรก ต่อ ≥ 1.5 + สูง ≥ 3.5 (API)", "kind": "ราคาจาก API", "crit": f"≥{FA.FHA_NEED} ไม้ · กำไร > 0 · z ≥ {FA.FHA_Z:g}",
                     "n": r["n"], "need": FA.FHA_NEED, "mean": None, "z": r["z"],
                     "status": "pass" if v.startswith("ผ่าน") else ("fail" if v.startswith("ไม่ผ่าน") else "wait"),
                     "ref": f'กำไร {_pm(r["profit"], 2)} หน่วย' if r["n"] else "",
                     "_rows": r["rows"], "_bet": FA.bet, "_judged": lambda f: FA.bet(f) is not None})
        import fh05 as F5                                       # ⑭ สูงครึ่งแรก 0.5 ราคาดีกว่ายุติธรรม (25 ธ.ค. 2026)
        for sd in F5.SIDES.values():                            # ⑭ สูง · ⑭u ต่ำ (ไม่มีประตูครึ่งแรก)
            r = F5.stats(state.get(sd["st"]) or [])
            v = r["verdict"]
            rows.append({"name": sd["name"] + " (API)", "kind": "ราคาจาก API", "crit": f"≥{F5.F5_NEED} ไม้ · กำไร > 0 · z ≥ {F5.F5_Z:g}",
                         "n": r["n"], "need": F5.F5_NEED, "mean": None, "z": r["z"],
                         "status": "pass" if v.startswith("ผ่าน") else ("fail" if v.startswith("ไม่ผ่าน") else "wait"),
                         "ref": f'กำไร {_pm(r["profit"], 2)} หน่วย' if r["n"] else "",
                         "_rows": r["rows"], "_bet": F5.bet, "_judged": lambda f: F5.bet(f) is not None})
    except Exception:  # noqa
        pass
    for nm, need, r in api:
        v = r.get("verdict") or ""
        stt = "pass" if v.startswith("ผ่าน") else ("fail" if v.startswith("ไม่ผ่าน") else "wait")
        rows.append({"name": nm, "kind": "ราคาจาก API", "crit": f"≥{need} ไม้ · CLV ≥ +1.0% · z ≥ 2", "n": r.get("n") or 0, "need": need,
                     "mean": r.get("mean"), "z": r.get("z"), "status": stt, "ref": r.get("ref") or "",
                     "_rows": r.get("rows")})
    try:                                               # ④e ⑭u2 ⑭up2 ตัวนับคู่ขนานจากกลุ่มย่อย (subsets · 1 ม.ค. 2027)
        import subsets as SS
        rows += SS.gate_rows(state)
    except Exception:  # noqa
        pass
    try:                                               # ⑮ ราคาไหลรายเจ้า (perbook · 29 ธ.ค. 2026)
        import perbook as PB
        rows += PB.gate_rows(state)
    except Exception:  # noqa
        pass
    rows = [_finish(x) for x in rows]
    co = (state or {}).get("card_off", True) is not False
    for x in rows:                                     # 🗄️ ระบบที่เลิกใช้/ไม่มีไม้ใหม่ (1 ม.ค. 2027) · ยังนับ แต่แสดงแยก
        x["retired"] = retire_of(x, co)
    order = {"pass": 0, "wait": 1, "fail": 2, "stop": 3}
    rows.sort(key=lambda x: (order.get(x["status"], 3), -(x["mean"] if x["mean"] is not None else -9), -x["n"]))
    return rows


def refresh(history, state):
    """คำนวณสถานะไม้กระดาษ (app เรียกทุกครั้งที่รันหน้า · คำนวณจริงเมื่อประวัติเปลี่ยน) -> STATE"""
    rows = table(history, state)
    STATE.clear()
    STATE.update(passed=[x["name"] for x in rows if x["status"] == "pass"], n_sys=len(rows),
                 n_fail=sum(1 for x in rows if x["status"] == "fail"))
    return rows


def paper_note():
    """ข้อความเตือนบนบทสรุป -> (ข้อความ, ระดับ) · ยังไม่เคยคำนวณ -> None"""
    if not STATE:
        return None
    if not STATE.get("passed"):
        return ("🧻 โหมดไม้กระดาษ: ยังไม่มีระบบไหนผ่านเกณฑ์ราคาปิด (CLV) · บันทึกเก็บข้อมูลได้ตามปกติ แต่ไม่แนะนำลงเงินจริง "
                "· ดูหน้า “ระบบที่ผ่านเกณฑ์” ในแท็บสถิติ", "paper")
    return ("✅ ระบบที่ผ่านเกณฑ์: " + ", ".join(STATE["passed"]) + " · ใช้ไม้ของระบบนี้ ระบบอื่นยังเป็นไม้กระดาษ", "live")


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

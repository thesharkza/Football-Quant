"""ระบบที่ผ่านเกณฑ์ + โหมดไม้กระดาษ (เริ่ม 19 ธ.ค. 2026 · ผู้ใช้สั่ง "ทำตามนี้เลย")
ที่มา: ไม้ของระบบวิเคราะห์ทุกตัวยังไม่ชนะราคาปิด (ระบบหลัก 857 ไม้ CLV ที่ราคาดีสุด −0.85% z −4.1)
-> ทุกระบบเป็น "ไม้กระดาษ" (เก็บข้อมูลต่อ ไม่แนะนำลงเงินจริง) จนกว่าจะมีระบบผ่านเกณฑ์ที่เขียนไว้ล่วงหน้า

เกณฑ์ (เขียนไว้ก่อนเริ่มนับ 19 ธ.ค. 2026 ห้ามขยับ):
- ระบบวิเคราะห์ที่ยังไม่มีเกณฑ์ของตัวเอง (ทุกระบบในบทสรุป + ระบบหลักจากข้อมูล API): นับไปข้างหน้าตั้งแต่ GATE_FROM
  เฉพาะไม้ที่วัด CLV ที่ราคาดีสุดได้ (clv_best ของตลาด/ฝั่งเดียวกับระบบ) · ผ่านเมื่อครบ GATE_NEED ไม้ และ CLV เฉลี่ย ≥ GATE_CLV และ z ≥ GATE_Z
  ครบแล้วไม่ถึง = ไม่ผ่าน · ตัวเลขย้อนหลังทั้งหมดแสดงไว้ดูประกอบ ไม่ใช้ตัดสิน
- ระบบที่มีเกณฑ์ของตัวเองอยู่แล้ว ใช้เกณฑ์เดิม: บทสรุป (verdict.stats), AI (askai.stats), ④ ⑤ ⑦ (CLV ≥ +1.0% z ≥ 2 ตามจำนวนของแต่ละอัน)
- ไม่มีระบบไหนผ่าน -> โหมดไม้กระดาษ (ป้ายเตือนบนบทสรุปทุกใบ) · มีระบบผ่าน -> บอกว่าระบบไหนผ่าน ให้ใช้ไม้ของระบบนั้น"""

import math
import statistics as _st

import football_quant_v58 as q

GATE_VER = 1
GATE_FROM = "2026-12-19 00:00"
GATE_NEED = 60
GATE_CLV = 0.010
GATE_Z = 2.0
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


def systems(history):
    return q._hist_memo("gate_sys", history, lambda: _sys_calc(history), (GATE_VER, 1))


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
                     "ref": f'กำไร {F["profit"]:+.1f} หน่วย' + (f" · CLV {cf[0]} ไม้" if cf[0] else "")})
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
                         "ref": ru["ref"] + (f' · ไปข้างหน้า กำไร {g["profit"]:+.1f} หน่วย ({g["settled"]} ไม้)' if g["settled"] else "")})
    except Exception:  # noqa
        pass
    try:                                               # AI: เกณฑ์เดิมของ askai.py
        import askai as AI
        s = AI.stats(history)
        S, c = s["own"], s["clv"]
        rows.append({"name": "🤖 AI วิเคราะห์ (ไม้ที่ AI แทง)", "kind": "ระบบวิเคราะห์", "crit": f"≥{AI.AI_NEED} ไม้ · กำไร > 0 · CLV > 0",
                     "n": S["n"], "need": AI.AI_NEED, "mean": c[1], "z": None,
                     "status": "pass" if s["pass"] else ("wait" if S["n"] < AI.AI_NEED else "fail"),
                     "ref": f'กำไร {S["profit"]:+.1f} หน่วย · รอผล {s["pending"]}'})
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
                     "ref": f'กำไร {r["profit"]:+.2f} หน่วย' if r["n"] else ""})
        r = FA.stats(state.get("fh_auto") or [], "b")           # ⑫b ต่อ ≥ 1.5 + สูง ≥ 3.5 (23 ธ.ค. 2026)
        v = r["verdict"]
        rows.append({"name": "⑫b สูงครึ่งแรก ต่อ ≥ 1.5 + สูง ≥ 3.5 (API)", "kind": "ราคาจาก API", "crit": f"≥{FA.FHA_NEED} ไม้ · กำไร > 0 · z ≥ {FA.FHA_Z:g}",
                     "n": r["n"], "need": FA.FHA_NEED, "mean": None, "z": r["z"],
                     "status": "pass" if v.startswith("ผ่าน") else ("fail" if v.startswith("ไม่ผ่าน") else "wait"),
                     "ref": f'กำไร {r["profit"]:+.2f} หน่วย' if r["n"] else ""})
        import fh05 as F5                                       # ⑭ สูงครึ่งแรก 0.5 ราคาดีกว่ายุติธรรม (25 ธ.ค. 2026)
        for sd in F5.SIDES.values():                            # ⑭ สูง · ⑭u ต่ำ (ไม่มีประตูครึ่งแรก)
            r = F5.stats(state.get(sd["st"]) or [])
            v = r["verdict"]
            rows.append({"name": sd["name"] + " (API)", "kind": "ราคาจาก API", "crit": f"≥{F5.F5_NEED} ไม้ · กำไร > 0 · z ≥ {F5.F5_Z:g}",
                         "n": r["n"], "need": F5.F5_NEED, "mean": None, "z": r["z"],
                         "status": "pass" if v.startswith("ผ่าน") else ("fail" if v.startswith("ไม่ผ่าน") else "wait"),
                         "ref": f'กำไร {r["profit"]:+.2f} หน่วย' if r["n"] else ""})
    except Exception:  # noqa
        pass
    for nm, need, r in api:
        v = r.get("verdict") or ""
        stt = "pass" if v.startswith("ผ่าน") else ("fail" if v.startswith("ไม่ผ่าน") else "wait")
        rows.append({"name": nm, "kind": "ราคาจาก API", "crit": f"≥{need} ไม้ · CLV ≥ +1.0% · z ≥ 2", "n": r.get("n") or 0, "need": need,
                     "mean": r.get("mean"), "z": r.get("z"), "status": stt, "ref": r.get("ref") or ""})
    try:                                               # ⑮ ราคาไหลรายเจ้า (perbook · 29 ธ.ค. 2026)
        import perbook as PB
        rows += PB.gate_rows(state)
    except Exception:  # noqa
        pass
    order = {"pass": 0, "wait": 1, "fail": 2}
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

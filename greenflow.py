"""🟩 กรอบ CLV อัตโนมัติสีเขียว ไม่มี ⚠️ -> ตาม (20 ธ.ค. 2026 · ผู้ใช้สังเกตจากการ์ด แล้วสั่ง "นับไปข้างหน้า")

กฎ (เขียนไว้ก่อนเริ่มนับ ห้ามขยับ) · อ่านจากกรอบ 🧭 CLV อัตโนมัติ บนการ์ด (app.flow_lean_view) แบบเดียวกันทุกอย่าง
· ไล่ระบบ สวนต่อ → มิกซ์ → ตัดสินใจสุดท้าย → ระบบหลัก · ระบบแรกที่มีไม้และวัดการไหลได้ = ตัวกำหนดสี
  ราคาเปิด → ราคาตอนวิเคราะห์ ไหลเข้าฝั่งของระบบนั้น (≥ CLV_LEAN_FLAT) = เขียว
· ไม่มี ⚠️ = ไม่มีระบบไหนในกรอบที่ราคาไหลสวน (ระบบหลักนับด้วยแม้ข้าม เพราะกรอบแสดง)
· ไม้ = ตลาด/ฝั่งของระบบที่กำหนดสี · นับระเบียนที่วิเคราะห์ตั้งแต่ GF_FROM
· วัดด้วย CLV ที่ราคาดีสุด (gate.clv_best ของตลาดนั้น · ถ้าไม่มี ใช้ rec["gf"] ที่ apiodds คำนวณจากราคาปิด API)
· ผ่าน = ครบ GF_NEED ไม้ · CLV เฉลี่ย ≥ +1.0% · z ≥ 2 · ครบแล้วไม่ถึง = ไม่ผ่าน · ผลแพ้ชนะดูประกอบเท่านั้น
· ย้อนหลังก่อนเริ่มนับ (5 พ.ย. – 20 ธ.ค. เช้า): 733 ไม้ กำไร +4.2 หน่วย · CLV ราคาดีสุด −1.18% (355 ไม้ z −3.6) · ตั้งแต่ 14 ธ.ค. กำไร −5.8%"""
import math
import statistics as _st

import football_quant_v58 as q

GF_VER = 1
GF_FROM = "2026-12-20 16:00"
GF_NEED, GF_CLV, GF_Z = 60, 0.010, 2.0
ORDER = (("fade", "ระบบสวนต่อ"), ("mix", "ระบบมิกซ์"), ("final", "ตัดสินใจสุดท้าย"), ("main", "ระบบหลัก"))


def signal(r):
    """-> {"color": "green"/"yellow"/"flat", "who", "m", "warn": [ระบบที่สวน]} หรือ None (กรอบไม่มีสี)"""
    try:
        ms = q.sys_markets(r)
    except Exception:  # noqa
        return None
    rel, who, m, warn = None, None, None, []
    for k, nm in ORDER:
        mk = ms.get(k)
        if not mk:
            continue
        try:
            v = q.flow_move(r, mk) if mk in q._PAIR4 else None
        except Exception:  # noqa
            v = None
        if v is None:
            continue
        r_ = "flat" if abs(v) < q.CLV_LEAN_FLAT else "green" if v > 0 else "yellow"
        if r_ == "yellow":
            warn.append(nm)
        if rel is None:
            rel, who, m = r_, nm, mk
    if rel is None:
        return None
    return {"color": rel, "who": who, "m": m, "warn": warn}


def counted(r):
    return str(r.get("created") or "") >= GF_FROM


def follow(r):
    """ตลาดที่กฎนี้ตาม (นับเข้าการทดสอบ) หรือ None"""
    if not counted(r):
        return None
    s = signal(r)
    return s["m"] if s and s["color"] == "green" and not s["warn"] else None


def clv_of(r, m):
    import gate as G
    v = G.clv_best(r, m)
    if v is None:
        g = r.get("gf") or {}
        if g.get("m") == m and g.get("clv_best") is not None:
            v = float(g["clv_best"])
    return v


def _calc(history):
    bets = []
    for r in history:
        if r.get("status") not in ("pending", "settled"):
            continue
        m = follow(r)
        if not m:
            continue
        x = {"id": r.get("id"), "m": m, "clv": clv_of(r, m), "settled": r.get("status") == "settled", "p": None}
        if x["settled"] and r.get("score"):
            try:
                w, _ = q._mk_waters(r.get("features") or {}, m)
                x["p"] = q.profit(q.settle_all(r, *r["score"])[m][1], w)
            except Exception:  # noqa
                pass
        bets.append(x)
    cl = [b["clv"] for b in bets if b["clv"] is not None]
    n = len(cl)
    mean = sum(cl) / n if n else None
    sd = _st.pstdev(cl) if n > 1 else None
    z = mean / (sd / math.sqrt(n)) if n > 1 and sd else None
    pr = [b["p"] for b in bets if b["p"] is not None]
    crit = [("ไม้ที่วัด CLV ได้", f"≥ {GF_NEED}", str(n), n >= GF_NEED),
            ("CLV เฉลี่ย (ราคาดีสุด)", f"≥ {GF_CLV:+.1%}", "—" if mean is None else f"{mean:+.2%}", None if mean is None else mean >= GF_CLV),
            ("z", f"≥ {GF_Z:g}", "—" if z is None else f"{z:.2f}", None if z is None else z >= GF_Z)]
    if n < GF_NEED:
        verdict = f"รอข้อมูล: {n}/{GF_NEED} ไม้"
    else:
        verdict = "ผ่าน: ตามกรอบเขียวไม่มี ⚠️ ได้ราคาดีกว่าราคาปิด" if all(c[3] for c in crit) else "ไม่ผ่าน: ตามกรอบเขียวไม่มี ⚠️ ไม่ชนะราคาปิด"
    return {"n": n, "mean": mean, "z": z, "crit": crit, "verdict": verdict, "bets": len(bets),
            "settled": len(pr), "profit": sum(pr), "w": sum(1 for p in pr if p > 0), "l": sum(1 for p in pr if p < 0)}


def stats(history):
    return q._hist_memo("greenflow_stats", history, lambda: _calc(history), GF_VER)


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

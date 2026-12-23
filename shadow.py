"""ตัวนับคู่ขนาน (กรองระดับน้ำ) ของ ⑤ และ ⑬ — 23 ธ.ค. 2026 เจ้าของสั่ง (ลงทะเบียนล่วงหน้า ก่อนนับ)

ที่มา: รายงาน 🔬 วันที่ 23 ธ.ค. 2026 พบว่า ⑤ น้ำ ≥ 1.05 เป็นกลุ่มเดียวที่ CLV บวก (+1.66%, 11 ไม้) และน้ำ < 0.85
CLV แย่สุด (⑤ −9.5% 3 ไม้, ⑬ −7.5% 2 ไม้) → เป็นสมมติฐานจากข้อมูลน้อย ต้องทดสอบไปข้างหน้าแยกต่างหาก

กฎ (ห้ามแก้หลังเริ่มนับ):
· ⑤w  = ไม้ ⑤ ที่นับตามกฎเดิม (MV.counted) และน้ำตอนเห็น (f["w"], ราคาดีที่สุดที่เรตนั้น) ≥ 1.05
· ⑤n  = ไม้ ⑤ ที่นับตามกฎเดิม และน้ำตอนเห็น ≥ 0.85 (ข้ามไม้น้ำต่ำกว่า 0.85)
· ⑬n  = ไม้ ⑬ ที่นับตามกฎเดิม (TR.counted) และน้ำตอนตัดสิน (f["w"]) ≥ 0.85 · ตัดสินแยกตลาด
· น้ำเท่าเกณฑ์พอดี (1.05 / 0.85) = ผ่าน · นับเฉพาะไม้ที่ f["at"] ≥ SV_FROM (เวลาไทย)
· CLV / ราคาปิด / ผลจริง ใช้ของไม้ต้นทางทุกอย่าง (ไม่มีการดึง API เพิ่ม · ระบบเดิมนับต่อไปตามปกติ)
· ผ่าน = ครบ SV_NEED 60 ไม้ที่ราคาปิดเรตเดิม · CLV เฉลี่ย ≥ +1.0% · z ≥ 2 (⑬n ต่อตลาด) · ครบ 60 แต่ไม่ถึง = ไม่ผ่าน

⑫h (23 ธ.ค. 2026 เจ้าของสั่ง ลงทะเบียนก่อนนับ · ห้ามแก้หลังเริ่มนับ):
· ไม้ ⑫ ที่นับตามกฎเดิม (FA.counted) เตะตั้งแต่ SVH_FROM และมีแฮนดิแคปครึ่งแรก f["hh"] (ชุดราคาเดียวกับที่ ⑫ ใช้ตัดสิน)
  ที่เปิดและปิดมีอย่างน้อย FHA_MIN_BOOKS 4 เจ้า
· ฝั่งต่อ = ทีมที่ต่อตอนเปิด (เรตเปิด < 0 = เจ้าบ้าน, > 0 = ทีมเยือน) · เปิด 0 -> ดูเรตปิด · ปิดก็ 0 = ไม่มีฝั่งต่อ ไม่นับ
· เข้าเกณฑ์เมื่อ น้ำฝั่งต่อตอนปิด < ตอนเปิด และ น้ำฝั่งรองตอนปิด > ตอนเปิด (เข้มงวด · เทียบน้ำทีมเดิมแม้เรตเปลี่ยน)
· แทงเหมือน ⑫ (สูงครึ่งแรกที่เรตและน้ำค่ากลางตอนปิด) · ผ่าน = เกณฑ์ของ ⑫: ครบ 150 ไม้ที่มีสกอร์ครึ่งแรก กำไร > 0 และ z ≥ 2
"""
import math
import statistics as _st

SV_FROM = "2026-12-23 12:00"
SV_NEED, SV_CLV, SV_Z = 60, 0.010, 2.0
MV_HI, W_LO = 1.05, 0.85
SVH_FROM = "2026-12-23 15:00"      # ⑫h: นับไม้ที่เตะตั้งแต่เวลานี้ (ไทย)

SETS = {  # key -> (ชื่อ, คีย์ state, ต้นทาง, น้ำขั้นต่ำ)
    "mv105": ("⑤w ตามราคาขยับแรง · น้ำ ≥ 1.05", "api_move", "move", MV_HI),
    "mv085": ("⑤n ตามราคาขยับแรง · ข้ามน้ำ < 0.85", "api_move", "move", W_LO),
    "tr085": ("⑬n ราคาไหลต่อเนื่อง · ข้ามน้ำ < 0.85", "api_trend", "trend", W_LO),
    "fhh": ("⑫h สูงครึ่งแรก · น้ำแฮนดิแคปครึ่งแรกฝั่งต่อลด ฝั่งรองขึ้น", "fh_auto", "fh", None),
}


def hh_ok(f):
    """⑫h -> True/False · ไม่มีข้อมูล/เจ้าไม่พอ/ไม่มีฝั่งต่อ -> None"""
    import fhauto as FA
    h = f.get("hh") or {}
    o, c = h.get("o"), h.get("c")
    if not o or not c or o[3] < FA.FHA_MIN_BOOKS or c[3] < FA.FHA_MIN_BOOKS:
        return None
    ref = o[0] if abs(o[0]) > 1e-9 else c[0]
    if abs(ref) < 1e-9:
        return None
    g = 1 if ref < 0 else 2                             # 1 = เจ้าบ้านต่อ (น้ำเหย้า) · 2 = ทีมเยือนต่อ (น้ำเยือน)
    u = 3 - g
    return c[g] < o[g] and c[u] > o[u]


def _base_counted(src):
    if src == "move":
        import apimove as MV
        return MV.counted
    if src == "fh":
        import fhauto as FA
        return FA.counted
    import apitrend as TR
    return TR.counted


def counted(key, f):
    _, _, src, wmin = SETS[key]
    if src == "fh":
        import fhauto as FA
        return f.get("ko", "") >= SVH_FROM and FA.counted(f) and hh_ok(f) is True
    w = f.get("w")
    return (f.get("at", "") >= SV_FROM and w is not None and w >= wmin - 1e-9 and _base_counted(src)(f))


def rows(key, state):
    return [f for f in ((state or {}).get(SETS[key][1]) or []) if counted(key, f)]


def _calc(xs):
    n = len(xs)
    mean = sum(xs) / n if n else None
    sd = _st.pstdev(xs) if n > 1 else None
    z = mean / (sd / math.sqrt(n)) if n > 1 and sd else None
    return n, mean, z


def _judge(rs):
    rs = [f for f in rs if f.get("close")]
    n, mean, z = _calc([f["close"]["clv"] for f in rs if f["close"].get("clv") is not None])
    crit = [("ไม้ที่ราคาปิดเรตเดิม", f"≥ {SV_NEED}", str(n), n >= SV_NEED),
            ("CLV เฉลี่ย", f"≥ {SV_CLV:+.1%}", "—" if mean is None else f"{mean:+.2%}", None if mean is None else mean >= SV_CLV),
            ("z", f"≥ {SV_Z:g}", "—" if z is None else f"{z:.2f}", None if z is None else z >= SV_Z)]
    v = f"รอข้อมูล: {n}/{SV_NEED} ไม้" if n < SV_NEED else ("ผ่าน" if all(c[3] for c in crit) else "ไม่ผ่าน")
    return {"n": n, "mean": mean, "z": z, "crit": crit, "verdict": v, "rows": rs}


def stats(key, state):
    """⑤w/⑤n -> ผลเดียว · ⑬n -> {"hdp", "ou", "verdict"}"""
    rs = rows(key, state)
    if SETS[key][2] == "fh":
        import fhauto as FA
        return FA.stats(rs)
    if SETS[key][2] == "move":
        return _judge(rs)
    out = {k: _judge([f for f in rs if f.get("kind") == k]) for k in ("hdp", "ou")}
    out["verdict"] = f"แฮนดิแคป {out['hdp']['verdict']} · สูง/ต่ำ {out['ou']['verdict']}"
    return out


def gate_rows(state):
    """[(ชื่อแถว 🏁, need, ผล)]"""
    out = []
    for key, (nm, _, src, _) in SETS.items():
        r = stats(key, state)
        if src == "fh":
            import fhauto as FA
            out.append((nm + " (API)", FA.FHA_NEED, r))
        elif src == "move":
            out.append((nm + " (API)", SV_NEED, r))
        else:
            out.append((nm + " · แฮนดิแคป (API)", SV_NEED, r["hdp"]))
            out.append((nm + " · สูง/ต่ำ (API)", SV_NEED, r["ou"]))
    return out


def lines(state):
    """บรรทัดสรุปสำหรับ askai / หน้าราคา"""
    out = []
    for key, (nm, _, src, _) in SETS.items():
        r = stats(key, state)
        if src == "fh":
            import fhauto as FA
            out.append(f'{nm}: {r["n"]}/{FA.FHA_NEED} ไม้' + (f' กำไร {r["profit"]:+.2f} หน่วย' if r["n"] else "")
                       + f" · ตัวนับคู่ขนาน นับคู่ที่เตะตั้งแต่ {SVH_FROM} · เกณฑ์เดียวกับ ⑫: กำไร > 0 และ z ≥ 2")
            continue
        parts = [r] if src == "move" else [r["hdp"], r["ou"]]
        lab = [""] if src == "move" else ["แฮนดิแคป ", "สูง/ต่ำ "]
        out.append(nm + ": " + " · ".join(
            f'{lb}{p["n"]}/{SV_NEED} ไม้' + (f' CLV {p["mean"] * 100:+.2f}%' if p["mean"] is not None else "") for lb, p in zip(lab, parts))
            + f" · ตัวนับคู่ขนาน นับตั้งแต่ {SV_FROM} · เกณฑ์ CLV ≥ +1% และ z ≥ 2")
    return out


_LOADED_AT = __import__("time").time()

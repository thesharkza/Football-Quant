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

⑤r สวนราคาขยับแรง (23 ธ.ค. 2026 เจ้าของสั่ง หลังดูไฟล์ ⑤ ทั้งหมด: เรตปิดย้อนกลับ 31/42 ครั้ง · ลงทะเบียนก่อนนับ ห้ามแก้):
· ทุกไม้ ⑤ ที่นับตามกฎเดิม (MV.counted รวมเพดาน MV_DAY_MAX) -> แทงฝั่งตรงข้ามในตลาดเดียวกัน ที่เรตค่ากลางเดียวกัน
  ด้วยน้ำดีสุดของฝั่งตรงข้าม ณ รอบที่เห็น (f["wr"], เจ้า f["bookr"], ใช้ราคาชุดเดิม ไม่ดึง API เพิ่ม)
· CLV = (1 + wr) × โอกาสยุติธรรมฝั่งตรงข้ามตอนปิด − 1 (close["clv_r"], เรตปิดเดิมเท่านั้น) · เรตปิดเปลี่ยน = ทิศทางอย่างเดียว (กลับด้านของ ⑤)
· นับเฉพาะไม้ที่มี wr (เก็บตั้งแต่โค้ดขึ้น 23 ธ.ค. 2026) และ at ≥ SV_FROM · เกณฑ์ผ่านเดียวกับด้านบน

⑤p ⑦p ⑧p ⑬p กรองราคาเทียบ Pinnacle (30 ธ.ค. 2026 เจ้าของสั่ง หลังพบว่า ⑤ ⑦ ⑧ ⑬ ติดลบเพราะแทงที่น้ำต่ำกว่าราคายุติธรรม
· เจ้าของเลือก ≥ 0% และตัวนับคู่ขนาน · ลงทะเบียนก่อนนับ ห้ามแก้):
· ทุกไม้ที่ระบบแม่นับตามกฎเดิม (MV/FL/SH/TR.counted) -> ตอนสร้างไม้ apiodds.cycle เรียก tag_pin() ด้วยราคาชุดเดียวกับที่สร้างไม้
  pe = (1 + น้ำที่แทง f["w"]) × โอกาสยุติธรรมของ Pinnacle (เจ้า "47", ตัดค่าต๋งแบบสัดส่วน) ฝั่งเดียวกัน − 1 · เรต Pinnacle ต้องเท่ากับเรตที่แทง
  ไม่มี Pinnacle / Pinnacle อยู่คนละเรต -> pe = None = ไม่นับ
· นับเมื่อ pe ≥ PF_EV 0% (เท่าพอดี = ผ่าน) และ f["at"] ≥ PF_FROM · CLV / ราคาปิด / ผลจริง ใช้ของไม้ต้นทาง (ระบบแม่นับต่อไม่เปลี่ยน)
· ตัดสินแยกเหมือนระบบแม่: ⑤p รวม · ⑦p ⑬p แยกตลาด · ⑧p แยกเจ้าที่นำ (Sbobet / Pinnacle)
· ผ่าน = ครบ 60 ไม้ที่ราคาปิดเรตเดิม · CLV เฉลี่ย ≥ +1.0% · z ≥ 2 · ครบ 60 แต่ไม่ถึง = ไม่ผ่าน

"""
import math
import statistics as _st

SV_FROM = "2026-12-24 00:00"   # 23 ธ.ค. 2026 ย้ายราคาไป API-Football -> นับใหม่ (เกณฑ์เดิม) · เดิม "2026-12-23 12:00"
SV_NEED, SV_CLV, SV_Z = 60, 0.010, 2.0
MV_HI, W_LO = 1.05, 0.85
PF_FROM = "2026-12-30 12:00"   # ⑤p ⑦p ⑧p ⑬p (30 ธ.ค. 2026 · ก่อนมีไม้ใดถูกติดป้าย)
PF_EV = 0.0
PF_PIN = "47"

SETS = {  # key -> (ชื่อ, คีย์ state, ต้นทาง, น้ำขั้นต่ำ)
    "mv105": ("⑤w ตามราคาขยับแรง · น้ำ ≥ 1.05", "api_move", "move", MV_HI),
    "mv085": ("⑤n ตามราคาขยับแรง · ข้ามน้ำ < 0.85", "api_move", "move", W_LO),
    "tr085": ("⑬n ราคาไหลต่อเนื่อง · ข้ามน้ำ < 0.85", "api_trend", "trend", W_LO),
    "mvr": ("⑤r สวนราคาขยับแรง · แทงฝั่งตรงข้าม", "api_move", "move_rev", None),
    "mvp": ("⑤p ตามราคาขยับแรง · น้ำ ≥ ยุติธรรม Pinnacle", "api_move", "move", "pin"),
    "flp": ("⑦p ราคาไหล · น้ำ ≥ ยุติธรรม Pinnacle", "api_flow", "flow", "pin"),
    "shp": ("⑧p เจ้าคมนำตลาด · น้ำ ≥ ยุติธรรม Pinnacle", "api_sharp", "sharp", "pin"),
    "trp": ("⑬p ราคาไหลต่อเนื่อง · น้ำ ≥ ยุติธรรม Pinnacle", "api_trend", "trend", "pin"),
}
PIN_KEYS = ("mvp", "flp", "shp", "trp")
DB_OF = {"move": "move", "flow": "flow", "sharp": "sharp", "trend": "trend"}   # ระบบ -> คีย์ใน api_odds.json


def _line(src, f):
    return (f.get("to") or [None])[0] if src == "move" else f.get("line")


def pin_edge(snap, kind, line, side, w):
    """(1 + w) × โอกาสยุติธรรม Pinnacle ฝั่ง side − 1 ที่เรตเดียวกัน · None ถ้าไม่มี Pinnacle หรือคนละเรต"""
    import apiscan as SC
    if w is None or line is None:
        return None
    pin = next((r for r in ((snap or {}).get(kind) or []) if str(r[0]) == PF_PIN), None)
    if not pin or pin[5] is None or pin[6] is None or abs(pin[4] - line) > 1e-9 or pin[5] <= 0 or pin[6] <= 0:
        return None
    pa = SC._devig(pin)
    return round((1 + w) * (pa if side == "a" else 1 - pa) - 1, 4)


def tag_pin(db, snaps, t):
    """ไม้ที่สร้างในรอบนี้ (f["at"] == t) ของ ⑤ ⑦ ⑧ ⑬ -> ใส่ pe (ใช้ราคาชุดเดียวกับที่สร้างไม้) · ติดครั้งเดียว"""
    n = 0
    for src, dk in DB_OF.items():
        for f in ((db.get(dk) or {}).get("flags") or {}).values():
            if "pe" in f or f.get("at") != t or t < PF_FROM:
                continue
            f["pe"] = pin_edge(snaps.get(str(f.get("mid"))) or snaps.get(f.get("mid")), f.get("kind"), _line(src, f), f.get("side"), f.get("w"))
            n += 1
    return n


def flip(f):
    """ไม้ ⑤ -> ไม้ฝั่งตรงข้าม (side/น้ำ/เจ้า/ราคาปิด กลับด้าน) หรือ None ถ้าไม่มีน้ำฝั่งตรงข้าม"""
    if f.get("wr") is None:
        return None
    cl = f.get("close")
    if cl:
        cl = dict(cl)
        if "dir" in cl:
            cl["dir"] = {"for": "against", "against": "for"}.get(cl["dir"], cl["dir"])
        else:
            if cl.get("p") is not None:
                cl["p"] = round(1 - cl["p"], 4)
            cl["clv"] = cl.get("clv_r")
    return dict(f, side="b" if f.get("side") == "a" else "a", w=f["wr"], book=f.get("bookr"), close=cl, rev=True)


def src_rows(key, state):
    """ไม้ต้นทางของชุด (⑤r = ไม้ ⑤ ที่กลับด้านแล้ว)"""
    raw = (state or {}).get(SETS[key][1]) or []
    if SETS[key][2] == "move_rev":
        return [g for g in (flip(f) for f in raw) if g]
    return raw



def _base_counted(src):
    if src in ("move", "move_rev"):
        import apimove as MV
        return MV.counted
    if src == "fh":
        import fhauto as FA
        return FA.counted
    if src == "flow":
        import apiflow as FL
        return FL.counted
    if src == "sharp":
        import apisharp as SH
        return SH.counted
    import apitrend as TR
    return TR.counted


def counted(key, f):
    _, _, src, wmin = SETS[key]
    w = f.get("w")
    if src == "move_rev" and not f.get("rev"):
        return False
    if wmin == "pin":
        pe = f.get("pe")
        return f.get("at", "") >= PF_FROM and pe is not None and pe >= PF_EV - 1e-9 and _base_counted(src)(f)
    return (f.get("at", "") >= SV_FROM and w is not None and (wmin is None or w >= wmin - 1e-9) and _base_counted(src)(f))


def rows(key, state):
    return [f for f in src_rows(key, state) if counted(key, f)]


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
    if SETS[key][2] in ("move", "move_rev"):
        return _judge(rs)
    if SETS[key][2] == "sharp":
        import apisharp as SH
        out = {b: _judge([f for f in rs if str(f.get("bid")) == b]) for b in SH.SH_BOOKS}
        out["verdict"] = " · ".join(f"{nm} {out[b]['verdict']}" for b, nm in SH.SH_BOOKS.items())
        return out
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
        elif src in ("move", "move_rev"):
            out.append((nm + " (API)", SV_NEED, r))
        elif src == "sharp":
            import apisharp as SH
            for b, bn in SH.SH_BOOKS.items():
                out.append((f"{nm} · {bn} (API)", SV_NEED, r[b]))
        else:
            out.append((nm + " · แฮนดิแคป (API)", SV_NEED, r["hdp"]))
            out.append((nm + " · สูง/ต่ำ (API)", SV_NEED, r["ou"]))
    return out


def lines(state):
    """บรรทัดสรุปสำหรับ askai / หน้าราคา"""
    out = []
    for key, (nm, _, src, _) in SETS.items():
        r = stats(key, state)
        one = src in ("move", "move_rev")
        if src == "sharp":
            import apisharp as SH
            parts, lab = [r[b] for b in SH.SH_BOOKS], [bn + " " for bn in SH.SH_BOOKS.values()]
        else:
            parts = [r] if one else [r["hdp"], r["ou"]]
            lab = [""] if one else ["แฮนดิแคป ", "สูง/ต่ำ "]
        out.append(nm + ": " + " · ".join(
            f'{lb}{p["n"]}/{SV_NEED} ไม้' + (f' CLV {p["mean"] * 100:+.2f}%' if p["mean"] is not None else "") for lb, p in zip(lab, parts))
            + f" · ตัวนับคู่ขนาน นับตั้งแต่ {PF_FROM if key in PIN_KEYS else SV_FROM} · เกณฑ์ CLV ≥ +1% และ z ≥ 2")
    return out


_LOADED_AT = __import__("time").time()

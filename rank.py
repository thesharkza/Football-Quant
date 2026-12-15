"""จัดอันดับไม้ที่ยังไม่เตะ (15 ธ.ค. 2026 · ผู้ใช้ขอ: วิเคราะห์หลายคู่พร้อมกัน อยากรู้ว่าไม้ไหนดีสุด เรียงดีสุดไว้บน)
หลักเดียวกับการ์ดตัดสินไม้ต่อไม้ V2: ใช้เหตุผลของแต่ละระบบ + ราคา ไม่ใช้อัตราชนะในอดีต
ชั้น (สำคัญกว่า EV):
  A = หลักฐานราคาแข็ง: มีเจ้าราคาหลุด (ราคาดีกว่าราคากลางจริง) หรือเหตุผล ≥ 2 ข้อชี้ฝั่งเดียวกัน
  B = มีเหตุผล 1 ข้อ (1X2 ไม่ยืนยัน / ระบบสวนต่อ)
  C = มีแค่ระบบหลักเลือก (ไม่มีหลักฐาน value) · D = ข้าม
ในชั้นเดียวกัน: ไม้ที่ราคาดีสุดน่าสงสัยว่าอ่านผิด/เหย้าเยือนสลับ อยู่ท้าย · แล้วเรียงตาม EV ที่ราคาดีที่สุด (มากไปน้อย)
ยังไม่ได้พิสูจน์ด้วยผลไปข้างหน้า · ใช้จัดลำดับ ไม่ได้บอกว่าไม้ชั้นบนจะชนะ
"""
from datetime import datetime, timedelta

import football_quant_v58 as q

TIERS = {"A": "หลักฐานราคาแข็ง", "B": "มีเหตุผล 1 ข้อ", "C": "มีแค่ระบบหลัก · ไม่มีหลักฐาน value", "D": "ข้าม"}
_PRICE_NOMS = ("ตัวจับราคาหลุด",)


def kickoff(rec):
    """เวลาเตะ (เวลาไทย, datetime) หรือ None"""
    f = rec.get("features") or {}
    k = f.get("kickoff_th")
    try:
        if k:
            return datetime.strptime(str(k)[:16], "%Y-%m-%d %H:%M")
        h = f.get("hrs_to_ko")
        if h is not None and rec.get("created"):
            return datetime.strptime(str(rec["created"])[:16], "%Y-%m-%d %H:%M") + timedelta(hours=float(h))
    except (TypeError, ValueError):
        pass
    return None


def _price_flag(rec, book):
    """ราคาดีสุดของไม้นี้มาจากเจ้าที่มีคำเตือนอ่านผิด หรือเหย้า/เยือนอาจสลับ -> ข้อความ/None"""
    import story_pages as SP
    if (rec.get("pick") or {}).get("verify_fail"):
        return "เหย้า/เยือนอาจสลับ"
    for w in rec.get("warns") or []:
        if SP.warn_level(w) == "red" and book and SP._same_book(book, SP._warn_book(w)):
            return f"ราคา {book} อาจอ่านผิด"
    return None


def score(rec):
    """-> dict ข้อมูลอันดับของคู่นี้"""
    import dpick as DP
    f = rec.get("features") or {}
    d = DP.evaluate(rec)
    p2, p1 = d.get("pick2"), d.get("pick")
    out = {"rec": rec, "ko": kickoff(rec), "why": [], "flag": None, "ev": None, "m": None, "label": "ข้าม", "book": None, "price": None}
    if p2:
        sup = [r for r in d["rows"] if r["ok"] and r["m"] == p2["m"]]
        ev_n = [r for r in sup if r["sys"] != DP.NO_VALUE]
        strong = any(r["sys"] in _PRICE_NOMS for r in ev_n) or len(ev_n) >= 2
        out.update(tier="A" if strong else "B", pk=p2, why=[r["sys"] for r in sup])
    elif p1:
        out.update(tier="C", pk=p1, why=[p1["sys"]])
    else:
        out.update(tier="D", pk=None)
    pk = out.pop("pk")
    if pk:
        try:
            lab = q.pick_label(None, f, pk["m"])[1]
        except Exception:  # noqa
            lab = pk["m"]
        out.update(m=pk["m"], label=lab, book=pk["book"], price=pk["price"], ev=pk["ev"], flag=_price_flag(rec, pk["book"]))
    return out


def rank(pending, now=None):
    """เฉพาะคู่ที่ยังไม่เตะ (ไม่รู้เวลาเตะ = นับว่ายังไม่เตะ) -> รายการเรียงดีสุดก่อน"""
    now = now or datetime.strptime(q.now_th("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M")
    rows = []
    for r in pending:
        if r.get("status") != "pending":
            continue
        try:
            s = score(r)
        except Exception:  # noqa
            continue
        if s["ko"] and s["ko"] <= now:
            continue
        rows.append(s)
    rows.sort(key=lambda s: (s["tier"], s["flag"] is not None, -(s["ev"] if s["ev"] is not None else -9),
                             s["ko"] or datetime.max))
    return rows

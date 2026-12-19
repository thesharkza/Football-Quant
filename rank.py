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

RANK_VER = 1
# ตัวนับผลไปข้างหน้าแต่ละชั้น (15 ธ.ค. 2026 ผู้ใช้สั่ง · เกณฑ์ตั้งก่อนเห็นผลไปข้างหน้า ห้ามเลื่อน):
# ผ่าน = ครบจำนวนไม้ · กำไรเป็นบวก (1 หน่วย ที่ราคาดีที่สุด) · CLV เฉลี่ยเป็นบวก
# ชั้น A เกิดน้อย (~9% ของคู่) จึงใช้ 100 ไม้ · B/C 150 ไม้ · C คือกลุ่มเทียบ (คาดว่าไม่ผ่าน)
# ดูประกอบ: ลำดับถูกไหม (ROI ไปข้างหน้า A ≥ B ≥ C)
RANK_FROM = "2026-12-15 19:10"
RANK_NEED = {"A": 100, "B": 150, "C": 150}
# ตัวนับย่อยในแต่ละชั้น (15 ธ.ค. 2026 ผู้ใช้สั่ง · ดูอย่างเดียว ไม่เปลี่ยนกติกาชั้น):
# ย้อนหลังชั้น A พบ (หลังเห็นข้อมูล ไม่ใช้ตัดสิน): ราคาหลุด CLV −3.75% · ระบบหลักเห็นด้วย 20 ไม้ +1.0 · ทีมต่อ 23 ไม้ +2.3
# ตัดสินใจเรื่องกลุ่มย่อยเมื่อกลุ่มนั้นมีไม้ใหม่ครบ 100 ไม้ (ดูทั้งกำไรและ CLV)
SUB_NEED = 100
_SIDE = ("side", "ฝั่งที่แทง", (("FAV", "ทีมต่อ"), ("DOG", "ทีมรอง"), ("OU", "สูง/ต่ำ")))
_MAIN = ("main", "ระบบหลัก", (("agree", "เห็นด้วย (เลือกไม้เดียวกัน)"), ("other", "ไม่เห็นด้วย / ข้าม")))
SUB_DIMS = {
    "A": (("reason", "ที่มาของเกรด A", (("price", "มีเจ้าราคาหลุด"), ("flow", "เหตุผลการไหล ≥ 2 ข้อ (ไม่มีราคาหลุด)"))), _MAIN, _SIDE),
    # B เป็นทีมรองแฮนดิแคปทั้งหมดตามนิยาม (1X2 ไม่ยืนยัน / สวนต่อ) จึงไม่แยกฝั่ง · C ระบบหลักระดับต่ำ = ข้ามเสมอ จึงไม่มี
    "B": (("reason", "เหตุผลข้อเดียวที่มี", (("unbacked", "1X2 ไม่ยืนยัน"), ("fade", "ระบบสวนต่อ"))), _MAIN),
    "C": (("lvl", "ระดับความมั่นใจของระบบหลัก", (("สูง", "ระดับสูง"), ("กลาง", "ระดับกลาง"))), _SIDE),
}
TIERS = {"A": "หลักฐานราคาแข็ง", "B": "มีเหตุผล 1 ข้อ", "C": "มีแค่ระบบหลัก · ไม่มีหลักฐาน value", "D": "ข้าม"}
_PRICE_NOMS = ("ตัวจับราคาหลุด",)


def day_fix(ko, created):
    """แก้วันเตะที่ช้าไป 1 วัน: วิเคราะห์ตอนดึก (เช่น 23:38) แล้วงานค้นได้วันที่ของวันนั้นมาแต่เวลาหลังเที่ยงคืน
    (เช่น "18 00:00" ที่จริงคือ 19 00:00) -> เวลาเตะเก่ากว่าเวลาวิเคราะห์ >= 12 ชม. แต่ +1 วันแล้วอยู่ใน -1..+12 ชม.
    คืน datetime ที่แก้แล้ว (หรือค่าเดิม)"""
    if ko is None or created is None:
        return ko
    h = (ko - created).total_seconds() / 3600
    return ko + timedelta(days=1) if h <= -12 and -1 <= h + 24 <= 12 else ko


def kickoff(rec):
    """เวลาเตะ (เวลาไทย, datetime) หรือ None · แก้วันที่ช้าไป 1 วันด้วย day_fix"""
    f = rec.get("features") or {}
    k = f.get("kickoff_th")
    try:
        if k:
            ko = datetime.strptime(str(k)[:16], "%Y-%m-%d %H:%M")
            try:
                cr = datetime.strptime(str(rec.get("created"))[:16], "%Y-%m-%d %H:%M")
            except (TypeError, ValueError):
                cr = None
            return day_fix(ko, cr)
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
        side = q.side_of(f, p2["m"]) if str(p2["m"]).startswith("HDP") else "OU"
        main = "agree" if any(r["sys"] == DP.NO_VALUE for r in sup) else "other"
        if strong:
            rsn = "price" if any(r["sys"] in _PRICE_NOMS for r in ev_n) else "flow"
        else:
            rsn = "unbacked" if any(r["sys"] == "1X2 ไม่ยืนยัน" for r in ev_n) else "fade"
        out.update(tier="A" if strong else "B", pk=p2, why=[r["sys"] for r in sup], sub={"reason": rsn, "main": main, "side": side})
    elif p1:
        out.update(tier="C", pk=p1, why=[p1["sys"]],
                   sub={"lvl": (rec.get("pick") or {}).get("tier"),
                        "side": q.side_of(f, p1["m"]) if str(p1["m"]).startswith("HDP") else "OU"})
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


def stats(history):
    return q._hist_memo("rank_stats", history, lambda: _calc(history), (RANK_VER, 3))


def _calc(history):
    import blend as B
    import flowsrc as FS
    rs = sorted([r for r in history if r.get("status") == "settled" and r.get("score")], key=lambda r: str(r.get("created", "")))
    acc = {t: {"walk": [], "fwd": [], "cw": [], "cf": []} for t in "ABC"}
    sub = {(t_, d_, k_): {"walk": [], "fwd": [], "cw": [], "cf": []} for t_, dims in SUB_DIMS.items() for d_, _, ks in dims for k_, _ in ks}
    series = {t: [] for t in "ABC"}
    skip = {"walk": 0, "fwd": 0}
    for r in rs:
        is_f = str(r.get("created", "")) >= RANK_FROM
        try:
            s_ = score(r)
        except Exception:  # noqa
            continue
        t = s_["tier"]
        if t == "D" or not s_["m"]:
            skip["walk"] += 1
            skip["fwd"] += is_f
            continue
        try:
            it = B._item_best(r, s_["m"], q.settle_all(r, *r["score"]))
        except Exception:  # noqa
            it = None
        if not it:
            continue
        v = FS._clv(r, s_["m"])
        tgt = [acc[t]] + [sub[k_] for k_ in ((t, d_, (s_.get("sub") or {}).get(d_)) for d_, _, _ in SUB_DIMS.get(t, ())) if k_ in sub]
        for a in tgt:
            a["walk"].append(it)
            if v is not None:
                a["cw"].append(v)
            if is_f:
                a["fwd"].append(it)
                if v is not None:
                    a["cf"].append(v)
        series[t].append((str(r.get("created", ""))[:16], q.profit(it[0], it[1])))

    def clv(xs):
        if not xs:
            return (0, None, None)
        m = sum(xs) / len(xs)
        sd = (sum((x - m) ** 2 for x in xs) / len(xs)) ** .5
        return (len(xs), m, m / (sd / len(xs) ** .5) if sd > 0 else None)
    by = {t: {"walk": q._vs_noskill(a["walk"]), "fwd": q._vs_noskill(a["fwd"]),
              "clv_walk": clv(a["cw"]), "clv_fwd": clv(a["cf"])} for t, a in acc.items()}
    verdict = {}
    for t, x in by.items():
        f_, c_ = x["fwd"], x["clv_fwd"]
        if f_["n"] < RANK_NEED[t]:
            verdict[t] = "pending"
        else:
            verdict[t] = "pass" if (f_["profit"] > 0 and c_[1] is not None and c_[1] > 0) else "fail"
    roi = {t: (by[t]["fwd"]["profit"] / by[t]["fwd"]["n"]) if by[t]["fwd"]["n"] else None for t in "ABC"}
    order = None if any(v is None for v in roi.values()) else (roi["A"] >= roi["B"] >= roi["C"])
    subs = {k_: {"walk": q._vs_noskill(a["walk"]), "fwd": q._vs_noskill(a["fwd"]),
                 "clv_walk": clv(a["cw"]), "clv_fwd": clv(a["cf"])} for k_, a in sub.items()}
    return {"by": by, "series": series, "skip": skip, "verdict": verdict, "order": order, "sub": subs}

"""แท็บ "ครึ่งแรก": ทดสอบหลัก "ราคาสูงเต็มเวลา ≥ 3 (โดยเฉพาะต่อ ≥ 1) มักเข้าสูงครึ่งแรก" · เก็บข้อมูลตั้งแต่ 14 ธ.ค. 2026
ย้อนหลังจาก football-data.co.uk (ยุโรป 17 ลีก 36,420 คู่ · ไม่มีราคาครึ่งแรกจริง ใช้ราคาสูง/ต่ำ 2.5 ปิดของ Pinnacle ประมาณ):
  ต่อ ≥1 และเต็มเวลา ≥3: 4,423 คู่ ครึ่งแรก 0.5 เข้า 80.2% · เกินที่ตลาดคาด +4.8% (z 4.0) ก่อนหักค่าน้ำ
  ต่อ <1 แต่เต็มเวลา ≥3: 2,516 คู่ +4.4% (z 2.7) · ต่อ ≥1 แต่เต็มเวลา <3: +0.8% (ไม่มีอะไร)
  -> ตัวที่มีผลคือราคาเต็มเวลาสูง ไม่ใช่แฮนดิแคป · ส่วนเกินบางกว่าค่าน้ำตลาดครึ่งแรกปกติ (5-7%)
ไม่เปลี่ยนไม้ของระบบใด · ต้องใช้ราคาครึ่งแรกจริงที่บันทึกก่อนเตะ จึงจะรู้ว่าเจ้ามือตั้งราคาเผื่อไว้แล้วหรือยัง
14 ธ.ค. 2026 (ผู้ใช้สั่ง ก่อนมีผลไปข้างหน้า): คัดเฉพาะเจ้าบ้านต่อ ≥ 0.5/1 (−0.75) และเต็มเวลา ≥ 3
  ย้อนหลัง: 3,768 คู่ ครึ่งแรก 0.5 เข้า 80.2% · เกินที่ตลาดคาด +5.1% (z 3.9) · ทีมเยือนต่อ ≥0.75 +4.3% (z 2.0)
เกณฑ์ (ตั้งไว้ก่อนเห็นผลไปข้างหน้า): แทงสูงครึ่งแรกทุกคู่ที่เข้าเกณฑ์ ที่ราคาที่บันทึก · ครบ 150 ไม้ · กำไรบวก · z ≥ 2
v3 (17 ธ.ค. 2026 ผู้ใช้สั่ง · เริ่มนับใหม่ 18 ธ.ค. 2026 · v2 หยุดนับ: 37 คู่ 32 ไม้มีราคา +3.39 z 0.7):
  ทีมต่อ ≥ 0.5/1 ฝั่งไหนก็ได้ · สูง/ต่ำเต็มเวลา ≥ 2.5/3 (2.75) · และไม้ของระบบหลักเป็นแฮนดิแคปฝั่งทีมต่อ (รวมไม้ที่ระบบให้ข้าม)
  ย้อนหลังส่วนราคา (ไม่มีไม้ของระบบในข้อมูลชุดนั้น): 8,166 คู่ ครึ่งแรก 0.5 เข้า 77.5% · เกินที่ตลาดคาด +3.6% (z 4.0)
    ที่เส้นครึ่งแรกที่ตลาดน่าจะตั้ง +2.1% (z 2.2) · บางกว่า v2 (+5.1%) แต่ได้คู่มากขึ้นราว 2 เท่า · ส่วนที่เพิ่ม (เส้น 2.75 พอดี) +1.5% (z 0.9)
  ในข้อมูลเรา ราว 6-7 คู่ต่อวัน · เกณฑ์ผ่านเดิม: ครบ 150 ไม้ · กำไรบวก · z ≥ 2 (ราคาครึ่งแรกจริงที่บันทึกก่อนเตะ)
v4 (18 ธ.ค. 2026 ผู้ใช้สั่ง): กลับไปใช้เกณฑ์ v2 (เจ้าบ้านต่อ ≥ 0.5/1 · เต็มเวลา ≥ 3) และนับต่อจาก 14 ธ.ค. 2026 · เกณฑ์ผ่านเดิม
  เหตุผล: v3 ได้ 6 ไม้ −2.96 (น้อยเกินตัดสิน) แต่ย้อนหลังส่วนที่ v3 เพิ่มเข้ามา (เต็มเวลา 2.75) แทบไม่มีส่วนเกิน (+0.7% ที่เส้นตลาด)
  ส่วนเต็มเวลา ≥ 3 ยังมี (+3% ถึง +5%) · v3 เก็บเป็นประวัติ (หยุดนับ FH_V3_TO)
v5 (23 ธ.ค. 2026 ผู้ใช้สั่ง · ตั้งก่อนนับ): ทีมต่อ ≥ 1.5 ฝั่งไหนก็ได้ · สูง/ต่ำเต็มเวลา ≥ 3.5 · เริ่มนับใหม่ FH_FROM
  เกณฑ์ผ่านเดิม (ครบ 150 ไม้ · กำไรบวก · z ≥ 2) · v4 หยุดนับ เก็บเป็นประวัติ (qualifies_v4)
"""
import math

import football_quant_v58 as q

FH_VER = 5
FH_FROM = "2026-12-23 14:30"              # v5 เริ่มนับใหม่ (ผู้ใช้สั่ง 23 ธ.ค. 2026)
FH_V4_FROM = "2026-12-14 00:00"           # v4 (= เกณฑ์ v2) นับตั้งแต่ · หยุดที่ FH_FROM
FH_FROM_V2 = FH_V4_FROM
FH_OU_MIN_V5, FH_FAV_MIN_V5 = 3.5, 1.5   # เกณฑ์ปัจจุบัน v5: เต็มเวลา ≥ 3.5 · ทีมต่อ ≥ 1.5 ฝั่งไหนก็ได้
FH_V3_FROM, FH_V3_TO = "2026-12-18 00:00", "2026-12-18 09:30"   # v3 (หยุดนับ · ประวัติ)
FH_NEED, FH_Z = 150, 2.0
FH_OU_MIN_V2, FH_HOME_MIN = 3.0, 0.75    # เกณฑ์ v4 (ประวัติ): เต็มเวลา ≥ 3 · เจ้าบ้านต่อ ≥ 0.5/1
FH_OU_MIN, FH_FAV_MIN = 2.75, 0.75       # เกณฑ์ v3 (ประวัติ): เต็มเวลา ≥ 2.5/3 · ทีมต่อฝั่งไหนก็ได้ ≥ 0.5/1
FH_HDP_BIG = 1.0                # แยกกลุ่มย่อย: ทีมต่อ ≥ 1 / ต่อ 0.5/1
FH_SHARE = 0.445                # สัดส่วนประตูครึ่งแรกเฉลี่ย (football-data 36,420 คู่) -> ใช้ประมาณราคายุติธรรมครึ่งแรก

STUDY = [  # (กลุ่ม, คู่, ครึ่งแรก 0.5 เข้า, เกินที่ตลาดคาด, z)
    ("ทั้งหมด", 36420, 0.699, 0.012, 2.44),
    ("ทีมต่อ ≥0.5/1 ฝั่งไหนก็ได้ · เต็มเวลา ≥2.5/3 (v3 หยุดนับ · ไม่รวมเงื่อนไขไม้ของระบบ)", 8166, 0.775, 0.036, 3.95),
    ("ส่วนที่ v3 เพิ่ม: เต็มเวลา 2.5/3 พอดี", 2990, 0.733, 0.015, 0.93),
    ("ทีมเยือนต่อ ≥0.5/1 · เต็มเวลา ≥2.5/3", 2319, 0.771, 0.033, 1.92),
    ("เจ้าบ้านต่อ ≥0.5/1 · เต็มเวลา ≥3 (เกณฑ์นี้)", 3768, 0.802, 0.051, 3.91),
    ("เจ้าบ้านต่อ 0.5/1 · เต็มเวลา ≥3", 484, 0.783, 0.045, 1.21),
    ("เจ้าบ้านต่อ ≥1 · เต็มเวลา ≥3", 3284, 0.805, 0.052, 3.72),
    ("ทีมเยือนต่อ ≥0.5/1 · เต็มเวลา ≥3 (กลุ่มเทียบ)", 1408, 0.794, 0.043, 2.01),
    ("เจ้าบ้านต่อ ≥0.5/1 · เต็มเวลา <3 (กลุ่มเทียบ)", 5588, 0.706, 0.022, 1.79),
]


def _v5_rule(f):
    return (bool(f.get("has_ou")) and (f.get("ou_c") or 0) >= FH_OU_MIN_V5 - 1e-9
            and abs(f.get("line_c") or 0) >= FH_FAV_MIN_V5 - 1e-9)


def _v4_rule(f):
    return (bool(f.get("has_ou")) and (f.get("ou_c") or 0) >= FH_OU_MIN_V2 - 1e-9
            and (f.get("line_c") or 0) <= -FH_HOME_MIN + 1e-9)


def qualifies(rec):
    """เกณฑ์ปัจจุบัน v5: ทีมต่อ ≥ 1.5 ฝั่งไหนก็ได้ · เต็มเวลา ≥ 3.5 · วิเคราะห์ตั้งแต่ FH_FROM"""
    return _v5_rule(rec.get("features") or {}) and str(rec.get("created") or "") >= FH_FROM


def qualifies_v4(rec):
    """v4 (14–23 ธ.ค. 2026 · หยุดนับ): เจ้าบ้านต่อ ≥0.5/1 · เต็มเวลา ≥3"""
    return _v4_rule(rec.get("features") or {}) and FH_V4_FROM <= str(rec.get("created") or "") < FH_FROM


def qualifies_any(rec):
    """ราคาครึ่งแรกจาก API (apiodds ③): คู่ตามเกณฑ์ v4 (ไม่มีวันหยุด · จักรวาลเดิมของการทดสอบ ③) หรือ v5"""
    f = rec.get("features") or {}
    c = str(rec.get("created") or "")
    return (_v4_rule(f) and c >= FH_V4_FROM) or (_v5_rule(f) and c >= FH_FROM)


def qualifies_v3(rec):
    """v3 (18 ธ.ค. 2026 · หยุดนับ): ทีมต่อ ≥0.5/1 ฝั่งไหนก็ได้ · เต็มเวลา ≥2.5/3 · ไม้ของระบบหลักเป็นแฮนดิแคปฝั่งทีมต่อ"""
    f = rec.get("features") or {}
    mk = str((rec.get("pick") or {}).get("market") or "")
    return (bool(f.get("has_ou")) and (f.get("ou_c") or 0) >= FH_OU_MIN - 1e-9
            and abs(f.get("line_c") or 0) >= FH_FAV_MIN - 1e-9
            and mk.startswith("HDP") and q.side_of(f, mk) == "FAV"
            and FH_V3_FROM <= str(rec.get("created") or "") < FH_V3_TO)


def big_hdp(rec):
    return abs((rec.get("features") or {}).get("line_c") or 0) >= FH_HDP_BIG - 1e-9


def home_fav(rec):
    return ((rec.get("features") or {}).get("line_c") or 0) < 0


# ---------------------------------------------------------------- แบบจำลองประตู (Poisson)
def _pois(lam, G=15):
    p, out = math.exp(-lam), []
    for k in range(G + 1):
        out.append(p)
        p *= lam / (k + 1)
    return out


def _over_ev(lam, line):
    """(P ชนะ, P แพ้) เฉลี่ยตามครึ่งเส้นของเส้นเอเชีย สำหรับฝั่งสูง"""
    pr = _pois(lam)
    w = lo = 0.0
    parts = q.split_line(line)
    for L in parts:
        w += sum(p for k, p in enumerate(pr) if k > L + 1e-9)
        lo += sum(p for k, p in enumerate(pr) if k < L - 1e-9)
    return w / len(parts), lo / len(parts)


def fair_over_water(lam, line):
    w, lo = _over_ev(lam, line)
    return lo / w if w > 0 else None


def lam_ft(rec):
    """ประตูคาดหมายเต็มเวลาจากเส้น/ค่าน้ำสูงต่ำตอนวิเคราะห์ (ตัดค่าต๋งแล้ว)"""
    f = rec.get("features") or {}
    try:
        line, ow, uw = float(f["ou_c"]), float(f["over_water_c"]), float(f["under_water_c"])
    except (KeyError, TypeError, ValueError):
        return None
    if ow <= 0 or uw <= 0:
        return None
    target = q._fair_dec(ow, uw) - 1.0                 # ค่าน้ำยุติธรรมฝั่งสูง
    lo_, hi_ = 0.2, 8.0
    for _ in range(60):                                # ค่าน้ำยุติธรรมฝั่งสูงลดลงเมื่อประตูคาดหมายเพิ่ม
        mid = (lo_ + hi_) / 2
        fw = fair_over_water(mid, line)
        if fw is None or fw > target:
            lo_ = mid
        else:
            hi_ = mid
    return (lo_ + hi_) / 2


def fh_model(rec, line=None):
    """{lam1, p05 (โอกาสครึ่งแรกมีประตู), line (เส้นครึ่งแรกที่ใกล้ราคาเสมอ), water (ค่าน้ำยุติธรรมฝั่งสูงที่ line)}"""
    lft = lam_ft(rec)
    if not lft:
        return None
    l1 = lft * FH_SHARE
    if line is None:                                   # เส้นที่ค่าน้ำยุติธรรมใกล้ 1.0 ที่สุด
        line = min((x / 4 for x in range(2, 13)), key=lambda L: abs(math.log(max(fair_over_water(l1, L) or 99, 1e-6))))
    return {"lam_ft": lft, "lam1": l1, "p05": 1 - math.exp(-l1), "line": line, "water": fair_over_water(l1, line)}


# ---------------------------------------------------------------- บันทึก (แอปเป็นผู้เขียนเพียงผู้เดียว)
def _find(store, rid):
    return next((r for r in store.history if r["id"] == rid), None)


def check_price(line, ow, uw):
    if not (0.25 <= line <= 4.0) or abs(line * 4 - round(line * 4)) > 1e-6:
        return "เส้นครึ่งแรกต้องเป็นทีละ 0.25 ระหว่าง 0.25 ถึง 4"
    if not (0.3 <= ow <= 2.5 and 0.3 <= uw <= 2.5):
        return "ค่าน้ำต้องอยู่ระหว่าง 0.30 ถึง 2.50 (แบบฮ่องกง)"
    mg = 1 / (1 + ow) + 1 / (1 + uw) - 1
    if not (-0.01 <= mg <= 0.15):
        return f"ค่าต๋งรวมสองฝั่ง {mg:+.1%} ผิดรูป (ปกติ 2-10%) · ตรวจว่าใส่ค่าน้ำสูง/ต่ำสลับกันไหม"
    return None


def set_price(store, rid, line, ow, uw):
    rec = _find(store, rid)
    if rec is None or rec.get("status") != "pending":
        raise ValueError("ใส่ราคาครึ่งแรกได้เฉพาะคู่ที่ยังรอผล (ราคาต้องเป็นก่อนเตะ)")
    prob = check_price(line, ow, uw)
    if prob:
        raise ValueError(prob)
    fh = dict(rec.get("fh") or {})
    fh.update(line=round(float(line), 2), over=round(float(ow), 3), under=round(float(uw), 3),
              at=q.now_th("%Y-%m-%d %H:%M"), ver=FH_VER)
    rec["fh"] = fh
    store.save()
    return fh


def ht_problem(rec, hh, ah, ft=None):
    ft = ft or rec.get("score")
    if hh < 0 or ah < 0:
        return "สกอร์ติดลบไม่ได้"
    if ft and (hh > ft[0] or ah > ft[1]):
        return f"สกอร์ครึ่งแรก {hh}-{ah} มากกว่าสกอร์จบเกม {ft[0]}-{ft[1]}"
    return None


def apply_ht(rec, hh, ah, ft=None):
    """ใส่สกอร์ครึ่งแรกลงรายการ (ยังไม่บันทึกไฟล์) · ft = สกอร์จบเกม (ตอนใส่พร้อมผล) · คืนข้อความปัญหา หรือ None"""
    p = ht_problem(rec, hh, ah, ft)
    if p:
        return p
    fh = dict(rec.get("fh") or {})
    fh["ht"] = [int(hh), int(ah)]
    fh["ht_at"] = q.now_th("%Y-%m-%d %H:%M")
    rec["fh"] = fh
    return None


def set_ht(store, rid, hh, ah):
    rec = _find(store, rid)
    if rec is None:
        raise ValueError("ไม่พบรายการ")
    p = apply_ht(rec, hh, ah)
    if p:
        raise ValueError(p)
    store.save()
    return rec["fh"]


# ---------------------------------------------------------------- ตัวนับไปข้างหน้า
def _z_goals(rows):
    """ประตูครึ่งแรกจริง เทียบที่ตลาดเต็มเวลาคาด (Poisson)"""
    act = sum(a for a, _ in rows)
    ex = sum(e for _, e in rows)
    return act, ex, (act - ex) / math.sqrt(ex) if ex > 0 else 0.0


def _z_hits(rows):
    n = len(rows)
    hit = sum(h for h, _ in rows)
    ex = sum(p for _, p in rows)
    var = sum(p * (1 - p) for _, p in rows)
    return n, hit, ex, (hit - ex) / math.sqrt(var) if var > 0 else 0.0


def stats(history):
    """ผลไปข้างหน้าตั้งแต่ FH_FROM ของคู่ที่เข้าเกณฑ์ปัจจุบัน (v3 = ประวัติ ใน out["v3"])
    money: แทงสูงครึ่งแรกที่ราคาที่บันทึกก่อนเตะ (เกณฑ์หลัก) · goals/hits: ไม่ต้องมีราคา ใช้สกอร์ครึ่งแรก + ราคาเต็มเวลา"""
    qual = [r for r in history if qualifies(r)]
    out = {"qual": len(qual), "pending": 0, "priced": 0, "need_ht": [], "groups": {}}
    groups = {"all": [], "home": [], "away": []}
    for r in qual:
        fh = r.get("fh") or {}
        if r.get("status") == "pending":
            out["pending"] += 1
        if fh.get("line"):
            out["priced"] += 1
        elif r.get("status") == "pending":
            out["pend_noprice"] = out.get("pend_noprice", 0) + 1
        if r.get("status") != "settled" or not r.get("score"):
            continue
        if not fh.get("ht"):
            out["need_ht"].append(r)
            continue
        if ht_problem(r, *fh["ht"]):                   # สกอร์จบเกมถูกแก้ทีหลังจนขัดกัน -> ไม่นับจนกว่าจะแก้
            out["need_ht"].append(r)
            continue
        mdl = fh_model(r, fh.get("line"))
        g = sum(fh["ht"])
        row = {"rec": r, "g": g, "mdl": mdl}
        if fh.get("line") and fh.get("over") and fh.get("under"):
            row["hv"] = q.halves_ou("over", fh["line"], fh["ht"][0], fh["ht"][1])
        groups["all"].append(row)
        groups["home" if home_fav(r) else "away"].append(row)
    for k, rows in groups.items():
        money = [(x["hv"], x["rec"]["fh"]["over"], x["rec"]["fh"]["under"]) for x in rows if "hv" in x]
        gm = [(x["g"], x["mdl"]["lam1"]) for x in rows if x["mdl"]]
        h05 = [(1 if x["g"] >= 1 else 0, x["mdl"]["p05"]) for x in rows if x["mdl"]]
        a, e, zg = _z_goals(gm)
        n5, hit5, ex5, z5 = _z_hits(h05)
        out["groups"][k] = {"n": len(rows), "money": q._vs_noskill(money), "goals": (len(gm), a, e, zg),
                            "h05": (n5, hit5, ex5, z5), "rows": rows}
    m = out["groups"]["all"]["money"]
    out["pass"] = m["n"] >= FH_NEED and m["profit"] > 0 and m["z"] >= FH_Z
    v3 = []                                            # v3 (หยุดนับ) · แสดงเป็นประวัติ
    v3n = 0
    for r in history:
        if not qualifies_v3(r):
            continue
        v3n += 1
        fh = r.get("fh") or {}
        if r.get("status") == "settled" and r.get("score") and not fh.get("ht") and r not in out["need_ht"]:
            out["need_ht"].append(r)                   # ยังใส่สกอร์ครึ่งแรกของคู่ v3 ได้ (ปิดบัญชี)
        if r.get("status") == "settled" and fh.get("ht") and fh.get("line") and fh.get("over") and fh.get("under"):
            v3.append((q.halves_ou("over", fh["line"], fh["ht"][0], fh["ht"][1]), fh["over"], fh["under"]))
    out["v3"] = {"qual": v3n, "money": q._vs_noskill(v3)}
    v4, v4n = [], 0                                    # v4 (หยุดนับ 23 ธ.ค. 2026) · แสดงเป็นประวัติ
    for r in history:
        if not qualifies_v4(r):
            continue
        v4n += 1
        fh = r.get("fh") or {}
        if r.get("status") == "settled" and r.get("score") and not fh.get("ht") and r not in out["need_ht"]:
            out["need_ht"].append(r)
        if r.get("status") == "settled" and fh.get("ht") and fh.get("line") and fh.get("over") and fh.get("under"):
            v4.append((q.halves_ou("over", fh["line"], fh["ht"][0], fh["ht"][1]), fh["over"], fh["under"]))
    out["v4"] = {"qual": v4n, "money": q._vs_noskill(v4)}
    return out

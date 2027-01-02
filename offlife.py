"""⏳ ราคาหลุดอยู่ได้นานแค่ไหน (เจ้าของสั่ง 1 ม.ค. 2027 "merge แล้วเริ่มทำเลยครับ") · ดูอย่างเดียว ไม่เปลี่ยนกฎหรือเกณฑ์ใด

ใช้คลังเส้นทางราคา 🛤️ afpath (เก็บทุกราคาที่ดึงมา ตั้งแต่ 30 ธ.ค. 2026) ดูไม้ ④ / ④h / ④x ที่นับ ว่าหลังระบบเจอ ราคาเดิมอยู่ได้อีกกี่นาที
· "ราคาเดิมหาย" = รอบดึงแรกหลังเจอที่เจ้านั้นเปลี่ยนเรต หรือน้ำฝั่งที่แทงต่ำกว่าน้ำที่เจอเกิน LIFE_TOL
· "ได้เปรียบหาย" = รอบดึงแรกที่ (1 + น้ำเจ้านั้นตอนนั้น) × โอกาสยุติธรรม Pinnacle ตอนนั้น − 1 < AS_EV4 (หรือเรตไม่ตรง Pinnacle)
· ยังไม่หายถึงรอบสุดท้ายก่อนเตะ = อยู่ถึงราคาปิด (ตัดข้อมูลตรงนั้น) · รู้ได้ละเอียดเท่าความถี่ที่ดึง (ราว 50 นาที ช่วงใกล้เตะ 5 นาที)
  และ API-Football อัปเดตราคาราว 2 ชม./ครั้ง จึงเป็นค่าประมาณ ไม่ใช่เวลาจริงที่เจ้าเปลี่ยนราคา
"""
import os
import statistics as _st

LIFE_TOL = 0.005                 # น้ำลดไม่เกินนี้ถือว่าราคาเดิม (ปัดเศษ)
CHECKS = (15, 30, 60, 120)       # นาทีหลังเจอ
_CACHE = globals().get("_CACHE") or {}


def _at(series, t):
    """[[เวลา, ...ราคา], ...] -> ราคา ณ เวลา t (แถวล่าสุดที่ ≤ t) หรือ None"""
    cur = None
    for r in series or []:
        if r[0] <= t:
            cur = r[1:]
        else:
            break
    return cur


def _side_w(f, px):
    """ราคาเจ้านั้น ณ เวลาหนึ่ง -> (เรต, น้ำฝั่งที่แทง) · x12 เรต = None"""
    if px is None:
        return None
    if f["kind"] == "x12":
        try:
            return None, float(px[("h", "d", "a").index(f["side"])]) - 1
        except (ValueError, IndexError, TypeError):
            return None
    if f["kind"] == "o05":                              # ④o: คลังเก็บ [น้ำสูง, น้ำต่ำ] ไม่มีเรต
        return None, px[0 if f["side"] == "a" else 1]
    return px[0], (px[1] if f["side"] == "a" else px[2])


def _fair(f, pin):
    """ราคา Pinnacle ณ เวลาหนึ่ง -> (เรต, โอกาสยุติธรรมฝั่งที่แทง) หรือ None"""
    if pin is None:
        return None
    try:
        if f["kind"] == "x12":
            inv = [1 / float(x) for x in pin[:3]]
            return None, inv[("h", "d", "a").index(f["side"])] / sum(inv)
        if f["kind"] == "o05":
            ia, ib = 1 / (1 + pin[0]), 1 / (1 + pin[1])
            return None, (ia if f["side"] == "a" else ib) / (ia + ib)
        ia, ib = 1 / (1 + pin[1]), 1 / (1 + pin[2])
        pa = ia / (ia + ib)
        return pin[0], (pa if f["side"] == "a" else 1 - pa)
    except (ZeroDivisionError, TypeError, ValueError, IndexError):
        return None


def life(f, m):
    """ไม้ 1 ไม้ + คู่ในคลัง afpath -> {"gone", "lost", "obs", "gap"} (นาทีหลังเจอ · None = ยังไม่หาย) หรือ None ถ้าไม่มีข้อมูล"""
    import afpath as AP
    import apiscan as SC
    from datetime import datetime
    try:
        t0 = AP.tmin(datetime.strptime(f["at"][:16], "%Y-%m-%d %H:%M"))
        ko = AP.tmin(datetime.strptime(f["ko"][:16], "%Y-%m-%d %H:%M"))
    except (KeyError, ValueError):
        return None
    ser = ((m.get("p") or {}).get(f["kind"]) or {})
    bk, pn = ser.get(str(f.get("cid"))), ser.get(SC.AS_PIN)
    fs = [t for t in m.get("f") or [] if t0 < t < ko]
    if not bk:
        return None
    gone = lost = None
    for t in fs:
        cur = _side_w(f, _at(bk, t))
        same = cur is not None and (f["kind"] in ("x12", "o05") or abs(cur[0] - f["line"]) < 1e-9) and cur[1] >= f["w"] - LIFE_TOL
        if gone is None and not same:
            gone = t - t0
        if lost is None:
            fr = _fair(f, _at(pn, t))
            ok = (cur is not None and fr is not None and (f["kind"] in ("x12", "o05") or (abs(cur[0] - f["line"]) < 1e-9 and abs(fr[0] - f["line"]) < 1e-9))
                  and (1 + cur[1]) * fr[1] - 1 >= SC.AS_EV4)
            if not ok:
                lost = t - t0
        if gone is not None and lost is not None:
            break
    obs = (fs[-1] - t0) if fs else 0
    return {"gone": gone, "lost": lost, "obs": obs, "gap": (fs[0] - t0) if fs else None, "lead": ko - t0}


def _flags(state, db):
    """ไม้ที่นับของ ④ ④h ④x (เตะแล้วใน state + ที่ยังเปิดใน db) -> [(ระบบ, ไม้)] ไม่ซ้ำ"""
    import apiscan as SC
    out, seen = [], set()
    for nm, stk, dbk, fn in (("④", "api_scan", "scan", SC.counted), ("④h", "api_scan_h", "scan_h", SC.counted_h),
                             ("④x", "api_scan_x", "scan_x", SC.counted_x), ("④o", "api_scan_o", "scan_o", SC.counted_o)):
        for f in list((state or {}).get(stk) or []) + list((((db or {}).get(dbk) or {}).get("flags") or {}).values()):
            try:
                k = (f["mid"], f["kind"], f["side"])
            except KeyError:
                continue
            if k in seen or not fn(f):
                continue
            seen.add(k)
            out.append((nm, f))
    return out


def _path_of(data_dir, day, mid):
    import afpath as AP
    p = AP._file(data_dir, day)
    try:
        mt = os.path.getmtime(p)
    except OSError:
        mt = None
    if day in AP._MEM:                                  # ถืออยู่ในหน่วยความจำ (เธรด apiodds) = ใหม่สุด
        return (AP._MEM[day].get("m") or {}).get(mid)
    c = _CACHE.get(day)
    if not c or c[0] != mt:
        c = _CACHE[day] = (mt, AP.load_day(data_dir, day))
    return (c[1].get("m") or {}).get(mid)


def rows(state, db, data_dir):
    """-> [{"sys", "f", "life"}] เฉพาะไม้ที่มีเส้นทางราคาในคลัง"""
    out = []
    for nm, f in _flags(state, db):
        m = _path_of(data_dir, str(f.get("ko", ""))[:10], f.get("mid"))
        if not m:
            continue
        lf = life(f, m)
        if lf:
            out.append({"sys": nm, "f": f, "life": lf})
    return out


def summary(rs, key="gone"):
    """-> {"n", "med_gone", "n_gone", "alive": {นาที: (ยังอยู่, ที่ดูได้)}, "close": (อยู่ถึงปิด, ทั้งหมดที่ดูถึงปิด), "gap"}"""
    n = len(rs)
    gs = [r["life"][key] for r in rs if r["life"][key] is not None]
    alive = {}
    for c in CHECKS:
        a = d = 0
        for r in rs:
            g = r["life"][key]
            if g is not None and g <= c:
                d += 1
            elif r["life"]["obs"] >= c or r["life"]["lead"] <= c:
                a += 1
                d += 1
        alive[c] = (a, d)
    cl = sum(1 for r in rs if r["life"][key] is None)
    gaps = [r["life"]["gap"] for r in rs if r["life"]["gap"] is not None]
    return {"n": n, "n_gone": len(gs), "med_gone": _st.median(gs) if gs else None, "alive": alive, "close": (cl, n),
            "gap": _st.median(gaps) if gaps else None}

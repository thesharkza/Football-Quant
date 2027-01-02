"""ผลจริงของราคาหลุด (apiscan) และราคาขยับแรง (apimove) · 18 ธ.ค. 2026 ผู้ใช้สั่ง "วัดผลด้วย"
· หลังเตะ AR_AFTER นาที: ดึงตารางแข่งของวันนั้น (1 ครั้งได้สกอร์ทุกคู่ · แคช AR_TTL) -> ใส่สกอร์ใน flag["res"]
  ยกเลิก/เลื่อน -> "void" · เกิน AR_GIVEUP ชม. ยังไม่จบ -> "none"
· กำไร = แทงฝั่งที่ flag ระบุ ที่เรตและค่าน้ำตอนเห็น (ราคาหลุด: น้ำของเจ้าที่หลุด · ขยับแรง: ราคาดีที่สุดในเรตนั้น)
· ดูประกอบเท่านั้น: เกณฑ์ผ่าน/ไม่ผ่านของ ④ ⑤ ยังเป็น CLV ตามที่เขียนไว้ก่อน (ผลแข่งมีโชคมาก ต้องใช้ไม้จำนวนมาก)
· โควตา: เรียกเฉพาะเมื่อใช้ทั้งวันไม่ถึง apiodds.SCAN_BUDGET · ไม่เกิน AR_DAYS วันต่อรอบ"""
from pmark import pm as _pm
from datetime import datetime, timedelta

AR_AFTER = 150           # นาทีหลังเวลาเตะ
AR_TTL = 3600            # วินาที: ตารางแข่งของวันเดียวกันดึงซ้ำได้ไม่บ่อยกว่านี้
AR_GIVEUP = 8            # ชม. หลังเตะ: ยังไม่จบ = ไม่มีผล
AR_DAYS = 2
VOID = (-10, -11, -12, -13, -14)


def _p(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None


def _sched_day(ko):
    import livescore as LS
    return (ko - timedelta(hours=LS.LS_DAY_SHIFT, minutes=30)).strftime("%Y-%m-%d")


def _put(f, m, now, LS):
    """ใส่ผลจากแถวตาราง -> True ถ้าใส่แล้ว"""
    ko = _p(f["ko"])
    if m and f.get("half") and LS.ht_ready(m) and m.get("status") not in VOID and not m.get("_noht"):
        f["res"] = LS.ht(m)
        if LS.finished(m):
            f["ft"] = LS.ft(m)
        return True
    if m and LS.finished(m) and m.get("homeScore") is not None and not f.get("half"):
        f["res"] = LS.ft(m)
        return True
    if m and m.get("status") in VOID:
        f["res"] = "void"
        return True
    if now > ko + timedelta(hours=AR_GIVEUP):
        f["res"] = "none"
        return True
    return False


def fill(flags, key, now, rows=None):
    """flags = รายการ dict (scan/move) -> จำนวนที่ใส่ผลรอบนี้ · เรียก API ผ่าน livescore.fetch_day (นับโควตา)
    rows = ตารางแข่ง API-Football แบบ iSports (afodds.sched · 23 ธ.ค. 2026) -> ใช้ก่อน · รหัส "af…" ไม่ถาม iSports"""
    import livescore as LS
    need = {}
    got = 0
    for f in flags:
        ko = _p(f.get("ko"))
        if f.get("res") is not None or ko is None or now < ko + timedelta(minutes=AR_AFTER):
            continue
        if rows is not None and str(f.get("mid")) in rows:
            if _put(f, rows[str(f.get("mid"))], now, LS):
                got += 1
            continue
        if str(f.get("mid", "")).startswith("af"):
            if now > ko + timedelta(hours=AR_GIVEUP):
                f["res"] = "none"
                got += 1
            continue
        need.setdefault(_sched_day(ko), []).append(f)
    for day in sorted(need)[:AR_DAYS]:
        try:
            rows = {str(m.get("matchId")): m for m in LS.fetch_day(day, key, AR_TTL)}
        except LS.LSError:
            continue
        for f in need[day]:
            m = rows.get(str(f.get("mid")))
            ko = _p(f["ko"])
            if m and f.get("half") and LS.ht_ready(m) and m.get("status") not in VOID:   # ⑫ ครึ่งแรก: สกอร์ครึ่งแรก
                f["res"] = LS.ht(m)
                if LS.finished(m):
                    f["ft"] = LS.ft(m)
                got += 1
            elif m and LS.finished(m):
                f["res"] = LS.ft(m)
                got += 1
            elif m and m.get("status") in VOID:
                f["res"] = "void"
                got += 1
            elif now > ko + timedelta(hours=AR_GIVEUP):
                f["res"] = "none"
                got += 1
    return got


def bet(f, kind_line):
    """flag + (ตลาด, เรตมุมเจ้าบ้าน/เส้นสูงต่ำ) -> (halves, กำไรต่อหน่วย) หรือ None"""
    import football_quant_v58 as q
    res, w = f.get("res"), f.get("w")
    if not isinstance(res, list) or w is None:
        return None
    kind, L = kind_line
    kind = {"hdph": "hdp", "ouh": "ou", "o05": "ou"}.get(kind, kind)     # ④h ครึ่งแรก · ④o ครึ่งแรก 0.5 (res = สกอร์ครึ่งแรก)
    hg, ag = res
    if kind == "x12":                                    # ④x 1X2 (1 ม.ค. 2027) · ผล 90 นาที · ชนะได้น้ำ แพ้เสียทุน
        won = {"h": hg > ag, "d": hg == ag, "a": hg < ag}.get(f["side"])
        if won is None:
            return None
        hv = [1 if won else -1]
        return hv, q.profit(hv, w)
    if kind == "hdp":
        hv = q.halves_hdp("home" if f["side"] == "a" else "away", L, hg, ag)
    else:
        hv = q.halves_ou("over" if f["side"] == "a" else "under", L, hg, ag)
    return hv, q.profit(hv, w)


def line_scan(f):
    return f["kind"], f["line"]


def line_move(f):
    return f["kind"], (f.get("to") or [None])[0]


def summary(flags, line_of):
    """-> {"n", "w", "d", "l", "profit", "roi", "void"}"""
    n = w = d = l_ = 0
    pf = 0.0
    void = 0
    for f in flags:
        if f.get("res") in ("void", "none"):
            void += 1
            continue
        b = bet(f, line_of(f))
        if not b:
            continue
        hv, p = b
        r = sum(hv) / len(hv)
        n += 1
        pf += p
        w += r > 0
        d += r == 0
        l_ += r < 0
    return {"n": n, "w": w, "d": d, "l": l_, "profit": pf, "roi": (pf / n) if n else None, "void": void}


def text(s):
    if not s["n"]:
        return "ยังไม่มีคู่ที่จบ" + (f" (ยกเลิก/ไม่มีผล {s['void']})" if s["void"] else "")
    return (f"{s['n']} ไม้ · ได้ {s['w']} เสมอ {s['d']} เสีย {s['l']} · กำไร {_pm(s['profit'], 2)} หน่วย (ROI {s['roi']:+.1%})"
            + (f" · ยกเลิก/ไม่มีผล {s['void']}" if s["void"] else ""))


def cell(f, line_of):
    """ข้อความผลของหนึ่งไม้ (ตาราง)"""
    r = f.get("res")
    if r is None:
        return ""
    if r == "void":
        return "ยกเลิก/เลื่อน"
    if r == "none":
        return "ไม่มีผล"
    b = bet(f, line_of(f))
    if not b:
        return f"{r[0]}-{r[1]}"
    hv, p = b
    rr = sum(hv) / len(hv)
    mark = "✅" if rr > 0 else ("➖" if rr == 0 else "❌")
    return f"{r[0]}-{r[1]} {mark} {p:+.2f}"


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

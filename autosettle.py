"""บันทึกผลอัตโนมัติหลังเกมจบ (เจ้าของสั่ง 23 ธ.ค. 2026: "หลังจากบอลจบแล้วให้บันทึกสกอร์ แล้วบันทึกอัตโนมัติเลย")

apiodds._loop เรียก step() หลัง livescore.prefetch (ทุก PF_GAP วินาที) · อ่านจากตารางแข่งในแคชเท่านั้น ไม่เรียก API เพิ่ม
(prefetch ดึงตารางวันนั้นไว้ให้แล้ว 110 นาที – 6 ชม. หลังเตะ)

บันทึกเฉพาะคู่ที่ปลอดภัย:
  · ยังรอผล และรู้รหัสคู่ใน API แน่นอน (rec["api_auto"]["mid"] หรือ rec["ls"]["mid"]) -> ไม่จับคู่จากชื่อ กันสกอร์ผิดคู่
  · คู่นั้นในตารางจบแล้ว (status -1)
  · สกอร์ 90 นาทีชัด: ถ้ามี extraExplain (ต่อเวลา/จุดโทษ) สกอร์ 90 นาทีในนั้นต้องตรงกับสกอร์หลัก ไม่งั้นข้าม (ให้บันทึกเอง)
บันทึกแบบเดียวกับปุ่ม "บันทึกผลจริง": ใส่สกอร์ครึ่งแรก (fhalf.apply_ht) + q.do_settle (เรียนรู้ + บันทึก + ซิงก์ชีต)
ไม้กระดาษ = ค่าตั้งต้นของผู้ใช้ (params risk_paper_default) เหมือนกล่องในหน้าต่าง · rec["auto_settle"] = เวลาที่บันทึกอัตโนมัติ
คู่ที่บันทึกไม่ได้ยังกดบันทึกเองในแท็บบันทึกผลได้ตามปกติ
"""
from datetime import timedelta

import football_quant_v58 as q

AS_MAX = 10                       # คู่สูงสุดต่อรอบ
AS_AF_AFTER = 110                 # นาทีหลังเตะ: เริ่มหาคู่เก่าในตาราง API-Football ด้วยชื่อ/เวลา
AS_WIN_H = 30                     # ดูเฉพาะคู่ที่เตะไม่เกินกี่ ชม.ที่แล้ว
STATUS = globals().get("STATUS", {})


def mid_of(rec):
    """รหัสคู่ใน API ที่รู้แน่นอน -> str หรือ None"""
    for v in ((rec.get("api_auto") or {}).get("mid"), (rec.get("ls") or {}).get("mid")):
        s = str(v).strip() if v is not None else ""
        if s.isdigit() or (s.startswith("af") and s[2:].isdigit()):
            return s
    return None


def score90(m):
    """สกอร์ 90 นาทีจากแถวตาราง -> [h, a] หรือ None (ต่อเวลา/จุดโทษที่สกอร์ไม่ชัด)"""
    try:
        h, a = int(m.get("homeScore")), int(m.get("awayScore"))
    except (TypeError, ValueError):
        return None
    ex = m.get("extraExplain")
    if isinstance(ex, dict) and ex.get("homeScore") is not None and ex.get("awayScore") is not None:
        try:
            if [int(ex["homeScore"]), int(ex["awayScore"])] != [h, a]:
                return None
        except (TypeError, ValueError):
            return None
    return [h, a]


def _cached_rows():
    import livescore as LS
    out = {}
    for _d, (_t, rows) in list(LS._CACHE.items()):
        for m in rows or []:
            if m.get("matchId") is not None:
                out[str(m["matchId"])] = m
    return out


def due(history, now, rows=None, extra=None):
    """[(rec, แถวตาราง, สกอร์ 90 นาที)] ที่บันทึกอัตโนมัติได้ · extra = {rid: แถว} ที่จับคู่จากตาราง API-Football ด้วยชื่อ/เวลา"""
    import livescore as LS
    import rank
    rows = rows if rows is not None else _cached_rows()
    out = []
    for r in history:
        if r.get("status") != "pending":
            continue
        mid = mid_of(r)
        m = rows.get(mid) if mid else None
        if (not m or not LS.finished(m)) and extra:
            m = extra.get(r.get("id"))
        if not m or not LS.finished(m):
            continue
        ko = rank.kickoff(r)
        if ko is None or now - ko > timedelta(hours=AS_WIN_H) or now < ko:
            continue
        sc = score90(m)
        if sc is None:
            continue
        out.append((r, m, sc))
    return out


def on(state):
    """สวิตช์ state["auto_settle"] (ค่าเริ่มต้น = เปิด)"""
    return (state or {}).get("auto_settle", True) is not False


def step(data_dir, now=None):
    """บันทึกคู่ที่จบแล้ว -> จำนวนคู่ที่บันทึก"""
    import apiodds as AO
    import fhalf as FH
    import livescore as LS
    now = (now or AO._now()).replace(tzinfo=None)
    store = q.Store(data_dir)
    if not on(store.state):
        STATUS["state"] = "ปิดอยู่"
        return 0
    STATUS["state"] = "ทำงานอยู่"
    STATUS["at"] = now.strftime("%Y-%m-%d %H:%M")
    rows = _cached_rows()
    try:                                               # ตารางแข่ง API-Football (afodds · 24 ธ.ค. 2026): รหัส "af…" + alias รหัส iSports
        import afodds as AFO
        for mid_, m_ in list(AFO.ROWS.items()):
            if m_.get("status") == -1 and m_.get("homeScore") is not None and not (rows.get(mid_) and LS.finished(rows[mid_])):
                rows[mid_] = m_
    except Exception as e:  # noqa
        STATUS["af_err"] = f"{type(e).__name__}: {str(e)[:160]}"
    try:                                               # สำรองจาก API-Football เมื่อ iSports ไม่มีผล (afb · 23 ธ.ค. 2026 เจ้าของสั่ง)
        import afb as AFB
        for mid_, m_ in AFB.score_rows(data_dir, store.history, now, rows).items():
            if not (rows.get(mid_) and LS.finished(rows[mid_])):
                rows[mid_] = m_
    except Exception as e:  # noqa
        STATUS["af_err"] = f"{type(e).__name__}: {str(e)[:160]}"
    extra = {}                                         # คู่เก่า (รหัส iSports/ไม่มีรหัส) ที่ยังไม่มีผล -> หาในตาราง API-Football ด้วยเวลาเตะ + ชื่อทีม (24 ธ.ค. 2026)
    try:
        import rank
        for r in store.history:
            if r.get("status") != "pending":
                continue
            mid = mid_of(r)
            if mid and rows.get(mid) and LS.finished(rows[mid]):
                continue
            ko = rank.kickoff(r)
            if ko is None or not (timedelta(minutes=AS_AF_AFTER) <= now - ko <= timedelta(hours=AS_WIN_H)):
                continue
            _o, a = LS.af_auto(r)
            if a is not None and LS.finished(a) and a.get("homeScore") is not None:
                extra[r["id"]] = dict(a, _name=True)
    except Exception as e:  # noqa
        STATUS["af_err"] = f"{type(e).__name__}: {str(e)[:160]}"
    todo = due(store.history, now, rows, extra)
    n = 0
    n_af = 0
    for r, m, sc in todo[:AS_MAX]:
        st_ = q.Store(data_dir)                        # ข้อมูลล่าสุดก่อนบันทึกแต่ละคู่ (หน้าเว็บ/เธรดอื่นอาจเพิ่งบันทึก)
        rec = next((x for x in st_.history if x.get("id") == r["id"]), None)
        if not rec or rec.get("status") != "pending":
            continue
        try:
            rec.setdefault("paper", bool(st_.params.get("risk_paper_default", False)))
            LS.link(rec, m)
            if LS.ht_ready(m) and not m.get("_noht") and not FH.ht_problem(rec, *LS.ht(m), sc):
                FH.apply_ht(rec, *LS.ht(m), sc)
            rec["auto_settle"] = now.strftime("%Y-%m-%d %H:%M")
            if m.get("_src") == "af":
                rec["auto_settle_src"] = "api-football-name" if m.get("_name") else "api-football"
            q.do_settle(st_, rec, int(sc[0]), int(sc[1]))
            n += 1
            n_af += m.get("_src") == "af"
        except Exception as e:  # noqa
            STATUS["err"] = f"{rec.get('id')}: {type(e).__name__}: {str(e)[:160]}"
    if n:
        STATUS["n"] = STATUS.get("n", 0) + n
        STATUS["last"] = f'{now.strftime("%H:%M")} บันทึก {n} คู่' + (f" (จาก API-Football {n_af})" if n_af else "")
    return n


_LOADED_AT = __import__("time").time()

"""⏱️ ความสดของราคาปิด API-Football (26 ธ.ค. 2026 เจ้าของสั่ง "เริ่มที่ข้อ 1")
· API-Football ไม่ได้อัปเดตราคาก่อนเตะตลอด: คลัง 17–22 ธ.ค. 1,533 คู่ อัปเดตครั้งสุดท้ายก่อนเตะห่างเตะมัธยฐาน 110 นาที
  มีแค่ 5% ที่อัปเดตภายใน 15 นาทีก่อนเตะ -> "ราคาปิด" ที่ดึงได้ ≤ 15 นาทีก่อนเตะ ส่วนใหญ่คือราคาราว 2 ชม. ก่อนเตะ
· afodds.note_upd จำเวลาอัปเดตล่าสุดก่อนเตะของแต่ละคู่ (api_odds.json "afupd") -> mirror เก็บนาที (เตะ − อัปเดตล่าสุด)
  ของคู่ที่เตะแล้วใน state["af_upd"] {mid: [นาที, วันเตะ]} (PA_KEEP_D วัน)
· แสดงต่อระบบ: ราคาปิดเก่ากี่นาที และ CLV แยกราคาปิดสด (≤ PA_FRESH นาที) / เก่า · ดูประกอบเท่านั้น
  เกณฑ์ผ่านของทุกระบบไม่เปลี่ยน (ถ้าจะนับเฉพาะราคาปิดที่สด = เปลี่ยนเกณฑ์ ต้องให้เจ้าของตัดสิน)"""
import math
import statistics as _st
from datetime import datetime, timedelta

PA_KEEP_D = 6        # วัน: เก็บนาทีของคู่ที่เตะแล้วใน state
PA_FRESH = 30        # นาที: แบ่ง "ราคาปิดสด" ไว้ดูเทียบ (ดูประกอบ ไม่ใช่เกณฑ์)


def _p(s):
    return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")


def mirror(state, db, now):
    """คู่ที่เตะแล้ว -> state["af_upd"] · -> True ถ้าเปลี่ยน"""
    cur = state.get("af_upd")
    cur = dict(cur) if isinstance(cur, dict) else {}
    t = now.strftime("%Y-%m-%d %H:%M")
    ch = False
    for mid, v in (db.get("afupd") or {}).items():
        try:
            u, ko = v[0], v[1]
        except (TypeError, IndexError):
            continue
        if ko > t or mid in cur:
            continue
        try:
            cur[mid] = [int((_p(ko) - _p(u)).total_seconds() // 60), ko[:10]]
            ch = True
        except ValueError:
            continue
    lim = (now - timedelta(days=PA_KEEP_D)).strftime("%Y-%m-%d")
    for mid in [m for m, v in cur.items() if str(v[1]) < lim]:
        cur.pop(mid, None)
        ch = True
    if ch:
        state["af_upd"] = cur
    return ch


def age(state, mid):
    v = (state.get("af_upd") or {}).get(str(mid))
    return v[0] if v else None


def live_age(db, mid, now):
    """ก่อนเตะ: ราคาล่าสุดอัปเดตเมื่อไร -> (เวลาอัปเดต HH:MM, นาทีก่อนเตะ) หรือ None"""
    v = (db.get("afupd") or {}).get(str(mid))
    if not v:
        return None
    try:
        return v[0][11:16], int((_p(v[1]) - _p(v[0])).total_seconds() // 60)
    except ValueError:
        return None


def _systems():
    import apiflow as FL
    import apimove as MV
    import apiscan as SC
    import apisharp as SH
    import apitrend as TR
    import fh05 as F5
    import fhauto as FA
    out = [("④ ราคาหลุด", "api_scan", SC.counted, True), ("⑤ ตามราคาขยับแรง", "api_move", MV.counted, True),
           ("⑦ ทฤษฎีราคาไหล", "api_flow", FL.counted, True), ("⑧ เจ้าคมนำตลาด", "api_sharp", SH.counted, True),
           ("⑬ ราคาไหลต่อเนื่อง", "api_trend", TR.counted, True),
           ("⑫ สูงครึ่งแรก", "fh_auto", lambda f: FA.counted(f), False),
           ("⑫b สูงครึ่งแรก ต่อ ≥ 1.5 + สูง ≥ 3.5", "fh_auto", lambda f: FA.counted(f, "b"), False)]
    for su, sd in F5.SIDES.items():
        out.append((sd["name"].split(" ")[0] + " ครึ่งแรก 0.5", sd["st"], F5.counted, False))
    return out


def _clv_txt(xs):
    if not xs:
        return "—"
    m = sum(xs) / len(xs)
    sd = _st.pstdev(xs) if len(xs) > 1 else 0
    z = m / (sd / math.sqrt(len(xs))) if sd else None
    return f"{m:+.2%} ({len(xs)} ไม้" + (f" · z {z:.1f})" if z is not None else ")")


def table(state):
    """-> แถวต่อระบบ (dict) สำหรับ st.dataframe"""
    rows = []
    for name, key, cnt, has_clv in _systems():
        fl = []
        for f in state.get(key) or []:
            try:
                if cnt(f):
                    fl.append(f)
            except Exception:  # noqa
                continue
        ag = [(f, age(state, f.get("mid"))) for f in fl]
        known = [a for _, a in ag if a is not None]
        r = {"ระบบ": name, "ไม้ที่นับ": len(fl), "รู้เวลาอัปเดต": len(known)}
        if known:
            r.update({"ราคาปิดเก่า (มัธยฐาน)": f"{int(_st.median(known))} นาที",
                      "≤ 15 นาที": f"{sum(a <= 15 for a in known) / len(known):.0%}",
                      f"≤ {PA_FRESH} นาที": f"{sum(a <= PA_FRESH for a in known) / len(known):.0%}",
                      "≤ 60 นาที": f"{sum(a <= 60 for a in known) / len(known):.0%}"})
        if has_clv:
            fr = [f["close"]["clv"] for f, a in ag if a is not None and a <= PA_FRESH and (f.get("close") or {}).get("clv") is not None]
            st = [f["close"]["clv"] for f, a in ag if a is not None and a > PA_FRESH and (f.get("close") or {}).get("clv") is not None]
            r.update({f"CLV ราคาปิดสด ≤ {PA_FRESH} นาที": _clv_txt(fr), f"CLV ราคาปิดเก่า > {PA_FRESH} นาที": _clv_txt(st)})
        rows.append(r)
    return rows


def overall(state):
    """ทุกคู่ที่เตะแล้ว -> (จำนวน, มัธยฐาน, % ≤ 15, % ≤ 60) หรือ None"""
    xs = [v[0] for v in (state.get("af_upd") or {}).values() if isinstance(v, list)]
    if not xs:
        return None
    return len(xs), int(_st.median(xs)), sum(x <= 15 for x in xs) / len(xs), sum(x <= 60 for x in xs) / len(xs)

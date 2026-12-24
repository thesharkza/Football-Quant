"""เหตุการณ์ในสนามจาก API-Football สำหรับหาเหตุผลไม้แพ้ใน 🔬/🗓️ (24 ธ.ค. 2026 เจ้าของสั่ง · แสดงผลเท่านั้น)

fixtures?ids= (≤ 20 นัดต่อครั้ง) ให้ทั้ง events และ statistics ของนัดที่จบแล้ว:
· นาทีที่ยิงประตู (ไม่รวมจุดโทษที่ยิงไม่เข้า · ประตูต่อเวลาพิเศษไม่นับ) -> สกอร์ ณ นาทีใดก็ได้ เช่นนาที 75
· ใบแดง/เหลืองใบที่สอง พร้อมนาทีและฝั่ง -> รู้ว่าใบแดงเกิดครึ่งไหน
· ยิงตรงกรอบ ยิงทั้งหมด xG (ลีกที่มี) -> แยกแพ้เพราะโชค/เพราะเกมเป็นของอีกฝั่ง
แคชในไฟล์ af_events.json (นัดจบแล้วไม่เปลี่ยน) · ใช้โควตา API-Football ไม่เกิน EV_CALLS ครั้งต่อรายงาน
"""
import json
import os
import threading
import time

EV_FILE = "af_events.json"
EV_CALLS = 40                     # ครั้ง/รายงาน (20 นัดต่อครั้ง)
EV_KEEP = 4000                    # นัดในแคช
LATE_MIN = 75                     # นาที: ประตูหลังนาทีนี้ = ท้ายเกม
_LOCK = globals().get("_LOCK") or threading.Lock()


def data_dir():
    return os.environ.get("QUANT_DATA_DIR", "quant_data")


def load(dd=None):
    try:
        with open(os.path.join(dd or data_dir(), EV_FILE), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save(d, dd=None):
    import football_quant_v58 as q
    p = os.path.join(dd or data_dir(), EV_FILE)
    if len(d) > EV_KEEP:
        for k in sorted(d, key=lambda k: d[k].get("at", ""))[:len(d) - EV_KEEP]:
            d.pop(k)
    tmp = q.tmp_name(p)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, p)


def fid_of(mid, m2f=None):
    """รหัสคู่ของระบบ ("af123" หรือรหัส iSports ที่จับคู่ทีมไว้) -> fixture id (str) หรือ None"""
    mid = str(mid or "")
    if mid.startswith("af") and mid[2:].isdigit():
        return mid[2:]
    f = (m2f or {}).get(mid)
    return str(f) if f else None


def m2f_map(dd=None):
    """รหัส iSports -> fixture id จากตารางจับคู่ทีม 🔗"""
    try:
        import teammap as TM
        return {k: v[0] for k, v in (TM.load(dd or data_dir()).get("pairs") or {}).items() if isinstance(v, list) and v}
    except Exception:  # noqa
        return {}


def _num(v):
    try:
        return float(str(v).rstrip("%"))
    except (TypeError, ValueError):
        return None


def parse(x):
    """fixture (มี events/statistics) -> {"ft", "g": [[นาที, ทด, "h"/"a"]], "r": [[นาที, ทด, "h"/"a"]], "sog", "shots", "xg", "at"} หรือ None"""
    try:
        fx, tm = x["fixture"], x["teams"]
        hid = tm["home"]["id"]
        st = (fx.get("status") or {}).get("short")
        sc = x.get("score") or {}
        ft = sc.get("fulltime") or {}
        if st not in ("FT", "AET", "PEN") or ft.get("home") is None:
            return None
        ft = [int(ft["home"]), int(ft["away"])]
    except (KeyError, TypeError, ValueError):
        return None
    goals, own, reds = [], [], []
    for e in x.get("events") or []:
        t = e.get("time") or {}
        mn, ex = t.get("elapsed"), t.get("extra")
        if mn is None or mn > 90:                       # ต่อเวลาพิเศษ (91–120) ไม่นับ: ราคาตัดสินที่ 90 นาที
            continue
        side = "h" if (e.get("team") or {}).get("id") == hid else "a"
        typ, det = e.get("type"), str(e.get("detail") or "")
        if typ == "Goal" and det != "Missed Penalty":
            (own if det == "Own Goal" else goals).append([int(mn), int(ex or 0), side])
        elif typ == "Card" and det in ("Red Card", "Second Yellow card"):
            reds.append([int(mn), int(ex or 0), side])
    g = None
    for flip in (False, True):                            # ประตูตัวเอง: API อาจใส่ทีมของคนยิงหรือทีมที่ได้ประตู -> เลือกแบบที่ตรงสกอร์จบ
        cand = goals + [[m, e, ("a" if s == "h" else "h") if flip else s] for m, e, s in own]
        if [sum(1 for c in cand if c[2] == "h"), sum(1 for c in cand if c[2] == "a")] == ft:
            g = sorted(cand)
            break
    out = {"ft": ft, "g": g, "r": sorted(reds), "at": time.strftime("%Y-%m-%d")}
    sts = {}
    for s in x.get("statistics") or []:
        side = "h" if (s.get("team") or {}).get("id") == hid else "a"
        sts[side] = {it.get("type"): it.get("value") for it in s.get("statistics") or []}
    if "h" in sts and "a" in sts:
        for k, nm in (("sog", "Shots on Goal"), ("shots", "Total Shots"), ("xg", "expected_goals")):
            a, b = _num(sts["h"].get(nm)), _num(sts["a"].get(nm))
            if a is not None and b is not None:
                out[k] = [a, b]
    return out


def get(fids, key=None, max_calls=EV_CALLS, dd=None):
    """fixture ids -> {fid: ข้อมูล} (แคชก่อน แล้วดึงที่ขาดไม่เกิน max_calls ครั้ง)"""
    fids = [str(f) for f in dict.fromkeys(fids) if f]
    with _LOCK:
        d = load(dd)
    miss = [f for f in fids if f not in d]
    if miss and max_calls and key:
        import apifootball as AF
        got = {}
        for i in range(0, min(len(miss), max_calls * 20), 20):
            part = miss[i:i + 20]
            resp, err = AF._get("/fixtures", {"ids": "-".join(part)}, key)
            if err or not isinstance(resp, dict):
                break
            for x in resp.get("response") or []:
                p = parse(x)
                if p:
                    got[str(x["fixture"]["id"])] = p
        if got:
            with _LOCK:
                d = load(dd)
                d.update(got)
                save(d, dd)
    return {f: d[f] for f in fids if f in d}


def score_at(e, minute):
    """สกอร์ ณ นาที (รวมทดเวลาของนาทีนั้น) -> [h, a] หรือ None"""
    if not e or e.get("g") is None:
        return None
    s = [0, 0]
    for m, _x, side in e["g"]:
        if m <= minute:
            s[0 if side == "h" else 1] += 1
    return s


def mtxt(m, x, side):
    return f"{m}'" + (f"+{x}" if x else "") + (" เหย้า" if side == "h" else " เยือน")


_LOADED_AT = time.time()

"""🛤️ คลังเส้นทางราคา API-Football (30 ธ.ค. 2026 · เจ้าของสั่ง "เริ่มเก็บคลังเส้นทางราคาเลยครับ")

ทำไม: คลัง 📦 afarch เก็บแค่ราคาสุดท้ายก่อนเตะ (API-Football ไม่มีประวัติเส้นทางราคา) จึงทดสอบระบบที่อ่านการไหลของราคา
(⑤ ⑦ ⑧ ⑬ ⑫ ⑮) ย้อนหลังไม่ได้ · ไฟล์นี้เก็บทุกราคาที่ apiodds.cycle ดึงมาอยู่แล้ว (ไม่เรียก API เพิ่ม) ไว้ทดสอบย้อนหลัง
ด้วยข้อมูลชุดเดียวกับที่ใช้จริง · ดูอย่างเดียว ไม่มีระบบใดอ่านไปตัดสินใจ

· ไฟล์ต่อวันเตะ (เวลาไทย): <QUANT_DATA_DIR>/af_path/YYYY-MM-DD.json = {"v": 1, "m": {mid: คู่}}
  คู่ = {"ko", "h", "a", "lg", "lid", "hi", "ai",
         "f": [เวลาที่ดึงราคาได้ ...],                       (ทุกครั้งที่ดึง แม้ราคาไม่เปลี่ยน -> รู้ว่าราคาค้างหรือไม่)
         "u": [เวลาอัปเดตของ API (ไทย "YYYY-MM-DD HH:MM") ...],  (เมื่อเปลี่ยน)
         "p": {ชนิดราคา: {รหัสเจ้า: [[เวลา, ...ราคา], ...]}},   (เพิ่มแถวเฉพาะเมื่อราคาเปลี่ยน)
         "r": [ประตูเจ้าบ้าน, ทีมเยือน, ครึ่งแรกเจ้าบ้าน, ครึ่งแรกทีมเยือน] เมื่อจบ (ครึ่งแรกไม่มี = null)}
  เวลา = นาทีนับจาก EPOCH 2026-01-01 00:00 เวลาไทย (int)
  ราคา: hdp/ou/hdph/ouh/x12 = [เรต, น้ำ a, น้ำ b] (x12 = [เจ้าบ้าน, เสมอ, ทีมเยือน] ราคาทศนิยม) · o05 = [น้ำสูง, น้ำต่ำ]
  แฮนดิแคปมุมเจ้าบ้าน (ลบ = เจ้าบ้านต่อ) · น้ำ = ราคาทศนิยม − 1 (เหมือน snapshot ของ apiodds)
· เก็บเฉพาะราคาที่ดึงก่อนเตะ · เขียนไฟล์อย่างมากทุก SAVE_GAP วินาที (เครื่องดับ = เสียไม่เกิน 5 นาที) · ไม่ส่งขึ้นชีต
"""
import json
import os
import time
from datetime import datetime

PATH_DIR = "af_path"
EPOCH = datetime(2026, 1, 1)
SAVE_GAP = 300                   # วินาที
MEM_DAYS = 4                     # วันที่ถือไว้ในหน่วยความจำ (เมื่อวาน .. พรุ่งนี้)
STATUS = {}
_MEM = globals().get("_MEM") or {}       # วัน -> {"v", "m"}
_DIRTY = globals().get("_DIRTY") or set()
_LAST = globals().get("_LAST") or [0.0]


def tmin(dt):
    return int((dt.replace(tzinfo=None) - EPOCH).total_seconds() // 60)


def tstr(m):
    from datetime import timedelta
    return (EPOCH + timedelta(minutes=int(m))).strftime("%Y-%m-%d %H:%M")


def _dir(data_dir):
    p = os.path.join(data_dir, PATH_DIR)
    os.makedirs(p, exist_ok=True)
    return p


def _file(data_dir, day):
    return os.path.join(_dir(data_dir), f"{day}.json")


def load_day(data_dir, day):
    if day in _MEM:
        return _MEM[day]
    try:
        import football_quant_v58 as q
        d = q._json_read(_file(data_dir, day))
    except Exception:  # noqa
        d = None
    return d if isinstance(d, dict) and isinstance(d.get("m"), dict) else {"v": 1, "m": {}}


def _day(data_dir, day):
    if day not in _MEM:
        _MEM[day] = load_day(data_dir, day)
    return _MEM[day]["m"]


def _row(r):
    """แถว snapshot -> ราคาปัจจุบัน (ตัดรหัสเจ้าและราคาเปิดที่แอปจำไว้ออก)"""
    if len(r) == 7:
        return [r[4], r[5], r[6]]
    return list(r[1:])


def note(data_dir, snaps, sched, db, now):
    """ราคาที่ดึงได้รอบนี้ -> คลัง · ไม่เรียก API · คืนจำนวนคู่ที่บันทึก"""
    import livescore as LS
    t = tmin(now)
    n = 0
    upd = (db or {}).get("afupd") or {}
    for mid, s in (snaps or {}).items():
        m = (sched or {}).get(mid)
        ko = LS.kick(m) if m else None
        if ko is None or now.replace(tzinfo=None) >= ko.replace(tzinfo=None) or not isinstance(s, dict):
            continue
        day = ko.strftime("%Y-%m-%d")
        e = _day(data_dir, day).get(mid)
        if e is None:
            e = _day(data_dir, day)[mid] = {"ko": ko.strftime("%Y-%m-%d %H:%M"), "h": m.get("homeName"), "a": m.get("awayName"),
                                             "lg": m.get("leagueName"), "lid": m.get("leagueId"), "hi": m.get("homeId"),
                                             "ai": m.get("awayId"), "f": [], "p": {}}
        if not e["f"] or e["f"][-1] != t:
            e["f"].append(t)
        u = (upd.get(mid) or [None])[0]
        if u and (not e.get("u") or e["u"][-1] != u):
            e.setdefault("u", []).append(u)
        for kind, rows in s.items():
            if not isinstance(rows, list):
                continue
            pk = e["p"].setdefault(kind, {})
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) < 3:
                    continue
                cur = _row(r)
                lst = pk.setdefault(str(r[0]), [])
                if not lst or lst[-1][1:] != cur:
                    lst.append([t] + cur)
        _DIRTY.add(day)
        n += 1
    _results(sched)
    STATUS.update({"at": now.strftime("%Y-%m-%d %H:%M"), "n": n})
    if time.time() - _LAST[0] >= SAVE_GAP:
        flush(data_dir)
    return n


def _results(sched):
    """คู่ในหน่วยความจำที่จบแล้ว (status −1 มีสกอร์) -> "r" """
    for day, d in _MEM.items():
        for mid, e in d["m"].items():
            if e.get("r"):
                continue
            m = (sched or {}).get(mid)
            if not m or m.get("status") != -1 or m.get("homeScore") is None:
                continue
            ht = [None, None] if m.get("_noht") else [m.get("homeHalfScore"), m.get("awayHalfScore")]
            e["r"] = [m.get("homeScore"), m.get("awayScore")] + ht
            _DIRTY.add(day)


def flush(data_dir):
    """เขียนวันที่เปลี่ยน · ปล่อยวันเก่าออกจากหน่วยความจำ"""
    import football_quant_v58 as q
    for day in sorted(_DIRTY):
        p = _file(data_dir, day)
        tmp = q.tmp_name(p)
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(json.dumps(_MEM[day], ensure_ascii=False, separators=(",", ":")))
            os.replace(tmp, p)
        except (OSError, KeyError) as ex:
            STATUS["err"] = f"{type(ex).__name__}: {str(ex)[:120]}"
            continue
    _DIRTY.clear()
    _LAST[0] = time.time()
    for day in sorted(_MEM)[:-MEM_DAYS]:
        _MEM.pop(day, None)


def summary(data_dir):
    """[(วัน, คู่, คู่ที่มีผล, ครั้งที่ดึงรวม, ขนาด KB)] ทุกไฟล์"""
    out = []
    try:
        names = sorted(x for x in os.listdir(_dir(data_dir)) if x.endswith(".json"))
    except OSError:
        return out
    for nm in names:
        day = nm[:-5]
        d = load_day(data_dir, day)["m"]
        try:
            kb = os.path.getsize(_file(data_dir, day)) / 1024
        except OSError:
            kb = 0
        out.append((day, len(d), sum(1 for e in d.values() if e.get("r")), sum(len(e.get("f") or []) for e in d.values()), round(kb)))
    return out


_LOADED_AT = time.time()

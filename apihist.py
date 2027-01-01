"""คลังข้อมูลย้อนหลังจาก iSportsAPI analysis (เริ่ม 18 ธ.ค. 2026 · ผู้ใช้สั่ง)
API ไม่มีราคาย้อนหลังโดยตรง แต่ analysis ของคู่ที่กำลังจะแข่งให้ H2H + 20 นัดล่าสุดของแต่ละทีม พร้อมราคาเปิด/ปิด
(แฮนดิแคป 1X2 สูงต่ำ ของเจ้าเดียวใน API) -> เธรดเบื้องหลังเรียกด้วยโควตาที่เหลือ แล้วเก็บนัดเก่าแบบไม่ซ้ำ
· ลำดับความสำคัญของโควตาต่ำสุด: เรียกเมื่อใช้ไปทั้งวันไม่ถึง HIST_STOP · ไม่เกิน HIST_MAX ครั้ง/วัน · ห่างกันอย่างน้อย HIST_GAP นาที
  และไม่เรียกเมื่อคู่ของเราใกล้เตะ (ช่วงเก็บราคาปิด) · ทุกการเรียกผ่าน livescore._get_paced (นับโควตา)
· เลือกคู่ที่จะเรียก: ลีกที่เราวิเคราะห์อยู่ก่อน แล้วทีมที่ยังไม่เคยเก็บ
· เก็บในไฟล์ api_hist.json ในเครื่องเซิร์ฟเวอร์ + ส่งขึ้น Google Sheets เป็นแท็บรายวัน "API ย้อนหลัง YYYY-MM-DD" (sheet_views)
  ไปพร้อมการซิงก์ปกติ (ผู้ใช้สั่ง 18 ธ.ค. 2026) · มีปุ่มดาวน์โหลด CSV ในแท็บราคาด้วย
· เรตแฮนดิแคปเก็บเป็นมุมเจ้าบ้านแบบของเรา (ลบ = เจ้าบ้านต่อ · API ใช้บวก = เจ้าบ้านต่อ จึงกลับเครื่องหมาย)
· ใช้หาไอเดีย/ทดสอบย้อนหลังเท่านั้น ไม่ใช้แทนเกณฑ์ไปข้างหน้าที่เขียนไว้ล่วงหน้า"""
import json
import os
import threading
import time
import urllib.parse
from datetime import datetime, timedelta

HIST_FILE = "api_hist.json"
HIST_MAX = 40            # ครั้ง/วัน
HIST_STOP = 135          # ใช้โควตาทั้งวันถึงเท่านี้แล้วหยุดเก็บ (ระเบียนของเรา/ตัวหาราคาหลุดมาก่อน)
HIST_GAP = 15            # นาทีระหว่างครั้ง
HIST_MAX_BOOST = 400     # ช่วงโควตาพิเศษของ key หลัก (livescore.boost_on · ถึง 31 ธ.ค. 2026): เก็บให้มากที่สุด
HIST_GAP_BOOST = 2
# ใช้ iSports เต็มที่ (24 ธ.ค. 2026 เจ้าของ: "คลังย้อนหลังสามารถใช้ iSports ได้อย่างเต็มที่") -> เมื่อราคาย้ายไป API-Football แล้ว
# (apiodds.PX_SRC "af") คลังมีเธรดของตัวเอง เรียกต่อเนื่องจน API แจ้งว่า key หมด (เว้นระยะตาม livescore._get_paced เท่านั้น)
HIST_VER = 4                 # เปลี่ยนเมื่อแก้ลูป -> เธรดเก่าหยุด
HIST_OFF = True              # ⏹️ หยุดเก็บคลัง (เจ้าของสั่ง 1 ม.ค. 2027 "ทำทั้ง 4 ข้อเลยครับ"): key โบนัส iSports หมด 31 ธ.ค. · เธรดนี้กินเครื่องมากสุด ·
                             #  ไม่มีระบบไหนใช้ตัดสินใจ (ใช้คลัง 📦 afarch / 🛤️ afpath ของ API-Football แทน) · ข้อมูลเดิมอยู่ครบ · False = เก็บต่อ
HIST_MAX_FULL = 100000       # ครั้ง/วัน (ไม่จำกัดจริง ๆ · หยุดเมื่อ API แจ้งว่าหมด)
HIST_IDLE = 300              # วินาที: ไม่มีคู่ให้เก็บ/โควตาหมด -> รอเท่านี้แล้วลองใหม่
HIST_DAYS = 10               # วัน: โหมดเต็มที่เลือกคู่จากตารางแข่งวันนี้ + ข้างหน้าเท่านี้วัน (25 ธ.ค. 2026: 4 -> 10 ได้ทีมมากขึ้นก่อน iSports หมดสิทธิ์)
HIST_FAR_TTL = 6 * 3600      # วินาที: ตารางวันที่ไกลกว่าพรุ่งนี้ ดึงใหม่ไม่บ่อยกว่านี้ (ประหยัดครั้ง)
HIST_RESEEN = 7              # วัน: โหมดเต็มที่ ทีมที่เก็บไว้นานกว่านี้เก็บซ้ำได้ (ได้นัดใหม่ ๆ เพิ่ม)
HIST_SCHED_TTL = 1800        # วินาที: ตารางแข่ง iSports ที่ใช้เลือกคู่ ดึงใหม่ไม่บ่อยกว่านี้
STATUS = globals().get("STATUS", {})


def full():
    """เก็บเต็มที่ไหม (ราคาไม่ใช้ iSports แล้ว)"""
    try:
        import apiodds as AO
        return getattr(AO, "PX_SRC", "isp") == "af"
    except Exception:  # noqa
        return False


def limits():
    """-> (ครั้ง/วัน, นาทีระหว่างครั้ง) ตามโควตาที่ใช้อยู่"""
    import livescore as LS
    if full():
        return HIST_MAX_FULL, 0
    if LS.boost_on() and LS.limit_of(LS.active_key()) > LS.DAY_LIMIT:
        return HIST_MAX_BOOST, HIST_GAP_BOOST
    return HIST_MAX, HIST_GAP
HIST_QUIET = 20          # นาที: คู่ของเราเตะภายในเท่านี้ -> ไม่เรียก (ไม่ให้ราคาปิดต้องรอคิว)
ISP = "https://api.isportsapi.com/sport/football/analysis"
_LOCK = globals().get("_LOCK") or threading.Lock()
_NEXT = globals().get("_NEXT") or {}     # data_dir -> เวลาที่ควรลองครั้งถัดไป (ไม่ต้องอ่านไฟล์ทุกนาที)
COLS = ("mid", "date", "league", "home", "away", "hg", "ag", "hhg", "hag", "red_h", "red_a", "corner_h", "corner_a",
        "hdp_open", "hw_open", "aw_open", "hdp_close", "hw_close", "aw_close",
        "x12h_open", "x12d_open", "x12a_open", "x12h_close", "x12d_close", "x12a_close",
        "ou_open", "over_open", "under_open", "ou_close", "over_close", "under_close")


# 25 ธ.ค. 2026 แอปหน่วง: โหมดเต็มที่เรียกทุก ~20 วิ และทุกครั้งอ่านไฟล์ 2 รอบ + เขียนทั้งไฟล์ (~15 MB ≈ 1.4 วิ CPU ที่ล็อก GIL)
# -> เก็บข้อมูลในหน่วยความจำ (load คืนสำเนาชั้นบนสุด ปลอดภัยข้ามเธรด) · เขียนไฟล์ไม่บ่อยกว่า HIST_SAVE_GAP (หรือ flush ตอนว่าง/force)
HIST_SAVE_GAP = 300          # วินาที
_MEM = globals().get("_MEM") or {}
_MLOCK = globals().get("_MLOCK") or threading.RLock()
_KEYS = ("m", "teams", "lg", "done", "day", "seen", "fd")


def _stamp(p):
    try:
        s = os.stat(p)
        return (s.st_mtime_ns, s.st_size)
    except OSError:
        return None


def _copy(d):
    return {k: (dict(v) if isinstance(v, dict) else v) for k, v in d.items()}


def _read(p):
    try:
        import football_quant_v58 as _q
        d = _q._json_read(p)
        if isinstance(d, dict):
            for k in _KEYS:
                d.setdefault(k, {})
            return d
    except (OSError, ValueError):
        pass
    return {k: {} for k in _KEYS}


def load(data_dir):
    p = os.path.join(data_dir, HIST_FILE)
    with _MLOCK:
        e = _MEM.get(p)
        if e is None or (not e["dirty"] and _stamp(p) != e["stamp"]):
            st = _stamp(p)
            e = _MEM[p] = {"d": _read(p), "stamp": st, "wrote": time.time(), "dirty": False}
        return _copy(e["d"])


def save(data_dir, d, force=False):
    p = os.path.join(data_dir, HIST_FILE)
    with _MLOCK:
        e = _MEM.get(p) or {"wrote": 0.0}
        e.update(d=_copy(d), dirty=True)
        _MEM[p] = e
        if force or time.time() - e.get("wrote", 0) >= HIST_SAVE_GAP:
            _write(p, e)


def flush(data_dir):
    """เขียนข้อมูลที่ค้างในหน่วยความจำลงไฟล์ (ถ้ามี)"""
    p = os.path.join(data_dir, HIST_FILE)
    with _MLOCK:
        e = _MEM.get(p)
        if e and e["dirty"]:
            _write(p, e)


def _write(p, e):
    import football_quant_v58 as _q
    tmp = _q.tmp_name(p)
    try:
        import orjson
        raw = orjson.dumps(e["d"])
    except (ImportError, TypeError):
        raw = json.dumps(e["d"], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with open(tmp, "wb") as f:
        f.write(raw)
    os.replace(tmp, p)
    e.update(stamp=_stamp(p), wrote=time.time(), dirty=False)


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _i(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def row(s):
    """แถวนัดเก่าใน analysis (34 ช่อง) -> (mid, [ts, ลีก, รหัสเหย้า, รหัสเยือน, สกอร์..., ราคา...], ชื่อ) หรือ None"""
    p = str(s).split(",")
    if len(p) < 34 or not p[0].isdigit():
        return None
    ft = [_i(p[8]), _i(p[9])]
    if None in ft:
        return None
    nums = [_f(x) for x in p[16:34]]
    h = lambda v: None if v is None else -v          # noqa: E731  เรตแฮนดิแคป -> มุมเจ้าบ้านแบบของเรา
    # API: [16]น้ำเหย้าเปิด [17]เรตเปิด [18]น้ำเยือนเปิด [19-21]ปิด · [22-24] 1X2 เปิด [25-27] ปิด · [28]สูง [29]เส้น [30]ต่ำ เปิด [31-33] ปิด
    prices = [h(nums[1]), nums[0], nums[2], h(nums[4]), nums[3], nums[5]] + nums[6:12] + \
             [nums[13], nums[12], nums[14], nums[16], nums[15], nums[17]]
    rec = [_i(p[3]), p[2], p[5], p[7], ft[0], ft[1], _i(p[10]), _i(p[11]), _i(p[12]), _i(p[13]), _i(p[14]), _i(p[15])] + prices
    return p[0], rec, {"lg": (p[2], p[1]), "home": (p[5], p[4]), "away": (p[7], p[6])}


def merge(d, data, day=None):
    """data ของ analysis -> เพิ่มนัดเก่าที่ยังไม่มี -> จำนวนนัดใหม่"""
    data = data[0] if isinstance(data, list) and data else data
    if not isinstance(data, dict):
        return 0
    new = 0
    for key in ("headToHead", "homeLastMatches", "awayLastMatches"):
        for s in data.get(key) or []:
            r = row(s)
            if not r:
                continue
            mid, rec, nm = r
            d["lg"].setdefault(nm["lg"][0], nm["lg"][1])
            for t in ("home", "away"):
                d["teams"].setdefault(nm[t][0], nm[t][1])
            if mid not in d["m"]:
                d["m"][mid] = rec
                if day:
                    d.setdefault("fd", {})[mid] = day          # วันที่เก็บได้ครั้งแรก (แบ่งแท็บในชีต)
                new += 1
    return new


def pick(d, sched, now, our_lgs):
    """คู่ที่จะเรียก analysis ครั้งถัดไป -> คู่ในตารางแข่ง หรือ None
    ลีกที่เราวิเคราะห์ก่อน · แล้วทีมที่ยังไม่เคยเก็บ (ทีมละครั้งก็ได้ 20 นัดล่าสุด)"""
    import livescore as LS
    best, bs = None, -1
    old = (now - timedelta(days=HIST_RESEEN)).strftime("%Y-%m-%d") if full() else ""
    unseen = lambda t: t not in d["seen"] or (old and d["seen"][t] < old)   # noqa: E731
    for mid, m in sched.items():
        if mid in d["done"] or str(m.get("status")) not in ("0", "None"):
            continue
        ko = LS.kick(m)
        if ko is None or ko <= now:
            continue
        h, a = str(m.get("homeId") or ""), str(m.get("awayId") or "")
        s = (3 if str(m.get("leagueId") or "") in our_lgs else 0) + unseen(h) + unseen(a)
        if s > bs:
            best, bs = m, s
    return best if bs >= 1 else None


def step(data_dir, key, sched, now, kos=(), our_lgs=()):
    """หนึ่งรอบ (เรียกจากเธรด apiodds ทุกนาที) -> จำนวนนัดใหม่ที่เก็บ หรือ None ถ้าไม่ได้เรียก"""
    if HIST_OFF:
        return None
    import livescore as LS
    day = now.strftime("%Y-%m-%d")
    if _NEXT.get(data_dir) and now < _NEXT[data_dir]:
        return None
    _NEXT[data_dir] = now + timedelta(minutes=1)
    with _LOCK:
        d = load(data_dir)
    hmax, hgap = limits()
    fl = full()
    if d["day"].get(day, 0) >= hmax or (not fl and LS.calls_today() >= LS.cap(HIST_STOP)):
        return None
    last = d.get("last")
    if last:
        try:
            if (now - datetime.strptime(last, "%Y-%m-%d %H:%M")).total_seconds() < hgap * 60:
                return None
        except ValueError:
            pass
    if not fl and any(k and 0 <= (k - now).total_seconds() <= HIST_QUIET * 60 for k in kos):
        return None
    m = pick(d, sched, now, set(our_lgs))
    if m is None:
        return None
    mid = str(m["matchId"])
    d["last"] = now.strftime("%Y-%m-%d %H:%M")
    _NEXT[data_dir] = now + timedelta(minutes=hgap) if hgap else now
    d["done"][mid] = day
    d["day"][day] = d["day"].get(day, 0) + 1
    try:
        r = LS._get_paced(ISP + "?" + urllib.parse.urlencode({"api_key": key, "matchId": mid}), "คลังย้อนหลัง")
        data = r.get("data") if isinstance(r, dict) and r.get("code") in (None, 0) else None
        new = merge(d, data, day)
        for t in ("homeId", "awayId"):
            if m.get(t):
                d["seen"][str(m[t])] = day
        d["err"] = None if data else str((r or {}).get("message") or "ไม่มีข้อมูล")[:100]
    except LS.LSError as e:
        new, d["err"] = 0, str(e)[:100]
    lim = (now - timedelta(days=3)).strftime("%Y-%m-%d")
    d["done"] = {k: v for k, v in d["done"].items() if v >= lim}
    d["day"] = {k: v for k, v in d["day"].items() if k >= lim}
    with _LOCK:
        cur = load(data_dir)                           # รวมกับไฟล์ล่าสุด (กันเขียนทับ)
        cur.setdefault("fd", {})
        for k in ("teams", "lg", "m", "seen", "fd"):
            cur[k].update(d.get(k) or {})
        for k in ("done", "day", "last", "err"):
            cur[k] = d.get(k)
        save(data_dir, cur)
    return new


def _loop(data_dir, ver):
    """เธรดคลังย้อนหลัง (โหมดเต็มที่): เรียกทีละคู่ต่อเนื่อง · livescore เว้นระยะ/สลับ key/หยุดเมื่อหมดเอง"""
    import time
    import livescore as LS
    sched, sat = {}, 0.0
    while True:
        mod = __import__("sys").modules.get("apihist")
        if mod is None or getattr(mod, "HIST_VER", None) != ver or not mod.full() or getattr(mod, "HIST_OFF", False):
            try:
                flush(data_dir)
            except Exception:  # noqa
                pass
            return
        key = mod.STATUS.get("_key")
        wait = HIST_IDLE
        try:
            if key and not LS.quota_out():
                import apiodds as AO
                now = AO._now()
                if time.time() - sat > HIST_SCHED_TTL or not sched:
                    sched, sat = {}, time.time()
                    for k in range(HIST_DAYS + 1):
                        try:
                            for m in LS.fetch_day((now + timedelta(days=k)).strftime("%Y-%m-%d"), key,
                                                  HIST_SCHED_TTL if k <= 1 else HIST_FAR_TTL):
                                sched[str(m.get("matchId"))] = m
                        except LS.LSError:
                            pass
                r = mod.step(data_dir, key, sched, now)
                mod.STATUS.update(at=now.strftime("%Y-%m-%d %H:%M"), err=None)
                if r is not None:
                    mod.STATUS["n"] = mod.STATUS.get("n", 0) + 1
                    wait = 1                           # เรียกต่อทันที (livescore เว้นระยะให้เอง)
            else:
                mod.STATUS["state"] = "โควตา iSports หมด · รอ" if key else "ยังไม่มี key iSports"
        except Exception as e:  # noqa
            mod.STATUS["err"] = f"{type(e).__name__}: {str(e)[:150]}"
        if wait > 1:
            try:
                mod.flush(data_dir)               # ว่าง/โควตาหมด -> เขียนข้อมูลที่ค้างลงไฟล์
            except Exception:  # noqa
                pass
        time.sleep(wait)


def ensure(data_dir, key):
    """เริ่มเธรดคลัง (โหมดเต็มที่เท่านั้น) · อัปเดต key"""
    if key and key != "-":
        STATUS["_key"] = key
    if HIST_OFF or not full() or not STATUS.get("_key"):
        return
    name = f"apihist-{HIST_VER}"
    if any(t.name == name and t.is_alive() for t in threading.enumerate()):
        return
    threading.Thread(target=_loop, args=(data_dir, HIST_VER), name=name, daemon=True).start()


def rows(d):
    """คลัง -> [dict] พร้อมชื่อทีม/ลีก (ใช้ทำ CSV/ตาราง)"""
    out = []
    for mid, r in d["m"].items():
        t = datetime.utcfromtimestamp(r[0]) + timedelta(hours=7) if r[0] else None
        x = dict(zip(COLS, [mid, t.strftime("%Y-%m-%d %H:%M") if t else "", d["lg"].get(r[1], r[1]),
                            d["teams"].get(r[2], r[2]), d["teams"].get(r[3], r[3])] + r[4:]))
        out.append(x)
    out.sort(key=lambda x: x["date"])
    return out


SHEET_PREFIX = "API ย้อนหลัง "
SHEET_EVERY = 2 * 3600           # วินาที: ส่งแท็บของวันนี้ซ้ำได้ไม่บ่อยกว่านี้ (เขียนทับทั้งแท็บทุกครั้ง)
SHEET_HEAD = ["matchId", "วันที่แข่ง", "ลีก", "เหย้า", "เยือน", "ประตูเหย้า", "ประตูเยือน", "HT เหย้า", "HT เยือน",
              "ใบแดงเหย้า", "ใบแดงเยือน", "เตะมุมเหย้า", "เตะมุมเยือน",
              "เรตเปิด (มุมเจ้าบ้าน ลบ=เจ้าบ้านต่อ)", "น้ำเหย้าเปิด", "น้ำเยือนเปิด", "เรตปิด", "น้ำเหย้าปิด", "น้ำเยือนปิด",
              "1X2 เหย้าเปิด", "1X2 เสมอเปิด", "1X2 เยือนเปิด", "1X2 เหย้าปิด", "1X2 เสมอปิด", "1X2 เยือนปิด",
              "สูงต่ำเปิด", "น้ำสูงเปิด", "น้ำต่ำเปิด", "สูงต่ำปิด", "น้ำสูงปิด", "น้ำต่ำปิด",
              "ts", "leagueId", "homeId", "awayId"]          # 4 ช่องท้าย: ใช้ดึงกลับหลังรีบูต (restore)


def sheet_views(state, data_dir=None, now=None):
    """แท็บใน Google Sheets: หนึ่งแท็บต่อวันที่เก็บ ("API ย้อนหลัง YYYY-MM-DD") -> {ชื่อแท็บ: ตาราง}
    สคริปต์ในชีตล้างแท็บแล้วเขียนใหม่ทุกครั้ง -> ส่งเฉพาะวันที่มีนัดมากกว่าที่เคยส่ง (จำไว้ใน state ซึ่งซิงก์ขึ้นชีต)
    ไฟล์ในเครื่องหายหลังรีบูต = จำนวนน้อยกว่าที่เคยส่ง -> ไม่ส่ง แท็บเดิมบนชีตจึงไม่ถูกเขียนทับ"""
    data_dir = data_dir or os.environ.get("QUANT_DATA_DIR", "quant_data")
    now = now or datetime.utcnow() + timedelta(hours=7)
    if not os.path.exists(os.path.join(data_dir, HIST_FILE)):
        return {}
    with _LOCK:
        d = load(data_dir)
    fd = d.get("fd") or {}
    cnt = {}
    for mid in d["m"]:
        k = fd.get(mid) or "ก่อนแบ่งวัน"
        cnt[k] = cnt.get(k, 0) + 1
    sent = state.setdefault("api_hist_sent", {})
    today = now.strftime("%Y-%m-%d")
    todo = []
    for day, n in cnt.items():
        n0, t0 = (sent.get(day) or [0, None])[:2]
        if n <= n0:
            continue
        if day == today and t0:
            try:
                if (now - datetime.strptime(t0, "%Y-%m-%d %H:%M")).total_seconds() < SHEET_EVERY:
                    continue
            except ValueError:
                pass
        todo.append(day)
    out = {}
    for day in todo:
        mids = [m for m in d["m"] if (fd.get(m) or "ก่อนแบ่งวัน") == day]
        sub = {"m": {k: d["m"][k] for k in mids}, "teams": d["teams"], "lg": d["lg"]}
        tab = [SHEET_HEAD] + [[_cell(v) for v in x.values()] + [_cell(v) for v in sub["m"][x["mid"]][:4]]
                              for x in reversed(rows(sub))]
        out[SHEET_PREFIX + day] = tab
        sent[day] = [len(mids), now.strftime("%Y-%m-%d %H:%M")]
    return out


def _cell(v):
    if v is None:
        return ""
    if isinstance(v, (int, float)):
        return v
    v = str(v)
    return " " + v if v[:1] in ("=", "+", "-", "@") else v


# ---------------------------------------------------------------- ดึงกลับจากชีตหลังรีบูต (ต้องเพิ่มคำสั่ง pull_views ใน Code.gs)
RESTORE = globals().get("RESTORE") or {}     # data_dir -> {"state": "ok"/"no_action"/"error"/"skip", "n": นัดที่ได้คืน, "msg"}


def _val(v):
    if v is None or v == "":
        return None
    if isinstance(v, str):
        v = v.strip()
        if v == "":
            return None
        try:
            return float(v) if "." in v else int(v)
        except ValueError:
            return v
    return v


def _ts_of(v):
    """ค่า "วันที่แข่ง" ที่ชีตอาจแปลงเป็นวันที่ (JSON ได้ ISO เวลา UTC) -> epoch"""
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v or "").strip()
    for fmt, off in (("%Y-%m-%dT%H:%M:%S.%fZ", 0), ("%Y-%m-%d %H:%M", 7), ("%Y-%m-%d %H:%M:%S", 7)):
        try:
            t = datetime.strptime(s, fmt) - timedelta(hours=off)
            return int((t - datetime(1970, 1, 1)).total_seconds())
        except ValueError:
            continue
    return None


def from_tabs(views):
    """{ชื่อแท็บ: ตาราง} จากชีต -> คลังแบบ load() (ข้อมูลที่อ่านไม่ได้ข้ามไป)"""
    d = {"m": {}, "teams": {}, "lg": {}, "done": {}, "day": {}, "seen": {}, "fd": {}}
    for name, tab in (views or {}).items():
        if not tab or not name.startswith(SHEET_PREFIX):
            continue
        day = name[len(SHEET_PREFIX):]
        head = [str(h).strip() for h in tab[0]]
        ix = {h: i for i, h in enumerate(head)}
        if "matchId" not in ix:
            continue
        for r in tab[1:]:
            g = lambda h: _val(r[ix[h]]) if h in ix and ix[h] < len(r) else None    # noqa: E731
            mid = g("matchId")
            if mid is None:
                continue
            mid = str(int(mid)) if isinstance(mid, float) else str(mid)
            ts = g("ts")
            ts = int(ts) if isinstance(ts, (int, float)) else _ts_of(r[ix["วันที่แข่ง"]] if "วันที่แข่ง" in ix else None)
            ids = []
            for idk, nmk, book in (("leagueId", "ลีก", "lg"), ("homeId", "เหย้า", "teams"), ("awayId", "เยือน", "teams")):
                i_, n_ = g(idk), g(nmk)
                i_ = str(int(i_)) if isinstance(i_, (int, float)) else (str(i_) if i_ is not None else str(n_))
                if n_ is not None:
                    d[book].setdefault(i_, str(n_))
                ids.append(i_)
            vals = [g(h) for h in SHEET_HEAD[5:31]]
            if None in vals[:2]:
                continue
            d["m"][mid] = [ts] + ids + vals
            d["fd"][mid] = day
    return d


def restore(data_dir, state, call):
    """ไฟล์ในเครื่องมีนัดน้อยกว่าที่เคยส่งขึ้นชีต (เช่น หลังรีบูต) -> ดึงแท็บกลับมารวม · ทำครั้งเดียวต่อเซิร์ฟเวอร์
    call = q._sheets_call -> RESTORE[data_dir]"""
    if data_dir in RESTORE:
        return RESTORE[data_dir]
    sent = sum((v or [0])[0] for v in (state.get("api_hist_sent") or {}).values())
    with _LOCK:
        d = load(data_dir)
    if not sent or len(d["m"]) >= sent:
        RESTORE[data_dir] = {"state": "skip", "n": 0}
        return RESTORE[data_dir]
    try:
        out = call({"action": "pull_views", "prefix": SHEET_PREFIX}, timeout=120)
    except Exception as e:  # noqa
        msg = str(e)
        RESTORE[data_dir] = {"state": "no_action" if "unknown action" in msg else "error", "n": 0, "msg": msg[:150]}
        return RESTORE[data_dir]
    got = from_tabs(out.get("views") or {})
    with _LOCK:
        cur = load(data_dir)
        n0 = len(cur["m"])
        for k in ("m", "teams", "lg", "fd"):
            for kk, vv in got[k].items():
                cur[k].setdefault(kk, vv)
        save(data_dir, cur, force=True)
    RESTORE[data_dir] = {"state": "ok", "n": len(cur["m"]) - n0, "tabs": len(out.get("views") or {})}
    return RESTORE[data_dir]


def summary(d):
    rs = d["m"].values()
    n = len(d["m"])
    ts = [r[0] for r in rs if r[0]]
    with_hdp = sum(1 for r in d["m"].values() if r[12] is not None and r[15] is not None)
    with_ou = sum(1 for r in d["m"].values() if r[24] is not None and r[27] is not None)
    by_lg = {}
    for r in d["m"].values():
        by_lg[r[1]] = by_lg.get(r[1], 0) + 1
    top = sorted(by_lg.items(), key=lambda kv: -kv[1])[:15]
    span = ((datetime.utcfromtimestamp(min(ts)) + timedelta(hours=7)).strftime("%Y-%m-%d"),
            (datetime.utcfromtimestamp(max(ts)) + timedelta(hours=7)).strftime("%Y-%m-%d")) if ts else None
    return {"n": n, "hdp": with_hdp, "ou": with_ou, "leagues": len(by_lg), "teams": len(d["teams"]),
            "top": [(d["lg"].get(k, k), v) for k, v in top], "span": span, "day": d["day"], "err": d.get("err"),
            "last": d.get("last")}


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

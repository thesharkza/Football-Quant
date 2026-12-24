"""ดึงสกอร์จบเกม/ครึ่งแรกจาก API ตารางแข่ง (18 ธ.ค. 2026 ผู้ใช้สั่ง)
· key ใน Secrets THSCORE_API_KEY ใช้ได้สองแบบ: key ของ api.isportsapi.com (ชื่ออังกฤษ · ลองก่อน) หรือของ thscore.info (ชื่อไทย)
  ทดสอบ iSportsAPI 17 ธ.ค. 2026: 51/51 คู่เลือกให้อัตโนมัติถูกทั้งหมด สกอร์จบ/ครึ่งแรกตรง
ใช้แทนการกรอกเอง: ปุ่มในหน้าต่างใส่ผลจริง และแท็บ "ครึ่งแรก" (เติมที่ขาด + ตรวจที่กรอกไว้)
· ทุกค่าจาก API ผู้ใช้ต้องกดยืนยันก่อนบันทึก
· key: Secrets THSCORE_API_KEY (ส่งไปกับลิงก์ ?api_key=) · ไม่มีราคาในแพ็กเกจนี้ (odds.aspx ยังไม่ได้ซื้อ)
· ตารางรายวัน (schedule.aspx?date=) ครอบคลุมราว 07:30 วันนั้น ถึง 06:30 วันถัดไป เวลาไทย · ชื่อทีมเป็นภาษาไทย
  จึงจับคู่จากชื่อทีม (เทียบโครงพยัญชนะอังกฤษ/ไทย) + เวลาเตะ (±LS_WIN นาที: เวลาของเราคลาดได้หลายชั่วโมง)
  + สกอร์จบเกม (ถ้ามี) + รหัสทีมที่เคยจับคู่แล้ว (rec["ls"])
· ทดสอบ 16-18 ธ.ค. 2026 (102 คู่ที่จบแล้ว): เลือกให้อัตโนมัติ 98 คู่ ผิด 0 · อีก 4 คู่ให้ผู้ใช้เลือกเอง
  สกอร์ครึ่งแรกตรงกับที่กรอกเอง ยกเว้น Al-Jandal (ผู้ใช้กรอกผิด) · ถ้ายังไม่มีสกอร์จบ: อัตโนมัติ 84/98 ผิด 0
· API ยอมให้ดึงราว 1 ครั้ง/นาที -> เว้นระยะเอง (LS_GAP) และเก็บผลรายวันไว้ในหน่วยความจำ"""
import difflib
import hashlib
import json
import re
import unicodedata
import threading
import time
from contextlib import contextmanager
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

LS_URL = "https://www.thscore.info/football_th/schedule.aspx"
KEY_NAME = "THSCORE_API_KEY"
LS_WIN = 240                    # นาที: เวลาเตะของเรา (จากการค้นตอนวิเคราะห์) คลาดจริงได้ถึงหลายชั่วโมง -> ใช้ชื่อทีมตัดสิน
LS_TEAM_MIN = 0.45              # เลือกอัตโนมัติด้วยชื่อ: ทั้งสองทีมต้องคล้ายอย่างน้อยเท่านี้ด้วย (19 ธ.ค. 2026 · กันทีมเดียวตรงแล้วจับผิดคู่)
LS_NAME_OK = 0.45               # ชื่อทีม (เฉลี่ยเหย้า/เยือน) คล้ายกันอย่างน้อยเท่านี้ และต้องนำคู่ที่สองชัดเจน จึงเลือกให้อัตโนมัติ
LS_WIDE_OK = 0.7                # ค้นวันข้างเคียง (เวลาเตะที่บันทึกไว้ผิดไป 1 วัน): ชื่อเฉลี่ยต้องคล้ายอย่างน้อยเท่านี้ และทั้งสองทีม ≥ LS_TEAM_MIN
LS_DAY_SHIFT = 7                # ชั่วโมง: วันของตาราง = (เวลาเตะ - 7 ชม.) · คู่ 06:00-08:00 ดูวันข้างเคียงด้วย
TTL_LIVE, TTL_OLD = 120, 24 * 3600
LS_GAP = 62                     # วินาที: เว้นระยะระหว่างการดึง (ทดสอบ: ห่าง 7-54 วิ ถูกปฏิเสธ · ราว 1 นาทีผ่าน)
STATUS_TH = {0: "ยังไม่เตะ", 1: "ครึ่งแรก", 2: "พักครึ่ง", 3: "ครึ่งหลัง", 4: "ต่อเวลา", 5: "ดวลจุดโทษ", -1: "จบแล้ว",
             -10: "ยกเลิก", -11: "รอประกาศ", -12: "ตัดจบ", -13: "หยุดชั่วคราว", -14: "เลื่อน"}
HT_OK = (2, 3, 4, 5, -1)        # สถานะที่สกอร์ครึ่งแรกจบแล้ว

_CACHE = globals().get("_CACHE", {})   # date -> (เวลาดึง, [คู่]) · คงอยู่ข้ามการโหลดโค้ดใหม่
_SRC = globals().get("_SRC", {})       # key -> "isp" / "ths" (โฮสต์ที่ key นี้ใช้ได้)
ISP_SCHEDULE = "https://api.isportsapi.com/sport/football/schedule"
_LAST = globals().get("_LAST", [0.0])  # เวลาที่ดึงครั้งล่าสุด (ใช้ร่วมกับ apiodds)
CALLS = globals().get("CALLS", {})      # วันที่ (เวลาไทย) -> จำนวนครั้งที่เรียก API รวมทุก key (ไว้แสดง)
DAY_LIMIT = 200
CALLS_BY = globals().get("CALLS_BY", {})  # วันที่ -> {ประเภท: จำนวน} ไว้ดูว่าโควตาหมดไปกับอะไร (19 ธ.ค. 2026: โควตาหมดก่อนบ่ายสอง)
_FAIL = globals().get("_FAIL", {})        # วันที่ของตาราง -> เวลาที่ดึงไม่สำเร็จ (ไม่ลองซ้ำทุกนาที)
LS_OUT_WAIT = 600                         # วินาที: API แจ้งโควตาหมด -> หยุดใช้ key นั้นเท่านี้ แล้วลองครั้งเดียว (ไม่รู้ว่า API ขึ้นวันใหม่กี่โมงไทย · เดิม 1 ชม. ลดเป็น 10 นาที 23 ธ.ค. 2026)
NO_LIMIT = True                           # 23 ธ.ค. 2026 เจ้าของสั่ง "ให้ชนไปเลย": ไม่ใช้เพดานของแอป (cap) · ทุกงานเรียกจน API ตอบว่าหมด แล้วสลับ key เอง
LS_FAIL_TTL = 600                         # วินาที: ตารางวันที่ดึงไม่สำเร็จ รอเท่านี้ก่อนลองใหม่
MANUAL_STOP = 195                       # ปุ่มกดเองหยุดที่นี่ (เผื่อคลาดเคลื่อน) · งานเบื้องหลังหยุดก่อนที่ apiodds.BG_BUDGET
# หลาย key (19 ธ.ค. 2026 เจ้าของขอ): THSCORE_API_KEY (หลัก) + THSCORE_API_KEY_2 (สำรอง) · นับแยกต่อ key (ลายนิ้วมือ SHA-256 ไม่เก็บ key)
# key ที่ใช้อยู่ใช้ไปถึง SWITCH_AT หรือ API ตอบว่าโควตาหมด -> สลับไป key ถัดไปเอง · key สุดท้ายใช้เพดานเดิม (BG_BUDGET/MANUAL_STOP)
KEY_NAMES = ("THSCORE_API_KEY", "THSCORE_API_KEY_2")
KEY_LABELS = ("หลัก", "สำรอง")
SWITCH_AT = 185                         # = apiodds.BG_BUDGET (งานเบื้องหลังของ key นี้จบแล้ว -> ไป key ถัดไป)
KEYS = globals().get("KEYS", [])          # [key, ...] ตามลำดับ (อยู่ในหน่วยความจำเท่านั้น · ตั้งจากหน้าแอปด้วย set_keys)
CALLS_K = globals().get("CALLS_K", {})    # ลายนิ้วมือ -> {วันที่: จำนวนครั้ง}
_OUT = globals().get("_OUT", {})          # ลายนิ้วมือ -> {"t": เวลาที่ API แจ้งว่าโควตาหมด, "msg": ข้อความ}
if "t" in _OUT or "msg" in _OUT:          # รูปแบบเดิม (key เดียว) -> เริ่มใหม่
    _OUT.clear()
# โควตาพิเศษ (21 ธ.ค. 2026 เจ้าของแจ้ง): key หลักใช้ได้ BOOST_LIMIT ครั้ง/วัน ถึงวันที่ BOOST_UNTIL (เวลาไทย) · 24 ธ.ค. 2026 iSports ขยายถึง 31 ธ.ค.
# -> เพดานทุกงาน (cap) ขยายตามสัดส่วน BOOST_LIMIT / DAY_LIMIT เมื่อกำลังใช้ key หลัก · ลำดับความสำคัญเดิมไม่เปลี่ยน
# เว้นระยะสั้นลงเป็น BOOST_GAP วินาที · API ตอบว่าถี่ไป -> กลับไปใช้ LS_GAP นาน BOOST_BACKOFF วินาที
BOOST_UNTIL = "2026-12-31"
BOOST_LIMIT = 3000
BOOST_GAP = 20
BOOST_BACKOFF = 1800
_FREQ = globals().get("_FREQ", [0.0])     # เวลาที่ API ตอบว่าถี่ไปครั้งล่าสุด


def _day():
    return _now().strftime("%Y-%m-%d")


def key_fp(key):
    return hashlib.sha256(str(key or "").encode()).hexdigest()[:10] if key else None


def set_keys(keys):
    """ตั้งรายการ key (หลักก่อน) · เรียกทุกครั้งที่โหลดหน้า"""
    ks = [k for k in keys if k]
    ks = [k for i, k in enumerate(ks) if k not in ks[:i]]
    if ks and ks != KEYS:
        KEYS[:] = ks


def used(fp, day=None):
    return (CALLS_K.get(fp) or {}).get(day or _day(), 0)


def _is_out(fp):
    o = _OUT.get(fp) or {}
    return time.time() - o.get("t", 0) < LS_OUT_WAIT


def boost_on():
    return _day() <= BOOST_UNTIL


def limit_of(k):
    """เพดานต่อวันของ key นี้ (key หลักช่วงโควตาพิเศษ = BOOST_LIMIT)"""
    return BOOST_LIMIT if k and KEYS and k == KEYS[0] and boost_on() else DAY_LIMIT


def cap(n, k=None):
    """เพดานของงาน (ตั้งไว้สำหรับ DAY_LIMIT) -> ขยายตามเพดานของ key ที่ใช้อยู่"""
    if NO_LIMIT:
        return 10 ** 9
    k = active_key() if k is None else k
    return int(n * limit_of(k) / DAY_LIMIT) if k else n


def day_limit():
    return limit_of(active_key())


def gap():
    """วินาทีระหว่างการเรียก · key หลักช่วงโควตาพิเศษ = BOOST_GAP (เว้นแต่ API เพิ่งตอบว่าถี่ไป)"""
    if KEYS and boost_on() and time.time() - _FREQ[0] > BOOST_BACKOFF and active_key() == KEYS[0]:
        return BOOST_GAP
    return LS_GAP


def active_key():
    """key ที่ควรใช้ตอนนี้: ตัวแรกที่ยังไม่ถึง SWITCH_AT และ API ยังไม่แจ้งว่าหมด · ถ้าไม่มี -> ตัวที่ยังไม่หมดซึ่งใช้น้อยที่สุด"""
    ok = [k for k in KEYS if not _is_out(key_fp(k))]
    for k in ok:
        if used(key_fp(k)) < cap(SWITCH_AT, k):
            return k
    return min(ok, key=lambda k: used(key_fp(k))) if ok else None


def calls_today():
    """จำนวนครั้งของ key ที่ใช้อยู่ (เพดานทุกงานเทียบกับค่านี้) · ไม่มีรายการ key -> ยอดรวม"""
    k = active_key()
    if k:
        return used(key_fp(k))
    if KEYS:
        return max(DAY_LIMIT, CALLS.get(_day(), 0))     # ทุก key แจ้งว่าหมด
    return CALLS.get(_day(), 0)


def key_status():
    """[{label, used, out, active}] ของทุก key (ไม่มีตัว key)"""
    a = active_key()
    return [{"label": KEY_LABELS[i] if i < len(KEY_LABELS) else f"key {i + 1}", "used": used(key_fp(k)), "limit": limit_of(k),
             "out": _is_out(key_fp(k)), "active": k == a} for i, k in enumerate(KEYS)]


class LSError(Exception):
    pass


def _now():
    return datetime.utcnow() + timedelta(hours=7)


def _count(fp, label):
    d_ = _day()
    CALLS[d_] = CALLS.get(d_, 0) + 1
    if fp:
        c = CALLS_K.setdefault(fp, {})
        c[d_] = c.get(d_, 0) + 1
        for k in [k for k in c if k < d_]:
            c.pop(k, None)
    by = CALLS_BY.setdefault(d_, {})
    by[_kind(label)] = by.get(_kind(label), 0) + 1
    for k in [k for k in CALLS_BY if k < d_]:
        CALLS_BY.pop(k, None)


def _swap_key(url, key):
    """แทน api_key ใน URL ด้วย key ที่ใช้อยู่"""
    if not key or "api_key=" not in url:
        return url
    base, _, qs = url.partition("?")
    prm = urllib.parse.parse_qsl(qs, keep_blank_values=True)
    return base + "?" + urllib.parse.urlencode([(k, key if k == "api_key" else v) for k, v in prm])


def _url_key(url):
    return dict(urllib.parse.parse_qsl(url.partition("?")[2])).get("api_key")


def _kind(label):
    s = str(label)
    return "ตารางแข่ง" if re.match(r"^\d{4}-\d{2}-\d{2}$", s) else s


def quota_out():
    """ทุก key ที่มีถูก API แจ้งว่าโควตาหมด (ภายใน LS_OUT_WAIT) -> ข้อความล่าสุด หรือ None"""
    fps = [key_fp(k) for k in KEYS] or list(_OUT)
    if fps and all(_is_out(f) for f in fps):
        return max((_OUT[f] for f in fps), key=lambda o: o.get("t", 0)).get("msg") or "โควตาหมด"
    return None


_PACE = globals().get("_PACE") or threading.Lock()   # เรียก API ทีละเธรด (21 ธ.ค. 2026: เธรดเบื้องหลังหลายตัวรอพร้อมกันแล้วยิงพร้อมกัน -> ถูกปฏิเสธเรื่องความถี่ -> ปุ่มรอเพิ่มอีกนาที)
_PRIO = globals().get("_PRIO", set())                # เธรดของปุ่มที่ผู้ใช้กด (ดึงสกอร์) -> งานเบื้องหลังหลีกให้ก่อน
PRIO_MAX_WAIT = 300                                  # วินาที: งานเบื้องหลังหลีกให้ปุ่มได้นานสุดเท่านี้


@contextmanager
def priority():
    """ปุ่มที่ผู้ใช้กดรออยู่ (ดึงสกอร์): การเรียก API ในบล็อกนี้ได้คิวก่อนงานเบื้องหลัง"""
    tid = threading.get_ident()
    _PRIO.add(tid)
    try:
        yield
    finally:
        _PRIO.discard(tid)


def _yield_to(me, t0):
    """เธรดเบื้องหลังต้องหลีกให้ปุ่มที่ผู้ใช้กดไหม (ไม่เกิน PRIO_MAX_WAIT)"""
    return bool(_PRIO) and me not in _PRIO and time.time() - t0 < PRIO_MAX_WAIT


def _slot(me):
    """รอคิว + เว้นระยะ LS_GAP แล้วคืนโดยถือ _PACE ไว้ (ผู้เรียกต้อง release)
    เธรดเบื้องหลังที่ได้คิวแล้วแต่ยังรอเว้นระยะ ถ้ามีปุ่มกดรออยู่ -> ปล่อยคิวให้ปุ่มก่อน"""
    t0 = time.time()
    while True:
        while _yield_to(me, t0):
            time.sleep(0.5)
        _PACE.acquire()
        while True:
            if _yield_to(me, t0):
                break
            wait = _LAST[0] + gap() - time.time()
            if wait <= 0:
                return
            time.sleep(min(wait, 0.5))
        _PACE.release()
        time.sleep(0.2)


def _get_paced(url, date_s):
    """GET แบบเว้นระยะ (API จำกัดความถี่) · ถูกจำกัดความถี่ -> รอแล้วลองอีกครั้ง
    ใช้ key ที่ควรใช้ตอนนี้ (active_key) แทน key ใน URL · API แจ้งว่าโควตาหมด -> ทำเครื่องหมาย key นั้น แล้วลอง key ถัดไปทันที
    เรียกทีละเธรด (_PACE) · เธรดเบื้องหลังรอก่อนถ้ามีปุ่มที่ผู้ใช้กดรออยู่ (_PRIO)"""
    me = threading.get_ident()
    for tries in range(2 + len(KEYS)):
        _slot(me)
        try:
            if quota_out():
                raise LSError(f"API แจ้งว่าโควตาวันนี้หมดแล้ว ({quota_out()[:60]}) · ลองใหม่พรุ่งนี้")
            if calls_today() >= cap(MANUAL_STOP):
                raise LSError(f"ใช้ API ครบโควตาวันนี้แล้ว ({calls_today()}/{day_limit()} ครั้ง) · ลองใหม่พรุ่งนี้")
            url = _swap_key(url, active_key())
            fp = key_fp(_url_key(url))
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25) as r_:
                    d = json.loads(r_.read().decode("utf-8"))
            except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
                raise LSError(f"ดึงตารางวันที่ {date_s} ไม่ได้: {type(e).__name__}")
            finally:
                _LAST[0] = time.time()
                _count(fp, date_s)
        finally:
            _PACE.release()
        msg = str(d.get("message") or "") if isinstance(d, dict) else ""
        if "trials" in msg.lower() or "try again tomorrow" in msg.lower():
            if fp:
                _OUT[fp] = {"t": time.time(), "msg": msg}   # key นี้หมด: หยุดใช้ LS_OUT_WAIT แล้วไป key ถัดไป
            if active_key() and not quota_out():
                continue
            raise LSError(f"API แจ้งว่าโควตาวันนี้หมดแล้ว: {msg[:80]}")
        if "frequency" not in msg.lower():
            return d
        _FREQ[0] = time.time()                             # ถี่ไป -> กลับไปเว้นระยะปกติชั่วคราว
    raise LSError("API จำกัดความถี่ · รอราว 1 นาทีแล้วกดใหม่ (วันที่ดึงได้แล้วจำไว้ ไม่ดึงซ้ำ)")


def _norm_isp(m):
    """แถวจาก iSportsAPI -> รูปแบบเดียวกับ thscore (เวลาไทยเป็นข้อความ · รหัสเป็นตัวเลข)"""
    m = dict(m)
    try:
        m["matchTime"] = (datetime.utcfromtimestamp(int(m["matchTime"])) + timedelta(hours=7)).strftime("%d-%m-%Y %H:%M:%S")
    except (KeyError, TypeError, ValueError):
        m["matchTime"] = None
    for k in ("matchId", "homeId", "awayId", "leagueId"):
        if str(m.get(k) or "").isdigit():
            m[k] = int(m[k])
    return m


def fetch_day(date_s, key, ttl=None):
    """ตารางแข่งของวัน (YYYY-MM-DD) -> [คู่] · LSError ถ้าดึงไม่ได้ · ttl = อายุแคช (วินาที) แทนค่าปกติ"""
    if not key:
        raise LSError(f"ยังไม่ได้ตั้งค่า {KEY_NAME}")
    old = date_s < (_now() - timedelta(days=1, hours=LS_DAY_SHIFT)).strftime("%Y-%m-%d")
    hit = _CACHE.get(date_s)
    if hit and time.time() - hit[0] < (ttl or (TTL_OLD if old else TTL_LIVE)):
        return hit[1]
    f0 = _FAIL.get(date_s)
    if f0 and time.time() - f0[0] < LS_FAIL_TTL:
        if hit:
            return hit[1]                               # เพิ่งดึงไม่สำเร็จ -> ใช้ของเดิมไปก่อน
        raise LSError(f0[1])
    try:
        rows = _fetch_day_raw(date_s, key)
    except LSError as e:
        _FAIL[date_s] = (time.time(), str(e))
        raise
    _FAIL.pop(date_s, None)
    _CACHE[date_s] = (time.time(), rows)
    return rows


def _fetch_day_raw(date_s, key):
    d = None
    for src in ([_SRC[key]] if key in _SRC else ["isp", "ths"]):   # key ของ iSportsAPI (ชื่ออังกฤษ) หรือของ thscore (ชื่อไทย)
        base = ISP_SCHEDULE if src == "isp" else LS_URL
        d = _get_paced(base + "?" + urllib.parse.urlencode({"date": date_s, "api_key": key}), date_s)
        if isinstance(d, dict) and d.get("code") in (None, 0) and isinstance(d.get("data"), list):
            _SRC[key] = src
            break
        msg = str(d.get("message") or "") if isinstance(d, dict) else ""
        if "api_key" not in msg.lower() or key in _SRC:
            raise LSError(f"API ตอบว่า: {msg[:120] or 'รูปแบบไม่ถูกต้อง'}")
    if key not in _SRC:
        raise LSError("key ใช้ไม่ได้ทั้ง api.isportsapi.com และ thscore.info")
    if _SRC[key] == "isp":
        d["data"] = [_norm_isp(m) for m in d["data"] if isinstance(m, dict)]
    return [m for m in d["data"] if isinstance(m, dict) and m.get("matchTime")]


# ---------------------------------------------------------------- เทียบชื่อทีม (ภาษาอังกฤษของเรา กับ ภาษาไทยใน API)
# ตัดเหลือโครงพยัญชนะทั้งสองภาษาแล้ววัดความคล้าย (Persib Bandung -> plsbbndn · เปอร์ซิบ บันดุง -> plsbbndn)
_TH = {}
for ch, v in (("กขฃคฅฆ", "k"), ("ง", "n"), ("จฉชฌ", "c"), ("ซศษส", "s"), ("ญย", ""), ("ฎด", "d"), ("ฏฐฑฒตถทธ", "t"),
              ("ณน", "n"), ("บ", "b"), ("ปผพภ", "p"), ("ฝฟ", "f"), ("ม", "m"), ("รลฬ", "l"), ("ว", "w"), ("หอฮ", "")):
    for c in ch:
        _TH[c] = v
_DROP_TH = ("เอฟซี", "เอสซี", "(ญ)", "สำรอง", "เยาวชน", "ยู", "ซีเอฟ", "เอเอฟซี")
_DROP_EN = r"\b(fc|sc|cf|afc|ac|club|women|w|u\d+|ii|b|youth|reserves?|cd|ca|fk|sk|if|bk|nk|hnk|gnk|znk)\b"

def sk_th(s):
    s = re.sub(r"\(.*?\)", " ", s)
    for t in _DROP_TH:
        s = s.replace(t, " ")
    s = re.sub(r"[ก-ฮ]์", "", s)          # ตัวการันต์ไม่ออกเสียง
    s = re.sub(r"[ก-ฮ][ิุ]์", "", s)
    out = "".join(_TH.get(c, "") if "\u0e01" <= c <= "\u0e2e" else (c.lower() if c.isascii() and c.isalpha() else "") for c in s)
    return re.sub(r"(.)\1+", r"\1", out)

def sk_en(s):
    s = s.lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(_DROP_EN, " ", s)
    s = re.sub(r"[^a-z]", "", s)
    for a, b in (("sch", "C"), ("tch", "C"), ("sh", "C"), ("ch", "C"), ("j", "C"), ("ph", "f"), ("th", "t"), ("ck", "k"),
                 ("ng", "n"), ("ce", "se"), ("ci", "si"), ("cy", "sy"), ("g", "k"), ("q", "k"), ("c", "k"), ("x", "ks"),
                 ("z", "s"), ("v", "w"), ("r", "l")):
        s = s.replace(a, b)
    s = re.sub(r"[aeiouyh]", "", s).replace("C", "c")
    return re.sub(r"(.)\1+", r"\1", s)

def _ascii(s):
    """ตัดเครื่องหมายเน้นเสียง/ขีดแบบพิเศษ (เช่น U+2011 ใน "Hay Al‑Amir Hasan", é, ü) ให้เป็นอักษรอังกฤษล้วน"""
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()

def sim(en, th):
    """ชื่อของเรา (อังกฤษ) กับชื่อใน API (ไทยจาก thscore หรืออังกฤษจาก iSportsAPI)"""
    th = th or ""
    a, b = sk_en(_ascii(en or "")), (sk_th(th) if re.search(r"[\u0e00-\u0e7f]", th) else sk_en(_ascii(th)))
    if not a or not b:
        return 0.5
    return difflib.SequenceMatcher(None, a, b).ratio()


def team_sims(rec, m):
    f = rec.get("features") or {}
    return sim(f.get("home"), m.get("homeName")), sim(f.get("away"), m.get("awayName"))


def name_sim(rec, m):
    return sum(team_sims(rec, m)) / 2


def kick(m):
    try:
        return datetime.strptime(m["matchTime"], "%d-%m-%Y %H:%M:%S")
    except (KeyError, TypeError, ValueError):
        return None


def days_for(ko):
    """วันของตารางที่ครอบคลุมเวลาเตะนี้ ±LS_WIN นาที"""
    out = []
    for dm in (-LS_WIN, 0, LS_WIN):
        out.append((ko + timedelta(minutes=dm) - timedelta(hours=LS_DAY_SHIFT, minutes=30)).strftime("%Y-%m-%d"))
    return list(dict.fromkeys(out))


def ft(m):
    return [int(m.get("homeScore") or 0), int(m.get("awayScore") or 0)]


def ht(m):
    return [int(m.get("homeHalfScore") or 0), int(m.get("awayHalfScore") or 0)]


def finished(m):
    return m.get("status") == -1


def ht_ready(m):
    return m.get("status") in HT_OK


def label(m):
    k = kick(m)
    st_ = STATUS_TH.get(m.get("status"), str(m.get("status")))
    sc = f'{m["homeScore"]}-{m["awayScore"]}' if m.get("status") not in (0, -10, -11, -14) else "vs"
    h = f' · ครึ่งแรก {m["homeHalfScore"]}-{m["awayHalfScore"]}' if ht_ready(m) else ""
    return (f'{m.get("homeName", "")} {sc} {m.get("awayName", "")}{h} · {m.get("leagueShortName") or m.get("leagueName", "")} '
            f'· {k.strftime("%d/%m %H:%M") if k else "?"} · {st_}')


def team_map(history):
    """ชื่อทีม (ของเรา) -> รหัสทีมใน API จากคู่ที่เคยจับคู่แล้ว"""
    out = {}
    for r in history:
        ls, f = r.get("ls") or {}, r.get("features") or {}
        if ls.get("hid") and f.get("home"):
            out[f["home"]] = ls["hid"]
        if ls.get("aid") and f.get("away"):
            out[f["away"]] = ls["aid"]
    return out


def _rank(rec, pool, ko, tmap, f, ls, sc):
    out = []
    for m in pool.values():
        nm = name_sim(rec, m)
        s = 8 * (nm - 0.45)
        if ls.get("mid") == m["matchId"]:
            s += 10
        known = [tmap.get(f.get("home")), tmap.get(f.get("away"))]
        s += 3 * (known[0] == m.get("homeId")) + 3 * (known[1] == m.get("awayId"))
        if any(x is not None for x in known) and not (known[0] in (None, m.get("homeId")) and known[1] in (None, m.get("awayId"))):
            s -= 3                                     # รหัสทีมที่รู้อยู่แล้วไม่ตรง
        if sc and finished(m):
            s += 2 if ft(m) == list(sc[:2]) else -4
        s -= 0.5 * abs((kick(m) - ko).total_seconds()) / 3600
        out.append((round(s, 2), m, nm))
    out.sort(key=lambda x: -x[0])
    auto = None
    if out:
        top, m0, nm0 = out[0]
        th0 = tmap.get(f.get("home"))
        strong = ((nm0 >= LS_NAME_OK and min(team_sims(rec, m0)) >= LS_TEAM_MIN)
                  or (ls.get("mid") is not None and ls.get("mid") == m0["matchId"])
                  or (th0 is not None and th0 == m0.get("homeId")))   # 24 ธ.ค. 2026: ไม่รู้รหัสทีม (None == None) ต้องไม่นับว่าตรง
        if strong and top >= 1.5 and (len(out) == 1 or (out[1][0] <= top - 1.0 and out[1][2] <= nm0 - 0.08)):
            auto = m0
    return out, auto


def af_auto(rec, sc=None):
    """หาคู่นี้ในตารางแข่ง API-Football (afodds.ROWS) ด้วยเวลาเตะ ±LS_WIN + ชื่อทีม (เกณฑ์เลือกอัตโนมัติเดียวกับ _rank)
    -> (รายการ [(คะแนน, แถว)], แถวที่เลือกอัตโนมัติ | None) · 24 ธ.ค. 2026: คู่เก่ารหัส iSports เมื่อ iSports หมดโควตา"""
    import rank
    try:
        import afodds as AFO
        rows = AFO.ROWS
    except Exception:  # noqa
        return [], None
    ko = rank.kickoff(rec)
    if ko is None or not rows:
        return [], None
    pool = {}
    for m in rows.values():
        k = kick(m)
        if str(m.get("matchId", "")).startswith("af") and k and abs((k - ko).total_seconds()) <= LS_WIN * 60 \
                and m.get("status") not in (-10, -14):
            pool[m["matchId"]] = m
    if not pool:
        return [], None
    out, auto = _rank(rec, pool, ko, {}, rec.get("features") or {}, {}, sc)
    if auto is not None and (name_sim(rec, auto) < LS_NAME_OK or min(team_sims(rec, auto)) < LS_TEAM_MIN):
        auto = None                                    # ไม่มีรหัสช่วย -> ชื่อทั้งสองทีมต้องตรงพอเสมอ
    return [(s_, m_) for s_, m_, _ in out], auto


def candidates(rec, key, tmap=None, history=None, ttl=None, wide=False):
    """คู่ใน API ที่น่าจะเป็นคู่นี้ เรียงจากน่าจะใช่ที่สุด -> (รายการ [(คะแนน, คู่)], คู่ที่เลือกให้อัตโนมัติ | None)
    wide=True (ปุ่มดึงสกอร์ · 19 ธ.ค. 2026): ช่วงเวลาปกติหาไม่เจอ -> ค้นคู่ที่เตะห่างราว 1 วัน (±LS_WIN) ที่ชื่อตรงชัด
    (เวลาเตะที่บันทึกตอนวิเคราะห์ผิดไป 1 วัน) · คู่ที่เจอแบบนี้มี "_dshift" = ชั่วโมงที่ต่าง · ใช้โควตาเพิ่มได้ถึง 2 ครั้ง"""
    import rank
    ko = rank.kickoff(rec)
    if ko is None:
        raise LSError("ไม่รู้เวลาเตะของคู่นี้")
    aa = str((rec.get("api_auto") or {}).get("mid") or "")
    if aa.startswith("af"):                            # คู่จาก API-Football (24 ธ.ค. 2026): ตารางแข่งของ afodds ในหน่วยความจำ · ไม่ใช้ iSports
        import afodds as AFO
        m = AFO.ROWS.get(aa)
        if m is None:
            raise LSError("ยังไม่มีคู่นี้ในตารางแข่ง API-Football (รอเธรดราคาดึงตาราง ราวทุก 1 ชม.)")
        return [(99.0, m)], m
    tmap = tmap if tmap is not None else team_map(history or [])
    f, ls = rec.get("features") or {}, dict(rec.get("ls") or {})
    if not ls.get("mid") and aa.isdigit():            # คู่ที่วิเคราะห์จาก API รู้รหัสคู่อยู่แล้ว
        ls["mid"] = int(aa)
    sc = rec.get("score") if rec.get("status") == "settled" else None
    pool, out, auto = {}, [], None
    days = days_for(ko)
    if ls.get("mid"):                                  # ทางลัด (21 ธ.ค. 2026): รู้รหัสคู่ + ตารางในแคชบอกว่าจบแล้ว -> ไม่ต้องเรียก API
        for d in days:
            for m in (_CACHE.get(d) or (0, []))[1]:
                if str(m.get("matchId")) == str(ls["mid"]) and finished(m):
                    return [(99.0, m)], m
    cpool = {}                                         # ทางลัด 2 (21 ธ.ค. 2026): ตารางในแคช (อายุเท่าไรก็ได้ · เธรดเบื้องหลังดึงเตรียมไว้ = prefetch)
    for d in days:                                     #   จับคู่ได้ชัดและจบแล้ว -> ไม่ต้องเรียก API (คู่ที่จบแล้วสกอร์ไม่เปลี่ยน)
        for m in (_CACHE.get(d) or (0, []))[1]:
            k = kick(m)
            if k and abs((k - ko).total_seconds()) <= LS_WIN * 60 and m.get("status") not in (-10, -14):
                cpool[m["matchId"]] = m
    if cpool:
        c_out, c_auto = _rank(rec, cpool, ko, tmap, f, ls, sc)
        if c_auto is not None and finished(c_auto):
            return [(s_, m_) for s_, m_, _ in c_out], c_auto
    a_out, a_auto = af_auto(rec, sc)                   # ตาราง API-Football (24 ธ.ค. 2026): จับได้ชัดและจบแล้ว -> ไม่ต้องใช้ iSports
    if a_auto is not None and finished(a_auto):
        return a_out, a_auto
    days.sort(key=lambda d: d != (ko - timedelta(hours=LS_DAY_SHIFT, minutes=30)).strftime("%Y-%m-%d"))
    for d in days:                                     # วันหลักก่อน · วันข้างเคียงดึงเฉพาะเมื่อยังเลือกไม่ได้ (ประหยัดโควตา)
        try:
            day_rows = fetch_day(d, key, ttl)
        except LSError:
            if a_out:                                  # iSports ใช้ไม่ได้ -> รายการจาก API-Football แทน
                return a_out, a_auto
            raise
        for m in day_rows:
            k = kick(m)
            if k and abs((k - ko).total_seconds()) <= LS_WIN * 60 and m.get("status") not in (-10, -14):
                pool[m["matchId"]] = m
        out, auto = _rank(rec, pool, ko, tmap, f, ls, sc)
        if auto is not None:
            break
    out = [(s_, m_) for s_, m_, _ in out]
    if wide and auto is None:
        far = []
        for sh in (-24, 24):
            k2 = ko + timedelta(hours=sh)
            for d in days_for(k2):
                try:
                    rows = fetch_day(d, key, ttl)
                except LSError:
                    continue
                for m in rows:
                    k = kick(m)
                    if (k and abs((k - k2).total_seconds()) <= LS_WIN * 60 and m["matchId"] not in pool
                            and m.get("status") not in (-10, -14)):
                        ts = team_sims(rec, m)
                        if sum(ts) / 2 >= LS_WIDE_OK and min(ts) >= LS_TEAM_MIN:
                            far.append((round(sum(ts) / 2, 3), dict(m, _dshift=round((k - ko).total_seconds() / 3600, 1))))
        far = list({m["matchId"]: (s_, m) for s_, m in sorted(far, key=lambda x: x[0])}.values())
        far.sort(key=lambda x: -x[0])
        if far:
            if len(far) == 1 or far[1][0] <= far[0][0] - 0.1:
                auto = far[0][1]
            out = far + out
    return out, auto


PF_AFTER = 110                     # นาทีหลังเตะ: เริ่มดึงตารางเตรียมไว้ให้ปุ่มดึงสกอร์ (เกมน่าจะจบแล้ว)
PF_UNTIL = 6 * 60                  # นาทีหลังเตะ: เลิกดึงเตรียม
PF_TTL = 20 * 60                   # วินาที: ตารางวันเดียวกันดึงเตรียมซ้ำไม่บ่อยกว่านี้
PF_DAY_MAX = 30                    # ครั้งต่อวันสูงสุดที่ดึงเตรียม
_PF = globals().get("_PF", {})     # วัน -> จำนวนครั้งที่ดึงเตรียม


def prefetch(history, key, now=None, budget=None):
    """เธรดเบื้องหลัง (apiodds._loop · 21 ธ.ค. 2026 ผู้ใช้บอกปุ่มดึงสกอร์ยังช้า): คู่ที่ยังไม่บันทึกผลและน่าจะจบแล้ว
    -> ดึงตารางวันนั้นเก็บแคชไว้ก่อน ปุ่มดึงสกอร์จึงได้ผลทันทีโดยไม่ต้องรอคิว API · ดึงไม่เกิน 1 วันต่อรอบ -> จำนวนครั้งที่ดึง"""
    import rank
    if not key or quota_out() or (budget is not None and calls_today() >= budget) or _PF.get(_day(), 0) >= PF_DAY_MAX:
        return 0
    now = now or datetime.strptime(_now().strftime("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M")
    tmap = None
    need = {}
    for r in history:
        if r.get("status") != "pending":
            continue
        ko = rank.kickoff(r)
        if ko is None or not (PF_AFTER <= (now - ko).total_seconds() / 60 <= PF_UNTIL):
            continue
        if str((r.get("api_auto") or {}).get("mid") or "").startswith("af"):
            continue                                   # คู่ API-Football ไม่ต้องดึงตาราง iSports
        day = (ko - timedelta(hours=LS_DAY_SHIFT, minutes=30)).strftime("%Y-%m-%d")
        hit = _CACHE.get(day)
        if hit and time.time() - hit[0] < PF_TTL:
            continue
        if hit:                                        # แคชบอกว่าคู่นี้จบแล้ว -> ไม่ต้องดึงอีก
            tmap = tmap if tmap is not None else team_map(history)
            f, ls = r.get("features") or {}, dict(r.get("ls") or {})
            aa = str((r.get("api_auto") or {}).get("mid") or "")
            if not ls.get("mid") and aa.isdigit():
                ls["mid"] = int(aa)
            pool = {m["matchId"]: m for m in hit[1] if kick(m) and abs((kick(m) - ko).total_seconds()) <= LS_WIN * 60}
            _o, auto = _rank(r, pool, ko, tmap, f, ls, None)
            if auto is not None and finished(auto):
                continue
        need[day] = min(need.get(day, ko), ko)
    for day in sorted(need, key=lambda d: need[d])[:1]:
        _PF[_day()] = _PF.get(_day(), 0) + 1
        try:
            fetch_day(day, key, ttl=1)
            return 1
        except LSError:
            return 0
    return 0


def link(rec, m):
    """จำว่าคู่นี้คือคู่ไหนใน API (รหัสทีมใช้จับคู่ครั้งต่อไป)"""
    rec["ls"] = {"mid": m["matchId"], "hid": m.get("homeId"), "aid": m.get("awayId"), "at": _now().strftime("%Y-%m-%d %H:%M")}


def check_ht(history, key, days=2):
    """แท็บครึ่งแรก: คู่ที่จบแล้ว (ขาดสกอร์ครึ่งแรก หรือเตะภายใน days วัน) เทียบกับ API
    -> (แถว [{rid, rec, m, ours, api, kind}], ข้อผิดพลาด [ข้อความ]) · kind: fill / diff / same / pick (หลายคู่) / none"""
    import fhalf as FH
    import rank
    need = {r["id"] for r in FH.stats(history)["need_ht"]}
    lim = _now() - timedelta(days=days)
    tmap = team_map(history)
    rows, errs = [], []
    for r in history:
        if r.get("status") != "settled" or not r.get("score"):
            continue
        ko = rank.kickoff(r)
        if ko is None or (r["id"] not in need and ko < lim):
            continue
        try:
            cs, auto = candidates(r, key, tmap)
        except LSError as e:
            if str(e) not in errs:
                errs.append(str(e))
            continue
        ours = (r.get("fh") or {}).get("ht")
        if auto is None:
            rows.append({"rid": r["id"], "rec": r, "m": None, "ours": ours, "api": None, "kind": "pick" if cs else "none",
                         "cands": [m for _, m in cs]})
            continue
        api = ht(auto) if ht_ready(auto) else None
        kind = "none" if api is None else "fill" if not ours else "same" if list(ours) == api else "diff"
        rows.append({"rid": r["id"], "rec": r, "m": auto, "ours": ours, "api": api, "kind": kind, "cands": [m for _, m in cs]})
    return rows, errs


# ---------------------------------------------------------------- ตรวจสิทธิ์ iSportsAPI (19 ธ.ค. 2026 ผู้ใช้สั่ง)
# key เดียวกันอาจใช้กับโฮสต์หลัก api.isportsapi.com (ชื่อทีม/ลีกภาษาอังกฤษ และอาจมีราคา/สถิติ)
# ปุ่มนี้เรียกทีละหน้า แล้วบอกว่าหน้าไหนใช้ได้ / ยังไม่ได้ซื้อ / ไม่มีหน้านี้ · ไม่แสดง key
ISP_URL = "https://api.isportsapi.com/sport/football/"
ISP_PROBES = (                                  # (ชื่อ, path, พารามิเตอร์: "date" / "mid" / None)
    ("ตารางแข่ง (อังกฤษ)", "schedule", "date"),
    ("สดตอนนี้", "livescores", None),
    ("ราคาหลัก (แฮนดิแคป/1X2/สูงต่ำ)", "odds/main", None),
    ("ราคาทุกเจ้ามือ", "odds/all", None),
    ("ราคาเปลี่ยน", "odds/main/changes", None),
    ("สถิติในเกม", "stats", "mid"),
    ("เหตุการณ์ในเกม", "events", "mid"),
    ("รายชื่อผู้เล่น", "lineups", "mid"),
    ("วิเคราะห์ก่อนเกม (H2H/ฟอร์ม)", "analysis", "mid"),
    ("ลีก", "league/basic", None),
)


def _isp_get(path, params, key):
    url = ISP_URL + path + "?" + urllib.parse.urlencode(dict(params, api_key=key))
    _count(key_fp(key), "ตรวจสิทธิ์")                  # นับเข้าโควตาของ key นี้ (ปุ่มตรวจสิทธิ์ = 10 ครั้ง)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25) as r_:
            d = json.loads(r_.read().decode("utf-8"))
        if isinstance(d, dict) and d.get("code") in (None, 0) and d.get("data") is not None:
            _OUT.pop(key_fp(key), None)                # API ตอบได้ปกติ -> key นี้ไม่ใช่โควตาหมดแล้ว
        return d, None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}"
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
        return None, type(e).__name__


def probe(key, mid=None, date_s=None, gap=2.0):
    """-> [{name, path, ok, note, n, sample}] · sample = คู่แรกที่ได้ (ตัดยาว) ไว้ดูว่ามีช่องอะไรบ้าง"""
    date_s = date_s or (_now() - timedelta(days=1)).strftime("%Y-%m-%d")
    if calls_today() + len(ISP_PROBES) > cap(MANUAL_STOP):
        raise LSError(f"โควตาวันนี้เหลือไม่พอตรวจ ({calls_today()}/{day_limit()} ครั้ง)")
    out = []
    for i, (nm, path, prm) in enumerate(ISP_PROBES):
        if prm == "mid" and not mid:
            out.append({"name": nm, "path": path, "ok": False, "note": "ข้าม: ยังไม่มีคู่ที่จับคู่กับ API ไว้", "n": 0, "sample": ""})
            continue
        if i:
            time.sleep(gap)
        params = {"date": date_s} if prm == "date" else {"matchId": mid} if prm == "mid" else {}
        d, err = _isp_get(path, params, key)
        if err:
            out.append({"name": nm, "path": path, "ok": False, "note": "ไม่มีหน้านี้ / เรียกไม่ได้ (" + err + ")", "n": 0, "sample": ""})
            continue
        data = d.get("data") if isinstance(d, dict) else None
        msg = str(d.get("message") or "") if isinstance(d, dict) else ""
        if data is None or (isinstance(d, dict) and d.get("code") not in (None, 0)):
            note = ("ยังไม่ได้ซื้อ" if "purchase" in msg.lower() else "ถูกจำกัดความถี่ · กดใหม่ภายหลัง" if "frequency" in msg.lower()
                    else "API ตอบว่า: " + (msg[:100] or "ไม่มีข้อมูล"))
            out.append({"name": nm, "path": path, "ok": False, "note": note, "n": 0, "sample": ""})
            continue
        if prm == "date" and not mid and isinstance(data, list):   # ยังไม่เคยจับคู่ -> ใช้คู่ที่จบแล้วจากตารางทดสอบหน้าที่เหลือ
            mid = next((m.get("matchId") for m in data if isinstance(m, dict) and m.get("status") == -1), None) or \
                next((m.get("matchId") for m in data if isinstance(m, dict)), None)
        n = len(data) if isinstance(data, (list, dict)) else 1
        first = data[0] if isinstance(data, list) and data else data
        out.append({"name": nm, "path": path, "ok": True, "note": "ใช้ได้", "n": n,
                    "sample": json.dumps(first, ensure_ascii=False)[:600]})
    return out


_LOADED_AT = time.time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

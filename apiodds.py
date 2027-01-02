"""เก็บราคาเปิด/ราคาปิดอัตโนมัติจาก iSportsAPI (odds/main) · 19 ธ.ค. 2026 ผู้ใช้สั่ง
· API ให้ราคาเฉพาะคู่ที่ยังไม่เตะ/กำลังเตะ (คู่จบแล้วดึงย้อนหลังไม่ได้) -> ต้องเก็บไว้ก่อนเตะ
· เธรดเบื้องหลังในเซิร์ฟเวอร์ (ทำงานเมื่อแอปตื่นอยู่) ทุก AO_EVERY วินาที:
  1) จับคู่ระเบียนที่รอผลกับคู่ใน API (livescore.candidates · เลือกให้อัตโนมัติเท่านั้น)
  2) ดึง odds/main ครั้งเดียว (ทุกคู่) แล้วเก็บราคาล่าสุดก่อนเตะของคู่ที่จับได้ลง api_odds.json (ไม่แตะ history)
· เมื่อเปิดแอปหลังเวลาเตะ (apply ในเธรดหลัก): ราคาชุดสุดท้ายก่อนเตะ = ราคาปิด
  -> บันทึก CLV ด้วย q.set_clv (ไม้ระบบหลัก และไม้บทสรุปที่อยู่คนละตลาด) ถ้ายังไม่มี CLV และผ่าน q.clv_check
  -> ไม่ผ่าน: เก็บเหตุผลไว้ ให้ผู้ใช้กดยืนยันเองในแผงราคาปิด
  -> เก็บสรุปราคาเปิด/ปิด (ค่ากลางทุกเจ้า) ไว้ใน rec["api_odds"]
· รูปแบบ odds/main (ตรวจ 18 ธ.ค. 2026):
  handicap: matchId,companyId,เรตเปิด,น้ำเหย้า,น้ำเยือน,เรตล่าสุด,น้ำเหย้า,น้ำเยือน,ปิดปรับปรุง,ระหว่างเกม,เวลา,ปิดรับ,ประเภท
            เรตบวก = เจ้าบ้านต่อ (ตรงข้ามกับ line_c ของเรา) · ค่าน้ำแบบฮ่องกง
  overUnder: matchId,companyId,เส้นเปิด,น้ำสูง,น้ำต่ำ,เส้นล่าสุด,น้ำสูง,น้ำต่ำ,เวลา,ปิดรับ,ประเภท
· ชื่อเจ้ามือ: หน้า odds/companies ยังไม่ได้ซื้อ -> เก็บเป็น "API-<รหัส>" (BOOK_HINT = ชื่อที่น่าจะใช่ ไว้แสดงเท่านั้น)"""
import json
import os
import statistics as _st
import sys
import threading
import time
from datetime import datetime, timedelta

AO_VER = 65                      # เปลี่ยนเลขเมื่อแก้ลูปเบื้องหลัง -> เธรดรุ่นเก่าหยุด เธรดรุ่นใหม่เริ่มแทน (เซิร์ฟเวอร์โหลดโค้ดใหม่โดยไม่รีสตาร์ต)
AO_FILE = "api_odds.json"
# แพ็กเกจทดลอง (19 ธ.ค. 2026): 200 ครั้ง/วัน -> เรียกเฉพาะเมื่อจำเป็น (เดิมทุก 5 นาที = 288 ครั้ง/วัน เกินโควตา)
REFRESH_GAP = 300               # วินาที: ปุ่ม 🔄 ค้นหาใหม่ (22 ธ.ค. 2026 เจ้าของขอ) กดได้ไม่ถี่กว่านี้ (กันเปลืองโควตา)
AO_TICK = 60                    # วินาที: เธรดตื่นมาตรวจทุกเท่านี้ (ไม่เรียก API ถ้าไม่ถึงเวลา)
AO_EVERY = 300                  # วินาที: ช่วงปิด เก็บราคาห่างกันอย่างน้อยเท่านี้ (ราคาปิด = ชุดสุดท้ายก่อนเตะ)
AO_CLOSE_WIN = 12               # นาที: ช่วงปิดก่อนเตะ -> เก็บราว 12, 7, 2 นาทีก่อนเตะ (3 ครั้งต่อเวลาเตะ · คู่ที่เตะเวลาเดียวกันใช้ครั้งเดียวกัน)
AO_FIRST_GAP = 30               # นาที: คู่ที่เพิ่งจับคู่ได้ เก็บราคาชุดแรก (ราคาเปิด) ห่างกันอย่างน้อยเท่านี้
AO_AHEAD = 6                    # ชั่วโมง: เริ่มจับคู่เมื่อใกล้เตะเท่านี้
AO_RETRY = 60                   # นาที: จับคู่ไม่ได้ ลองใหม่หลังเท่านี้
AO_SCHED_TTL = 3 * 3600         # วินาที: ตารางแข่งที่ใช้จับคู่ ใช้ซ้ำได้นานเท่านี้
PF_GAP = 300                    # วินาที: ตรวจคู่ที่น่าจะจบแล้วเพื่อดึงตารางเตรียมให้ปุ่มดึงสกอร์ (livescore.prefetch)
BG_BUDGET = 185                 # งานเบื้องหลังหยุดเมื่อวันนี้เรียกครบเท่านี้ (เหลือให้ปุ่มกดเอง) · 150 -> 185 (19 ธ.ค. 2026: วิเคราะห์อัตโนมัติใช้โควตาเพิ่ม ราคาปิดต้องได้ก่อน)
AO_KEEP = 3                     # วัน: ลบข้อมูลของคู่ที่เตะไปแล้วเกินเท่านี้
# บันทึกราคาปิดจากเธรดเบื้องหลัง (21 ธ.ค. 2026 เจ้าของ: ปิดแอปตอนหลับ -> ราคาปิด 24 คู่หาย เพราะเดิมบันทึกตอนเปิดแอปเท่านั้น
# แล้วไฟล์ชั่วคราวหายเมื่อรีสตาร์ต) -> หลังเวลาเตะ เธรดเรียก apply() เอง บันทึกลงประวัติ + ซิงก์ขึ้นชีตทันที
BG_SYNC_GAP = 300               # วินาที: เธรดเบื้องหลังสำรองไม้ที่ยังไม่เตะ/ไม้ที่จบแล้ว/ข้อมูลชั่วคราวขึ้น state + ชีตเอง (ไม่ต้องรอเปิดแอป · 22 ธ.ค. 2026)
BG_CLOSE_GAP = 120              # วินาที: ตรวจคู่ที่เตะแล้วยังไม่บันทึกราคาปิด อย่างน้อยห่างกันเท่านี้
BG_CLOSE_WIN = 12               # ชั่วโมง: บันทึกเองเฉพาะคู่ที่เตะไปแล้วไม่เกินเท่านี้
# ราคาตอนวิเคราะห์ (ข้อ 5 · 19 ธ.ค. 2026): ระเบียนที่เพิ่งวิเคราะห์ -> จับคู่ทันที แล้วเก็บราคา API ชุดหนึ่งคู่กับราคาจากรูป
AO_ANA_WIN = 60                 # นาที: ระเบียนที่สร้างภายในเท่านี้ถือว่า "เพิ่งวิเคราะห์"
AO_ANA_AHEAD = 48               # ชั่วโมง: จับคู่ทันทีถ้าเตะภายในเท่านี้
AO_ANA_RETRY = 10               # นาที: จับคู่ไม่ได้ ลองใหม่หลังเท่านี้ (เฉพาะช่วงเพิ่งวิเคราะห์)
AO_ANA_GAP = 3                  # นาที: ดึงราคาเพื่อเก็บราคาตอนวิเคราะห์ห่างกันอย่างน้อยเท่านี้
AO_MISS_MAX = 2                 # คู่ที่ดึงราคาแล้วไม่มีใน odds/main ครบเท่านี้ -> ไม่ดึงเพื่อมันอีก (ราคาชุดแรก/ตอนวิเคราะห์) · 19 ธ.ค. 2026 โควตาหมดเพราะดึงซ้ำทุก 3 นาที
# ตัวหาราคาหลุด (ข้อ 3 · apiscan.py)
AO_SCAN_GAP = 50                # นาที: สแกนอย่างน้อยทุกเท่านี้ · 50 (20 ธ.ค. 2026 เดิม 90) ให้ทุกคู่มีรอบดึงในช่วงตัดสิน ⑦ (30–90 นาทีก่อนเตะ = กว้าง 60 นาที)
PX_SRC = "af"                   # แหล่งราคาของระบบ ④–⑬ + ราคาปิดระเบียน: "af" = API-Football (afodds.py · 23 ธ.ค. 2026 เจ้าของสั่งย้ายทันที) · "isp" = iSports odds/main
PX_FROM = "2026-12-24 00:00"    # ระบบราคาเริ่มนับใหม่ด้วยราคา API-Football ตั้งแต่เวลานี้ (เกณฑ์เดิม) · ก่อนหน้านี้ = ราคา iSports
SCAN_BUDGET = 120               # งานที่ทำเพื่อตัวหาราคาหลุดอย่างเดียว หยุดเมื่อวันนี้เรียกครบเท่านี้ (ระเบียนของเราได้ก่อน)
ODDS_URL = "https://api.isportsapi.com/sport/football/odds/main"
SKIP_BOOKS = {"48"}             # ฮ่องกงจ็อกกี้คลับ (รูปแบบเรต/ค่าน้ำต่างจากเจ้าอื่น)
BOOK_HINT = {"1": "Macauslot", "3": "Crown", "4": "Ladbrokes", "8": "Bet365", "9": "William Hill", "12": "Easybets",
             "14": "Vcbet", "17": "Mansion88", "19": "Interwetten", "24": "12bet", "31": "Sbobet", "35": "Wewbet",
             "42": "18bet", "47": "Pinnacle", "48": "HKJC", "50": "1xBet"}
W_MIN, W_MAX = 0.3, 2.5
STATUS = globals().get("STATUS") or {"state": "ยังไม่เริ่ม", "at": None, "err": None, "matched": 0, "tracked": 0}
_LOCK = globals().get("_LOCK") or threading.Lock()
_THREAD_NAME = "fq-apiodds"
LAST_SNAPS = globals().get("LAST_SNAPS") or {}      # ราคาทุกคู่ชุดล่าสุด {"at": datetime, "snaps": {...}} (อยู่ในหน่วยความจำ)


def _now():
    return datetime.utcnow() + timedelta(hours=7)


def _fmt(t):
    return t.strftime("%Y-%m-%d %H:%M")


def _parse_t(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- ไฟล์เก็บราคา (แยกจาก history: เธรดเบื้องหลังไม่แตะข้อมูลหลัก)
def load(data_dir):
    try:
        import football_quant_v58 as _q                   # orjson ถ้ามี (เร็วกว่า ~2.5 เท่า · 25 ธ.ค. 2026 แอปหน่วง: ไฟล์นี้ถูกอ่านทุกรอบงานเบื้องหลัง)
        d = _q._json_read(os.path.join(data_dir, AO_FILE))
        if isinstance(d, dict):
            d.setdefault("map", {})
            d.setdefault("odds", {})
            return d
    except (OSError, ValueError):
        pass
    return {"map": {}, "odds": {}}


def save(data_dir, d):
    import football_quant_v58 as _q
    p = os.path.join(data_dir, AO_FILE)
    tmp = _q.tmp_name(p)
    try:
        import orjson
        raw = orjson.dumps(d)
    except (ImportError, TypeError):
        raw = json.dumps(d, ensure_ascii=False).encode("utf-8")
    with open(tmp, "wb") as f:
        f.write(raw)
    os.replace(tmp, p)


# ---------------------------------------------------------------- ราคาจาก API
def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


KINDS = (("hdp", "handicap"), ("ou", "overUnder"), ("hdph", "handicapHalf"), ("ouh", "overUnderHalf"))
SNAP_KEYS = ("hdp", "ou", "hdph", "ouh", "x12")


def parse(data, mids=None):
    """odds/main -> {matchId(str): {"hdp"/"ou"/"hdph"/"ouh": [[รหัสเจ้า, เรตเปิด, น้ำ, น้ำ, เรตล่าสุด, น้ำ, น้ำ]]}}
    hdph/ouh = ครึ่งแรก · mids=None = ทุกคู่ (ตัวหาราคาหลุด)
    เรตแฮนดิแคปแปลงเป็นมุมเจ้าบ้านแบบของเรา (ลบ = เจ้าบ้านต่อ) · ตัดแถวระหว่างเกม/ปิดรับ/ค่าน้ำผิดรูป
    (เต็มเวลามีช่องสถานะ: แฮนดิแคป [9]=ระหว่างเกม [11]=ปิดรับ · สูงต่ำ [9]=ปิดรับ · ครึ่งแรกไม่มีช่องสถานะ)"""
    out = {}
    mids = None if mids is None else {str(m) for m in mids}
    for kind, src in KINDS:
        for row in (data or {}).get(src) or []:
            p = str(row).split(",")
            if len(p) < 10 or (mids is not None and p[0] not in mids) or p[1] in SKIP_BOOKS:
                continue
            if kind == "hdp" and (len(p) < 12 or p[9] == "true" or p[11] == "true"):
                continue
            if kind == "ou" and p[9] == "true":
                continue
            v = [_f(x) for x in p[2:8]]
            if None in v or not all(W_MIN <= w <= W_MAX for w in (v[1], v[2], v[4], v[5])):
                continue
            if kind in ("hdp", "hdph"):
                v[0], v[3] = -v[0], -v[3]
            out.setdefault(p[0], {k: [] for k, _ in KINDS})[kind].append([p[1]] + [round(x, 3) for x in v])
    for row in (data or {}).get("europeOdds") or []:     # 1X2 (18 ธ.ค. 2026 · ใช้วิเคราะห์คู่ขนาน apipar) [รหัส, เปิด H D A, ล่าสุด H D A]
        p = str(row).split(",")
        if len(p) < 10 or p[0] not in out or p[1] in SKIP_BOOKS or p[9] == "true":
            continue
        v = [_f(x) for x in p[2:8]]
        if None in v or not all(1.01 <= x <= 200 for x in v):
            continue
        out[p[0]].setdefault("x12", []).append([p[1]] + [round(x, 3) for x in v])
    return out


def fetch_odds(key):
    import livescore as LS
    import urllib.parse
    d = LS._get_paced(ODDS_URL + "?" + urllib.parse.urlencode({"api_key": key}), "ราคา")
    if not (isinstance(d, dict) and d.get("code") in (None, 0) and isinstance(d.get("data"), dict)):
        msg = str(d.get("message") or "") if isinstance(d, dict) else ""
        raise LS.LSError("ดึงราคาไม่ได้: " + ("แพ็กเกจยังไม่รวมราคา / key นี้ใช้กับ iSportsAPI ไม่ได้" if "purchase" in msg.lower() or "api_key" in msg.lower()
                                              else msg[:100] or "รูปแบบไม่ถูกต้อง"))
    return d["data"]


def summary(rows, ref=None):
    """ราคาหลายเจ้าของตลาดหนึ่ง -> {"open": [เรต, น้ำ a, น้ำ b, จำนวนเจ้า], "close": [...]} ที่เรตที่เจ้าส่วนใหญ่อยู่
    (เท่ากัน -> ใกล้ ref) · a/b = เหย้า/เยือน หรือ สูง/ต่ำ"""
    out = {}
    for nm, i in (("open", 1), ("close", 4)):
        by = {}
        for r in rows:
            by.setdefault(round(r[i] * 4) / 4, []).append(r)
        if not by:
            continue
        L = max(by, key=lambda k: (len(by[k]), -abs(k - ref) if ref is not None else 0))
        same = by[L]
        out[nm] = [L, round(_st.median(r[i + 1] for r in same), 3), round(_st.median(r[i + 2] for r in same), 3), len(same)]
    return out


def close_for(rec, snap):
    """ราคาปิดของไม้ใน rec (rec อาจเป็น alt_view) จากราคาชุดสุดท้ายก่อนเตะ
    -> dict(line, w_mine, w_other, consensus, detail) ในรูปแบบเดียวกับ read_closing_image หรือ None"""
    f, mk = rec.get("features") or {}, (rec.get("pick") or {}).get("market") or ""
    kind = "hdp" if mk.startswith("HDP") else "ou" if mk.startswith("OU") else None
    rows = (snap or {}).get(kind) or [] if kind else []
    if not rows:
        return None
    sm = summary(rows, f.get("line_c") if kind == "hdp" else f.get("ou_c")).get("close")
    if not sm:
        return None
    L, a, b, n = sm
    if kind == "hdp":
        line, mine, oth = (L, a, b) if mk == "HDP_HOME" else (-L, b, a)
    else:
        line, mine, oth = (L, a, b) if mk == "OU_OVER" else (L, b, a)
    return {"line": line, "w_mine": mine, "w_other": oth, "consensus": n,
            "detail": [{"book": "API-" + r[0], "line": r[4], "a": r[5], "b": r[6]} for r in rows]}


def book_label(code):
    c = str(code).replace("API-", "")
    return f"API-{c}" + (f" ({BOOK_HINT[c]}?)" if c in BOOK_HINT else "")


# ---------------------------------------------------------------- เธรดเบื้องหลัง
def _recent(r, now, mins):
    c = _parse_t(r.get("created"))
    return c is not None and 0 <= (now - c).total_seconds() <= mins * 60


def _sched(LS, key, now):
    """ตารางแข่ง (ใช้แคชเป็นหลัก) ของช่วง 12 ชม. ข้างหน้า -> {matchId(str): คู่}"""
    out = {}
    for t in (now, now + timedelta(hours=12)):
        d = (t - timedelta(hours=LS.LS_DAY_SHIFT, minutes=30)).strftime("%Y-%m-%d")
        try:
            for m in LS.fetch_day(d, key, AO_SCHED_TTL):
                out[str(m.get("matchId"))] = m
        except LS.LSError:
            pass
    return out


def cycle(data_dir, key, now=None):
    """หนึ่งรอบ (ทุกนาที · เรียก API เฉพาะเมื่อถึงเวลา) -> (จำนวนที่จับคู่ได้, จำนวนที่เก็บราคารอบนี้)
    ลำดับความสำคัญของโควตา: ระเบียนของเรา (ราคาปิด/ราคาตอนวิเคราะห์) ก่อน · ตัวหาราคาหลุดใช้ได้ถึง SCAN_BUDGET"""
    import apiscan as SC
    import livescore as LS
    import rank
    now = now or _now()
    try:
        with open(os.path.join(data_dir, "history.json"), encoding="utf-8") as f_:
            hist = json.load(f_)
    except (OSError, ValueError):
        hist = []
    with _LOCK:
        db = load(data_dir)
    pend = {r["id"]: r for r in hist if isinstance(r, dict) and r.get("status") == "pending"}
    day = now.strftime("%Y-%m-%d")
    if not LS.KEYS:
        LS.set_keys([key])                               # ไม่มีรายการจากหน้าแอป (เช่นหลังรีสตาร์ต) -> ใช้ key ที่ได้มา
    db.pop("key_fp", None)
    for fp, c in (db.get("calls_k") or {}).items():    # จำนวนครั้งต่อ key ที่เรียกไปแล้ว (ข้ามการรีสตาร์ต · ลายนิ้วมือ ไม่ใช่ key)
        n = (c or {}).get(day, 0)
        if n > LS.used(fp, day):
            LS.CALLS_K.setdefault(fp, {})[day] = n
    LS.CALLS[day] = max(LS.CALLS.get(day, 0), (db.get("calls") or {}).get(day, 0))
    by0 = (db.get("calls_by") or {}).get(day) or {}
    by = LS.CALLS_BY.setdefault(day, {})
    for k, n in by0.items():
        by[k] = max(by.get(k, 0), n)
    tried = db.setdefault("tried", {})
    scan = db.setdefault("scan", {})
    over = lambda: LS.calls_today() >= LS.cap(BG_BUDGET)                                    # noqa: E731
    scan_over = lambda: LS.calls_today() >= LS.cap(SCAN_BUDGET)                             # noqa: E731
    for rid, r in pend.items():                       # คู่ที่วิเคราะห์จาก API มี mid/เวลาเตะอยู่แล้ว -> ใส่แผนที่เลย (หลังรีสตาร์ตไฟล์หาย ไม่ต้องจับคู่ด้วยชื่อใหม่)
        a_ = r.get("api_auto") or {}
        if rid not in db["map"] and a_.get("mid") and a_.get("ko"):
            db["map"][rid] = {"mid": str(a_["mid"]), "ko": a_["ko"], "lg": str(a_.get("lg") or ""), "name": a_.get("name") or ""}
    for rid, r in pend.items():
        if rid in db["map"] or over():
            continue
        ko = rank.kickoff(r)
        ana = _recent(r, now, AO_ANA_WIN)
        if ko is None or not (-1 <= (ko - now).total_seconds() / 3600 <= (AO_ANA_AHEAD if ana else AO_AHEAD)):
            continue
        t0 = _parse_t(tried.get(rid))
        if t0 and (now - t0).total_seconds() < (AO_ANA_RETRY if ana else AO_RETRY) * 60:
            continue
        tried[rid] = _fmt(now)
        try:
            _, auto = LS.candidates(r, key, history=hist, ttl=AO_SCHED_TTL)
        except LS.LSError:
            continue
        if auto is not None and LS.kick(auto):
            db["map"][rid] = {"mid": str(auto["matchId"]), "ko": _fmt(LS.kick(auto)), "lg": str(auto.get("leagueId") or ""),
                              "name": f'{auto.get("homeName", "")} v {auto.get("awayName", "")}'}
    due = {rid: v for rid, v in db["map"].items()
           if rid in pend and _parse_t(v["ko"]) and _parse_t(v["ko"]) > now}
    kos = [_parse_t(v["ko"]) for v in due.values()] + ([] if scan_over() else [_parse_t(k) for k in SC.watch_kos(scan, now)
                                                                               + SC.watch_kos(db.setdefault("scan_h", {}), now)
                                                                               + SC.watch_kos(db.setdefault("scan_x", {}), now)
                                                                               + SC.watch_kos(db.setdefault("scan_o", {}), now)])
    last = _parse_t(db.get("odds_at"))
    gap = (now - last).total_seconds() if last else 1e9
    closing = any(k and (k - now).total_seconds() <= AO_CLOSE_WIN * 60 for k in kos)
    miss = db.setdefault("miss", {})
    fresh = any(rid not in db["odds"] and miss.get(rid, 0) < AO_MISS_MAX for rid in due)
    ana_need = {rid for rid in due if _recent(pend[rid], now, AO_ANA_WIN) and "ana" not in (db["odds"].get(rid) or {})
                and miss.get(rid, 0) < AO_MISS_MAX}
    scan_due = not scan_over() and gap >= AO_SCAN_GAP * 60
    flow_close = False                                 # ⑦ ไม้ที่นับยังไม่มีราคาปิด: ดึงครั้งเดียวก่อนเตะ ≤ FL_CLOSE_FETCH นาที (ถ้ายังไม่มีรอบในช่วงปิด)
    try:
        import apiflow as FL
        if not scan_over():
            for k in FL.watch_kos(db.get("flow") or {}, now):
                kt = _parse_t(k)
                if kt and 0 < (kt - now).total_seconds() <= FL.FL_CLOSE_FETCH * 60 and (
                        last is None or (kt - last).total_seconds() > FL.FL_CLOSE_MAX * 60):
                    flow_close = True
                    break
    except Exception:  # noqa
        pass
    try:                                               # ⑧ เจ้าคมนำตลาด: เหมือน ⑦ (ดึงครั้งเดียวก่อนเตะ ถ้ายังไม่มีรอบในช่วงปิด)
        import apisharp as SH
        if not scan_over() and not flow_close:
            for k in SH.watch_kos(db.get("sharp") or {}, now):
                kt = _parse_t(k)
                if kt and 0 < (kt - now).total_seconds() <= SH.SH_CLOSE_FETCH * 60 and (
                        last is None or (kt - last).total_seconds() > SH.SH_CLOSE_MAX * 60):
                    flow_close = True
                    break
    except Exception:  # noqa
        pass
    try:                                               # ⑨ ราคาดีกว่าเจ้าคม: เหมือน ⑦ ⑧ (ดึงครั้งเดียวก่อนเตะ ถ้ายังไม่มีรอบในช่วงปิด)
        import apivalue as VL
        if not scan_over() and not flow_close:
            for k in VL.watch_kos(db.get("value") or {}, now) + VL.watch_kos(db.get("value365") or {}, now):
                kt = _parse_t(k)
                if kt and 0 < (kt - now).total_seconds() <= VL.VAL_CLOSE_FETCH * 60 and (
                        last is None or (kt - last).total_seconds() > VL.VAL_CLOSE_MAX * 60):
                    flow_close = True
                    break
    except Exception:  # noqa
        pass
    try:                                               # ⑬ ราคาไหลต่อเนื่อง: เหมือน ⑦ (ดึงครั้งเดียวก่อนเตะ ถ้ายังไม่มีรอบในช่วงปิด)
        import apitrend as TR
        if not scan_over() and not flow_close:
            for k in TR.watch_kos(db.get("trend") or {}, now):
                kt = _parse_t(k)
                if kt and 0 < (kt - now).total_seconds() <= TR.TR_CLOSE_FETCH * 60 and (
                        last is None or (kt - last).total_seconds() > TR.TR_CLOSE_MAX * 60):
                    flow_close = True
                    break
    except Exception:  # noqa
        pass
    try:                                               # ⑫ สูงครึ่งแรกอัตโนมัติ: คู่ที่รอบล่าสุดเข้าเงื่อนไข -> ดึงราคาปิดครั้งเดียวก่อนเตะ
        import fhauto as FA
        if not scan_over() and not flow_close:
            for k in FA.watch_kos(db.get("fhauto") or {}, now):
                kt = _parse_t(k)
                if kt and 0 < (kt - now).total_seconds() <= FA.FHA_CLOSE_FETCH * 60 and (
                        last is None or (kt - last).total_seconds() > FA.FHA_CLOSE_MAX * 60):
                    flow_close = True
                    break
    except Exception:  # noqa
        pass
    try:                                               # ⑪ AI ทายทิศราคาปิด: เหมือน ⑦ ⑧ ⑨ (ดึงครั้งเดียวก่อนเตะ ถ้ายังไม่มีรอบในช่วงปิด)
        import aidir as AID
        if not scan_over() and not flow_close:
            for k in AID.watch_kos(data_dir):
                kt = _parse_t(k)
                if kt and 0 < (kt - now).total_seconds() <= AID.AID_CLOSE_FETCH * 60 and (
                        last is None or (kt - last).total_seconds() > AID.AID_CLOSE_MAX * 60):
                    flow_close = True
                    break
    except Exception:  # noqa
        pass
    force = bool(STATUS.pop("_force", False))           # ปุ่ม 🔄 ค้นหาใหม่: ดึง odds/main ทุกคู่ทันที (ยังหยุดที่เพดานงานเบื้องหลัง)
    use_af = PX_SRC == "af"
    if db.get("px_src", "isp") != PX_SRC:              # เพิ่งสลับแหล่งราคา -> ล้างราคารอบก่อน/เส้นทางราคา/ราคาเปิดของแหล่งเดิมครั้งเดียว (ไม่ปนสองแหล่ง)
        for part, sub_ in (("move", "prev"), ("sharp", "prev"), ("flow", "path"), ("trend", "path"), ("fhauto", "cand"), ("fh05", "cand"), ("fh05u", "cand"), ("fh05p", "cand"), ("fh05pu", "cand")):
            (db.get(part) or {}).pop(sub_, None)
        db.pop("afopen", None)
        db.pop("afearly", None)
        db["px_src"], db["px_at"] = PX_SRC, _fmt(now)
    af_want, af_key = {}, None
    if use_af:                                         # ราคา API-Football (afodds): สแกนทุกคู่ทุก AO_SCAN_GAP · ดึงเฉพาะคู่ช่วงใกล้เตะ/ระเบียนของเรา
        import afodds as AFO
        import teammap as TM
        af_key = AFO.key()
        tm = TM.load(data_dir)
        if af_key:
            try:
                AFO.fixtures(db, af_key, now)          # ตารางแข่งของ API-Football เอง (ไม่พึ่ง iSports)
            except Exception as e:  # noqa
                AFO.STATUS["err"] = f"ตารางแข่ง: {e}"[:150]
        sl = _parse_t(db.get("af_scan_at"))
        scan_due = (sl is None or (now - sl).total_seconds() >= AO_SCAN_GAP * 60)
        af_want = AFO.close_need(db, now, tm, AO_CLOSE_WIN, AO_EVERY - 5)
        _f2m, m2f = AFO.fid_index(tm)
        AFO.rows_all(db, tm)                           # แถวตารางในหน่วยความจำ (ปุ่มดึงสกอร์/บันทึกผลอัตโนมัติ)
        try:
            import afb as AFB
        except Exception:  # noqa
            AFB = None
        for rid, v in due.items():                     # ระเบียนของเรา: ใกล้เตะ / เพิ่งจับคู่ / ราคาตอนวิเคราะห์
            ko_ = _parse_t(v["ko"])
            lf = _parse_t((db.get("af_last") or {}).get(v["mid"]))
            age = (now - lf).total_seconds() if lf else 1e9
            need = ((ko_ and (ko_ - now).total_seconds() <= AO_CLOSE_WIN * 60 and age >= AO_EVERY - 5)
                    or (rid not in db["odds"] and miss.get(rid, 0) < AO_MISS_MAX and age >= AO_FIRST_GAP * 60)
                    or (rid in ana_need and age >= AO_ANA_GAP * 60))
            if not need:
                continue
            am = AFO.alias(v["mid"], m2f)
            if not am and AFB is not None:
                fid, _ok = AFB.fid_of(pend[rid], tm)
                am = f"af{fid}" if fid else None
            if am:
                af_want[am] = am[2:]
        want = bool(af_key) and (scan_due or force or bool(af_want))
    else:
        want = ((closing and gap >= AO_EVERY - 5) or (fresh and gap >= AO_FIRST_GAP * 60)
                or (ana_need and gap >= AO_ANA_GAP * 60) or scan_due or flow_close or force)
    got = 0
    if force and over() and not use_af:
        STATUS["refresh_msg"] = f"ค้นหาใหม่ไม่ได้: โควตาวันนี้ถึงเพดานงานเบื้องหลังแล้ว ({_fmt(now)[11:]})"
    if want and (use_af or not over()):
        if force:
            STATUS["refresh_msg"] = f"ค้นหาใหม่แล้ว {_fmt(now)[11:]}"
        db["odds_at"] = _fmt(now)
        if use_af:
            snaps = {}
            if scan_due or force:
                db["af_scan_at"] = _fmt(now)
                snaps, _n = AFO.scan(db, af_key, now, AFO.fid_index(tm)[0])
            rest = {m: f for m, f in af_want.items() if m not in snaps}
            if rest:
                more, _n = AFO.fetch_fixtures(db, af_key, now, rest)
                snaps.update(more)
            AFO.prune(db, now)
            AFO.merge_last(snaps, now)
        else:
            snaps = parse(fetch_odds(key))
            globals()["LAST_SNAPS"] = {"at": now, "snaps": snaps, "src": "isp"}   # วิเคราะห์อัตโนมัติ (apiauto) ใช้ซ้ำได้ไม่ต้องดึงเพิ่ม
        for rid, v in due.items():
            s = snaps.get(v["mid"]) or (snaps.get(AFO.alias(v["mid"], m2f) or "") if use_af else None)
            if s and (s["hdp"] or s["ou"]):
                e = db["odds"].setdefault(rid, {"first": _fmt(now)})
                e["last"] = dict(s, at=_fmt(now))
                if rid in ana_need:
                    e["ana"] = dict(s, at=_fmt(now))
                got += 1
            elif (rid not in db["odds"] or rid in ana_need) and (not use_af or (AFO.alias(v["mid"], m2f) or "") in af_want):
                miss[rid] = miss.get(rid, 0) + 1
        sched = AFO.sched(db, tm) if use_af else _sched(LS, key, now)
        if use_af:
            try:                                       # 🛤️ คลังเส้นทางราคา (afpath · 30 ธ.ค. 2026 · ไม่เรียก API เพิ่ม)
                import afpath as APH
                APH.note(data_dir, snaps, sched, db, now)
            except Exception as ex_:  # noqa
                __import__("afpath").STATUS["err"] = f"{type(ex_).__name__}: {str(ex_)[:120]}"
        if not scan_over():
            SC.update(scan, snaps, sched, now, (db.get("move") or {}).get("prev"))   # ก่อน apimove เขียนรอบนี้ทับ
            try:                                       # ④h ราคาหลุดครึ่งแรก (31 ธ.ค. 2026 · ตัวนับแยก)
                SC.update(db.setdefault("scan_h", {}), snaps, sched, now, half=True)
            except Exception:  # noqa
                pass
            try:                                       # ④x ราคาหลุดตลาด 1X2 (1 ม.ค. 2027 · ตัวนับแยก)
                SC.update(db.setdefault("scan_x", {}), snaps, sched, now, x=True)
            except Exception:  # noqa
                pass
            try:                                       # ④o ราคาหลุดครึ่งแรก 0.5 (2 ม.ค. 2027 · ตัวนับแยก)
                SC.update(db.setdefault("scan_o", {}), snaps, sched, now, o=True)
            except Exception:  # noqa
                pass
            try:                                       # 🧩 สเตปประจำวัน จากไม้ ④/④h ของระบบที่ผ่านเกณฑ์ (31 ธ.ค. 2026)
                import stepbet as SB
                _lv = SB.load(data_dir)
                SB.note(db, now, {k: v for k, v in _lv.items() if not k.startswith("_")}, _lv.get("_books"))
            except Exception:  # noqa
                pass
        try:                                           # ราคาขยับแรง (apimove · ไม่ใช้โควตาเพิ่ม)
            import apimove as MV
            ours = {}
            for rid, v in db["map"].items():
                pk = (pend.get(rid) or {}).get("pick") or {}
                ours[str(v["mid"])] = (rid, None if pk.get("skip") else pk.get("market"))
                if use_af and AFO.alias(v["mid"], m2f):
                    ours[AFO.alias(v["mid"], m2f)] = ours[str(v["mid"])]
            MV.update(db.setdefault("move", {}), snaps, sched, now, ours)
        except Exception:  # noqa
            pass
        try:                                           # ⑦ ทฤษฎีราคาไหล (apiflow · ไม่ใช้โควตาเพิ่ม)
            import apiflow as FL
            FL.update(db.setdefault("flow", {}), snaps, sched, now)
        except Exception:  # noqa
            pass
        try:                                           # ⑧ เจ้าคมนำตลาด (apisharp · ไม่ใช้โควตาเพิ่ม)
            import apisharp as SH
            SH.update(db.setdefault("sharp", {}), snaps, sched, now)
        except Exception:  # noqa
            pass
        try:                                           # ⑨ ราคาดีกว่าเจ้าคม (apivalue · ไม่ใช้โควตาเพิ่ม)
            import apivalue as VL
            VL.update(db.setdefault("value", {}), snaps, sched, now)
            VL.update(db.setdefault("value365", {}), snaps, sched, now, VL.VAL365_BET)     # ⑨b Bet365 (22 ธ.ค. 2026)
        except Exception:  # noqa
            pass
        try:                                           # ⑫ สูงครึ่งแรกอัตโนมัติ (fhauto · ไม่ใช้โควตาเพิ่ม)
            import fhauto as FA
            FA.update(db.setdefault("fhauto", {}), snaps, sched, now, db.get("afearly") if PX_SRC == "af" else None)
        except Exception:  # noqa
            pass
        try:                                           # ⑭ สูงครึ่งแรก 0.5 ราคาดีกว่ายุติธรรม (fh05 · ไม่ใช้โควตาเพิ่ม)
            import fh05 as F5
            for su_, sd_ in F5.SIDES.items():         # ⑭ สูง · ⑭u ต่ำ · ⑭p ⑭up ยุติธรรมจาก Pinnacle
                F5.update(db.setdefault(sd_["db"], {}), snaps, sched, now, su_)
        except Exception:  # noqa
            pass
        try:                                           # ⑬ ราคาไหลต่อเนื่อง (apitrend · ไม่ใช้โควตาเพิ่ม)
            import apitrend as TR
            TR.update(db.setdefault("trend", {}), snaps, sched, now, db.get("afearly") if PX_SRC == "af" else None)
        except Exception:  # noqa
            pass
        try:                                           # ⑮ ราคาไหลรายเจ้า (perbook · 29 ธ.ค. 2026 · ไม่ใช้โควตาเพิ่ม)
            import perbook as PB
            PB.update(db.setdefault("pb", {}), snaps, sched, now, db.get("afearly") if PX_SRC == "af" else None)
        except Exception:  # noqa
            pass
        try:                                           # ⑤p ⑦p ⑧p ⑬p: ติดป้ายราคาเทียบ Pinnacle ให้ไม้ใหม่รอบนี้ (30 ธ.ค. 2026)
            import shadow as SV
            SV.tag_pin(db, snaps, _fmt(now))
        except Exception:  # noqa
            pass
    try:                                               # ผลจริงของราคาหลุด/ราคาขยับแรง (apiresult · ตารางแข่งวันละ 1-2 ครั้ง)
        import apiresult as AR
        if not scan_over():
            AR.fill(list((scan.get("flags") or {}).values()) + list(((db.get("move") or {}).get("flags") or {}).values())
                    + list(((db.get("scan_h") or {}).get("flags") or {}).values())
                    + list(((db.get("scan_x") or {}).get("flags") or {}).values())
                    + list(((db.get("scan_o") or {}).get("flags") or {}).values())
                    + list(((db.get("flow") or {}).get("flags") or {}).values())
                    + list(((db.get("sharp") or {}).get("flags") or {}).values())
                    + list(((db.get("value") or {}).get("flags") or {}).values())
                    + list(((db.get("value365") or {}).get("flags") or {}).values())
                    + list(((db.get("fhauto") or {}).get("flags") or {}).values())
                    + list(((db.get("fh05") or {}).get("flags") or {}).values())
                    + list(((db.get("fh05u") or {}).get("flags") or {}).values())
                    + list(((db.get("fh05p") or {}).get("flags") or {}).values())
                    + list(((db.get("fh05pu") or {}).get("flags") or {}).values())
                    + list(((db.get("trend") or {}).get("flags") or {}).values())
                    + list(((db.get("pb") or {}).get("flags") or {}).values()), key, now,
                    rows=AFO.rows_all(db, tm) if use_af else None)
    except Exception:  # noqa
        pass
    try:                                               # คลังข้อมูลย้อนหลังจาก analysis (apihist · โควตาลำดับสุดท้าย)
        import apihist as HI
        if not HI.full() and LS.calls_today() < LS.cap(HI.HIST_STOP):   # โหมดเต็มที่ = เธรดของคลังเอง (ไม่ถ่วงเธรดราคา)
            HI.step(data_dir, key, _sched(LS, key, now), now, kos=[k for k in kos if k],
                    our_lgs=[v.get("lg") for v in db["map"].values() if v.get("lg")])
    except Exception:  # noqa
        pass
    db["calls"] = {day: LS.CALLS.get(day, 0)}
    db["calls_k"] = {fp: {day: c[day]} for fp, c in LS.CALLS_K.items() if c.get(day)}
    db["calls_by"] = {day: dict(LS.CALLS_BY.get(day) or {})}
    lim = now - timedelta(days=AO_KEEP)
    gone = [k for k, v in db["map"].items() if (_parse_t(v.get("ko")) or now) < lim]
    for rid in gone:
        db["map"].pop(rid, None)
        db["odds"].pop(rid, None)
    for rid in [k for k in tried if k not in pend]:
        tried.pop(rid, None)
    for rid in [k for k in miss if k not in pend]:
        miss.pop(rid, None)
    with _LOCK:
        cur = load(data_dir)
        for k in ("tried", "odds_at", "calls", "calls_by", "calls_k", "miss", "scan", "scan_h", "scan_x", "scan_o", "step", "move", "flow", "sharp", "value", "value365", "fhauto", "fh05", "fh05u", "fh05p", "fh05pu", "trend", "pb",
                  "af_scan_at", "afopen", "afearly", "afupd", "af_last", "af_calls", "px_src", "px_at", "afsx", "afsx_at"):
            if k in db:
                cur[k] = db[k]
        cur["map"].update(db["map"])
        for rid, e in db["odds"].items():
            cur["odds"][rid] = dict(cur["odds"].get(rid) or {}, **e)
        for rid in gone:                               # ลบเฉพาะที่รอบนี้หมดอายุเอง (ไม่ลบที่เธรดอื่นเพิ่งเขียน เช่น apiauto)
            cur["map"].pop(rid, None)
            cur["odds"].pop(rid, None)
        save(data_dir, cur)
    return len(db["map"]), got


def _loop(data_dir, ver):
    while True:
        mod = sys.modules.get("apiodds")
        if mod is None or getattr(mod, "AO_VER", None) != ver:
            return                                     # โค้ดถูกโหลดใหม่เป็นรุ่นอื่น -> ให้เธรดรุ่นใหม่ทำแทน
        key = mod.STATUS.get("_key")
        if key:
            try:
                mod.STATUS.update(state="กำลังทำงาน")
                n, got = mod.cycle(data_dir, key)
                mod.STATUS.update(state="ทำงานอยู่", err=None, matched=n, tracked=got, **({"at": _fmt(_now())} if got else {}))
            except Exception as e:  # noqa
                mod.STATUS.update(state="ผิดพลาด", at=_fmt(_now()), err=f"{type(e).__name__}: {str(e)[:160]}")
            try:                                       # 📨 แจ้งเตือน Telegram คู่ใหม่ (telebot · 22 ธ.ค. 2026)
                import telebot as TB
                TB.step(data_dir)
            except Exception as e:  # noqa
                mod.STATUS.update(tg_err=f"{type(e).__name__}: {str(e)[:160]}")
            try:
                mod.bg_close(data_dir)
            except Exception as e:  # noqa
                mod.STATUS.update(bg_err=f"{type(e).__name__}: {str(e)[:160]}")
            try:                                       # 📋 สรุปคู่วิเคราะห์อัตโนมัติเข้า Telegram ทันทีหลังได้ราคาปิด (ย้ายมาจากเธรด aiauto)
                import aiauto as AIA
                AIA.step_tg_close(data_dir)
            except Exception as e:  # noqa
                mod.STATUS.update(tg_err=f"{type(e).__name__}: {str(e)[:160]}")
            try:
                mod.bg_sync(data_dir)
            except Exception as e:  # noqa
                mod.STATUS.update(sync_err=f"{type(e).__name__}: {str(e)[:160]}")
            try:                                       # ดึงตารางเตรียมไว้ให้ปุ่มดึงสกอร์ (21 ธ.ค. 2026) · ตรวจทุก PF_GAP วินาที
                if time.time() - mod.STATUS.get("_pf_t", 0) >= PF_GAP:
                    mod.STATUS["_pf_t"] = time.time()
                    import football_quant_v58 as q
                    import livescore as LS
                    LS.prefetch(q.hist_ro(data_dir), key, budget=LS.cap(BG_BUDGET))
                    try:                               # บันทึกผลอัตโนมัติคู่ที่จบแล้ว (autosettle · 23 ธ.ค. 2026 เจ้าของสั่ง) · อ่านจากแคช ไม่เรียก API
                        import autosettle as ASET
                        ASET.step(data_dir)
                    except Exception as e:  # noqa
                        mod.STATUS.update(as_err=f"{type(e).__name__}: {str(e)[:160]}")
            except Exception as e:  # noqa
                mod.STATUS.update(pf_err=f"{type(e).__name__}: {str(e)[:160]}")
        t_end = time.time() + AO_TICK                  # หลับทีละวินาที: กดปุ่มค้นหาใหม่แล้วเริ่มรอบทันที
        while time.time() < t_end and not mod.STATUS.get("_force"):
            time.sleep(1)


def close_due(db, now):
    """คู่ของเราที่เตะแล้ว (≤ BG_CLOSE_WIN ชม.) มีราคาชุดสุดท้ายก่อนเตะ แต่เธรดยังไม่ได้บันทึกราคาปิด"""
    done = db.get("bg_closed") or {}
    out = []
    for rid, m in db["map"].items():
        ko = _parse_t(m.get("ko"))
        if ko and ko <= now and (now - ko).total_seconds() <= BG_CLOSE_WIN * 3600 \
                and (db["odds"].get(rid) or {}).get("last") and rid not in done:
            out.append(rid)
    return out


def bg_close(data_dir, now=None):
    """เธรดเบื้องหลัง: มีคู่ที่เตะแล้วรอราคาปิด -> apply() กับประวัติล่าสุด (บันทึก + ซิงก์ขึ้นชีต) ไม่ต้องรอเปิดแอป -> จำนวนที่บันทึก"""
    import football_quant_v58 as q
    now = now or _now()
    t0 = STATUS.get("_bg_at")
    if t0 and (time.time() - t0) < BG_CLOSE_GAP:
        return 0
    STATUS["_bg_at"] = time.time()
    with _LOCK:
        db = load(data_dir)
    due = close_due(db, now)
    if not due:
        return 0
    n = apply(q.Store(data_dir), now)
    with _LOCK:
        cur = load(data_dir)
        bc = cur.setdefault("bg_closed", {})
        for rid in due:
            bc[rid] = (db["map"].get(rid) or {}).get("ko")
        lim = now - timedelta(days=AO_KEEP)
        for rid in [k for k, v in bc.items() if (_parse_t(v) or now) < lim]:
            bc.pop(rid, None)
        save(data_dir, cur)
    STATUS.update(bg_at=_fmt(now), bg_n=n)
    return n


def request_refresh():
    """ปุ่ม 🔄 ค้นหาใหม่ -> (True, "") หรือ (False, เหตุผล) · เธรดเบื้องหลังดึงราคาทุกคู่ในรอบถัดไป (ภายในไม่กี่วินาที)"""
    left = REFRESH_GAP - (time.time() - STATUS.get("_force_t", 0))
    if left > 0:
        return False, f"เพิ่งค้นหาไป รอได้อีก {int(left // 60)} นาที {int(left % 60)} วินาที"
    if not any(t.name == f"{_THREAD_NAME}-{AO_VER}" and t.is_alive() for t in threading.enumerate()):
        return False, "ระบบเบื้องหลังยังไม่ทำงาน (ยังไม่มี API key ในรอบนี้)"
    STATUS["_force_t"] = time.time()
    STATUS["_force"] = True
    STATUS["refresh_msg"] = "กำลังค้นหา..."
    return True, ""


def bg_sync(data_dir, now=None):
    """ทุก BG_SYNC_GAP วินาที: apply() กับข้อมูลล่าสุด -> ไม้ที่ยังไม่เตะ (api_open) ไม้ที่จบแล้ว และข้อมูลชั่วคราว (api_cache)
    ลง state + ชีต แม้ไม่มีใครเปิดแอป (เดิมทำเฉพาะตอนเปิดหน้า -> รีบูตระหว่างนั้นแล้วไม้ที่รอเตะหาย) -> True ถ้าทำรอบนี้"""
    import football_quant_v58 as q
    t0 = STATUS.get("_sync_t")
    if t0 and time.time() - t0 < BG_SYNC_GAP:
        return False
    STATUS["_sync_t"] = time.time()
    apply(q.Store(data_dir), now)
    STATUS["sync_at"] = _fmt(now or _now())
    return True


def ensure(data_dir, key):
    """เริ่มเธรดเบื้องหลัง (ครั้งเดียวต่อเซิร์ฟเวอร์) · อัปเดต key ทุกครั้งที่เรียก
    ราคา API-Football (PX_SRC "af") ไม่ต้องมี key iSports (24 ธ.ค. 2026)"""
    try:                                               # คลังย้อนหลังใช้ iSports เต็มที่ (เธรดแยก · 24 ธ.ค. 2026)
        import apihist as HI
        HI.ensure(data_dir, key)
    except Exception:  # noqa
        pass
    if not key and PX_SRC == "af":
        key = "-"
    if not key:
        return
    STATUS["_key"] = key
    name = f"{_THREAD_NAME}-{AO_VER}"
    if any(t.name == name and t.is_alive() for t in threading.enumerate()):
        return
    threading.Thread(target=_loop, args=(data_dir, AO_VER), name=name, daemon=True).start()


# ---------------------------------------------------------------- เธรดหลัก: แปลงราคาชุดสุดท้ายก่อนเตะเป็นราคาปิด/CLV
AO_HDP_GAP, AO_OU_GAP = 0.75, 1.0   # เรต/เส้นจาก API ห่างจากตอนวิเคราะห์เกินนี้ = อาจจับคู่ผิด -> ไม่บันทึกเอง


def mismatch(rec, ao):
    """ราคา API (เปิดหรือปิด) ห่างจากราคาตอนวิเคราะห์มาก หรือทีมต่อสลับข้าง -> เหตุผล (น่าจะจับคู่ผิด) หรือ None
    (ทดสอบ: ใส่ราคาของคู่อื่น เรต -1.5 -> +1.25 แต่ 12 เจ้าเห็นตรงกัน clv_check จึงไม่หยุด)"""
    f = rec.get("features") or {}
    lc, oc = f.get("line_c"), f.get("ou_c")
    for nm in ("open", "close"):
        h = (ao.get("hdp") or {}).get(nm)
        if h and lc is not None:
            if abs(h[0] - lc) > AO_HDP_GAP or (lc * h[0] < 0 and min(abs(lc), abs(h[0])) >= 0.5):
                return f"เรตแฮนดิแคปจาก API ({nm} {h[0]:+.2f}) ห่างจากตอนวิเคราะห์ ({lc:+.2f}) มาก · อาจจับคู่ผิดคู่"
        o = (ao.get("ou") or {}).get(nm)
        if o and oc is not None and abs(o[0] - oc) > AO_OU_GAP:
            return f"เส้นสูง/ต่ำจาก API ({nm} {o[0]:g}) ห่างจากตอนวิเคราะห์ ({oc:g}) มาก · อาจจับคู่ผิดคู่"
    return None


def _sums(snap, f):
    """สรุปค่ากลางทุกเจ้าของทุกตลาดในราคาชุดหนึ่ง"""
    ref = {"hdp": f.get("line_c"), "ou": f.get("ou_c")}
    return {k: summary(snap.get(k) or [], ref.get(k)) for k, _ in KINDS if snap.get(k)}


def fh_close(snap):
    """ราคาสูง/ต่ำครึ่งแรกจากราคาชุดหนึ่ง -> (เส้น, น้ำสูง, น้ำต่ำ, จำนวนเจ้า) หรือ None"""
    c = summary((snap or {}).get("ouh") or []).get("close")
    return tuple(c) if c else None


# ---------------------------------------------------------------- ไม้ ④⑤ ที่ยังไม่เตะ: สำรองใน state (ซิงก์ขึ้นชีต) กันหายตอนรีบูต (18 ธ.ค. 2026 ผู้ใช้สั่ง)
# api_odds.json อยู่แค่บนเซิร์ฟเวอร์ · ไม้ที่ยังไม่เตะ (และไม้ที่เตะแล้วแต่ผลยังไม่มา) หายถ้ารีบูต
# -> state["api_open"] เก็บเฉพาะไม้ที่ยังไม่เตะ (④ ทั้งหมด · ⑤ เฉพาะที่นับเข้าการทดสอบ) ไม่รวมราคาปิด (รอบดึงก่อนเตะคำนวณใหม่เอง)
# -> ไฟล์ไม่มีไม้ไหน ก็เติมกลับ (เติมเฉพาะที่ขาด ไม่ทับของในไฟล์) + ไม้ใน state["api_scan"/"api_move"] ที่ผลยังไม่มา (ไม่เกิน AR_GIVEUP ชม.)
def _strip(f):
    return {k: v for k, v in f.items() if k != "close"}


def open_snapshot(db, now):
    """ไม้ที่ยังไม่เตะในไฟล์ -> dict เล็ก ๆ สำหรับ state["api_open"]"""
    import apiflow as FL
    import apimove as MV
    import apisharp as SH
    import apivalue as VL
    import apitrend as TR
    t = _fmt(now)
    sc, mv, fw = db.get("scan") or {}, db.get("move") or {}, db.get("flow") or {}
    sh, vl, v3 = db.get("sharp") or {}, db.get("value") or {}, db.get("value365") or {}
    return {"scan": {k: _strip(f) for k, f in (sc.get("flags") or {}).items() if f.get("ko", "") > t},
            "move": {k: _strip(f) for k, f in (mv.get("flags") or {}).items() if f.get("ko", "") > t and MV.counted(f)},
            "flow": {k: _strip(f) for k, f in (fw.get("flags") or {}).items() if f.get("ko", "") > t and FL.counted(f)},
            "scan_day": {d: n for d, n in (sc.get("day") or {}).items() if d >= t[:10]},
            "scan_h": {k: _strip(f) for k, f in (((db.get("scan_h") or {}).get("flags")) or {}).items() if f.get("ko", "") > t},
            "scan_h_day": {d: n for d, n in (((db.get("scan_h") or {}).get("day")) or {}).items() if d >= t[:10]},
            "scan_x": {k: _strip(f) for k, f in (((db.get("scan_x") or {}).get("flags")) or {}).items() if f.get("ko", "") > t},
            "scan_x_day": {d: n for d, n in (((db.get("scan_x") or {}).get("day")) or {}).items() if d >= t[:10]},
            "scan_o": {k: _strip(f) for k, f in (((db.get("scan_o") or {}).get("flags")) or {}).items() if f.get("ko", "") > t},
            "scan_o_day": {d: n for d, n in (((db.get("scan_o") or {}).get("day")) or {}).items() if d >= t[:10]},
            "move_day": {d: n for d, n in (mv.get("day") or {}).items() if d >= t[:10]},
            "flow_day": {d: n for d, n in (fw.get("day") or {}).items() if d[:10] >= t[:10]},
            "sharp": {k: _strip(f) for k, f in (sh.get("flags") or {}).items() if f.get("ko", "") > t and SH.counted(f)},
            "sharp_day": {d: n for d, n in (sh.get("day") or {}).items() if d[:10] >= t[:10]},
            "value": {k: _strip(f) for k, f in (vl.get("flags") or {}).items() if f.get("ko", "") > t and VL.counted(f)},
            "value_day": {d: n for d, n in (vl.get("day") or {}).items() if d[:10] >= t[:10]},
            "value365": {k: _strip(f) for k, f in (v3.get("flags") or {}).items() if f.get("ko", "") > t and VL.counted(f)},
            "value365_day": {d: n for d, n in (v3.get("day") or {}).items() if d[:10] >= t[:10]},
            "trend": {k: _strip(f) for k, f in (((db.get("trend") or {}).get("flags")) or {}).items() if f.get("ko", "") > t and TR.counted(f)},
            "fhauto_cand": {k: c for k, c in ((db.get("fhauto") or {}).get("cand") or {}).items() if (c.get("ok") or c.get("okb")) and c.get("ko", "") > t},
            "fh05_cand": {k: c for k, c in ((db.get("fh05") or {}).get("cand") or {}).items() if c.get("ok") and c.get("ko", "") > t},
            "fh05u_cand": {k: c for k, c in ((db.get("fh05u") or {}).get("cand") or {}).items() if c.get("ok") and c.get("ko", "") > t},
            "fh05p_cand": {k: c for k, c in ((db.get("fh05p") or {}).get("cand") or {}).items() if c.get("ok") and c.get("ko", "") > t},
            "fh05pu_cand": {k: c for k, c in ((db.get("fh05pu") or {}).get("cand") or {}).items() if c.get("ok") and c.get("ko", "") > t},
            "pb": _pb_open(db, now)}


def _pb_open(db, now):
    try:
        import perbook as PB
        return PB.open_part(db.get("pb") or {}, now)
    except Exception:  # noqa
        return {}


def restore_open(state, db, now):
    """เติมไม้ที่ไฟล์ไม่มี (หลังรีบูต) จาก state -> จำนวนที่เติม (แก้ db ในที่)"""
    try:
        import apiresult as AR
        giveup = AR.AR_GIVEUP
    except Exception:  # noqa
        giveup = 8
    t, lim = _fmt(now), _fmt(now - timedelta(hours=giveup))
    op = state.get("api_open") or {}
    n = 0
    for kind, tag, key_of, kept in (("scan", "scan", lambda f: f'{f["mid"]}:{f["kind"]}:{f["side"]}', state.get("api_scan") or []),
                                    ("scan_h", "scan_h", lambda f: f'{f["mid"]}:{f["kind"]}:{f["side"]}', state.get("api_scan_h") or []),
                                    ("scan_x", "scan_x", lambda f: f'{f["mid"]}:{f["kind"]}:{f["side"]}', state.get("api_scan_x") or []),
                                    ("scan_o", "scan_o", lambda f: f'{f["mid"]}:{f["kind"]}:{f["side"]}', state.get("api_scan_o") or []),
                                    ("move", "move", lambda f: f'{f["mid"]}|{f["kind"]}', state.get("api_move") or []),
                                    ("flow", "flow", lambda f: f'{f["mid"]}|{f["kind"]}', state.get("api_flow") or []),
                                    ("sharp", "sharp", lambda f: f'{f["mid"]}|{f["kind"]}|{f["bid"]}', state.get("api_sharp") or []),
                                    ("value", "value", lambda f: f'{f["mid"]}|{f["kind"]}', state.get("api_value") or []),
                                    ("value365", "value365", lambda f: f'{f["mid"]}|{f["kind"]}', state.get("api_value365") or []),
                                    ("fhauto", "fhauto", lambda f: f["mid"], state.get("fh_auto") or []),
                                    ("fh05", "fh05", lambda f: f["mid"], state.get("fh05") or []),
                                    ("fh05u", "fh05u", lambda f: f["mid"], state.get("fh05u") or []),
                                    ("fh05p", "fh05p", lambda f: f["mid"], state.get("fh05p") or []),
                                    ("fh05pu", "fh05pu", lambda f: f["mid"], state.get("fh05pu") or []),
                                    ("trend", "trend", lambda f: f'{f["mid"]}|{f["kind"]}', state.get("api_trend") or [])):
        part = db.setdefault(kind, {})
        flags = part.setdefault("flags", {})
        for k, f in (op.get(tag) or {}).items():
            if k not in flags and f.get("ko", "") > t:
                flags[k] = dict(f)
                n += 1
        for f in kept:                                    # เตะแล้ว มีราคาปิด แต่ผลยังไม่มา -> ให้ apiresult เติมผลต่อ
            try:
                k = key_of(f)
            except KeyError:
                continue
            if k not in flags and f.get("res") is None and lim <= f.get("ko", "") <= t:
                flags[k] = dict(f, **({"close_final": True} if kind in ("move", "flow", "sharp", "value", "value365", "trend") else {}))
                n += 1
        dd = part.setdefault("day", {})
        for d, c in (op.get(f"{tag}_day") or {}).items():
            if c > dd.get(d, 0):
                dd[d] = c
    cand = db.setdefault("fhauto", {}).setdefault("cand", {})   # ⑫ คู่ที่รอบล่าสุดเข้าเงื่อนไข (รอราคาปิดตอนเตะ)
    for k, c in (op.get("fhauto_cand") or {}).items():
        if k not in cand and c.get("ko", "") > t:
            cand[k] = dict(c)
            n += 1
    try:                                                           # ⑮ ราคาไหลรายเจ้า
        import perbook as PB
        n += PB.restore(state, db, now, giveup)
    except Exception:  # noqa
        pass
    for part in ("fh05", "fh05u", "fh05p", "fh05pu"):              # ⑭ ⑭u ⑭p ⑭up ครึ่งแรก 0.5
        cand5 = db.setdefault(part, {}).setdefault("cand", {})
        for k, c in (op.get(f"{part}_cand") or {}).items():
            if k not in cand5 and c.get("ko", "") > t:
                cand5[k] = dict(c)
                n += 1
    return n


AC_GAP = 10                     # นาที (22 ธ.ค. 2026: 30 -> 10 · ข้อมูลรอเตะหายบ่อยหลังรีบูต): สำรองข้อมูลชั่วคราวขึ้นชีต (state["api_cache"]) ไม่ถี่กว่านี้ · 20 ธ.ค. 2026 เจ้าของขอ (รีบูตแล้วข้อมูลหาย)
AC_MAX_AGE = 180                # นาที: ข้อมูลสำรองเก่ากว่านี้ไม่เติมกลับ (รอบก่อนของ ④⑤⑧ ใช้ได้ไม่เกิน 180 นาทีอยู่แล้ว)
AC_AHEAD = 13 * 60              # นาที: เก็บรอบก่อนเฉพาะคู่ที่เตะภายในเท่านี้ (⑤⑧ จับ 1–12 ชม. ก่อนเตะ)


def _ac_src(db):
    """เวลารอบดึงล่าสุดในไฟล์ (ใช้ดูว่ามีอะไรใหม่ให้สำรองไหม)"""
    ats = [v.get("at", "") for part in ("move", "sharp") for v in ((db.get(part) or {}).get("prev") or {}).values()]
    return max(ats) if ats else ""


def _ac_pack(part, v, ats, base):
    """รอบก่อนแบบย่อ (ลดขนาด state): [ลำดับเวลาใน ats, ko เป็นนาทีจาก base, hdp, ou]
    move: hdp/ou = [เรต, p] · sharp: hdp/ou = [[เรต, p] ต่อเจ้าตาม SH_BOOKS..., [เรต, p] ค่ากลางเจ้าอื่น]"""
    import apisharp as SH
    at = v.get("at")
    if at not in ats:
        ats.append(at)
    ko = _parse_t(v.get("ko"))
    out = [ats.index(at), int((ko - base).total_seconds() // 60) if ko else None]
    for k in ("hdp", "ou"):
        x = v.get(k)
        if not x:
            out.append(None)
        elif part == "move":
            out.append(list(x[:2]))
        else:
            out.append([(x.get("b") or {}).get(b) for b in SH.SH_BOOKS] + [x.get("c")])
    return out


def _ac_unpack(part, a, ats, base):
    import apisharp as SH
    v = {"at": ats[a[0]]}
    if a[1] is not None:
        v["ko"] = _fmt(base + timedelta(minutes=a[1]))
    for k, x in zip(("hdp", "ou"), a[2:4]):
        if not x:
            continue
        if part == "move":
            v[k] = list(x)
        else:
            v[k] = {"b": {b: y for b, y in zip(SH.SH_BOOKS, x[:-1]) if y}, "c": x[-1]}
    return v


def cache_snapshot(db, now):
    """ข้อมูลชั่วคราวในไฟล์ที่รีบูตแล้วหาย -> dict เล็ก ๆ สำหรับ state["api_cache"]
    1) ตัวนับ call วันนี้ (รวม/ต่อ key/ตามงาน)  2) ราคารอบก่อนของ ④⑤⑧ (apimove/apisharp prev)  3) เส้นทางราคา ⑦ (apiflow path)"""
    t, day = _fmt(now), _fmt(now)[:10]
    old, lim = _fmt(now - timedelta(minutes=AC_MAX_AGE)), _fmt(now + timedelta(minutes=AC_AHEAD))

    ats, base = [], _parse_t(t)

    def prev_of(part):
        out = {}
        for mid, v in (((db.get(part) or {}).get("prev")) or {}).items():
            if v.get("at", "") >= old and t < v.get("ko", t + "~") <= lim:
                out[mid] = _ac_pack(part, v, ats, base)
        return out

    fl = db.get("flow") or {}
    return {"at": t, "src": _ac_src(db), "day": day, "px": PX_SRC,
            "calls": {day: (db.get("calls") or {}).get(day, 0)},
            "calls_k": {fp: {day: c[day]} for fp, c in (db.get("calls_k") or {}).items() if (c or {}).get(day)},
            "calls_by": {day: dict((db.get("calls_by") or {}).get(day) or {})},
            "move_prev": prev_of("move"), "sharp_prev": prev_of("sharp"), "ats": ats,
            "flow_path": {k: v for k, v in (fl.get("path") or {}).items() if v.get("ko", "") > t},
            "flow_reset": fl.get("reset"),
            "trend_path": {k: v for k, v in (((db.get("trend") or {}).get("path")) or {}).items() if v.get("ko", "") > t}}


def restore_cache(state, db, now):
    """เติมข้อมูลสำรองจาก state["api_cache"] กลับเข้าไฟล์ (หลังรีบูต) -> จำนวนที่เติม (แก้ db ในที่ · ไม่ทับของที่มีอยู่)"""
    ac = state.get("api_cache") or {}
    at = _parse_t(ac.get("at"))
    if not at or (now - at).total_seconds() / 60 > AC_MAX_AGE:
        return 0
    n, day = 0, _fmt(now)[:10]
    if ac.get("day") == day:                               # ตัวนับ call: เอาค่ามากกว่า (กันใช้เกินงบหลังรีบูต)
        for k in ("calls", "calls_by"):
            src, dst = (ac.get(k) or {}).get(day), db.setdefault(k, {}).setdefault(day, {} if k == "calls_by" else 0)
            if k == "calls" and (src or 0) > dst:
                db[k][day] = src
                n += 1
            elif k == "calls_by":
                for lb, c in (src or {}).items():
                    if c > dst.get(lb, 0):
                        dst[lb] = c
                        n += 1
        for fp, c in (ac.get("calls_k") or {}).items():
            cur = db.setdefault("calls_k", {}).setdefault(fp, {})
            if (c or {}).get(day, 0) > cur.get(day, 0):
                cur[day] = c[day]
                n += 1
    if ac.get("px", "isp") != PX_SRC:                       # ราคาสำรองมาจากอีกแหล่ง (ก่อนย้ายไป API-Football) -> ไม่เติม (ไม่ปนสองแหล่ง)
        return n
    t = _fmt(now)
    for part in ("move", "sharp"):                         # ราคารอบก่อน ④⑤⑧: เติมเฉพาะคู่ที่ไฟล์ไม่มี
        prev = db.setdefault(part, {}).setdefault("prev", {})
        for mid, a in (ac.get(f"{part}_prev") or {}).items():
            if mid not in prev:
                try:
                    prev[mid] = _ac_unpack(part, a, ac.get("ats") or [], at)
                    n += 1
                except (TypeError, IndexError, AttributeError):
                    continue
    tr = db.setdefault("trend", {})                       # เส้นทางเรต ⑬ (ใช้ตรวจ "ไหลต่อเนื่อง")
    tpath, tdec = tr.setdefault("path", {}), set(tr.get("flags") or {}) | set(tr.get("skips") or {})
    for k, v in (ac.get("trend_path") or {}).items():
        if k not in tpath and k not in tdec and v.get("ko", "") > t:
            tpath[k] = v
            n += 1
    fl = db.setdefault("flow", {})
    try:
        import apiflow as FL
        ok = ac.get("flow_reset") == FL.FL_RESET and state.get("api_flow_reset") == FL.FL_RESET
    except Exception:  # noqa
        ok = False
    if ok:                                                 # เส้นทางราคา ⑦ (รุ่นล้างข้อมูลเดียวกันเท่านั้น)
        if fl.get("reset") != FL.FL_RESET:                 # ไฟล์ใหม่หลังรีบูต: ทำเครื่องหมายว่าล้างแล้ว (กัน FL.update ล้างเส้นทางที่เติมคืน)
            fl["flags"] = {k: f for k, f in (fl.get("flags") or {}).items() if FL.counted(f)}
            fl["reset"] = FL.FL_RESET
        path = fl.setdefault("path", {})
        decided = set(fl.get("flags") or {}) | set(fl.get("skips") or {})
        for k, v in (ac.get("flow_path") or {}).items():
            if k not in path and k not in decided and v.get("ko", "") > t:
                path[k] = v
                n += 1
    return n


def keep_cache(state, db, now):
    """สำรองข้อมูลชั่วคราวขึ้น state (ซิงก์ขึ้นชีต) เมื่อมีรอบดึงใหม่และห่างจากครั้งก่อน ≥ AC_GAP นาที -> True ถ้าเปลี่ยน"""
    ac = state.get("api_cache") or {}
    src = _ac_src(db)
    if not src or src <= ac.get("src", ""):
        return False
    at = _parse_t(ac.get("at"))
    if at and (now - at).total_seconds() / 60 < AC_GAP:
        return False
    state["api_cache"] = cache_snapshot(db, now)
    return True


def apply(store, now=None):
    """เรียกทุกครั้งที่เปิดแอป (เบา: อ่านไฟล์เล็ก) -> จำนวนคู่ที่บันทึกราคาปิดจาก API รอบนี้
    1) ราคาตอนวิเคราะห์ -> rec["api_ana"] ทันที (ไม่รอเตะ · ไม่หายถ้าเซิร์ฟเวอร์รีสตาร์ต)
    2) หลังเวลาเตะ: ราคาชุดสุดท้ายก่อนเตะ -> rec["api_odds"] + CLV (ถ้ายังไม่มี) + ราคาครึ่งแรก (คู่เข้าเกณฑ์ที่ยังไม่ได้ใส่ราคาเอง)
    3) ราคาหลุดที่เตะแล้ว -> store.state["api_scan"] (ซิงก์ขึ้นชีต)"""
    import football_quant_v58 as q
    now = now or _now()
    reset = False
    try:                                                   # ⑦ ล้างข้อมูลเดิมใน state ครั้งเดียว (ในเครื่องล้างใน FL.update)
        import apiflow as FL
        reset = FL.reset_state(store.state)
    except Exception:  # noqa
        pass
    with _LOCK:
        db = load(store.dir)
        try:                                               # ไม้ ④⑤ ที่หายจากไฟล์ (รีบูต) -> เติมกลับจาก state
            n_ = restore_open(store.state, db, now)
            n_ += restore_cache(store.state, db, now)      # ข้อมูลชั่วคราว (ตัวนับ call · รอบก่อน ④⑤⑧ · เส้นทาง ⑦) จากชีต
            if n_:
                cur = load(store.dir)
                for k in ("scan", "scan_h", "scan_x", "scan_o", "move", "flow", "sharp", "value", "value365", "fhauto", "fh05", "fh05u", "fh05p", "fh05pu", "trend", "calls", "calls_k", "calls_by"):
                    if k in db:
                        cur[k] = db[k]
                save(store.dir, cur)
        except Exception:  # noqa
            pass
    recs = {r["id"]: r for r in store.history}
    done, dirty = 0, reset
    for rid, e in db["odds"].items():
        m, rec = db["map"].get(rid), recs.get(rid)
        if not rec or not m:
            continue
        f = rec.get("features") or {}
        if e.get("ana") and not rec.get("api_ana"):
            rec["api_ana"] = {"mid": m["mid"], "at": e["ana"].get("at"), "sum": _sums(e["ana"], f),
                              "snap": {k: e["ana"].get(k) for k in SNAP_KEYS}}
            dirty = True
        ko = _parse_t(m.get("ko"))
        if not e.get("last") or ko is None or now < ko or rec.get("api_odds"):
            continue
        snap = e["last"]
        ao = {"mid": m["mid"], "ko": m["ko"], "at": snap.get("at"), "first": e.get("first"),
              "hdp": summary(snap.get("hdp") or [], f.get("line_c")), "ou": summary(snap.get("ou") or [], f.get("ou_c")),
              "hdph": summary(snap.get("hdph") or []), "ouh": summary(snap.get("ouh") or []),
              "snap": {k: snap.get(k) for k in SNAP_KEYS}}
        rec["api_odds"] = ao
        dirty = True
        bad = mismatch(rec, ao)
        try:                                               # ราคาครึ่งแรก (ข้อ 4): คู่เข้าเกณฑ์ที่ยังไม่ได้ใส่ราคาเอง
            import fhalf as FH
            fc = fh_close(snap)
            if fc and not bad and FH.qualifies_any(rec) and not (rec.get("fh") or {}).get("line") and not FH.check_price(*fc[:3]):
                rec["fh"] = dict(rec.get("fh") or {}, line=fc[0], over=fc[1], under=fc[2], at=snap.get("at"), ver=FH.FH_VER,
                                 src="api", books=fc[3])
        except Exception:  # noqa
            pass
        mins = int((ko - (_parse_t(snap.get("at")) or ko)).total_seconds() // 60)
        try:                                               # 🟩 กรอบเขียวไม่มี ⚠️ (greenflow): ไม้คนละตลาด/ฝั่งกับที่มีราคาปิด -> CLV ของตัวเอง
            import greenflow as GF
            for gm in GF.follows(rec):
                if bad or GF.clv_of(rec, gm) is not None or gm in (rec.get("gf") or {}):
                    continue
                v = q.alt_view(rec, gm)
                c = close_for(v, snap)
                if c and not q.clv_check(v, c["line"], c["w_mine"], c["w_other"], c["consensus"]):
                    cc = q.clv_compute(v, c["line"], c["w_mine"], c["w_other"])
                    if cc:
                        rec.setdefault("gf", {})[gm] = {"clv": cc.get("clv"), "clv_best": cc.get("clv_best", cc.get("clv")),
                                                        "line": c["line"], "books": c["consensus"], "at": snap.get("at"), "src": "api"}
        except Exception:  # noqa
            pass
        targets = [None]
        try:
            import verdict as _V
            vd = _V.decide(rec)
            if vd["act"] in ("bet", "check") and q.needs_alt_clv(rec, vd["m"]):
                targets.append(vd["m"])
        except Exception:  # noqa
            pass
        for alt in targets:
            if (rec.get("clv_alt") if alt else rec.get("clv")):
                continue                                   # มีราคาปิดจากรูป/กรอกเองแล้ว -> ไม่ทับ
            v = q.alt_view(rec, alt) if alt else rec
            c = close_for(v, snap)
            if not c:
                continue
            src = f"API ราคาปิด ค่ากลาง {c['consensus']} เจ้า · {snap.get('at', '')[11:]} (ก่อนเตะ {mins} นาที)"
            prob = bad or q.clv_check(v, c["line"], c["w_mine"], c["w_other"], c["consensus"])
            if prob:
                ao.setdefault("problem", {})[alt or "main"] = dict(c, why=prob, source=src)
                continue
            if q.set_clv(store, rid, c["line"], c["w_mine"], c["w_other"], source=src, books=c["detail"],
                         consensus=c["consensus"], market=alt):
                done += 1
                dirty = False                              # set_clv บันทึกแล้ว
    try:                                                   # วิเคราะห์คู่ขนานด้วยราคา API (apipar · 18 ธ.ค. 2026)
        import apipar as PA
        if PA.run_due(store):
            dirty = True
    except Exception:  # noqa
        pass
    try:                                                   # ราคาขยับแรงที่ปิดแล้ว -> state (apimove)
        import apimove as MV
        if MV.keep(store.state, db.get("move") or {}, now):
            dirty = True
    except Exception:  # noqa
        pass
    try:                                                   # ⑧ เจ้าคมนำตลาดที่เตะแล้ว -> state (apisharp)
        import apisharp as SH
        if SH.keep(store.state, db.get("sharp") or {}):
            dirty = True
    except Exception:  # noqa
        pass
    try:                                                   # ⑨ ราคาดีกว่าเจ้าคมที่เตะแล้ว -> state (apivalue)
        import apivalue as VL
        if VL.keep(store.state, db.get("value") or {}):
            dirty = True
        if VL.keep(store.state, db.get("value365") or {}, "api_value365"):
            dirty = True
    except Exception:  # noqa
        pass
    try:                                                   # 📨 คู่ที่ส่ง Telegram แล้ว -> state (กันส่งซ้ำหลังรีบูต)
        import telebot as TB
        if TB.keep(store.state, db):
            dirty = True
    except Exception:  # noqa
        pass
    try:                                                   # ⑬ ราคาไหลต่อเนื่องที่เตะแล้ว -> state (apitrend)
        import apitrend as TR
        if TR.keep(store.state, db.get("trend") or {}):
            dirty = True
    except Exception:  # noqa
        pass
    try:                                                   # ⑫ สูงครึ่งแรกอัตโนมัติที่เตะแล้ว -> state (fhauto)
        import fhauto as FA
        if FA.keep(store.state, db.get("fhauto") or {}, now):
            dirty = True
    except Exception:  # noqa
        pass
    try:                                                   # ⑭ สูงครึ่งแรก 0.5 ที่เตะแล้ว -> state (fh05)
        import fh05 as F5
        for su_, sd_ in F5.SIDES.items():
            if F5.keep(store.state, db.get(sd_["db"]) or {}, now, su_):
                dirty = True
    except Exception:  # noqa
        pass
    try:                                                   # ⏱️ ความสดของราคาปิด API-Football -> state (pxage)
        import pxage as PA
        if PA.mirror(store.state, db, now):
            dirty = True
    except Exception:  # noqa
        pass
    try:                                                   # สำรองข้อมูลชั่วคราวขึ้นชีต (กันรีบูตแล้วหาย)
        if keep_cache(store.state, db, now):
            dirty = True
    except Exception:  # noqa
        pass
    try:                                                   # ⑮ ราคาไหลรายเจ้าที่เตะแล้ว -> state (perbook)
        import perbook as PB
        if PB.keep(store.state, db.get("pb") or {}):
            dirty = True
    except Exception:  # noqa
        pass
    try:                                                   # ⑦ ทฤษฎีราคาไหลที่เตะแล้ว -> state (apiflow)
        import apiflow as FL
        if FL.keep(store.state, db.get("flow") or {}):
            dirty = True
    except Exception:  # noqa
        pass
    t = _fmt(now)
    kept = store.state.setdefault("api_scan", [])
    import apiscan as SC
    for x in kept:                                         # ไม้เก่าที่เก็บไว้แล้ว: แก้ราคาปิดที่ห่างเตะเกิน 15 นาที (ครั้งเดียว)
        if SC.close_fix(x):
            dirty = True
    have = {(x.get("mid"), x.get("kind"), x.get("side")) for x in kept}
    byk = {(x.get("mid"), x.get("kind"), x.get("side")): x for x in kept}
    for fl in ((db.get("scan") or {}).get("flags") or {}).values():
        k3 = (fl["mid"], fl["kind"], fl["side"])
        if fl.get("ko", "") <= t and fl.get("close") and k3 not in have:
            fl = dict(fl)
            SC.close_fix(fl)                               # ราคาปิดต้อง ≤ SC.AS_CLOSE_MAX นาทีก่อนเตะ (26 ธ.ค. 2026)
            kept.append(fl)
            dirty = True
        elif k3 in byk and fl.get("res") is not None and byk[k3].get("res") is None:
            byk[k3]["res"] = fl["res"]                     # ผลจริงมาทีหลังราคาปิด (apiresult)
            dirty = True
    try:                                                   # 🧩 สเตปที่บันทึกแล้ว -> state["step_log"] + ผล (31 ธ.ค. 2026)
        import stepbet as SB
        if SB.mirror(store.state, db):
            dirty = True
    except Exception:  # noqa
        pass
    for dbk_, stk_ in (("scan_h", "api_scan_h"), ("scan_x", "api_scan_x"), ("scan_o", "api_scan_o")):   # ④h (31 ธ.ค. 2026) · ④x 1X2 (1 ม.ค. 2027) · ④o ครึ่งแรก 0.5 (2 ม.ค. 2027) · แบบเดียวกับ ④
        kept_h = store.state.setdefault(stk_, [])
        byh = {(x.get("mid"), x.get("kind"), x.get("side")): x for x in kept_h}
        for fl in ((db.get(dbk_) or {}).get("flags") or {}).values():
            k3 = (fl["mid"], fl["kind"], fl["side"])
            if fl.get("ko", "") <= t and fl.get("close") and k3 not in byh:
                fl = dict(fl)
                SC.close_fix(fl)
                kept_h.append(fl)
                byh[k3] = fl
                dirty = True
            elif k3 in byh and fl.get("res") is not None and byh[k3].get("res") is None:
                byh[k3]["res"] = fl["res"]
                if fl.get("ft") is not None:
                    byh[k3]["ft"] = fl["ft"]
                dirty = True
    try:                                                   # สำรองไม้ที่ยังไม่เตะ (เปลี่ยนเมื่อมีไม้ใหม่/ไม้เตะ เท่านั้น)
        snap = open_snapshot(db, now)
        if snap != store.state.get("api_open"):
            store.state["api_open"] = snap
            dirty = True
    except Exception:  # noqa
        pass
    if dirty:
        store.save()
    return done



# ---------------------------------------------------------------- เทียบราคาปิดจาก API กับจากรูป (ช่วงทดลอง key · 19 ธ.ค. 2026 ผู้ใช้สั่ง)
# เกณฑ์ผ่าน เขียนไว้ก่อนเริ่มนับ (ห้ามขยับภายหลัง) · ใช้ตัดสินว่าจะซื้อแพ็กเกจจริงหรือไม่
AOC_FROM = "2026-12-19 00:00"   # นับคู่ที่เตะตั้งแต่เวลานี้
AOC_NEED = 30                   # คู่ที่มีราคาปิดทั้งจากรูปและจาก API อย่างน้อยเท่านี้ จึงตัดสิน
AOC_COVER = 0.80                # เก็บราคาปิดจาก API ได้ ≥ 80% ของคู่ที่เตะแล้ว (ไม้แฮนดิแคป/สูงต่ำ)
AOC_LINE = 0.90                 # เรตปิด (ค่ากลางทุกเจ้า) ตรงกับรูป ≥ 90% ของคู่
AOC_WATER = 0.03                # ค่าน้ำฝั่งที่แทง ต่างจากรูป (ค่ามัธยฐาน) ≤ 0.03
AOC_CLV = 0.015                 # CLV ต่างจากรูปเฉลี่ย ≤ 1.5 จุด (ค่าสัมบูรณ์)


def compare(history, now=None):
    """-> {"cover": (เก็บได้, ทั้งหมด), "rows": [คู่ที่มีทั้งสองแหล่ง], "miss": [คู่ที่ไม่มีราคา API], "crit": [...], "verdict"}
    ราคาปิดจากรูป = rec["clv"] ที่อ่านจากรูป (มีราคารายเจ้า ไม่ใช่จาก API) · กรอกเองไม่นับ (ไม่มีรายเจ้า)"""
    import football_quant_v58 as q
    import rank
    now = now or _now()
    t0 = _parse_t(AOC_FROM)
    n_all, n_ok, rows, miss = 0, 0, [], []
    for r in history:
        mk = (r.get("pick") or {}).get("market") or ""
        if r.get("src") == "api":                           # วิเคราะห์จาก API (ไม่มีรูปให้เทียบ)
            continue
        if not (mk.startswith("HDP") or mk.startswith("OU")) or r.get("status") not in ("pending", "settled"):
            continue
        ao = r.get("api_odds") or {}
        ko = _parse_t(ao.get("ko")) or rank.kickoff(r)
        if ko is None or ko < t0 or ko > now:
            continue
        f = r.get("features") or {}
        nm = f'{f.get("home", "")} v {f.get("away", "")}'
        n_all += 1
        a = close_for(r, ao.get("snap")) if ao else None
        if not a:
            miss.append({"คู่": nm, "เตะ": ko.strftime("%d/%m %H:%M")})
            continue
        n_ok += 1
        c = r.get("clv") or {}
        if not c.get("books") or str(c.get("source", "")).startswith("API"):
            continue
        ca = q.clv_compute(r, a["line"], a["w_mine"], a["w_other"]) or {}
        if "clv" not in ca or "clv" not in c:
            continue
        rows.append({"คู่": nm, "ไม้": (r.get("pick") or {}).get("label", mk), "เตะ": ko.strftime("%d/%m %H:%M"),
                     "เรตรูป": c["line"], "เรต API": a["line"], "น้ำรูป": c["w_mine"], "น้ำ API": a["w_mine"],
                     "เจ้า API": a["consensus"], "CLV รูป %": round(c["clv"] * 100, 2), "CLV API %": round(ca["clv"] * 100, 2),
                     "same": abs(c["line"] - a["line"]) < 1e-6, "dw": abs(c["w_mine"] - a["w_mine"]), "dclv": abs(c["clv"] - ca["clv"])})
    n = len(rows)
    cov = n_ok / n_all if n_all else None
    la = sum(x["same"] for x in rows) / n if n else None
    dw = _st.median(x["dw"] for x in rows) if n else None
    dc = sum(x["dclv"] for x in rows) / n if n else None
    crit = [("เก็บราคาปิดจาก API ได้", f"≥ {AOC_COVER:.0%}", None if cov is None else f"{cov:.0%} ({n_ok}/{n_all})", None if cov is None else cov >= AOC_COVER),
            ("เรตปิดตรงกับรูป", f"≥ {AOC_LINE:.0%}", None if la is None else f"{la:.0%}", None if la is None else la >= AOC_LINE),
            ("ค่าน้ำต่างจากรูป (มัธยฐาน)", f"≤ {AOC_WATER:.2f}", None if dw is None else f"{dw:.3f}", None if dw is None else dw <= AOC_WATER),
            ("CLV ต่างจากรูป (เฉลี่ย)", f"≤ {AOC_CLV * 100:.1f} จุด", None if dc is None else f"{dc * 100:.2f} จุด", None if dc is None else dc <= AOC_CLV)]
    if n < AOC_NEED:
        verdict = f"รอข้อมูล: มีคู่ที่เทียบได้ {n}/{AOC_NEED} คู่"
    else:
        verdict = "ผ่านทุกข้อ: ราคาปิดจาก API ใช้แทนรูปได้" if all(x[3] for x in crit) else "ไม่ผ่าน: ยังใช้แทนรูปไม่ได้"
    return {"cover": (n_ok, n_all), "rows": rows, "miss": miss, "crit": crit, "verdict": verdict, "n": n}



# ---------------------------------------------------------------- ข้อ 5: ราคาตอนวิเคราะห์ (รูป) เทียบกับ API ชุดที่เก็บหลังวิเคราะห์ไม่กี่นาที
# ถ้าผ่าน = ใส่แค่ชื่อทีมแล้วใช้ราคาจาก API แทนการส่งรูปได้ · เกณฑ์เขียนไว้ก่อนเริ่มนับ (ห้ามขยับ)
AOA_NEED = 30                   # ระเบียนที่มีทั้งสองแหล่ง
AOA_COVER = 0.80                # ระเบียนที่วิเคราะห์ (ผ่านไปแล้ว ≥ AOA_WAIT นาที) มีราคา API ตอนวิเคราะห์ ≥ 80%
AOA_LINE = 0.90                 # เรตแฮนดิแคปหลัก (line_c) และเส้นสูง/ต่ำหลัก (ou_c) ตรงกับค่ากลาง API ≥ 90% (แยกแต่ละตลาด)
AOA_WATER = 0.03                # ค่าน้ำ (เจ้าบ้าน / สูง) ต่างกัน (มัธยฐาน เฉพาะเรตตรงกัน) ≤ 0.03
AOA_WAIT = 30                   # นาที: ระเบียนที่เพิ่งวิเคราะห์ยังไม่นับ (รอเธรดเก็บราคา)

# ---------------------------------------------------------------- ข้อ 4: ราคาครึ่งแรก (คู่เข้าเกณฑ์ fhalf) จาก API
AOF_NEED = 15                   # คู่ที่ผู้ใช้ใส่ราคาเองด้วย (ไว้เทียบ)
AOF_COVER = 0.80                # คู่เข้าเกณฑ์ที่เตะแล้ว มีราคาปิดครึ่งแรกจาก API ≥ 80%
AOF_LINE = 0.90                 # เส้นครึ่งแรกตรงกับที่ผู้ใช้ใส่ ≥ 90%
AOF_WATER = 0.03                # น้ำสูงต่างกัน (มัธยฐาน เฉพาะเส้นตรงกัน) ≤ 0.03


def _verdict(n, need, crit, ok_txt, bad_txt):
    if n < need:
        return f"รอข้อมูล: {n}/{need}"
    return ok_txt if all(c[3] for c in crit) else bad_txt


def _home_w(f):
    return f.get("fav_water_c") if f.get("fav_hdp") == "HDP_HOME" else f.get("dog_water_c")


def compare_ana(history, now=None):
    now = now or _now()
    t0, lim = _parse_t(AOC_FROM), now - timedelta(minutes=AOA_WAIT)
    n_all, n_ok, rows = 0, 0, []
    for r in history:
        c = _parse_t(r.get("created"))
        if c is None or c < t0 or c > lim or r.get("status") not in ("pending", "settled") or r.get("src") == "api":
            continue
        n_all += 1
        a = r.get("api_ana")
        if not a:
            continue
        n_ok += 1
        f, sm = r.get("features") or {}, a.get("sum") or {}
        h, o = (sm.get("hdp") or {}).get("close"), (sm.get("ou") or {}).get("close")
        fe = f'{f.get("home", "")} v {f.get("away", "")}'
        rows.append({"คู่": fe, "วิเคราะห์": r.get("created", "")[5:], "ห่าง (นาที)": int(((_parse_t(a.get("at")) or c) - c).total_seconds() // 60),
                     "แฮนดิแคป รูป": f.get("line_c"), "แฮนดิแคป API": h[0] if h else None,
                     "น้ำเหย้า รูป": _home_w(f), "น้ำเหย้า API": h[1] if h else None,
                     "สูงต่ำ รูป": f.get("ou_c"), "สูงต่ำ API": o[0] if o else None,
                     "น้ำสูง รูป": f.get("over_water_c"), "น้ำสูง API": o[1] if o else None})
    def _same(k1, k2):
        xs = [x for x in rows if x[k1] is not None and x[k2] is not None]
        return xs, (sum(abs(x[k1] - x[k2]) < 1e-6 for x in xs) / len(xs) if xs else None)
    hx, hs = _same("แฮนดิแคป รูป", "แฮนดิแคป API")
    ox, os_ = _same("สูงต่ำ รูป", "สูงต่ำ API")
    dws = [abs(x["น้ำเหย้า รูป"] - x["น้ำเหย้า API"]) for x in hx if abs(x["แฮนดิแคป รูป"] - x["แฮนดิแคป API"]) < 1e-6 and x["น้ำเหย้า รูป"]]
    dws += [abs(x["น้ำสูง รูป"] - x["น้ำสูง API"]) for x in ox if abs(x["สูงต่ำ รูป"] - x["สูงต่ำ API"]) < 1e-6 and x["น้ำสูง รูป"]]
    dw = _st.median(dws) if dws else None
    cov = n_ok / n_all if n_all else None
    pc = lambda v: None if v is None else f"{v:.0%}"                       # noqa: E731
    crit = [("มีราคา API ตอนวิเคราะห์", f"≥ {AOA_COVER:.0%}", None if cov is None else f"{cov:.0%} ({n_ok}/{n_all})", None if cov is None else cov >= AOA_COVER),
            ("เรตแฮนดิแคปตรงกับรูป", f"≥ {AOA_LINE:.0%}", pc(hs), None if hs is None else hs >= AOA_LINE),
            ("เส้นสูง/ต่ำตรงกับรูป", f"≥ {AOA_LINE:.0%}", pc(os_), None if os_ is None else os_ >= AOA_LINE),
            ("ค่าน้ำต่างจากรูป (มัธยฐาน)", f"≤ {AOA_WATER:.2f}", None if dw is None else f"{dw:.3f}", None if dw is None else dw <= AOA_WATER)]
    return {"rows": rows, "crit": crit, "n": len(rows),
            "verdict": _verdict(len(rows), AOA_NEED, crit, "ผ่านทุกข้อ: ใส่ชื่อทีมแล้วใช้ราคาจาก API แทนรูปได้", "ไม่ผ่าน: ยังต้องส่งรูปตอนวิเคราะห์")}


def compare_fh(history, now=None):
    import fhalf as FH
    import rank
    now = now or _now()
    t0 = _parse_t(AOC_FROM)
    n_all, n_ok, n_auto, rows = 0, 0, 0, []
    for r in history:
        if r.get("status") not in ("pending", "settled") or not FH.qualifies_any(r):
            continue
        ao = r.get("api_odds") or {}
        ko = _parse_t(ao.get("ko")) or rank.kickoff(r)
        if ko is None or ko < t0 or ko > now:
            continue
        n_all += 1
        fc = fh_close(ao.get("snap")) if ao else None
        if not fc:
            continue
        n_ok += 1
        fh = r.get("fh") or {}
        n_auto += fh.get("src") == "api"
        if fh.get("line") and fh.get("src") != "api":
            f = r.get("features") or {}
            rows.append({"คู่": f'{f.get("home", "")} v {f.get("away", "")}', "เตะ": ko.strftime("%d/%m %H:%M"),
                         "เส้น ใส่เอง": fh["line"], "เส้น API": fc[0], "น้ำสูง ใส่เอง": fh.get("over"), "น้ำสูง API": fc[1], "เจ้า API": fc[3]})
    n = len(rows)
    same = sum(abs(x["เส้น ใส่เอง"] - x["เส้น API"]) < 1e-6 for x in rows) / n if n else None
    dws = [abs(x["น้ำสูง ใส่เอง"] - x["น้ำสูง API"]) for x in rows if abs(x["เส้น ใส่เอง"] - x["เส้น API"]) < 1e-6 and x["น้ำสูง ใส่เอง"]]
    dw = _st.median(dws) if dws else None
    cov = n_ok / n_all if n_all else None
    crit = [("มีราคาปิดครึ่งแรกจาก API", f"≥ {AOF_COVER:.0%}", None if cov is None else f"{cov:.0%} ({n_ok}/{n_all})", None if cov is None else cov >= AOF_COVER),
            ("เส้นตรงกับที่ใส่เอง", f"≥ {AOF_LINE:.0%}", None if same is None else f"{same:.0%}", None if same is None else same >= AOF_LINE),
            ("น้ำสูงต่างจากที่ใส่เอง (มัธยฐาน)", f"≤ {AOF_WATER:.2f}", None if dw is None else f"{dw:.3f}", None if dw is None else dw <= AOF_WATER)]
    return {"rows": rows, "crit": crit, "n": n, "auto": n_auto,
            "verdict": _verdict(n, AOF_NEED, crit, "ผ่านทุกข้อ: ใช้ราคาครึ่งแรกจาก API แทนการใส่เองได้", "ไม่ผ่าน: ยังต้องใส่ราคาครึ่งแรกเอง")}


_LOADED_AT = time.time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

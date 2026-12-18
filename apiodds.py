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

AO_VER = 2                      # เปลี่ยนเลขเมื่อแก้ลูปเบื้องหลัง -> เธรดรุ่นเก่าหยุด เธรดรุ่นใหม่เริ่มแทน (เซิร์ฟเวอร์โหลดโค้ดใหม่โดยไม่รีสตาร์ต)
AO_FILE = "api_odds.json"
# แพ็กเกจทดลอง (19 ธ.ค. 2026): 200 ครั้ง/วัน -> เรียกเฉพาะเมื่อจำเป็น (เดิมทุก 5 นาที = 288 ครั้ง/วัน เกินโควตา)
AO_TICK = 60                    # วินาที: เธรดตื่นมาตรวจทุกเท่านี้ (ไม่เรียก API ถ้าไม่ถึงเวลา)
AO_EVERY = 300                  # วินาที: ช่วงปิด เก็บราคาห่างกันอย่างน้อยเท่านี้ (ราคาปิด = ชุดสุดท้ายก่อนเตะ)
AO_CLOSE_WIN = 12               # นาที: ช่วงปิดก่อนเตะ -> เก็บราว 12, 7, 2 นาทีก่อนเตะ (3 ครั้งต่อเวลาเตะ · คู่ที่เตะเวลาเดียวกันใช้ครั้งเดียวกัน)
AO_FIRST_GAP = 30               # นาที: คู่ที่เพิ่งจับคู่ได้ เก็บราคาชุดแรก (ราคาเปิด) ห่างกันอย่างน้อยเท่านี้
AO_AHEAD = 6                    # ชั่วโมง: เริ่มจับคู่เมื่อใกล้เตะเท่านี้
AO_RETRY = 60                   # นาที: จับคู่ไม่ได้ ลองใหม่หลังเท่านี้
AO_SCHED_TTL = 3 * 3600         # วินาที: ตารางแข่งที่ใช้จับคู่ ใช้ซ้ำได้นานเท่านี้
BG_BUDGET = 150                 # งานเบื้องหลังหยุดเมื่อวันนี้เรียกครบเท่านี้ (เหลือให้ปุ่มกดเอง)
AO_KEEP = 3                     # วัน: ลบข้อมูลของคู่ที่เตะไปแล้วเกินเท่านี้
ODDS_URL = "https://api.isportsapi.com/sport/football/odds/main"
SKIP_BOOKS = {"48"}             # ฮ่องกงจ็อกกี้คลับ (รูปแบบเรต/ค่าน้ำต่างจากเจ้าอื่น)
BOOK_HINT = {"1": "Macauslot", "3": "Crown", "4": "Ladbrokes", "8": "Bet365", "9": "William Hill", "12": "Easybets",
             "14": "Vcbet", "17": "Mansion88", "19": "Interwetten", "24": "12bet", "31": "Sbobet", "35": "Wewbet",
             "42": "18bet", "47": "Pinnacle", "48": "HKJC", "50": "1xBet"}
W_MIN, W_MAX = 0.3, 2.5
STATUS = globals().get("STATUS") or {"state": "ยังไม่เริ่ม", "at": None, "err": None, "matched": 0, "tracked": 0}
_LOCK = globals().get("_LOCK") or threading.Lock()
_THREAD_NAME = "fq-apiodds"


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
        with open(os.path.join(data_dir, AO_FILE), encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            d.setdefault("map", {})
            d.setdefault("odds", {})
            return d
    except (OSError, ValueError):
        pass
    return {"map": {}, "odds": {}}


def save(data_dir, d):
    p = os.path.join(data_dir, AO_FILE)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, p)


# ---------------------------------------------------------------- ราคาจาก API
def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def parse(data, mids):
    """odds/main -> {matchId(str): {"hdp": [[รหัสเจ้า, เรตเปิด, น้ำ, น้ำ, เรตล่าสุด, น้ำ, น้ำ]], "ou": [...]}}
    เรตแฮนดิแคปแปลงเป็นมุมเจ้าบ้านแบบของเรา (ลบ = เจ้าบ้านต่อ) · ตัดแถวระหว่างเกม/ปิดรับ/ค่าน้ำผิดรูป"""
    out = {}
    mids = {str(m) for m in mids}
    for kind, src in (("hdp", "handicap"), ("ou", "overUnder")):
        for row in (data or {}).get(src) or []:
            p = str(row).split(",")
            if len(p) < 10 or p[0] not in mids or p[1] in SKIP_BOOKS:
                continue
            if kind == "hdp" and (len(p) < 12 or p[9] == "true" or p[11] == "true"):
                continue
            if kind == "ou" and p[9] == "true":
                continue
            v = [_f(x) for x in p[2:8]]
            if None in v or not all(W_MIN <= w <= W_MAX for w in (v[1], v[2], v[4], v[5])):
                continue
            if kind == "hdp":
                v[0], v[3] = -v[0], -v[3]
            out.setdefault(p[0], {"hdp": [], "ou": []})[kind].append([p[1]] + [round(x, 3) for x in v])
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
def cycle(data_dir, key, now=None):
    """หนึ่งรอบ: จับคู่ระเบียนที่รอผล + เก็บราคาล่าสุดก่อนเตะ -> (จำนวนที่จับคู่ได้, จำนวนที่เก็บราคารอบนี้)"""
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
    LS.CALLS[day] = max(LS.CALLS.get(day, 0), (db.get("calls") or {}).get(day, 0))   # จำนวนครั้งที่เรียกไปแล้ว (ข้ามการรีสตาร์ต)
    tried = db.setdefault("tried", {})
    over = lambda: LS.calls_today() >= BG_BUDGET                                    # noqa: E731
    for rid, r in pend.items():
        if rid in db["map"] or over():
            continue
        ko = rank.kickoff(r)
        if ko is None or not (-1 <= (ko - now).total_seconds() / 3600 <= AO_AHEAD):
            continue
        t0 = _parse_t(tried.get(rid))
        if t0 and (now - t0).total_seconds() < AO_RETRY * 60:
            continue
        tried[rid] = _fmt(now)
        try:
            _, auto = LS.candidates(r, key, history=hist, ttl=AO_SCHED_TTL)
        except LS.LSError:
            continue
        if auto is not None and LS.kick(auto):
            db["map"][rid] = {"mid": str(auto["matchId"]), "ko": _fmt(LS.kick(auto)),
                              "name": f'{auto.get("homeName", "")} v {auto.get("awayName", "")}'}
    due = {rid: v for rid, v in db["map"].items()
           if rid in pend and _parse_t(v["ko"]) and _parse_t(v["ko"]) > now}
    last = _parse_t(db.get("odds_at"))
    gap = (now - last).total_seconds() if last else 1e9
    closing = any((_parse_t(v["ko"]) - now).total_seconds() <= AO_CLOSE_WIN * 60 for v in due.values())
    fresh = any(rid not in db["odds"] for rid in due)
    got = 0
    if due and not over() and ((closing and gap >= AO_EVERY - 5) or (fresh and gap >= AO_FIRST_GAP * 60)):
        db["odds_at"] = _fmt(now)
        snaps = parse(fetch_odds(key), [v["mid"] for v in due.values()])
        for rid, v in due.items():
            s = snaps.get(v["mid"])
            if s and (s["hdp"] or s["ou"]):
                e = db["odds"].setdefault(rid, {"first": _fmt(now)})
                e["last"] = dict(s, at=_fmt(now))
                got += 1
    db["calls"] = {day: LS.calls_today()}
    lim = now - timedelta(days=AO_KEEP)
    for rid in [k for k, v in db["map"].items() if (_parse_t(v.get("ko")) or now) < lim]:
        db["map"].pop(rid, None)
        db["odds"].pop(rid, None)
    for rid in [k for k in tried if k not in pend]:
        tried.pop(rid, None)
    with _LOCK:
        cur = load(data_dir)
        for k in ("tried", "odds_at", "calls"):
            if k in db:
                cur[k] = db[k]
        cur["map"].update(db["map"])
        for rid, e in db["odds"].items():
            cur["odds"][rid] = dict(cur["odds"].get(rid) or {}, **e)
        for rid in [k for k in cur["map"] if k not in db["map"]]:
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
        time.sleep(AO_TICK)


def ensure(data_dir, key):
    """เริ่มเธรดเบื้องหลัง (ครั้งเดียวต่อเซิร์ฟเวอร์) · อัปเดต key ทุกครั้งที่เรียก"""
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


def apply(store, now=None):
    """เรียกทุกครั้งที่เปิดแอป (เบา: อ่านไฟล์เล็ก) -> จำนวนคู่ที่บันทึกราคาปิดจาก API รอบนี้"""
    import football_quant_v58 as q
    now = now or _now()
    with _LOCK:
        db = load(store.dir)
    if not db["odds"]:
        return 0
    recs = {r["id"]: r for r in store.history}
    done, dirty = 0, False
    for rid, e in db["odds"].items():
        m, rec = db["map"].get(rid), recs.get(rid)
        ko = _parse_t((m or {}).get("ko"))
        if not rec or not m or not e.get("last") or ko is None or now < ko or rec.get("api_odds"):
            continue
        snap, f = e["last"], rec.get("features") or {}
        ao = {"mid": m["mid"], "ko": m["ko"], "at": snap.get("at"), "first": e.get("first"),
              "hdp": summary(snap.get("hdp") or [], f.get("line_c")), "ou": summary(snap.get("ou") or [], f.get("ou_c")),
              "snap": {k: snap.get(k) for k in ("hdp", "ou")}}
        rec["api_odds"] = ao
        dirty = True
        mins = int((ko - (_parse_t(snap.get("at")) or ko)).total_seconds() // 60)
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
            prob = mismatch(rec, ao) or q.clv_check(v, c["line"], c["w_mine"], c["w_other"], c["consensus"])
            if prob:
                ao.setdefault("problem", {})[alt or "main"] = dict(c, why=prob, source=src)
                continue
            if q.set_clv(store, rid, c["line"], c["w_mine"], c["w_other"], source=src, books=c["detail"],
                         consensus=c["consensus"], market=alt):
                done += 1
                dirty = False                              # set_clv บันทึกแล้ว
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


_LOADED_AT = time.time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

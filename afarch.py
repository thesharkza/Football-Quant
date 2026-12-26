"""📦 คลังข้อมูลย้อนหลังจาก API-Football (26 ธ.ค. 2026 · เจ้าของสั่ง "ทำทั้ง ⑭p และตัวเก็บคลัง API-Football")

ทำไม: ตาราง ⑭ สร้างจากคลัง iSports (เจ้าเดียว) แต่ราคาที่ใช้แทงมาจาก API-Football · API-Football เก็บราคาย้อนหลังไว้แค่ราว 7–8 วัน
จึงต้องเก็บเองทุกวัน เพื่อสร้าง/ตรวจตารางจากแหล่งเดียวกับที่ใช้แทง (ดูอย่างเดียว ไม่เปลี่ยนกฎหรือเกณฑ์ระบบใด)

· ทุกวัน (วันที่ตาม UTC เหมือน API) เมื่อวันนั้นจบไปแล้ว ≥ ARC_LAG_H ชม.: odds?date= ทุกหน้า (= ราคาสุดท้ายก่อนเตะของแต่ละเจ้า)
  + fixtures?date= หนึ่งครั้ง (ชื่อทีม ลีก สถานะ สกอร์ครึ่งแรก/เต็มเวลา) · ย้อนเก็บ ARC_BACK วัน (ส่วนที่ API ยังมี)
· เก็บต่อวันเป็นไฟล์ <QUANT_DATA_DIR>/af_arch/YYYY-MM-DD.json (เขียนครั้งเดียวต่อวัน ไม่เขียนไฟล์ใหญ่ซ้ำ)
  odds {fid: {"u": เวลาอัปเดต, "b": {รหัสเจ้า: {"ah"/"ou"/"ah1"/"ouh": [เรต, น้ำ, น้ำ], "x": [H, D, A], "o05": [น้ำสูง, น้ำต่ำ]}}}}
  fx {fid: {"ko", "lg", "ln", "c", "s", "h", "a", "hi", "ai", "st", "ht", "ft"}}
· ≤ ARC_STEP หน้า/รอบ (เธรด afb ทุก 30 วินาที) · ≤ ARC_DAY ครั้ง/วัน · ใช้โควตา API-Football ราว 20 ครั้ง/วัน
"""
import json
import os
import time
from datetime import datetime, timedelta

ARC_DIR = "af_arch"
ARC_BACK = 9                     # วัน: ย้อนเก็บ (API เก็บราคาไว้ราว 7–8 วัน · วันที่ไม่มีแล้ว = ไฟล์ว่าง gone)
ARC_LAG_H = 6                    # ชม.หลังจบวัน (UTC) ค่อยเก็บ (ทุกคู่เตะแล้ว · ส่วนใหญ่จบแล้ว)
ARC_STEP = 12                    # หน้าสูงสุดต่อรอบ
ARC_MAX_PAGES = 120
ARC_DAY = 400                    # ครั้ง/วัน (UTC) ของไฟล์นี้
ARC_RETRY_MIN = 20               # นาที: เรียกพลาดแล้วรอ
STATUS = {}
_CALLS = {}
_CACHE = {}


def _dir(data_dir):
    p = os.path.join(data_dir, ARC_DIR)
    os.makedirs(p, exist_ok=True)
    return p


def _path(data_dir, day):
    return os.path.join(_dir(data_dir), f"{day}.json")


def load_day(data_dir, day):
    try:
        with open(_path(data_dir, day), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def save_day(data_dir, day, d):
    import football_quant_v58 as q
    p = _path(data_dir, day)
    tmp = q.tmp_name(p)
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
    os.replace(tmp, p)


def _w(v):
    return round(float(v) - 1, 3)


def parse_item(it):
    """หนึ่ง item ของ odds?date= -> (fid, {"u", "b"})"""
    import afodds as AFO
    import apifootball as AF
    out = {}
    for bk in it.get("bookmakers") or []:
        code = AFO.book_code(bk)
        e = {}
        for b in bk.get("bets") or []:
            nm, vals = str(b.get("name") or ""), b.get("values")
            if nm == "Match Winner":
                x = AFO._x12(vals)
                if x:
                    e["x"] = x
            elif nm in ("Asian Handicap", "Asian Handicap First Half"):
                m = AF._ah_main(vals)
                if m:
                    e["ah" if nm == "Asian Handicap" else "ah1"] = [m[0], m[1], m[2]]
            elif nm in ("Goals Over/Under", "Goals Over/Under First Half"):
                m = AF._ou_main(vals)
                if m:
                    e["ou" if nm == "Goals Over/Under" else "ouh"] = [m[0], m[1], m[2]]
                if nm == "Goals Over/Under First Half":
                    o5 = AFO._o05(vals)
                    if o5:
                        e["o05"] = [o5[0], o5[1]]
        if e:
            out[code] = e
    fid = str((it.get("fixture") or {}).get("id") or "")
    return fid, {"u": it.get("update"), "b": out}


def parse_fx(r):
    f, lg, tm, sc = r.get("fixture") or {}, r.get("league") or {}, r.get("teams") or {}, r.get("score") or {}
    g = lambda k: [sc.get(k, {}).get("home"), sc.get(k, {}).get("away")] if (sc.get(k) or {}).get("home") is not None else None
    return str(f.get("id") or ""), {
        "ko": f.get("timestamp"), "lg": lg.get("id"), "ln": lg.get("name"), "c": lg.get("country"), "s": lg.get("season"),
        "h": (tm.get("home") or {}).get("name"), "a": (tm.get("away") or {}).get("name"),
        "hi": (tm.get("home") or {}).get("id"), "ai": (tm.get("away") or {}).get("id"),
        "st": (f.get("status") or {}).get("short"), "ht": g("halftime"), "ft": g("fulltime")}


def _due_days(now_utc):
    out = []
    for k in range(ARC_BACK, 0, -1):
        day = (now_utc - timedelta(days=k)).strftime("%Y-%m-%d")
        if now_utc >= datetime.strptime(day, "%Y-%m-%d") + timedelta(days=1, hours=ARC_LAG_H):
            out.append(day)
    return out


def _take():
    day = datetime.utcnow().strftime("%Y-%m-%d")
    if _CALLS.get("day") != day:
        _CALLS.clear()
        _CALLS.update(day=day, n=0)
    if _CALLS["n"] >= ARC_DAY:
        return False
    _CALLS["n"] += 1
    return True


def step(data_dir, key, now_utc=None, get=None):
    """หนึ่งรอบ: เก็บวันที่ยังไม่ครบ (เก่าสุดก่อน) ≤ ARC_STEP หน้า -> จำนวนครั้งที่เรียก"""
    import apifootball as AF
    get = get or (lambda path, params: AF._get(path, params, key))
    now_utc = now_utc or datetime.utcnow()
    if STATUS.get("wait_until", 0) > time.time():
        return 0
    calls = 0
    for day in _due_days(now_utc):
        d = load_day(data_dir, day) or {"day": day, "odds": {}, "fx": {}, "page": 0, "tot": None, "done": False}
        if d.get("done"):
            continue
        while calls < ARC_STEP and (d["tot"] is None or d["page"] < min(d["tot"], ARC_MAX_PAGES)):
            if not _take():
                STATUS["note"] = f"ครบเพดาน {ARC_DAY} ครั้ง/วัน"
                save_day(data_dir, day, d)
                return calls
            r, err = get("/odds", {"date": day, "page": d["page"] + 1})
            calls += 1
            if err or not isinstance(r, dict):
                STATUS.update(err=f"{day} odds: {err}", wait_until=time.time() + ARC_RETRY_MIN * 60)
                save_day(data_dir, day, d)
                return calls
            d["tot"] = int((r.get("paging") or {}).get("total") or 0)
            d["page"] += 1
            for it in r.get("response") or []:
                fid, e = parse_item(it)
                if fid and e["b"]:
                    d["odds"][fid] = e
        if d["tot"] is not None and d["page"] >= min(d["tot"], ARC_MAX_PAGES):
            if not d["odds"]:
                d.update(done=True, gone=True, at=now_utc.strftime("%Y-%m-%d %H:%M"))
            elif _take():
                r, err = get("/fixtures", {"date": day})
                calls += 1
                if err or not isinstance(r, dict):
                    STATUS.update(err=f"{day} fixtures: {err}", wait_until=time.time() + ARC_RETRY_MIN * 60)
                    save_day(data_dir, day, d)
                    return calls
                for x in r.get("response") or []:
                    fid, e = parse_fx(x)
                    if fid in d["odds"]:
                        d["fx"][fid] = e
                d.update(done=True, at=now_utc.strftime("%Y-%m-%d %H:%M"))
        save_day(data_dir, day, d)
        STATUS.pop("err", None)
        if calls >= ARC_STEP:
            break
    if calls:
        STATUS["at"] = now_utc.strftime("%Y-%m-%d %H:%M")
    return calls


# ---------------------------------------------------------------- อ่านคลัง (หน้าแอป)
def _stamp(data_dir):
    p = _dir(data_dir)
    fs = sorted(f for f in os.listdir(p) if f.endswith(".json"))
    return tuple((f, os.path.getmtime(os.path.join(p, f))) for f in fs)


def rows(data_dir):
    """ทุกคู่ที่มีทั้งราคาและข้อมูลนัด -> list ของ dict แบน (cache ตามไฟล์)"""
    import apiodds as AO
    stp = _stamp(data_dir)
    if _CACHE.get("stamp") == stp:
        return _CACHE["rows"]
    out = []
    for f, _ in stp:
        d = load_day(data_dir, f[:-5]) or {}
        for fid, o in (d.get("odds") or {}).items():
            x = (d.get("fx") or {}).get(fid)
            if not x:
                continue
            b = o.get("b") or {}
            ou = [[c, e["ou"][0], e["ou"][1], e["ou"][2], e["ou"][0], e["ou"][1], e["ou"][2]] for c, e in b.items() if e.get("ou")]
            ah = [[c, e["ah"][0], e["ah"][1], e["ah"][2], e["ah"][0], e["ah"][1], e["ah"][2]] for c, e in b.items() if e.get("ah")]
            so, sa = (AO.summary(ou) or {}).get("close"), (AO.summary(ah) or {}).get("close")
            o5 = [(c, e["o05"]) for c, e in b.items() if e.get("o05")]
            pin = (b.get("47") or {}).get("o05")
            pin_over = None
            if pin:
                io, iu = 1 / (1 + pin[0]), 1 / (1 + pin[1])
                pin_over = round(io / (io + iu), 4)
            ht, ft = x.get("ht"), x.get("ft")
            out.append({"day": d.get("day"), "fid": fid, "ko": datetime.utcfromtimestamp(x["ko"]).strftime("%Y-%m-%d %H:%M") if x.get("ko") else "",
                        "country": x.get("c"), "league": x.get("ln"), "home": x.get("h"), "away": x.get("a"), "status": x.get("st"),
                        "ht_h": ht[0] if ht else None, "ht_a": ht[1] if ht else None, "ft_h": ft[0] if ft else None, "ft_a": ft[1] if ft else None,
                        "books": len(b), "ou_line": so[0] if so else None, "ou_books": so[3] if so else 0,
                        "ou_over_w": so[1] if so else None, "ou_under_w": so[2] if so else None,
                        "ah_line_home": sa[0] if sa else None, "ah_books": sa[3] if sa else 0,
                        "o05_books": len(o5), "o05_best_over": max((v[0] for _, v in o5), default=None),
                        "o05_best_under": max((v[1] for _, v in o5), default=None),
                        "pin_o05_over": pin[0] if pin else None, "pin_o05_under": pin[1] if pin else None, "pin_p_goal": pin_over})
    _CACHE.update(stamp=stp, rows=out)
    return out


def summary(data_dir):
    rs = rows(data_dir)
    days = [f[:-5] for f, _ in _stamp(data_dir)]
    fin = [r for r in rs if r["ht_h"] is not None and r["status"] in ("FT", "AET", "PEN")]
    return {"days": len(days), "first": days[0] if days else None, "last": days[-1] if days else None, "n": len(rs),
            "ht": len(fin), "pin": sum(1 for r in fin if r["pin_p_goal"] is not None)}


def calib(data_dir, min_books=4):
    """ตรวจตาราง ⑭ ด้วยข้อมูล API-Football: ต่อเรตสูง/ต่ำเต็มเวลา (ค่ากลาง ≥ min_books เจ้า) -> คู่, มีประตูครึ่งแรกจริง, ตาราง ⑭, Pinnacle"""
    import fh05 as F5
    g = {}
    for r in rows(data_dir):
        if r["ht_h"] is None or r["status"] not in ("FT", "AET", "PEN") or r["ou_line"] is None or r["ou_books"] < min_books:
            continue
        x = g.setdefault(round(r["ou_line"] * 4) / 4, {"n": 0, "goal": 0, "pin": []})
        x["n"] += 1
        x["goal"] += 1 if (r["ht_h"] + r["ht_a"]) > 0 else 0
        if r["pin_p_goal"] is not None:
            x["pin"].append(r["pin_p_goal"])
    out = []
    for ln in sorted(g):
        x = g[ln]
        out.append({"line": ln, "n": x["n"], "real": x["goal"] / x["n"], "table": F5.FAIR.get(ln),
                    "pin": (sum(x["pin"]) / len(x["pin"])) if x["pin"] else None, "n_pin": len(x["pin"])})
    return out

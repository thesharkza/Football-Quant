"""วิเคราะห์อัตโนมัติจาก API แทนการส่งรูป (เริ่ม 19 ธ.ค. 2026 · ผู้ใช้สั่ง "แทนการส่งรูปเลย")
ผู้ใช้ติ๊กเลือกคู่จากรายการ (ตารางแข่ง + ราคาจาก iSportsAPI) -> คิวในไฟล์ api_auto.json (สำเนาใน state["api_auto_q"] กันรีบูต)
เธรดเบื้องหลังวิเคราะห์แต่ละคู่เมื่อเหลือ AA_WIN (ไม่เกิน 1 ชม. · เดิม 1-3 ชม.) ก่อนเตะ (ติ๊กช้า: วิเคราะห์ทันทีจนถึง AA_LATE นาทีก่อนเตะ)
- ราคา: odds/main (ทุกเจ้า เปิด/ปัจจุบัน แฮนดิแคป สูงต่ำ 1X2) ใช้ชุดที่เธรดราคาดึงไว้ไม่เกิน AA_SNAP_AGE นาที ไม่งั้นดึงใหม่ 1 ครั้ง
- ฟอร์ม/H2H/สถิติเหย้า-เยือน: analysis 1 ครั้งต่อคู่ (เก็บไว้ใน rec["api_team"] ปุ่ม AI ใช้ต่อได้ไม่ต้องดึงซ้ำ)
- อันดับตาราง: จากตารางแข่ง · มูลค่าทีม: ไม่มีใน API · บริบท/ข่าวทีม: ค้นด้วย Gemini แบบเดิม
- เวลาเตะจาก API (ตรงเสมอ) · ผูก rec["ls"] และตัวเก็บราคาปิด (apiodds map) ทันที
ระเบียนที่ได้เป็นระเบียนปกติ (บทสรุป CLV การเรียนรู้ทำงานเหมือนเดิม) ติด rec["src"]="api" เพื่อแยกดูภายหลัง
และไม่นับในการทดสอบที่เทียบรูปกับ API (① ② ⑥) เพราะไม่มีรูปให้เทียบ
โควตา: ราว 1-2 ครั้งต่อคู่ · ไม่เริ่มคู่ใหม่เมื่อวันนี้เรียกครบ AA_STOP"""

import json
import os
import re
import sys
import threading
import time
import urllib.parse
from datetime import datetime, timedelta

AA_VER = 9                      # เปลี่ยนเมื่อแก้ลูปเบื้องหลัง -> เธรดรุ่นเก่าหยุด
AA_FILE = "api_auto.json"
AA_FROM = "2026-12-19 00:00"
AA_DAY_MAX = 60                 # คู่ต่อวัน (วันของตารางแข่ง) · ผู้ใช้กำหนด 19 ธ.ค. 2026
AA_WIN = (0, 60)                # นาทีก่อนเตะ: วิเคราะห์ในช่วงนี้ (ผู้ใช้เปลี่ยนเป็น 1 ชม.ก่อนเตะ 21 ธ.ค. 2026 · เดิม 1-3 ชม.)
AA_LATE = 10                    # ติ๊กช้า: ยังวิเคราะห์ได้จนเหลือเท่านี้
AA_SNAP_AGE = 15                # นาที: ราคาที่เธรดราคาดึงไว้ ใช้ซ้ำได้ถ้าไม่เก่ากว่านี้
AA_MIN_BOOKS = 3                # เจ้าที่มีราคาแฮนดิแคปอย่างน้อยเท่านี้ ไม่งั้นรอรอบถัดไป
AA_RETRY = 20                   # นาที: รอราคา/ดึงไม่ได้ -> ลองใหม่
AA_STOP = 175                   # ไม่เริ่มคู่ใหม่เมื่อวันนี้เรียก API ครบเท่านี้ (ราคาปิดของไม้เราได้ถึง apiodds.BG_BUDGET · เหลือให้ปุ่มกดเอง)
AA_LIST_H = 24                  # รายการให้เลือก: คู่ที่จะเตะภายในกี่ชั่วโมง
AA_TICK = 60
AA_PICK_GAP = 30                # นาที: เลือกคู่อัตโนมัติทุกเท่านี้ (23 ธ.ค. 2026 เจ้าของสั่ง)
AA_PICK_AHEAD = 6 * 60          # นาที: เลือกเฉพาะคู่ที่จะเตะภายในเท่านี้
AA_HIST_MIN = 5                 # ลีกที่เคยวิเคราะห์อย่างน้อยเท่านี้คู่ = เข้าเกณฑ์ (เจ้าของเลือก 23 ธ.ค. 2026)
AA_KEEP = 3                     # วัน: เก็บคิวที่เสร็จแล้วไว้แสดง
ISP = "https://api.isportsapi.com/sport/football/"

_LOCK = globals().get("_LOCK") or threading.Lock()
STATUS = globals().get("STATUS") or {"state": "ยังไม่เริ่ม", "at": None, "err": None}
_THREAD_NAME = "fq-apiauto"


def _now():
    import livescore as LS
    return datetime.strptime(LS._now().strftime("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M")


def _fmt(t):
    return t.strftime("%Y-%m-%d %H:%M")


def _pt(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None


def day_of(ko):
    """วันของตารางแข่ง (แบบเดียวกับ livescore.days_for) -> ใช้นับเพดานต่อวัน"""
    import livescore as LS
    return (ko - timedelta(hours=LS.LS_DAY_SHIFT, minutes=30)).strftime("%Y-%m-%d")


# ---------------------------------------------------------------- ไฟล์คิว
def load(data_dir):
    try:
        with open(os.path.join(data_dir, AA_FILE), encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            d.setdefault("q", {})
            return d
    except (OSError, ValueError):
        pass
    return {"q": {}}


def save(data_dir, d):
    p = os.path.join(data_dir, AA_FILE)
    import football_quant_v58 as _q
    tmp = _q.tmp_name(p)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, p)


def _upd(data_dir, mid, **kw):
    with _LOCK:
        d = load(data_dir)
        if mid in d["q"]:
            d["q"][mid].update(kw)
            save(data_dir, d)


def _rank(s):
    m = re.search(r"(\d+)\s*$", str(s or ""))
    return int(m.group(1)) if m and 0 < int(m.group(1)) <= 60 else None


def item_of_af(m):
    """แถวตาราง API-Football (afodds.row_is) -> รายการในคิว (รหัส "af<fid>" · 24 ธ.ค. 2026)"""
    import livescore as LS
    ko = LS.kick(m)
    return {"mid": str(m["matchId"]), "home": m.get("homeName", ""), "away": m.get("awayName", ""),
            "lg": m.get("leagueName", ""), "lgid": str(m.get("leagueId") or ""), "season": m.get("season"), "cup": False,
            "ko": _fmt(ko) if ko else None, "hid": str(m.get("homeId") or ""), "aid": str(m.get("awayId") or ""),
            "hr": None, "ar": None, "src": "af"}


def item_of(m):
    """คู่ในตารางแข่ง (livescore รูปแบบเวลาไทย) -> รายการในคิว"""
    import livescore as LS
    ko = LS.kick(m)
    return {"mid": str(m["matchId"]), "home": m.get("homeName", ""), "away": m.get("awayName", ""),
            "lg": m.get("leagueName", ""), "lgid": str(m.get("leagueId") or ""), "cup": m.get("leagueType") == 2,
            "ko": _fmt(ko) if ko else None, "hid": str(m.get("homeId") or ""), "aid": str(m.get("awayId") or ""),
            "hr": _rank(m.get("homeRank")), "ar": _rank(m.get("awayRank"))}


def add(data_dir, items, now=None):
    """เพิ่มคู่ที่เลือกเข้าคิว -> (เพิ่มได้, เกินเพดาน [ชื่อคู่])"""
    now = now or _now()
    added, over = 0, []
    with _LOCK:
        d = load(data_dir)
        per = {}
        for it in list(d["q"].values()) + list((d.get("gone") or {}).values()):   # ที่ล้างออกแล้วยังนับเพดานวัน
            if it.get("st") != "cancel" and _pt(it.get("ko")):
                per[day_of(_pt(it["ko"]))] = per.get(day_of(_pt(it["ko"])), 0) + 1
        for it in items:
            ko = _pt(it.get("ko"))
            if not ko or it["mid"] in d["q"] or it["mid"] in (d.get("gone") or {}):
                continue
            dy = day_of(ko)
            if per.get(dy, 0) >= AA_DAY_MAX:
                over.append(f'{it["home"]} v {it["away"]}')
                continue
            per[dy] = per.get(dy, 0) + 1
            d["q"][it["mid"]] = dict(it, st="wait", add=_fmt(now))
            added += 1
        save(data_dir, d)
    return added, over


def remove(data_dir, mid):
    with _LOCK:
        d = load(data_dir)
        it = d["q"].get(mid)
        if it and it.get("st") in ("wait", "err"):
            d["q"].pop(mid)
            save(data_dir, d)
            return True
    return False


def paused(data_dir):
    return bool(load(data_dir).get("paused"))


def set_paused(data_dir, on):
    """ซ่อนระบบวิเคราะห์เดิม (20 ธ.ค. 2026) -> หยุดวิเคราะห์คิว (คิวยังอยู่ เปิดกลับแล้วทำต่อ) · คืน True ถ้าเปลี่ยน"""
    with _LOCK:
        d = load(data_dir)
        if bool(d.get("paused")) == bool(on):
            return False
        d["paused"] = bool(on)
        save(data_dir, d)
        return True


def clear_done(data_dir):
    """ล้างคู่ที่เสร็จ/ไม่ทันออกจากรายการ (ไม้ยังอยู่ในแท็บบันทึกผล) -> จำนวนที่ล้าง
    จำ mid + เวลาเตะไว้ใน d["gone"] (ถึง AA_KEEP วัน) กันติ๊กซ้ำ และยังนับเพดานคู่ต่อวัน"""
    with _LOCK:
        d = load(data_dir)
        ks = [k for k, v in d["q"].items() if v.get("st") in ("done", "late")]
        g = d.setdefault("gone", {})
        for k in ks:
            g[k] = {"ko": d["q"].pop(k).get("ko")}
        if ks:
            save(data_dir, d)
        return len(ks)


# ---------------------------------------------------------------- เลือกคู่อัตโนมัติ (23 ธ.ค. 2026 เจ้าของสั่ง: ลีกใหญ่ + ลีกที่เคยวิเคราะห์)
_DEM = {"english": "england", "spanish": "spain", "italian": "italy", "german": "germany", "french": "france",
        "dutch": "netherlands", "holland": "netherlands", "portuguese": "portugal", "turkish": "turkey", "japanese": "japan",
        "korean": "korea", "chinese": "china", "australian": "australia", "brazilian": "brazil", "argentine": "argentina",
        "argentinian": "argentina", "scottish": "scotland", "belgian": "belgium", "danish": "denmark", "swedish": "sweden",
        "norwegian": "norway", "polish": "poland", "romanian": "romania", "russian": "russia", "ukrainian": "ukraine",
        "greek": "greece", "austrian": "austria", "swiss": "switzerland", "croatian": "croatia", "serbian": "serbia",
        "egyptian": "egypt", "mexican": "mexico", "american": "usa", "thai": "thailand", "vietnamese": "vietnam",
        "indonesian": "indonesia", "indian": "india", "emirati": "uae", "qatari": "qatar", "iranian": "iran", "israeli": "israel",
        "finnish": "finland", "irish": "ireland", "welsh": "wales", "chilean": "chile", "colombian": "colombia",
        "uruguayan": "uruguay", "peruvian": "peru", "paraguayan": "paraguay", "ecuadorian": "ecuador", "hungarian": "hungary",
        "bulgarian": "bulgaria", "kuwaiti": "kuwait", "malaysian": "malaysia", "singaporean": "singapore", "czech": "czech"}
_DROP = {"league", "football", "the", "of", "fc"}
_YOUTH = re.compile(r"^(u\d{2}|women|womens|w|youth|reserve|reserves)$")
BIG = ["England Premier League", "England Championship", "English Football League Championship", "Spain La Liga",
       "Spain Primera Division", "Spain Segunda Division", "Italy Serie A", "Italy Serie B", "Germany Bundesliga", "Bundesliga",
       "Germany Bundesliga 2", "Germany 2 Bundesliga", "France Ligue 1", "France Ligue 2", "UEFA Champions League",
       "UEFA Europa League", "UEFA Europa Conference League", "UEFA Conference League", "Netherlands Eredivisie",
       "Portugal Primeira Liga", "Portugal Liga Portugal", "Portugal Liga NOS", "Turkey Super Lig", "Turkey Super League",
       "Belgium Pro League", "Belgium First Division A", "Scotland Premiership", "Saudi Professional League", "Saudi Pro League",
       "Japan J1 League", "Japan J League", "Korea K League 1", "Korea K1 League", "USA Major League Soccer", "Major League Soccer",
       "Brazil Serie A", "Argentina Primera Division", "Argentina Liga Profesional", "Australia A-League",
       "AFC Champions League Elite", "AFC Champions League", "Mexico Liga MX", "Denmark Superliga", "Switzerland Super League",
       "Austria Bundesliga", "Greece Super League", "Thailand League 1", "Thai League 1", "China Super League",
       # ชื่อแบบ API-Football (ประเทศ + ชื่อลีก · 24 ธ.ค. 2026)
       "Belgium Jupiler Pro League", "Greece Super League 1", "Turkey Super Lig", "Korea K League 1", "Japan J1 League",
       "Saudi Pro League", "Argentina Liga Profesional Argentina", "Netherlands Eredivisie", "Portugal Primeira Liga",
       "Spain Segunda División", "Mexico Liga MX", "China Super League", "Australia A-League"]


def lg_key(name):
    """ชื่อลีก (รูป/API สะกดต่างกัน) -> คีย์เทียบ: ตัดส่วนหลัง " - ", แปลงชื่อชาติเป็นประเทศ, ตัดคำทั่วไป"""
    import unicodedata
    t = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower().split(" - ")[0].replace("-", " ")
    for a, b in (("united states", "usa"), ("south korea", "korea"), ("korea republic", "korea"), ("saudi arabia", "saudi"),
                 ("a league", "aleague"), ("liga mx", "ligamx")):
        t = t.replace(a, b)
    toks = [_DEM.get(w, w) for w in re.findall(r"[a-z0-9]+", t)]
    return tuple(sorted({w for w in toks if w not in _DROP}))


_BIG_KEYS = {lg_key(x) for x in BIG}


def hist_keys(history, nmin=AA_HIST_MIN):
    """ลีกที่เคยวิเคราะห์ ≥ nmin คู่ -> {คีย์: จำนวน}"""
    c = {}
    for r in history or []:
        k = lg_key((r.get("match") or {}).get("league"))
        if k:
            c[k] = c.get(k, 0) + 1
    return {k: n for k, n in c.items() if n >= nmin}


def pick_reason(lg, keys, cfg=None):
    """ลีกนี้เข้าเกณฑ์ไหม -> "big" / "hist" / "add" / None (คำที่ไม่เอาชนะทุกอย่าง)"""
    cfg = cfg or {}
    low = str(lg or "").lower()
    if any(w and w in low for w in cfg.get("block") or []):
        return None
    k = lg_key(lg)
    if k in _BIG_KEYS and not any(_YOUTH.match(w) for w in k):
        return "big"
    if k in (keys or ()):
        return "hist"
    if any(w and w in low for w in cfg.get("add") or []):
        return "add"
    return None


def auto_pick(data_dir, key, cfg, now=None):
    """เลือกคู่ที่จะเตะภายใน AA_PICK_AHEAD จากลีกที่เข้าเกณฑ์ -> คิว (เพดานวันเดียวกับที่ติ๊กเอง) -> (เพิ่ม, เกินเพดาน, ที่เข้าเกณฑ์)"""
    now = now or _now()
    items, _ = choices(key, now, data_dir)
    keys = set(map(tuple, cfg.get("keys") or ()))
    cand = []
    for it in items:
        ko = _pt(it.get("ko"))
        if not ko or (ko - now).total_seconds() / 60 > AA_PICK_AHEAD:
            continue
        why = pick_reason(it.get("lg"), keys, cfg)
        if not why or (it.get("nb") is not None and it["nb"] < AA_MIN_BOOKS):
            continue
        cand.append(dict(it, auto=why))
    cand.sort(key=lambda x: (x["auto"] != "big", x["ko"]))
    added, over = add(data_dir, cand, now)
    return added, over, len(cand)


def day_count(d, dy):
    return sum(1 for it in d["q"].values() if _pt(it.get("ko")) and day_of(_pt(it["ko"])) == dy)


# ---------------------------------------------------------------- สำเนาใน state (กันไฟล์หายหลังรีบูต)
def mirror(state, data_dir):
    """คิวที่ยังไม่เสร็จ -> state["api_auto_q"] · คืน True ถ้าเปลี่ยน (ต้อง save)"""
    d = load(data_dir)
    snap = {k: {x: v[x] for x in v if x not in ("err",)} for k, v in d["q"].items() if v.get("st") in ("wait", "run", "err")}
    if snap != (state.get("api_auto_q") or {}):
        state["api_auto_q"] = snap
        return True
    return False


def restore(state, data_dir, now=None):
    """ไฟล์ไม่มีคู่ไหนที่อยู่ใน state และยังไม่เตะ -> เติมกลับ (สถานะ run -> wait เพราะเธรดเดิมตายไปแล้ว)"""
    now = now or _now()
    n = 0
    with _LOCK:
        d = load(data_dir)
        for k, v in (state.get("api_auto_q") or {}).items():
            ko = _pt(v.get("ko"))
            if k not in d["q"] and ko and ko > now:
                d["q"][k] = dict(v, st="wait" if v.get("st") == "run" else v.get("st"))
                n += 1
        if n:
            save(data_dir, d)
    return n


# ---------------------------------------------------------------- รายการให้เลือก
def use_af():
    """ตารางแข่ง/ข้อมูลทีมจาก API-Football (24 ธ.ค. 2026 · ตามแหล่งราคา apiodds.PX_SRC)"""
    import apiodds as AO
    return getattr(AO, "PX_SRC", "isp") == "af"


def choices(key, now=None, data_dir=None):
    """คู่ที่ยังไม่เตะภายใน AA_LIST_H ชม. จากตารางแข่ง (แคชร่วมกับตัวเก็บราคา) + จำนวนเจ้าที่มีราคา (ถ้ามีราคาชุดล่าสุด)
    -> (รายการ, เวลาราคาชุดล่าสุดหรือ None) · แหล่ง API-Football: ตารางแข่งที่ตัวเก็บราคาดึงไว้ (api_odds.json afsx · ไม่เรียกเพิ่ม)"""
    import apiodds as AO
    import livescore as LS
    now = now or _now()
    days = sorted({day_of(now + timedelta(minutes=AA_LATE)), day_of(now + timedelta(hours=AA_LIST_H))})
    seen, out = set(), []
    if use_af() and data_dir:
        import afodds as AFO
        with AO._LOCK:
            db = AO.load(data_dir)
        for m in AFO.sched(db, {}).values():
            ko = LS.kick(m)
            if m.get("status") not in (0, None) or not ko:
                continue
            if now + timedelta(minutes=AA_LATE) < ko <= now + timedelta(hours=AA_LIST_H):
                out.append(item_of_af(m))
        days = []
    for dy in days:
        for m in LS.fetch_day(dy, key, AO.AO_SCHED_TTL):
            ko = LS.kick(m)
            mid = str(m.get("matchId"))
            if mid in seen or not ko or m.get("status") not in (0, None):
                continue
            if not (now + timedelta(minutes=AA_LATE) < ko <= now + timedelta(hours=AA_LIST_H)):
                continue
            seen.add(mid)
            out.append(item_of(m))
    ls_ = getattr(AO, "LAST_SNAPS", None) or {}
    snaps = ls_.get("snaps") or {}
    for it in out:
        s = snaps.get(it["mid"]) or {}
        it["nb"] = len(s.get("hdp") or []) if snaps else None
        it["nbo"] = len(s.get("ou") or []) if snaps else None
    out.sort(key=lambda x: (x["ko"], x["lg"], x["home"]))
    return out, ls_.get("at")


# ---------------------------------------------------------------- สร้างข้อมูลแมตช์จาก API
def _form(views, n=5):
    v = [x for x in views if x][:n]
    if not v:
        return None
    w = sum(x["res"] == "W" for x in v)
    return {"seq": "".join(x["res"] for x in v), "gf": sum(x["gf"] for x in v), "ga": sum(x["ga"] for x in v),
            "games": len(v), "win_rate": round(100.0 * w / len(v), 1)}


def _wdl(views):
    v = [x for x in views if x][:5]
    if len(v) < 5:
        return None
    return {"w": sum(x["res"] == "W" for x in v), "d": sum(x["res"] == "D" for x in v), "l": sum(x["res"] == "L" for x in v)}


def team_data(raw, hid, aid):
    """data ของ analysis -> ฟอร์ม 5 นัด, ฟอร์มเหย้า/เยือน 5 นัด, สถิติประตูเหย้า/เยือน (≤10 นัด), H2H
    raw = ana ของ API-Football (afdata.analysis · มี "src": "af") ก็ได้"""
    import apiteam as AT
    d = raw[0] if isinstance(raw, list) and raw else raw
    if not isinstance(d, dict):
        return {}
    if d.get("src") == "af":
        hv, av = list(d.get("home") or []), list(d.get("away") or [])
        h2r = [{"home": r["home"], "away": r["away"], "hid": r.get("hid"), "ft": r["ft"], "t": r["t"]} for r in d.get("h2h") or []]
    else:
        hv = [AT.team_view(AT.row(s), hid) for s in (d.get("homeLastMatches") or [])]
        av = [AT.team_view(AT.row(s), aid) for s in (d.get("awayLastMatches") or [])]
        h2r = [AT.row(s) for s in d.get("headToHead") or []]
    hv, av = [x for x in hv if x], [x for x in av if x]
    out = {"form": {}}
    if _form(hv):
        out["form"]["home"] = _form(hv)
    if _form(av):
        out["form"]["away"] = _form(av)
    hh, aa = [x for x in hv if x["ha"] == "H"], [x for x in av if x["ha"] == "A"]
    if _wdl(hh):
        out["home_form_home"] = _wdl(hh)
    if _wdl(aa):
        out["away_form_away"] = _wdl(aa)
    hh10, aa10 = hh[:10], aa[:10]
    if len(hh10) >= 5 and len(aa10) >= 5:
        out["stats"] = {"home_gf": round(sum(x["gf"] for x in hh10) / len(hh10), 3),
                        "home_ga": round(sum(x["ga"] for x in hh10) / len(hh10), 3),
                        "away_gf": round(sum(x["gf"] for x in aa10) / len(aa10), 3),
                        "away_ga": round(sum(x["ga"] for x in aa10) / len(aa10), 3),
                        "venue": True, "games_home": len(hh10), "games_away": len(aa10)}
    h2h = []
    for r in h2r:
        if not r or None in r["ft"]:
            continue
        h2h.append({"home_team": r["home"], "away_team": r["away"], "hg": r["ft"][0], "ag": r["ft"][1],
                    "home_is_current_home": str(r["hid"]) == str(hid), "date": r["t"]})
        if len(h2h) >= 5:
            break
    out["h2h"] = h2h
    return out


def build_m(it, snap, raw=None):
    """รายการในคิว + ราคา (snapshot ของ apiodds) + analysis -> m แบบเดียวกับที่อ่านจากรูป"""
    import apipar as PAR
    m = {"league": it.get("lg") or "", "home": it["home"], "away": it["away"], "ah_left_team": it["home"],
         "rank": {k: v for k, v in (("home", it.get("hr")), ("away", it.get("ar"))) if v},
         "league_size": None, "team_value": {},
         "context": {"type": "cup" if it.get("cup") else "league", "derby": False, "high_volatility": False,
                     "high_scoring_league": False, "cup_group_stage": False, "knockout": False, "desperation": None,
                     "late_goal_tendency": False, "high_draw_league": False, "continental_cup": False},
         "books": PAR.books_from_snap(snap), "form": {}, "h2h": []}
    rk = (raw or {}).get("rank") if isinstance(raw, dict) else None
    if rk:                                             # อันดับจาก standings ของ API-Football
        m["rank"] = dict(rk)
    if raw is not None:
        td = team_data(raw, it.get("hid"), it.get("aid"))
        for k in ("form", "h2h", "stats", "home_form_home", "away_form_away"):
            if td.get(k):
                m[k] = td[k]
    return m


# ---------------------------------------------------------------- วิเคราะห์หนึ่งคู่ (รันในเธรดเบื้องหลัง)
def _snaps(key, now, mid=None, data_dir=None):
    import apiodds as AO
    if getattr(AO, "PX_SRC", "isp") == "af" and mid and data_dir:   # ราคา API-Football (afodds · 23 ธ.ค. 2026)
        import afodds as AFO
        s, t = AFO.snap_for(data_dir, mid, AFO.key(), now, AA_SNAP_AGE)
        return {str(mid): s}, t or now
    ls_ = getattr(AO, "LAST_SNAPS", None) or {}
    t = ls_.get("at")
    if t and ls_.get("snaps") and (now - t).total_seconds() <= AA_SNAP_AGE * 60:
        return ls_["snaps"], t
    snaps = AO.parse(AO.fetch_odds(key))
    AO.LAST_SNAPS = {"at": now, "snaps": snaps}
    return snaps, now


def _analysis(mid, key):
    import livescore as LS
    d = LS._get_paced(ISP + "analysis?" + urllib.parse.urlencode({"api_key": key, "matchId": mid}), "analysis")
    if not (isinstance(d, dict) and d.get("code") in (None, 0)):
        raise LS.LSError("analysis: " + (str(d.get("message") or "")[:80] if isinstance(d, dict) else "รูปแบบไม่ถูกต้อง"))
    return d.get("data")


def research(m, opts):
    """ค้นบริบท (+ข่าวทีมถ้าเปิดไว้) แบบเดียวกับ app.run_research -> ข้อความผิดพลาด หรือ None"""
    import football_quant_v58 as q
    err = None
    try:
        with q.gem_tag("⚡ วิเคราะห์อัตโนมัติ: บริบท"):
            r, srcs, qs = q.research_context(m.get("home"), m.get("away"), m.get("league"), opts["model_ctx"], opts["api_key"])
        q.apply_research(m, r, srcs, qs)
    except SystemExit as e:
        err = str(e.code)
    except Exception as e:  # noqa
        err = f"{type(e).__name__}: {str(e)[:150]}"
    if opts.get("team_news"):
        try:
            with q.gem_tag("⚡ วิเคราะห์อัตโนมัติ: ข่าวทีม"):
                r2, srcs2, qs2 = q.research_team_news(m.get("home"), m.get("away"), m.get("league"), opts["model_ctx"], opts["api_key"])
            q.apply_team_news(m, r2, srcs2, qs2)
        except SystemExit as e:
            m["team_news"] = {"error": str(e.code)}
        except Exception as e:  # noqa
            m["team_news"] = {"error": f"{type(e).__name__}: {str(e)[:150]}"}
    return err


def analyse(data_dir, it, snap, raw, opts, now, snap_at=None):
    """m จาก API -> ค้นบริบท -> วิเคราะห์ -> บันทึกระเบียน -> rid"""
    import apiodds as AO
    import apiteam as AT
    import football_quant_v58 as q
    m = build_m(it, snap, raw)
    bg = q.gem_job_ok("ctx")                                   # ⏸️ พัก AI หรือปิด 🤖 งาน AI เบื้องหลัง -> ไม่ค้นบริบท (ไม่เรียก Gemini)
    rerr = (research(m, opts) if opts.get("research", True) and bg
            else (None if bg else "⏸️ ปิดงาน AI อยู่ · ไม่ได้ค้นบริบท/ข่าวทีม"))
    rs = m.setdefault("research", {}) if m.get("research") else None
    if rs is not None:
        rs["kickoff_th"] = it["ko"]                    # เวลาเตะจาก API ตรงกว่าที่ค้นได้
    else:
        m["research"] = {"kickoff_th": it["ko"]}
    m["id"] = q.slug(f"{m['home']}-vs-{m['away']}-{q.now_th('%Y%m%d-%H%M')}")
    m["research_status"] = (("ok" if rs is not None else "missing") if rerr is None else f"error: {str(rerr)[:120]}")
    m["src"] = "api"
    m, warns = q.validate_match(m)
    store = q.Store(data_dir)
    f, contribs, pick = q.analyze_match(m, store)
    crit = ["ร้ายแรง: " + x for x in (m.get("critical") or [])]
    fit_w = q.price_fit_warn(f)
    rid, ok = q.record_prediction(store, m, f, contribs, pick, crit + ([fit_w] if fit_w else []) + warns)
    if not ok:
        raise RuntimeError("บันทึกระเบียนไม่ได้ (รหัสซ้ำ)")
    rec = next(r for r in store.history if r["id"] == rid)
    rec["src"] = "api"
    rec["ls"] = {"mid": it["mid"], "hid": it.get("hid"), "aid": it.get("aid"), "at": _fmt(now)}
    rec["api_auto"] = {"ver": AA_VER, "mid": it["mid"], "ko": it["ko"], "at": _fmt(now),
                       "snap_at": _fmt(snap_at) if snap_at else None,
                       "nb": len(snap.get("hdp") or []), "nbo": len(snap.get("ou") or []), "team": raw is not None}
    if raw is not None:
        try:
            rec["api_team"] = {"ver": AT.AT_VER, "err": [], "mid": it["mid"], "hid": it.get("hid"), "aid": it.get("aid"),
                               "name": f'{it["home"]} v {it["away"]}',
                               "ana": (raw if isinstance(raw, dict) and raw.get("src") == "af"
                                       else AT.parse_analysis(raw, it.get("hid"), it.get("aid"))), "ana_at": _fmt(now)}
            if isinstance(raw, dict) and raw.get("src") == "af":
                rec["api_team"].update(src="af", lgid=it.get("lgid"), season=it.get("season"))
                if raw.get("ctx"):
                    rec["af_ctx"] = dict(raw["ctx"], at=_fmt(now))
        except Exception:  # noqa
            pass
    store.save()
    with AO._LOCK:                                      # ตัวเก็บราคาปิดรู้จักคู่นี้ทันที (ไม่ต้องจับคู่ชื่อ)
        db = AO.load(data_dir)
        db["map"][rid] = {"mid": it["mid"], "ko": it["ko"], "lg": it.get("lgid") or "", "name": f'{it["home"]} v {it["away"]}'}
        sa = _fmt(snap_at or now)                       # ราคาที่ใช้วิเคราะห์ = ราคาชุดแรก/ตอนวิเคราะห์ -> เธรดราคาไม่ต้องดึงเพิ่มให้คู่นี้
        db["odds"].setdefault(rid, {"first": sa, "ana": dict(snap, at=sa), "last": dict(snap, at=sa)})
        AO.save(data_dir, db)
    return rid


def due(it, now):
    """ถึงเวลาวิเคราะห์คู่นี้ไหม -> "go" / "wait" / "late" """
    ko = _pt(it.get("ko"))
    if not ko:
        return "late"
    mins = (ko - now).total_seconds() / 60
    if mins < AA_LATE:
        return "late"
    if mins > AA_WIN[1]:
        return "wait"
    t0 = _pt(it.get("try"))
    if t0 and (now - t0).total_seconds() < AA_RETRY * 60:
        return "wait"
    return "go"


def step(data_dir, key, opts, now=None):
    """หนึ่งรอบ: วิเคราะห์คู่ที่ถึงเวลา (ทีละคู่ เรียงเวลาเตะ) -> จำนวนที่วิเคราะห์เสร็จ"""
    import livescore as LS
    now = now or _now()
    with _LOCK:
        d = load(data_dir)
    if d.get("paused"):
        return 0
    todo = []
    for mid, it in d["q"].items():
        if it.get("st") not in ("wait", "err"):
            continue
        s = due(it, now)
        if s == "late":
            _upd(data_dir, mid, st="late", at=_fmt(now),
                 err=it.get("err") or f"ไม่ทันวิเคราะห์ (เหลือไม่ถึง {AA_LATE} นาทีก่อนเตะ)")
        elif s == "go":
            todo.append(it)
    done = 0
    for it in sorted(todo, key=lambda x: x["ko"]):
        now = _now()
        if due(it, now) != "go":
            continue
        af_it = str(it["mid"]).startswith("af")
        if not af_it and LS.calls_today() >= LS.cap(AA_STOP):
            _upd(data_dir, it["mid"], st="err", err=f"โควตา API วันนี้ใกล้หมด ({LS.calls_today()}/{LS.day_limit()}) · รอรอบถัดไป",
                 **{"try": _fmt(now)})
            break
        if not (opts or {}).get("api_key"):
            _upd(data_dir, it["mid"], st="err", err="ยังไม่ได้ตั้งค่า GEMINI_API_KEY (เปิดแอปด้วยบัญชีแอดมินหนึ่งครั้ง)", **{"try": _fmt(now)})
            continue
        _upd(data_dir, it["mid"], st="run", at=_fmt(now), err=None)
        try:
            snaps, sat = _snaps(key, now, it["mid"], data_dir)
            snap = snaps.get(it["mid"]) or {}
            if len(snap.get("hdp") or []) < AA_MIN_BOOKS:
                _upd(data_dir, it["mid"], st="err", err=f"ยังมีราคาแฮนดิแคปไม่ถึง {AA_MIN_BOOKS} เจ้า · ลองใหม่ทุก {AA_RETRY} นาที",
                     **{"try": _fmt(now)})
                continue
            try:
                if af_it:                              # API-Football: ฟอร์ม/H2H/อันดับ (afdata · 24 ธ.ค. 2026)
                    import afdata as AD
                    import afodds as AFO
                    raw, _e = AD.analysis(it, AFO.key())
                    if isinstance(raw, dict):
                        try:                           # 😴 วันพัก/ตัวเจ็บ (24 ธ.ค. 2026)
                            raw["ctx"] = AD.match_ctx(it, raw, AFO.key())
                        except Exception:  # noqa
                            pass
                else:
                    raw = _analysis(it["mid"], key)
            except Exception:  # noqa  (ฟอร์ม/H2H เป็นส่วนเสริม ราคาสำคัญกว่า)
                raw = None
            rid = analyse(data_dir, it, snap, raw, opts, _now(), sat)
            _upd(data_dir, it["mid"], st="done", rid=rid, at=_fmt(_now()), err=None)
            done += 1
        except Exception as e:  # noqa
            _upd(data_dir, it["mid"], st="err", err=f"{type(e).__name__}: {str(e)[:160]}", **{"try": _fmt(now)})
    with _LOCK:                                         # ล้างคิวเก่า
        d = load(data_dir)
        lim = _fmt(now - timedelta(days=AA_KEEP))
        old = [k for k, v in d["q"].items() if (v.get("ko") or "") < lim]
        g = d.get("gone") or {}
        og = [k for k, v in g.items() if (v.get("ko") or "") < lim]
        if old or og:
            for k in old:
                d["q"].pop(k)
            for k in og:
                g.pop(k)
            save(data_dir, d)
    return done


def _loop(data_dir, ver):
    while True:
        mod = sys.modules.get("apiauto")
        if mod is None or getattr(mod, "AA_VER", None) != ver:
            return
        key, opts = mod.STATUS.get("_key"), mod.STATUS.get("_opts")
        if key:
            cfg = mod.STATUS.get("_auto") or {}
            lp = mod.STATUS.get("pick_t") or 0
            if cfg.get("on") and time.time() - lp >= AA_PICK_GAP * 60 and not mod.paused(data_dir):   # หยุดคิว = หยุดเลือกคู่ด้วย (ปิดโหมดการ์ด 25 ธ.ค. 2026)
                mod.STATUS["pick_t"] = time.time()
                try:
                    a, o, nc = mod.auto_pick(data_dir, key, cfg)
                    mod.STATUS["pick"] = {"at": _fmt(mod._now()), "added": a, "over": len(o), "cand": nc, "err": None}
                except Exception as e:  # noqa
                    mod.STATUS["pick"] = {"at": _fmt(mod._now()), "err": f"{type(e).__name__}: {str(e)[:160]}"}
            try:
                n = mod.step(data_dir, key, opts)
                mod.STATUS.update(state="ทำงานอยู่", err=None, **({"at": _fmt(mod._now()), "last_n": n} if n else {}))
            except Exception as e:  # noqa
                mod.STATUS.update(state="ผิดพลาด", at=_fmt(mod._now()), err=f"{type(e).__name__}: {str(e)[:160]}")
        time.sleep(AA_TICK)


def ensure(data_dir, key, opts=None, auto=None):
    """เริ่มเธรด (ครั้งเดียวต่อเซิร์ฟเวอร์) · อัปเดต key ค่าตั้ง Gemini และค่าเลือกคู่อัตโนมัติ ทุกครั้งที่เรียก"""
    if not key and use_af():                            # ไม่มี key iSports ก็ทำงานได้ (ตาราง/ราคา/ข้อมูลทีมจาก API-Football)
        key = "-"
    if not key:
        return
    STATUS["_key"] = key
    if auto is not None:
        STATUS["_auto"] = auto
    if opts and opts.get("api_key"):
        STATUS["_opts"] = {k: opts.get(k) for k in ("api_key", "model_ctx", "team_news")}
    name = f"{_THREAD_NAME}-{AA_VER}"
    if any(t.name == name and t.is_alive() for t in threading.enumerate()):
        return
    threading.Thread(target=_loop, args=(data_dir, AA_VER), name=name, daemon=True).start()


_LOADED_AT = time.time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

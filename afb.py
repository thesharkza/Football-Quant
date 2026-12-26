"""API-Football เป็นแหล่งสำรองเมื่อ iSports ใช้ไม่ได้ (23 ธ.ค. 2026 · เจ้าของสั่ง "ถ้าไม่ได้จริง ๆ ให้ไปใช้ API-Football")

โควตา API-Football ของตัวเอง (เจ้าของซื้อแผน 7,500 ครั้ง/วัน 23 ธ.ค. 2026 · เดิมแผนฟรี 100) · key จาก Secrets APIFOOTBALL_KEY (aiauto.STATUS["_af"] · ไม่บันทึกที่ไหน)
นับครั้งในไฟล์ af_fb.json · งานในไฟล์นี้รวมกันไม่เกิน AFB_DAY ครั้ง/วัน (teammap ใช้ของตัวเองอีกไม่เกิน TM_AF_*)

1) สกอร์สำรองให้บันทึกผลอัตโนมัติ (autosettle.step เรียก score_rows)
   · คู่ที่รอผล รู้รหัสคู่ iSports · เตะแล้ว ≥ AFB_AFTER นาที (≤ autosettle.AS_WIN_H ชม.) · ตารางแข่ง iSports ในแคชยังไม่บอกว่าจบ
   · และ iSports ใช้ไม่ได้ (ทุก key หมด) หรือเตะไปแล้ว ≥ AFB_LATE นาที
   · หา fixture ของ API-Football จากตารางจับคู่ทีม 🔗 (teammap): นัดที่จับคู่แล้ว (pairs) หรือรหัสทีมทั้งสองฝั่ง + เวลาเตะ ±10 นาที
     ไม่จับจากชื่อ · ทีมเหย้า/เยือนกลับด้านกับรหัสทีมที่รู้ = ข้าม
   · fixtures?ids= (ครั้งละ ≤ 20 คู่) ทุก ≥ AFB_GAP นาที · จบ (FT) = สกอร์ 90 นาที score.fulltime · ต่อเวลา/จุดโทษ (AET/PEN) = ข้าม
2) ข้อมูลทีมสำรองให้ AI (apiteam.fetch): iSports ล้มเหลว -> ผู้เล่นเจ็บ/แบน + ตัวจริง (ภายใน 90 นาทีก่อนเตะ) จาก API-Football
3) 🧪 ทดสอบความถี่ราคา + 🚚 เกณฑ์ย้ายแหล่งราคา (odds_step / migrate_check ในเธรดของไฟล์นี้ · ดูรายละเอียดใน CLAUDE.md)
   (เดิม: odds_step จากเธรด aiauto): คู่ของเราที่จะเตะใน AFO_AHEAD ชม. (ใกล้เตะก่อน)
   ดึง odds?fixture= ทุก AFO_GAP นาที (≤ AFO_DAY ครั้ง/วัน) เก็บเวลาอัปเดตของ API + เรต/น้ำหลัก Pinnacle/Bet365/ค่ากลาง
   เทียบกับราคา iSports รอบเดียวกัน (apiodds.LAST_SNAPS) -> ดูว่าราคาเปลี่ยนถี่พอใช้กับระบบราคาไหม · ดูอย่างเดียว ไม่นับเป็นระบบ
"""
import json
import os
import statistics as _st
import sys
import time
from datetime import datetime, timedelta

import football_quant_v58 as q

AFB_FILE = "af_fb.json"
AFB_VER = 3                      # เธรดของไฟล์นี้ (เปลี่ยนเมื่อแก้ลูป)
AFB_TICK = 30                    # วินาทีต่อรอบ
AFB_DAY = 5000                   # ครั้ง/วัน รวมทุกงานในไฟล์นี้ (แผน 7,500/วัน · 23 ธ.ค. 2026 · เดิม 45 ตอนแผนฟรี)
AFB_AFTER = 130                  # นาทีหลังเตะ
AFB_LATE = 180                   # นาทีหลังเตะ: iSports ยังไม่ให้ผล -> ใช้ API-Football แม้ iSports ยังไม่หมด
AFB_GAP = 20                     # นาทีระหว่างการดึงสกอร์
AFB_IDS = 20                     # fixtures?ids= รับได้ครั้งละ 20
AFO_GAP_OUR = 10                 # นาทีระหว่างรอบ: คู่ของเรา (เกิน 60 นาทีก่อนเตะ)
AFO_GAP = 5                      # คู่ของเรา ≤ 60 นาทีก่อนเตะ
AFO_GAP_OTHER = 30               # นัดอื่นที่จับคู่ทีมแล้ว
AFO_GAP_CLOSE = 5                # ทุกคู่ ≤ AFO_CLOSE นาทีก่อนเตะ (เก็บราคาปิด)
AFO_DAY = 0                      # ปิดแล้ว (23 ธ.ค. 2026): เจ้าของสั่งย้ายราคาไป API-Football ทันที -> เทียบกับ iSports ไม่ได้แล้ว (LAST_SNAPS = ราคา API-Football เอง) · เดิม 4000
AFO_STEP = 15                    # ครั้งต่อรอบเธรด
AFO_UPDS = 80                    # เวลาอัปเดตที่เก็บต่อคู่
AFO_DONE_KEEP = 600              # แถวย่อของคู่ที่จบแล้ว
# เกณฑ์ย้ายแหล่งราคา (ตั้ง 23 ธ.ค. 2026 ก่อนมีผล · ห้ามเปลี่ยนภายหลัง)
AFM_FROM = "2026-12-24 00:00"    # นับคู่ที่เตะตั้งแต่เวลานี้ (ไทย)
AFM_NEED = 30
AFM_CAPTURE = 0.80
AFM_LINE = 0.90
AFM_WDIFF = 0.03
AFM_GAP = 15
AFM_PIN = 0.80
AFO_AHEAD = 6                    # ชม.
AFO_CLOSE = 15                   # นาทีก่อนเตะ: รอบสุดท้ายในช่วงนี้ = ราคาปิด
FT_OK = ("FT",)                  # จบใน 90 นาที (AET/PEN = ข้าม เพราะต้องใช้สกอร์ 90 นาที)


def _now():
    return datetime.strptime(q.now_th("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M")


def load(data_dir):
    try:
        with open(os.path.join(data_dir, AFB_FILE), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    for k in ("day", "fx", "odds"):
        d.setdefault(k, {})
    if not isinstance(d.get("done"), list):
        d["done"] = []
    if any("s" in o for o in d["odds"].values()):       # รูปแบบเก่า (เก็บทุกรอบ) -> เริ่มใหม่
        d["odds"] = {}
    return d


def save(data_dir, d):
    p = os.path.join(data_dir, AFB_FILE)
    tmp = q.tmp_name(p)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, p)


def af_key():
    try:
        import apifootball as AF
        if AF.AF_OFF:
            return None
        if STATUS.get("_key"):
            return STATUS["_key"]
        import aiauto as AIA
        return AIA.STATUS.get("_af")
    except Exception:  # noqa
        return None


def used(d, now):
    return d["day"].get(now.strftime("%Y-%m-%d"), 0)


def _bump(d, now):
    k = now.strftime("%Y-%m-%d")
    d["day"][k] = d["day"].get(k, 0) + 1
    for x in [x for x in d["day"] if x < (now - timedelta(days=7)).strftime("%Y-%m-%d")]:
        d["day"].pop(x, None)


def _get(d, now, path, params, key):
    """เรียก API-Football (นับโควตา) -> (resp dict, err)"""
    import apifootball as AF
    if used(d, now) >= AFB_DAY:
        return None, "ครบโควตาสำรองวันนี้"
    _bump(d, now)
    return AF._get(path, params, key)


# ----------------------------------------------------------------------------- จับคู่ fixture
def fid_of(rec, tm=None, data_dir=None):
    """รหัส fixture ของ API-Football ของระเบียนนี้ (จากตารางจับคู่ทีม) -> (fid, ทิศทางตรวจได้ไหม) หรือ (None, None)"""
    import rank
    import teammap as TM
    tm = tm if tm is not None else TM.load(data_dir)
    mid = str((rec.get("api_auto") or {}).get("mid") or (rec.get("ls") or {}).get("mid") or "")
    if mid.startswith("af") and mid[2:].isdigit():      # คู่จาก API-Football โดยตรง (24 ธ.ค. 2026)
        return mid[2:], True
    if not mid.isdigit():
        return None, None
    p = (tm.get("pairs") or {}).get(mid)
    if p:
        return p[0], True
    ls = rec.get("ls") or {}
    th, ta = (tm.get("teams") or {}).get(str(ls.get("hid"))), (tm.get("teams") or {}).get(str(ls.get("aid")))
    ko = rank.kickoff(rec)
    if not th or not ta or not th.get("af") or not ta.get("af") or ko is None:
        return None, None
    ts = int((ko - timedelta(hours=7) - datetime(1970, 1, 1)).total_seconds())
    for fx in (tm.get("afx") or {}).values():
        for x in fx:
            if str(x[5]) == str(th["af"]) and str(x[7]) == str(ta["af"]) and abs(int(x[1]) - ts) <= 600:
                return x[0], True
    return None, None


def _flip(rec, x, tm):
    """ทีมเหย้าของ fixture ตรงกับทีมเยือนที่รู้รหัส = กลับด้าน"""
    ls = rec.get("ls") or {}
    th = (tm.get("teams") or {}).get(str(ls.get("hid"))) or {}
    try:
        hid = str(x["teams"]["home"]["id"])
    except (KeyError, TypeError):
        return True
    ta = (tm.get("teams") or {}).get(str(ls.get("aid"))) or {}
    return (th.get("af") is not None and str(th["af"]) != hid) or (ta.get("af") is not None and str(ta["af"]) == hid)


# ----------------------------------------------------------------------------- 1) สกอร์สำรอง
def row_of(x, mid, rec):
    """fixture API-Football -> แถวรูปแบบตาราง iSports (เฉพาะที่ autosettle ใช้) หรือ None"""
    try:
        stt = x["fixture"]["status"]["short"]
        ft, hf = x["score"]["fulltime"], x["score"]["halftime"]
    except (KeyError, TypeError):
        return None
    if stt not in FT_OK or ft.get("home") is None or ft.get("away") is None:
        return None
    ls = rec.get("ls") or {}
    m = {"matchId": int(mid), "status": -1, "homeScore": int(ft["home"]), "awayScore": int(ft["away"]),
         "homeId": ls.get("hid"), "awayId": ls.get("aid"), "_src": "af", "_fid": (x.get("fixture") or {}).get("id")}
    if hf and hf.get("home") is not None and hf.get("away") is not None:
        m["homeHalfScore"], m["awayHalfScore"] = int(hf["home"]), int(hf["away"])
    else:
        m["_noht"] = True                               # ไม่มีสกอร์ครึ่งแรก -> ไม่ใส่ (กันได้ 0-0 ปลอม)
    return m


def need_score(history, now, isp_rows):
    """[(rec, mid)] ที่ควรลองสกอร์จาก API-Football"""
    import autosettle as ASET
    import livescore as LS
    import rank
    out_ = bool(LS.quota_out())
    out = []
    for r in history:
        if r.get("status") != "pending":
            continue
        mid = ASET.mid_of(r)
        if not mid or mid.startswith("af"):            # คู่ API-Football ได้ผลจากตาราง afodds แล้ว
            continue
        m = isp_rows.get(mid)
        if m and LS.finished(m):
            continue
        ko = rank.kickoff(r)
        if ko is None:
            continue
        mins = (now - ko).total_seconds() / 60
        if mins < AFB_AFTER or mins > ASET.AS_WIN_H * 60:
            continue
        if out_ or mins >= AFB_LATE:
            out.append((r, mid))
    return out


def score_rows(data_dir, history, now, isp_rows, key=None):
    """-> {mid: แถวรูปแบบ iSports} ของคู่ที่ API-Football บอกว่าจบแล้ว (ใช้แคช fixture ในไฟล์ · ดึงใหม่ไม่บ่อยกว่า AFB_GAP)"""
    import teammap as TM
    key = key or af_key()
    todo = need_score(history, now, isp_rows)
    if not todo or not key:
        return {}
    tm = TM.load(data_dir)
    d = load(data_dir)
    want = {}
    for r, mid in todo:
        fid, _ok = fid_of(r, tm)
        if fid:
            want[str(fid)] = (r, mid)
    if not want:
        return {}
    t = now.strftime("%Y-%m-%d %H:%M")
    stale = [f for f in want if not (d["fx"].get(f) or {}).get("fin")
             and (not d["fx"].get(f) or (now - datetime.strptime(d["fx"][f]["at"], "%Y-%m-%d %H:%M")).total_seconds() >= AFB_GAP * 60)]
    for i in range(0, len(stale), AFB_IDS):
        part = stale[i:i + AFB_IDS]
        resp, err = _get(d, now, "/fixtures", {"ids": "-".join(part)}, key)
        if err or not isinstance(resp, dict):
            d["err"] = f"{t} สกอร์: {err or 'ไม่มีข้อมูล'}"
            break
        for x in resp.get("response") or []:
            f = str((x.get("fixture") or {}).get("id"))
            if f in want:
                d["fx"][f] = {"at": t, "x": {k: x.get(k) for k in ("fixture", "teams", "score")},
                              "fin": (((x.get("fixture") or {}).get("status") or {}).get("short") in ("FT", "AET", "PEN", "PST", "CANC", "ABD", "AWD", "WO"))}
        for f in part:
            d["fx"].setdefault(f, {"at": t})["at"] = t
    lim = (now - timedelta(days=3)).strftime("%Y-%m-%d")
    for f in [f for f, v in d["fx"].items() if v.get("at", "") < lim]:
        d["fx"].pop(f, None)
    save(data_dir, d)
    out = {}
    for f, (r, mid) in want.items():
        x = (d["fx"].get(f) or {}).get("x")
        if not x or _flip(r, x, tm):
            continue
        m = row_of(x, mid, r)
        if m:
            out[mid] = m
    return out


# ----------------------------------------------------------------------------- 2) ข้อมูลทีมสำรองให้ AI
def team_fallback(rec, data_dir, now, ko, key=None):
    """ผู้เล่นเจ็บ/แบน + ตัวจริง (≤ 90 นาทีก่อนเตะ) จาก API-Football -> dict หรือ None (ใส่ rec["api_team"]["af"])"""
    import apiteam as AT
    key = key or af_key()
    if not key or data_dir is None:
        return None
    fid, _ok = fid_of(rec, data_dir=data_dir)
    if not fid:
        return None
    d = load(data_dir)
    out = dict(((rec.get("api_team") or {}).get("af")) or {})
    out["fid"] = fid
    if "inj" not in out:
        resp, err = _get(d, now, "/injuries", {"fixture": fid}, key)
        if not err and isinstance(resp, dict):
            out["inj"] = [f'{(x.get("team") or {}).get("name", "")}: {(x.get("player") or {}).get("name", "")} '
                          f'({(x.get("player") or {}).get("reason") or (x.get("player") or {}).get("type") or ""})'
                          for x in resp.get("response") or []][:40]
    mins = (ko - now).total_seconds() / 60 if ko else None
    if not out.get("lu") and mins is not None and mins <= AT.AT_LU_WIN:
        resp, err = _get(d, now, "/fixtures/lineups", {"fixture": fid}, key)
        if not err and isinstance(resp, dict):
            lu = {}
            for x in resp.get("response") or []:
                nm = str((x.get("team") or {}).get("name") or "")
                lu[nm] = {"f": x.get("formation") or "",
                          "xi": [f'{(p.get("player") or {}).get("number", "")} {(p.get("player") or {}).get("name", "")}'.strip()
                                 for p in x.get("startXI") or []]}
            if lu:
                out["lu"] = lu
    out["at"] = now.strftime("%Y-%m-%d %H:%M")
    save(data_dir, d)
    return out


def context_lines(af):
    """ข้อความส่งให้ AI จากข้อมูลสำรอง API-Football"""
    if not af:
        return []
    out = ['แหล่งสำรอง: API-Football (iSports ใช้ไม่ได้ตอนดึง · ใส่ source ว่า "API-Football")']
    if af.get("inj"):
        out.append("ผู้เล่นเจ็บ/แบน: " + " · ".join(af["inj"]))
    elif "inj" in af:
        out.append("ผู้เล่นเจ็บ/แบน: API-Football ไม่มีรายชื่อ")
    for nm, v in (af.get("lu") or {}).items():
        out.append(f'ตัวจริง {nm} {v.get("f") or ""}: ' + ", ".join(v.get("xi") or []))
    return out


# ----------------------------------------------------------------------------- 3) ทดสอบความถี่ราคา
def _cons(rows):
    """[(เจ้า, เส้น, น้ำ, น้ำ, ...)] -> [เส้นส่วนใหญ่, น้ำกลาง, น้ำกลาง, จำนวนเจ้า] หรือ None"""
    if not rows:
        return None
    by = {}
    for r in rows:
        by.setdefault(round(float(r[1]) * 4) / 4, []).append(r)
    ln = max(by, key=lambda k: len(by[k]))
    xs = by[ln]
    return [ln, round(_st.median(float(r[2]) for r in xs), 3), round(_st.median(float(r[3]) for r in xs), 3), len(xs)]


def _isp_now(mid):
    """ค่ากลาง iSports ล่าสุด (apiodds.LAST_SNAPS) -> {"at", "hdp": [...], "ou": [...]} หรือ None"""
    try:
        import apiodds as AO
        ls_ = getattr(AO, "LAST_SNAPS", None) or {}
        sn = ls_.get("snaps") or {}
        s = sn.get(str(mid)) or sn.get(mid)
    except Exception:  # noqa
        s, ls_ = None, {}
    if not s:
        return None
    at = ls_.get("at")
    out = {"at": at.strftime("%Y-%m-%d %H:%M") if hasattr(at, "strftime") else str(at or "")[:16]}
    for k in ("hdp", "ou"):
        c = (AO.summary(s.get(k) or []) or {}).get("close")
        if c:
            out[k] = c
    return out


def _pt(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None


def _upd_min(iso):
    """เวลาอัปเดตของ API (ISO) -> นาทีนับจาก epoch (int) หรือ None"""
    try:
        t = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None
    if t.tzinfo is not None:
        t = t.astimezone(__import__("datetime").timezone.utc).replace(tzinfo=None)
    return int((t - datetime(1970, 1, 1)).total_seconds() // 60)


def _due_gap(our, mins_left):
    """นาทีระหว่างรอบของคู่นี้"""
    if mins_left <= AFO_CLOSE:
        return AFO_GAP_CLOSE
    if our:
        return AFO_GAP if mins_left <= 60 else AFO_GAP_OUR
    return AFO_GAP_OTHER


def odds_due(history, now, tm, d):
    """คู่ที่ถึงรอบดึงราคา -> [(fid, ko, ชื่อ, mid, ของเรา)] ใกล้เตะก่อน
    ของเรา = ระเบียน src="api" ที่รอผล · อื่น ๆ = นัด iSports ที่จับคู่กับ API-Football แล้ว (ตารางจับคู่ทีม 🔗)"""
    import rank
    cand = {}
    for r in history:
        if r.get("src") != "api" or r.get("status") != "pending":
            continue
        ko = rank.kickoff(r)
        if ko is None or not (0 < (ko - now).total_seconds() <= AFO_AHEAD * 3600):
            continue
        fid, _ok = fid_of(r, tm)
        if fid:
            f_ = r.get("features") or {}
            cand[str(fid)] = (ko, f'{f_.get("home", "")} v {f_.get("away", "")}', str((r.get("api_auto") or {}).get("mid") or ""), True)
    afx = {str(x[0]): x for xs in (tm.get("afx") or {}).values() for x in xs}
    for mid, pr in (tm.get("pairs") or {}).items():
        fid = str((pr or [None])[0] or "")
        x = afx.get(fid)
        if not x or fid in cand:
            continue
        ko = datetime(1970, 1, 1) + timedelta(seconds=int(x[1]) + 7 * 3600)
        if 0 < (ko - now).total_seconds() <= AFO_AHEAD * 3600:
            cand[fid] = (ko, f"{x[6]} v {x[8]}", str(mid), False)
    out = []
    for fid, (ko, nm, mid, our) in cand.items():
        o = d["odds"].get(fid) or {}
        last = _pt((o.get("last") or {}).get("t"))
        left = (ko - now).total_seconds() / 60
        if last and (now - last).total_seconds() < _due_gap(our, left) * 60 - 20:
            continue
        out.append((fid, ko, nm, mid, our))
    out.sort(key=lambda x: (not x[4], x[1]))
    return out


def _sample(resp, mid, now):
    import apifootball as AF
    v = AF.odds_view(resp.get("response"))
    smp = {"t": now.strftime("%Y-%m-%d %H:%M"), "upd": (v.get("upd") or "")[:19], "nb": v.get("books")}
    names = {str(b[0]).lower().replace(" ", "") for mk in ("ah", "ou") for b in (v.get(mk) or [])}
    names |= {str(x).lower().replace(" ", "") for x in v.get("sharp") or []}
    smp["has"] = "".join(c for c, k in (("P", "pinnacle"), ("S", "sbobet"), ("B", "bet365")) if k in names)
    for mk in ("ah", "ou"):
        smp[mk] = _cons(v.get(mk) or [])
    smp["isp"] = _isp_now(mid)
    return smp


def odds_step(data_dir, history, now=None, key=None):
    """หนึ่งรอบ (เธรด afb) -> จำนวนครั้งที่ดึง"""
    import teammap as TM
    now = now or _now()
    key = key or af_key()
    if not key:
        return 0
    d = load(data_dir)
    k = "o|" + now.strftime("%Y-%m-%d")
    due = odds_due(history, now, TM.load(data_dir), d)
    n = 0
    for fid, ko, nm, mid, our in due[:AFO_STEP]:
        if d["day"].get(k, 0) >= AFO_DAY or used(d, now) >= AFB_DAY:
            break
        resp, err = _get(d, now, "/odds", {"fixture": fid}, key)
        d["day"][k] = d["day"].get(k, 0) + 1
        n += 1
        o = d["odds"].setdefault(fid, {"name": nm, "ko": ko.strftime("%Y-%m-%d %H:%M"), "mid": mid, "our": our,
                                       "n": 0, "err": 0, "upds": [], "chg": 0})
        o["our"] = o.get("our") or our
        if err or not isinstance(resp, dict) or not (resp.get("response") or []):
            o["err"] = o.get("err", 0) + 1
            o["last_err"] = (err or "ไม่มีราคา")[:80]
            o["last"] = dict(o.get("last") or {}, t=now.strftime("%Y-%m-%d %H:%M"))
            continue
        smp = _sample(resp, mid, now)
        sig = json.dumps([smp.get("ah"), smp.get("ou")])
        if o.get("sig") is not None and sig != o["sig"]:
            o["chg"] = o.get("chg", 0) + 1
        o["sig"] = sig
        o["n"] = o.get("n", 0) + 1
        um = _upd_min(smp.get("upd"))
        if um is not None and um not in o["upds"]:
            o["upds"] = (o["upds"] + [um])[-AFO_UPDS:]
        o["last"] = smp
        if (ko - now).total_seconds() / 60 <= AFO_CLOSE:
            o["close"] = smp
    _finalize(d, now)
    save(data_dir, d)
    return n


def _gaps(upds):
    xs = sorted(upds or [])
    return [b - a for a, b in zip(xs, xs[1:])]


def _close_cmp(o):
    """ราคาปิดของทั้งสองแหล่ง (ดึง ≤ AFO_CLOSE นาทีก่อนเตะทั้งคู่) -> {"ah": (เส้นตรง, น้ำต่าง|None), "ou": ...} หรือ None"""
    c = o.get("close")
    ko = _pt(o.get("ko"))
    if not c or not ko:
        return None
    isp = c.get("isp") or {}
    it = _pt(isp.get("at"))
    if not it or not (0 <= (ko - it).total_seconds() / 60 <= AFO_CLOSE):
        return None
    out = {}
    for mk, ik in (("ah", "hdp"), ("ou", "ou")):
        a_, i_ = c.get(mk), isp.get(ik)
        if a_ and i_:
            same = abs(float(a_[0]) - float(i_[0])) < 1e-6
            out[mk] = (same, round(abs(a_[1] - i_[1]), 3) if same else None)
    return out or None


def _finalize(d, now):
    """คู่ที่เตะไปแล้ว > 30 นาที -> แถวย่อใน d["done"] แล้วลบออกจาก d["odds"]"""
    for fid in list(d["odds"]):
        o = d["odds"][fid]
        ko = _pt(o.get("ko"))
        if not ko or (now - ko).total_seconds() < 1800:
            continue
        g = _gaps(o.get("upds"))
        cc = _close_cmp(o) or {}
        c = o.get("close") or {}
        d["done"].append([fid, o.get("ko"), bool(o.get("our")), o.get("n", 0), len(o.get("upds") or []),
                          _st.median(g) if g else None, o.get("chg", 0), bool(o.get("close")),
                          (cc.get("ah") or (None, None))[0], (cc.get("ou") or (None, None))[0],
                          (cc.get("ah") or (None, None))[1], (cc.get("ou") or (None, None))[1],
                          c.get("has", ""), c.get("nb"), o.get("name", "")[:60]])
        d["odds"].pop(fid)
    if len(d["done"]) > AFO_DONE_KEEP:
        d["done"] = d["done"][-AFO_DONE_KEEP:]


# ----------------------------------------------------------------------------- เกณฑ์ย้ายราคาไป API-Football (ลงทะเบียนก่อนนับ)
def migrate_check(d, history=None):
    """เกณฑ์ย้ายแหล่งราคา iSports -> API-Football (ตั้ง 23 ธ.ค. 2026 ก่อนมีผล · ห้ามเปลี่ยนตัวเลขภายหลัง)
    นับคู่ที่เตะตั้งแต่ AFM_FROM · ตัดสินเมื่อมีราคาปิดทั้งสองแหล่ง ≥ AFM_NEED คู่"""
    rows = [x for x in d.get("done") or [] if str(x[1] or "") >= AFM_FROM]
    ours = [x for x in rows if x[2]]
    both = [x for x in rows if x[8] is not None or x[9] is not None]
    ah = [x[8] for x in both if x[8] is not None]
    ou = [x[9] for x in both if x[9] is not None]
    wd = [w for x in both for w in (x[10], x[11]) if w is not None]
    gp = [x[5] for x in rows if x[5] is not None]
    pin = [("P" in (x[12] or "")) for x in rows if x[7]]
    def pct(xs):
        return (sum(xs) / len(xs)) if xs else None
    items = [
        ("ได้ราคาปิด API-Football ของคู่เรา", pct([x[7] for x in ours]), AFM_CAPTURE, "≥", "pct"),
        ("เรตแฮนดิแคปปิดตรง iSports", pct(ah), AFM_LINE, "≥", "pct"),
        ("เรตสูง/ต่ำปิดตรง iSports", pct(ou), AFM_LINE, "≥", "pct"),
        ("น้ำปิดต่างกัน (ค่ากลาง · เรตเดียวกัน)", _st.median(wd) if wd else None, AFM_WDIFF, "≤", "w"),
        ("ห่างระหว่างอัปเดตราคาของ API (ค่ากลาง)", _st.median(gp) if gp else None, AFM_GAP, "≤", "min"),
        ("มี Pinnacle ตอนราคาปิด", pct(pin), AFM_PIN, "≥", "pct"),
    ]
    res = []
    for nm, v, th, op, kind in items:
        ok = None if v is None else (v >= th if op == "≥" else v <= th)
        res.append({"name": nm, "v": v, "th": th, "op": op, "ok": ok, "kind": kind})
    n = len(both)
    if n < AFM_NEED:
        verdict = f"⏳ เก็บอยู่ {n}/{AFM_NEED} คู่ที่มีราคาปิดทั้งสองแหล่ง"
    elif all(r["ok"] for r in res):
        verdict = "✅ ผ่าน: ย้ายแหล่งราคาไป API-Football ได้ (ระบบ ④–⑬ เริ่มนับใหม่ เกณฑ์เดิม)"
    else:
        verdict = "❌ ไม่ผ่าน: ยังใช้ราคา iSports ต่อ"
    ref = {"rows": len(rows), "ours": len(ours), "sbo": pct([("S" in (x[12] or "")) for x in rows if x[7]]),
           "b365": pct([("B" in (x[12] or "")) for x in rows if x[7]]),
           "books": _st.median([x[13] for x in rows if x[13]]) if any(x[13] for x in rows) else None}
    return {"n": n, "need": AFM_NEED, "items": res, "verdict": verdict, "ref": ref}


def odds_summary(d):
    """ผลทดสอบความถี่ราคา -> (สรุปรวม dict, [แถวต่อคู่ที่ยังไม่เตะ/เพิ่งเตะ + คู่ที่จบแล้วล่าสุด])"""
    rows = []
    for fid, o in sorted(d.get("odds", {}).items(), key=lambda x: x[1].get("ko", "")):
        last = o.get("last") or {}
        g = _gaps(o.get("upds"))
        isp = last.get("isp") or {}
        rows.append({"คู่": o.get("name", ""), "ของเรา": "✓" if o.get("our") else "", "เตะ": o.get("ko", "")[5:], "ดึง": o.get("n", 0),
                     "เวลาอัปเดตต่างกัน": len(o.get("upds") or []), "ราคาเปลี่ยน": o.get("chg", 0),
                     "ห่างระหว่างอัปเดต (นาที)": f"{_st.median(g):.0f}" if g else "—",
                     "อัปเดตล่าสุดของ API": _th(last.get("upd")), "เจ้า": f'{last.get("nb") or "—"} {last.get("has", "")}',
                     "แฮนดิแคป AF | iSports": _cmp_txt(last.get("ah"), isp.get("hdp")),
                     "สูง/ต่ำ AF | iSports": _cmp_txt(last.get("ou"), isp.get("ou")),
                     "ราคาปิด": "✓" if o.get("close") else "", "ผิดพลาด": o.get("err", 0) or ""})
    for x in reversed((d.get("done") or [])[-60:]):
        f = lambda b: "—" if b is None else ("✓" if b else "✗")   # noqa: E731
        rows.append({"คู่": x[14], "ของเรา": "✓" if x[2] else "", "เตะ": str(x[1])[5:], "ดึง": x[3], "เวลาอัปเดตต่างกัน": x[4],
                     "ราคาเปลี่ยน": x[6], "ห่างระหว่างอัปเดต (นาที)": f"{x[5]:.0f}" if x[5] is not None else "—",
                     "อัปเดตล่าสุดของ API": "จบแล้ว", "เจ้า": f'{x[13] or "—"} {x[12] or ""}',
                     "แฮนดิแคป AF | iSports": f"เรตปิด {f(x[8])}" + (f" น้ำต่าง {x[10]:.3f}" if x[10] is not None else ""),
                     "สูง/ต่ำ AF | iSports": f"เรตปิด {f(x[9])}" + (f" น้ำต่าง {x[11]:.3f}" if x[11] is not None else ""),
                     "ราคาปิด": "✓" if x[7] else "", "ผิดพลาด": ""})
    pulls = sum(o.get("n", 0) for o in d.get("odds", {}).values()) + sum(x[3] for x in d.get("done") or [])
    summ = {"open": len(d.get("odds", {})), "done": len(d.get("done") or []), "pulls": pulls,
            "pairs": len(d.get("odds", {})) + len(d.get("done") or [])}
    return summ, rows


def _th(iso):
    """เวลา ISO ของ API-Football (UTC) -> 'MM-DD HH:MM' เวลาไทย"""
    try:
        t = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return ""
    if t.tzinfo is not None:
        t = t.astimezone(__import__("datetime").timezone(timedelta(hours=7))).replace(tzinfo=None)
    return t.strftime("%m-%d %H:%M")


def _cmp_txt(a, i):
    f = lambda x: f"{x[0]:+g} {x[1]:.2f}/{x[2]:.2f} ({x[3]})" if x else "—"   # noqa: E731
    return f"{f(a)} | {f(i)}"


# ----------------------------------------------------------------------------- เธรดของตัวเอง (ไม่รอ Gemini)
STATUS = {}


def set_key(key):
    if key:
        STATUS["_key"] = key


def _loop(data_dir, ver):
    while True:
        mod = sys.modules.get("afb")
        if mod is None or getattr(mod, "AFB_VER", None) != ver:
            return
        key = mod.af_key()
        if key:
            try:
                import teammap as TM
                try:
                    import aiauto as AIA
                    opts = AIA.STATUS.get("_opts")
                    isp_key = AIA.STATUS.get("_key")
                except Exception:  # noqa
                    opts, isp_key = None, None
                tm = TM.step(data_dir, key, opts, isp_key=isp_key)
                if tm:
                    mod.STATUS["tm"] = tm
            except Exception as e:  # noqa
                mod.STATUS["tm_err"] = f"{type(e).__name__}: {str(e)[:120]}"
            try:                                       # ทดสอบราคาปิดอยู่ (AFO_DAY 0) -> ไม่ต้องอ่านประวัติทุก 30 วินาที (24 ธ.ค. 2026 หน้าเว็บช้า)
                n = mod.odds_step(data_dir, q.hist_ro(data_dir), key=key) if getattr(mod, "AFO_DAY", 0) > 0 else 0
                if n:
                    mod.STATUS["afo_at"] = mod._now().strftime("%Y-%m-%d %H:%M")
                    mod.STATUS["afo_n"] = n
                mod.STATUS.pop("afo_err", None)
            except (SystemExit, Exception) as e:  # noqa
                mod.STATUS["afo_err"] = f"{type(e).__name__}: {str(e)[:120]}"
            try:                                       # 📦 คลังย้อนหลัง API-Football (afarch · 26 ธ.ค. 2026)
                import afarch as ARC
                ARC.step(data_dir, key)
            except (SystemExit, Exception) as e:  # noqa
                try:
                    import afarch as ARC
                    ARC.STATUS["err"] = f"{type(e).__name__}: {str(e)[:120]}"
                except Exception:  # noqa
                    pass
        time.sleep(AFB_TICK)


def ensure(data_dir, key=None):
    """เริ่มเธรด (ครั้งเดียวต่อเซิร์ฟเวอร์) · ทุกหน้าโหลดส่ง key ใหม่ (เก็บในหน่วยความจำเท่านั้น)"""
    import threading
    set_key(key)
    name = f"afb-{AFB_VER}"
    if any(t.name == name and t.is_alive() for t in threading.enumerate()):
        return
    threading.Thread(target=_loop, args=(data_dir, AFB_VER), name=name, daemon=True).start()


# ----------------------------------------------------------------------------- สำรองขึ้น state (aiauto.bg_mirror)
def mirror(state, data_dir):
    """ผลทดสอบราคา (ย่อ: คู่ที่ยังไม่จบไม่เก็บรายละเอียด) -> state["af_odds"] · ตัวนับ -> state["af_day"] -> True ถ้าเปลี่ยน"""
    d = load(data_dir)
    if not d["done"] and not d["day"]:
        return False
    new = {"done": d["done"]}
    if new == (state.get("af_odds") or {}) and d["day"] == (state.get("af_day") or {}):
        return False
    state["af_odds"], state["af_day"] = new, d["day"]
    return True


def restore(state, data_dir):
    """หลังรีบูต: เติมผลที่จบแล้ว/ตัวนับจาก state (ไม่เขียนทับ)"""
    d = load(data_dir)
    ch = False
    so = state.get("af_odds") or {}
    have = {x[0] for x in d["done"]}
    add = [x for x in (so.get("done") or []) if isinstance(x, list) and x and x[0] not in have]
    if add:
        d["done"] = sorted(d["done"] + add, key=lambda x: str(x[1]))[-AFO_DONE_KEEP:]
        ch = True
    for k, v in (state.get("af_day") or {}).items():
        if isinstance(v, int) and v > d["day"].get(k, 0):
            d["day"][k] = v
            ch = True
    if ch:
        save(data_dir, d)
    return ch


_LOADED_AT = time.time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

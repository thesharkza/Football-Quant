"""API-Football เป็นแหล่งสำรองเมื่อ iSports ใช้ไม่ได้ (23 ธ.ค. 2026 · เจ้าของสั่ง "ถ้าไม่ได้จริง ๆ ให้ไปใช้ API-Football")

โควตา API-Football ของตัวเอง (แผนฟรี 100 ครั้ง/วัน) · key จาก Secrets APIFOOTBALL_KEY (aiauto.STATUS["_af"] · ไม่บันทึกที่ไหน)
นับครั้งในไฟล์ af_fb.json · งานในไฟล์นี้รวมกันไม่เกิน AFB_DAY ครั้ง/วัน (teammap ใช้ของตัวเองอีกไม่เกิน TM_AF_*)

1) สกอร์สำรองให้บันทึกผลอัตโนมัติ (autosettle.step เรียก score_rows)
   · คู่ที่รอผล รู้รหัสคู่ iSports · เตะแล้ว ≥ AFB_AFTER นาที (≤ autosettle.AS_WIN_H ชม.) · ตารางแข่ง iSports ในแคชยังไม่บอกว่าจบ
   · และ iSports ใช้ไม่ได้ (ทุก key หมด) หรือเตะไปแล้ว ≥ AFB_LATE นาที
   · หา fixture ของ API-Football จากตารางจับคู่ทีม 🔗 (teammap): นัดที่จับคู่แล้ว (pairs) หรือรหัสทีมทั้งสองฝั่ง + เวลาเตะ ±10 นาที
     ไม่จับจากชื่อ · ทีมเหย้า/เยือนกลับด้านกับรหัสทีมที่รู้ = ข้าม
   · fixtures?ids= (ครั้งละ ≤ 20 คู่) ทุก ≥ AFB_GAP นาที · จบ (FT) = สกอร์ 90 นาที score.fulltime · ต่อเวลา/จุดโทษ (AET/PEN) = ข้าม
2) ข้อมูลทีมสำรองให้ AI (apiteam.fetch): iSports ล้มเหลว -> ผู้เล่นเจ็บ/แบน + ตัวจริง (ภายใน 90 นาทีก่อนเตะ) จาก API-Football
3) 🧪 ทดสอบความถี่ราคา API-Football (odds_step จากเธรด aiauto): คู่ของเราที่จะเตะใน AFO_AHEAD ชม. (ใกล้เตะก่อน)
   ดึง odds?fixture= ทุก AFO_GAP นาที (≤ AFO_DAY ครั้ง/วัน) เก็บเวลาอัปเดตของ API + เรต/น้ำหลัก Pinnacle/Bet365/ค่ากลาง
   เทียบกับราคา iSports รอบเดียวกัน (apiodds.LAST_SNAPS) -> ดูว่าราคาเปลี่ยนถี่พอใช้กับระบบราคาไหม · ดูอย่างเดียว ไม่นับเป็นระบบ
"""
import json
import os
import statistics as _st
import time
from datetime import datetime, timedelta

import football_quant_v58 as q

AFB_FILE = "af_fb.json"
AFB_DAY = 45                     # ครั้ง/วัน รวมทุกงานในไฟล์นี้
AFB_AFTER = 130                  # นาทีหลังเตะ
AFB_LATE = 180                   # นาทีหลังเตะ: iSports ยังไม่ให้ผล -> ใช้ API-Football แม้ iSports ยังไม่หมด
AFB_GAP = 20                     # นาทีระหว่างการดึงสกอร์
AFB_IDS = 20                     # fixtures?ids= รับได้ครั้งละ 20
AFO_GAP = 15                     # นาทีระหว่างการดึงราคา (ทดสอบ)
AFO_DAY = 24
AFO_AHEAD = 6                    # ชม.
AFO_CLOSE = 15                   # นาทีก่อนเตะ: รอบสุดท้ายในช่วงนี้ = ราคาปิด
AFO_KEEP = 40                    # คู่ที่เก็บผลทดสอบ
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
        if not mid:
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
    """ค่ากลาง iSports ตอนนี้ (apiodds.LAST_SNAPS) -> {"at", "hdp": [...], "ou": [...]} หรือ None"""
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


def odds_pick(history, now, tm, d):
    """คู่ที่จะทดสอบรอบนี้ (ใกล้เตะก่อน) -> (rec, fid, ko) หรือ None"""
    import rank
    best = None
    for r in history:
        if r.get("src") != "api" or r.get("status") != "pending":
            continue
        ko = rank.kickoff(r)
        if ko is None or not (0 < (ko - now).total_seconds() <= AFO_AHEAD * 3600):
            continue
        fid, _ok = fid_of(r, tm)
        if not fid:
            continue
        o = d["odds"].get(str(fid)) or {}
        last = o.get("s", [{}])[-1].get("t") if o.get("s") else None
        if last and (now - datetime.strptime(last, "%Y-%m-%d %H:%M")).total_seconds() < AFO_GAP * 60:
            continue
        if best is None or ko < best[2]:
            best = (r, str(fid), ko)
    return best


def odds_step(data_dir, history, now=None, key=None):
    """หนึ่งรอบทดสอบ (เรียกจากเธรด aiauto) -> True ถ้าดึง"""
    import apifootball as AF
    import teammap as TM
    now = now or _now()
    key = key or af_key()
    if not key:
        return False
    d = load(data_dir)
    if d["day"].get("o|" + now.strftime("%Y-%m-%d"), 0) >= AFO_DAY or used(d, now) >= AFB_DAY:
        return False
    pk = odds_pick(history, now, TM.load(data_dir), d)
    if not pk:
        return False
    r, fid, ko = pk
    resp, err = _get(d, now, "/odds", {"fixture": fid}, key)
    k = "o|" + now.strftime("%Y-%m-%d")
    d["day"][k] = d["day"].get(k, 0) + 1
    o = d["odds"].setdefault(fid, {"name": f'{(r.get("features") or {}).get("home", "")} v {(r.get("features") or {}).get("away", "")}',
                                   "ko": ko.strftime("%Y-%m-%d %H:%M"), "mid": str((r.get("api_auto") or {}).get("mid") or ""), "s": []})
    smp = {"t": now.strftime("%Y-%m-%d %H:%M")}
    if err or not isinstance(resp, dict):
        smp["err"] = (err or "ไม่มีข้อมูล")[:80]
    else:
        v = AF.odds_view(resp.get("response"))
        smp["upd"] = (v.get("upd") or "")[:19]
        smp["books"] = v.get("books")
        for mk in ("ah", "ou"):
            rows = v.get(mk) or []
            smp[mk] = _cons(rows)
            for bk in ("Pinnacle", "Bet365"):
                b = next((x for x in rows if x[0] == bk), None)
                if b:
                    smp[f"{mk}_{bk[0]}"] = [b[1], b[2], b[3]]
        smp["isp"] = _isp_now(o["mid"])
    o["s"].append(smp)
    if len(d["odds"]) > AFO_KEEP:
        for f in sorted(d["odds"], key=lambda f: d["odds"][f].get("ko", ""))[:len(d["odds"]) - AFO_KEEP]:
            d["odds"].pop(f, None)
    save(data_dir, d)
    return True


def odds_summary(d):
    """ผลทดสอบความถี่ราคา -> (สรุปรวม dict, [แถวต่อคู่])"""
    rows, gaps_all, chg_all, n_all = [], [], 0, 0
    close_cmp = []
    for fid, o in sorted(d.get("odds", {}).items(), key=lambda x: x[1].get("ko", ""), reverse=True):
        ss = [s for s in o.get("s") or [] if not s.get("err")]
        if not ss:
            continue
        upds = sorted({s.get("upd") for s in ss if s.get("upd")})
        gaps = []
        for a, b in zip(upds, upds[1:]):
            try:
                gaps.append((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 60)
            except ValueError:
                pass
        sig = [(json.dumps(s.get("ah")), json.dumps(s.get("ou"))) for s in ss]
        chg = sum(1 for a, b in zip(sig, sig[1:]) if a != b)
        n_all += max(len(ss) - 1, 0)
        chg_all += chg
        gaps_all += gaps
        last = ss[-1]
        try:
            near = (datetime.strptime(o["ko"], "%Y-%m-%d %H:%M") - datetime.strptime(last["t"], "%Y-%m-%d %H:%M")).total_seconds() / 60 <= AFO_CLOSE
        except (KeyError, ValueError):
            near = False
        isp = last.get("isp") or {}
        cmpv = {}
        for mk, ik in (("ah", "hdp"), ("ou", "ou")):
            a_, i_ = last.get(mk), isp.get(ik)
            if a_ and i_:
                cmpv[mk] = (a_[0] == i_[0], round(abs(a_[1] - i_[1]), 3) if a_[0] == i_[0] else None)
        if near and cmpv:
            close_cmp.append(cmpv)
        rows.append({"คู่": o.get("name", ""), "เตะ": o.get("ko", "")[5:], "ดึง": len(ss), "เวลาอัปเดตต่างกัน": len(upds),
                     "ราคาเปลี่ยน (ครั้ง)": chg, "ห่างระหว่างอัปเดต (นาที)": f"{_st.median(gaps):.0f}" if gaps else "—",
                     "อัปเดตล่าสุดของ API": _th(last.get("upd")),
                     "แฮนดิแคป AF / iSports": _cmp_txt(last.get("ah"), isp.get("hdp")),
                     "สูง/ต่ำ AF / iSports": _cmp_txt(last.get("ou"), isp.get("ou")), "ราคาปิด": "✓" if near else ""})
    same = {mk: [c[mk][0] for c in close_cmp if mk in c] for mk in ("ah", "ou")}
    wd = [c[mk][1] for c in close_cmp for mk in ("ah", "ou") if mk in c and c[mk][1] is not None]
    summ = {"pairs": len(rows), "pulls": sum(r["ดึง"] for r in rows), "chg": chg_all, "n": n_all,
            "gap": _st.median(gaps_all) if gaps_all else None, "close": len(close_cmp),
            "same_ah": (sum(same["ah"]), len(same["ah"])), "same_ou": (sum(same["ou"]), len(same["ou"])),
            "wdiff": _st.median(wd) if wd else None}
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


# ----------------------------------------------------------------------------- สำรองขึ้น state (aiauto.bg_mirror)
def mirror(state, data_dir):
    """ผลทดสอบราคา (ย่อ) -> state["af_odds"] · ตัวนับวันนี้ -> state["af_day"] -> True ถ้าเปลี่ยน"""
    d = load(data_dir)
    if not d["odds"] and not d["day"]:
        return False
    new = {"odds": d["odds"], "day": d["day"]}
    old = {"odds": state.get("af_odds") or {}, "day": state.get("af_day") or {}}
    if new == old:
        return False
    state["af_odds"], state["af_day"] = d["odds"], d["day"]
    return True


def restore(state, data_dir):
    """หลังรีบูต: ไฟล์ไม่มีผลทดสอบ/ตัวนับ -> เติมจาก state (ไม่เขียนทับ)"""
    d = load(data_dir)
    ch = False
    for f, o in (state.get("af_odds") or {}).items():
        if f not in d["odds"]:
            d["odds"][f] = o
            ch = True
    for k, v in (state.get("af_day") or {}).items():
        if v > d["day"].get(k, 0):
            d["day"][k] = v
            ch = True
    if ch:
        save(data_dir, d)
    return ch


_LOADED_AT = time.time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

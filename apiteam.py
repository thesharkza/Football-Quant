"""ข้อมูลทีมจาก iSportsAPI สำหรับปุ่ม 🤖 AI วิเคราะห์ (เริ่ม 18 ธ.ค. 2026 · ผู้ใช้สั่ง)
ตอนกดปุ่ม AI: ดึง analysis (H2H + นัดล่าสุดของทั้งสองทีม พร้อมราคาเปิด/ปิด + โปรแกรมถัดไป) และ lineups (ตัวจริง/สำรอง)
ของคู่นี้จาก API แล้วเก็บแบบย่อใน rec["api_team"] · askai.context() ส่งให้ AI เป็นข้อมูลทางการ (ไม่ต้องค้นซ้ำ)
- โควตา: analysis 1 ครั้งต่อคู่ (เก็บไว้ ไม่ดึงซ้ำ) · lineups เฉพาะเมื่อเหลือไม่เกิน AT_LU_WIN นาทีก่อนเตะ (ก่อนนั้นยังไม่ประกาศ)
  ทุกการเรียกผ่าน livescore._get_paced (นับโควตา · เว้นระยะราว 1 นาทีต่อครั้ง)
- ดึงไม่ได้ ไม่ทำให้ปุ่ม AI ล้ม: เก็บเหตุผลไว้ใน rec["api_team"]["err"] แล้ว AI ทำงานต่อด้วยข้อมูลที่มี
- เรตในแถวของ API: บวก = เจ้าบ้านต่อ (กลับกับ line_c) · ที่นี่แปลงเป็นมุมของทีมนั้น (ลบ = ทีมนั้นต่อ)
"""

import urllib.parse
from datetime import datetime, timedelta

AT_VER = 1
AT_LU_WIN = 90          # นาทีก่อนเตะ: เริ่มดึงตัวจริง
AT_LAST = 8             # นัดล่าสุดต่อทีมที่เก็บ/ส่งให้ AI
AT_H2H = 6
ISP = "https://api.isportsapi.com/sport/football/"


def _th(ts):
    try:
        return datetime.utcfromtimestamp(int(ts)) + timedelta(hours=7)
    except (TypeError, ValueError, OverflowError):
        return None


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
    """แถวนัดเก่าใน analysis (34 ช่อง) -> dict · ช่องที่อ่านไม่ได้เป็น None"""
    p = str(s).split(",")
    if len(p) < 16:
        return None
    g = lambda i: p[i] if i < len(p) else None      # noqa: E731
    t = _th(g(3))
    return {"mid": g(0), "lg": g(1), "t": t.strftime("%Y-%m-%d") if t else None, "ts": _i(g(3)),
            "home": g(4), "hid": g(5), "away": g(6), "aid": g(7),
            "ft": [_i(g(8)), _i(g(9))], "ht": [_i(g(10)), _i(g(11))], "red": [_i(g(12)), _i(g(13))],
            "hdp_o": _f(g(17)), "hdp_c": _f(g(20)), "ou_o": _f(g(29)), "ou_c": _f(g(32)),
            "x12_c": [_f(g(25)), _f(g(26)), _f(g(27))]}


def team_view(r, tid):
    """แถวนัดเก่า -> มุมของทีม tid: ผล, เรตปิด (ลบ = ทีมนี้ต่อ), ได้/เสียราคา, สูง/ต่ำ"""
    if not r or None in r["ft"]:
        return None
    home = str(r["hid"]) == str(tid)
    gf, ga = (r["ft"][0], r["ft"][1]) if home else (r["ft"][1], r["ft"][0])
    out = {"t": r["t"], "ts": r["ts"], "ha": "H" if home else "A", "opp": r["away"] if home else r["home"],
           "gf": gf, "ga": ga, "res": "W" if gf > ga else ("D" if gf == ga else "L"),
           "ht": (r["ht"] if home else r["ht"][::-1]) if None not in r["ht"] else None}
    if r["hdp_c"] is not None:
        ln = -r["hdp_c"] if home else r["hdp_c"]            # มุมทีมนี้ แบบ line_c (ลบ = ต่อ)
        m = gf - ga + ln
        out["line"] = ln
        out["ats"] = "ได้" if m > 0.25 else ("ได้ครึ่ง" if m > 0 else ("เสมอราคา" if m == 0 else ("เสียครึ่ง" if m >= -0.25 else "เสีย")))
    if r["ou_c"] is not None:
        tot = gf + ga
        out["ou"] = r["ou_c"]
        out["ou_r"] = "สูง" if tot > r["ou_c"] else ("ต่ำ" if tot < r["ou_c"] else "เท่าเส้น")
    return out


def parse_analysis(d, hid, aid):
    """data ของ analysis -> ย่อ {"h2h": [...], "home": [...], "away": [...], "next_h", "next_a"}"""
    d = d[0] if isinstance(d, list) and d else d
    if not isinstance(d, dict):
        return None
    h2h = [r for r in (row(s) for s in d.get("headToHead") or []) if r and None not in r["ft"]][:AT_H2H]
    home = [team_view(row(s), hid) for s in (d.get("homeLastMatches") or [])]
    away = [team_view(row(s), aid) for s in (d.get("awayLastMatches") or [])]

    def nxt(lst):
        out = []
        for s in (lst or [])[:2]:
            p = str(s).split(",")
            t = _th(p[3]) if len(p) > 7 else None
            if t:
                out.append({"t": t.strftime("%Y-%m-%d %H:%M"), "home": p[4], "away": p[6], "lg": p[1]})
        return out
    return {"h2h": [{k: r[k] for k in ("t", "lg", "home", "away", "ft", "ht", "hdp_c", "ou_c")} for r in h2h],
            "home": [x for x in home if x][:AT_LAST], "away": [x for x in away if x][:AT_LAST],
            "next_h": nxt(d.get("homeSchedule")), "next_a": nxt(d.get("awaySchedule"))}


def parse_lineups(d):
    d = d[0] if isinstance(d, list) and d else d
    if not isinstance(d, dict):
        return None
    nm = lambda lst: [f'{x.get("number", "")} {x.get("name", "")}{" (C)" if x.get("isCaptain") else ""}'.strip()   # noqa: E731
                      for x in lst or [] if isinstance(x, dict)]
    out = {k: nm(d.get(k)) for k in ("homeLineup", "awayLineup", "homeBackup", "awayBackup")}
    out["homeFormation"], out["awayFormation"] = d.get("homeFormation") or "", d.get("awayFormation") or ""
    return out if out["homeLineup"] or out["awayLineup"] else None


def _get(path, mid, key):
    import livescore as LS
    d = LS._get_paced(ISP + path + "?" + urllib.parse.urlencode({"api_key": key, "matchId": mid}), path)
    if not (isinstance(d, dict) and d.get("code") in (None, 0)):
        raise LS.LSError(f"{path}: " + (str(d.get("message") or "")[:80] if isinstance(d, dict) else "รูปแบบไม่ถูกต้อง"))
    return d.get("data")


def _match(rec, key, data_dir, history):
    """คู่นี้ใน API -> (matchId, homeId, awayId, ชื่อใน API) · จาก rec["ls"] / ตัวเก็บราคา / จับคู่ใหม่จากตารางแข่ง"""
    import livescore as LS
    ls = rec.get("ls") or {}
    m = None
    if ls.get("mid") and ls.get("hid"):
        return str(ls["mid"]), str(ls["hid"]), str(ls.get("aid") or ""), None
    try:
        import apiodds as AO
        mp = (AO.load(data_dir).get("map") or {}).get(rec.get("id")) if data_dir else None
    except Exception:  # noqa
        mp = None
    _, auto = LS.candidates(rec, key, history=history, ttl=3 * 3600)
    if auto is not None and (not mp or str(auto.get("matchId")) == str(mp.get("mid"))):
        m = auto
    if m is None:
        raise LS.LSError("จับคู่กับ API ไม่ได้ (ชื่อทีม/เวลาเตะไม่ตรงพอ)")
    return str(m["matchId"]), str(m.get("homeId") or ""), str(m.get("awayId") or ""), f'{m.get("homeName", "")} v {m.get("awayName", "")}'


def fetch(rec, key, data_dir=None, history=None, now=None, ko=None):
    """ดึงข้อมูลทีมจาก API ใส่ rec["api_team"] (ไม่ save) -> dict ที่เก็บ · ไม่ raise (ข้อผิดพลาดอยู่ใน "err")"""
    import livescore as LS
    now = now or datetime.strptime(LS._now().strftime("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M")
    at = dict(rec.get("api_team") or {})
    at["ver"], at["err"] = AT_VER, []
    amid = str(at.get("mid") or (rec.get("api_auto") or {}).get("mid") or "")
    if amid.startswith("af"):                          # คู่จาก API-Football (24 ธ.ค. 2026): ฟอร์ม/H2H/ตัวจริงจาก afdata + ผู้เล่นเจ็บ
        return _fetch_af(rec, at, amid, data_dir, now, ko)
    if not key:
        at["err"].append("ยังไม่ได้ตั้งค่า THSCORE_API_KEY")
        rec["api_team"] = at
        return at
    try:
        if not at.get("mid"):
            mid, hid, aid, nm = _match(rec, key, data_dir, history)
            at.update({"mid": mid, "hid": hid, "aid": aid, "name": nm})
        if not at.get("ana"):
            at["ana"] = parse_analysis(_get("analysis", at["mid"], key), at["hid"], at["aid"])
            at["ana_at"] = now.strftime("%Y-%m-%d %H:%M")
        mins = (ko - now).total_seconds() / 60 if ko else None
        if not at.get("lu"):
            if mins is not None and mins <= AT_LU_WIN:
                at["lu"] = parse_lineups(_get("lineups", at["mid"], key))
                at["lu_at"] = now.strftime("%Y-%m-%d %H:%M")
                if not at["lu"]:
                    at["err"].append("ตัวจริงยังไม่ประกาศใน API")
            else:
                at["err"].append(f"ยังไม่ดึงตัวจริง (ดึงเมื่อเหลือไม่เกิน {AT_LU_WIN} นาทีก่อนเตะ)")
    except LS.LSError as e:
        at["err"].append(str(e)[:160])
    except Exception as e:  # noqa
        at["err"].append(f"{type(e).__name__}: {str(e)[:120]}")
    if at["err"] and not at.get("lu"):                  # iSports ไม่ได้ข้อมูลครบ -> ผู้เล่นเจ็บ/ตัวจริงจาก API-Football (afb · 23 ธ.ค. 2026)
        try:
            import afb as AFB
            af = AFB.team_fallback(dict(rec, api_team=at), data_dir, now, ko)
            if af:
                at["af"] = af
        except Exception as e:  # noqa
            at["err"].append(f"API-Football: {type(e).__name__}: {str(e)[:100]}")
    rec["api_team"] = at
    return at


def _fetch_af(rec, at, amid, data_dir, now, ko):
    import afdata as AD
    import afodds as AFO
    key = AFO.key()
    at.setdefault("mid", amid)
    at["src"] = "af"
    if not key:
        at["err"].append("ยังไม่มี APIFOOTBALL_KEY")
        rec["api_team"] = at
        return at
    try:
        if not at.get("ana"):
            aa = rec.get("api_auto") or {}
            it = {"mid": amid, "hid": at.get("hid") or (rec.get("ls") or {}).get("hid"), "aid": at.get("aid") or (rec.get("ls") or {}).get("aid"),
                  "lgid": at.get("lgid") or aa.get("lgid"), "season": at.get("season") or aa.get("season")}
            ana, er = AD.analysis(it, key)
            at["err"] += er
            if ana:
                at["ana"], at["ana_at"] = ana, now.strftime("%Y-%m-%d %H:%M")
        mins = (ko - now).total_seconds() / 60 if ko else None
        if not at.get("lu"):
            if mins is not None and mins <= AT_LU_WIN:
                at["lu"] = AD.lineups(amid[2:], key)
                at["lu_at"] = now.strftime("%Y-%m-%d %H:%M")
                if not at["lu"]:
                    at["err"].append("ตัวจริงยังไม่ประกาศใน API")
            else:
                at["err"].append(f"ยังไม่ดึงตัวจริง (ดึงเมื่อเหลือไม่เกิน {AT_LU_WIN} นาทีก่อนเตะ)")
    except Exception as e:  # noqa
        at["err"].append(f"{type(e).__name__}: {str(e)[:120]}")
    try:
        import afb as AFB
        af = AFB.team_fallback(dict(rec, api_team=at), data_dir, now, ko)
        if af:
            at["af"] = af
    except Exception as e:  # noqa
        at["err"].append(f"ผู้เล่นเจ็บ: {type(e).__name__}: {str(e)[:100]}")
    rec["api_team"] = at
    return at


def _ln(x):
    return "0" if abs(x) < 1e-9 else f"{x:+g}"


def _team_lines(lst, n=AT_LAST):
    out = []
    for x in lst[:n]:
        t = f'  {x["t"]} {"เหย้า" if x["ha"] == "H" else "เยือน"} vs {x["opp"]} {x["gf"]}-{x["ga"]} ({x["res"]})'
        if x.get("ht"):
            t += f' HT {x["ht"][0]}-{x["ht"][1]}'
        if x.get("line") is not None:
            t += f' · เรตปิด {_ln(x["line"])} {x.get("ats", "")}'
        if x.get("ou") is not None:
            t += f' · สูงต่ำปิด {x["ou"]:g} {x.get("ou_r", "")}'
        out.append(t)
    return out


def _rec_sum(lst):
    a = [x for x in lst if x.get("ats")]
    o = [x for x in lst if x.get("ou_r")]
    s = f'ผล {"".join(x["res"] for x in lst)}'
    if a:
        s += f' · ราคา ได้{sum(x["ats"].startswith("ได้") for x in a)} เสมอ{sum(x["ats"] == "เสมอราคา" for x in a)} เสีย{sum(x["ats"].startswith("เสีย") for x in a)} (จาก {len(a)})'
    if o:
        s += f' · สูง{sum(x["ou_r"] == "สูง" for x in o)} ต่ำ{sum(x["ou_r"] == "ต่ำ" for x in o)}'
    return s


def context_lines(rec, ko=None):
    """ข้อความส่งให้ AI (askai.context) -> [บรรทัด]"""
    at = rec.get("api_team") or {}
    if not at:
        return []
    out = (["แหล่ง: API-Football (ข้อมูลทางการ ใช้อ้างอิงได้ ใส่ source ว่า \"API-Football\") · นัดเก่าไม่มีเรต/สูงต่ำปิด"]
           if at.get("src") == "af" else
           ["แหล่ง: iSportsAPI (ข้อมูลทางการ ใช้อ้างอิงได้ ใส่ source ว่า \"iSports API\") · เรตในส่วนนี้เป็นมุมของทีมนั้น (ลบ = ทีมนั้นต่อ) · ราคาเป็นของเจ้าเดียวใน API"])
    rk = (at.get("ana") or {}).get("rank") or {}
    if rk:
        out.append("อันดับในตาราง: " + " · ".join(f'{"เจ้าบ้าน" if k == "home" else "ทีมเยือน"} {v}' for k, v in rk.items()))
    if at.get("name"):
        out.append(f'คู่ใน API: {at["name"]} (ทีมแรก = เจ้าบ้าน) · ถ้าชื่อไม่ตรงกับคู่ของเรา ให้ระวังว่าอาจจับคู่ผิด')
    a = at.get("ana") or {}
    for side, th in (("home", "เจ้าบ้าน"), ("away", "ทีมเยือน")):
        lst = a.get(side) or []
        if lst:
            out.append(f"นัดล่าสุดของ{th} ({_rec_sum(lst)}):")
            out += _team_lines(lst)
            last = _th(lst[0].get("ts"))
            if last and ko:
                out.append(f"  นัดล่าสุด {(ko.date() - last.date()).days} วันก่อนนัดนี้")
        nx = a.get("next_" + side[0]) or []
        if nx:
            out.append(f"  นัดถัดไปของ{th}: " + " · ".join(f'{x["t"]} {x["home"]} v {x["away"]} ({x["lg"]})' for x in nx))
    if a.get("h2h"):
        out.append("H2H (พร้อมเรต/สูงต่ำปิด มุมเจ้าบ้านของนัดนั้น ลบ = เจ้าบ้านต่อ):")
        for r in a["h2h"]:
            t = f'  {r["t"]} {r["home"]} {r["ft"][0]}-{r["ft"][1]} {r["away"]}'
            if r.get("hdp_c") is not None:
                t += f' · เรตปิด {_ln(-r["hdp_c"])}'
            if r.get("ou_c") is not None:
                t += f' · สูงต่ำปิด {r["ou_c"]:g}'
            out.append(t)
    lu = at.get("lu") or {}
    if lu:
        out.append(f'ตัวจริงที่ประกาศ (ดึงเมื่อ {at.get("lu_at")}):')
        for side, th in (("home", "เจ้าบ้าน"), ("away", "ทีมเยือน")):
            out.append(f'  {th} {lu.get(side + "Formation") or ""}: ' + ", ".join(lu.get(side + "Lineup") or []))
            if lu.get(side + "Backup"):
                out.append(f'  สำรอง{th}: ' + ", ".join(lu[side + "Backup"]))
    try:
        import afb as AFB
        out += AFB.context_lines(at.get("af"))
    except Exception:  # noqa
        pass
    for e in at.get("err") or []:
        out.append(f"หมายเหตุ: {e}")
    return out


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

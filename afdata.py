"""ข้อมูลทีมจาก API-Football แทน iSports analysis/lineups (24 ธ.ค. 2026 · เจ้าของสั่ง "ย้ายทุกอย่างมา API-Football เท่าที่ทำได้")

ใช้กับคู่ที่มีรหัส "af<fixture id>" (คิว ⚡ วิเคราะห์อัตโนมัติ + ปุ่ม 🤖 AI):
· analysis(): นัดล่าสุด 10 นัดของแต่ละทีม (fixtures?team&last) + H2H 6 นัด (fixtures/headtohead) + นัดถัดไป 2 นัด (fixtures?team&next)
  + อันดับในตาราง (standings · แคชต่อลีก/ฤดูกาล) -> รูปแบบเดียวกับ apiteam.parse_analysis (ไม่มีเรต/สูงต่ำปิดของนัดเก่า:
  API-Football เก็บราคาไว้แค่ราว 7 วันหลังแข่ง)
· lineups(): ตัวจริง/สำรอง/แผน -> รูปแบบเดียวกับ apiteam.parse_lineups
ใช้โควตา API-Football (apifootball._get นับและหยุดเมื่อเหลือน้อย) ราว 6 ครั้งต่อคู่ + ตัวจริง 1 ครั้ง
"""
import time
from datetime import datetime, timedelta

AD_LAST = 10
AD_H2H = 6
AD_NEXT = 2
AD_ST_TTL = 6 * 3600              # วินาที: แคชตารางคะแนนต่อลีก
_ST = globals().get("_ST", {})    # (ลีก, ฤดูกาล) -> (เวลา, {รหัสทีม: อันดับ})
DONE = ("FT", "AET", "PEN")


class AFError(Exception):
    pass


def _get(path, params, key):
    import apifootball as AF
    resp, err = AF._get(path, params, key)
    if err or not isinstance(resp, dict):
        raise AFError(f"{path}: {err or 'ไม่มีข้อมูล'}")
    return resp.get("response") or []


def _th(ts):
    try:
        return datetime(1970, 1, 1) + timedelta(seconds=int(ts) + 7 * 3600)
    except (TypeError, ValueError):
        return None


def row(x):
    """fixture API-Football -> แถวแบบ apiteam.row (ไม่มีราคา)"""
    try:
        fx, tm, sc = x["fixture"], x["teams"], x.get("score") or {}
        ft = (sc.get("fulltime") or {})
        g = x.get("goals") or {}
        ht = sc.get("halftime") or {}
        t = _th(fx.get("timestamp"))
        fh = ft.get("home") if ft.get("home") is not None else g.get("home")
        fa = ft.get("away") if ft.get("away") is not None else g.get("away")
        return {"mid": f'af{fx["id"]}', "lg": (x.get("league") or {}).get("name"), "t": t.strftime("%Y-%m-%d") if t else None,
                "ts": fx.get("timestamp"), "home": tm["home"]["name"], "hid": str(tm["home"]["id"]),
                "away": tm["away"]["name"], "aid": str(tm["away"]["id"]),
                "ft": [fh, fa], "ht": [ht.get("home"), ht.get("away")], "red": [None, None],
                "hdp_o": None, "hdp_c": None, "ou_o": None, "ou_c": None, "x12_c": [None, None, None],
                "st": (fx.get("status") or {}).get("short")}
    except (KeyError, TypeError):
        return None


def last(tid, key, n=AD_LAST):
    rs = [row(x) for x in _get("/fixtures", {"team": tid, "last": n}, key)]
    rs = [r for r in rs if r and r["st"] in DONE and None not in r["ft"]]
    rs.sort(key=lambda r: -(r["ts"] or 0))
    return rs


def h2h(hid, aid, key, n=AD_H2H):
    rs = [row(x) for x in _get("/fixtures/headtohead", {"h2h": f"{hid}-{aid}", "last": n}, key)]
    rs = [r for r in rs if r and r["st"] in DONE and None not in r["ft"]]
    rs.sort(key=lambda r: -(r["ts"] or 0))
    return rs


def nxt(tid, key, n=AD_NEXT):
    out = []
    for r in [row(x) for x in _get("/fixtures", {"team": tid, "next": n + 1}, key)]:
        t = _th(r["ts"]) if r else None
        if t:
            out.append({"t": t.strftime("%Y-%m-%d %H:%M"), "home": r["home"], "away": r["away"], "lg": r["lg"], "mid": r["mid"]})
    return out


def standings(lgid, season, key):
    """-> {รหัสทีม(str): อันดับ} (แคช AD_ST_TTL) · ลีกที่ไม่มีตาราง = {}"""
    if not lgid or not season:
        return {}
    k = (str(lgid), str(season))
    hit = _ST.get(k)
    if hit and time.time() - hit[0] < AD_ST_TTL:
        return hit[1]
    out = {}
    for x in _get("/standings", {"league": lgid, "season": season}, key):
        for grp in ((x.get("league") or {}).get("standings") or []):
            for t in grp or []:
                try:
                    out.setdefault(str(t["team"]["id"]), int(t["rank"]))
                except (KeyError, TypeError, ValueError):
                    pass
    _ST[k] = (time.time(), out)
    return out


def analysis(it, key):
    """รายการในคิว (มี hid/aid/lgid/season แบบ API-Football) -> (ana แบบ apiteam.parse_analysis + "src": "af", ข้อผิดพลาด [str])"""
    import apiteam as AT
    hid, aid = str(it.get("hid") or ""), str(it.get("aid") or "")
    err = []
    ana = {"src": "af", "h2h": [], "home": [], "away": [], "next_h": [], "next_a": []}
    if not hid or not aid:
        return None, ["ไม่รู้รหัสทีมใน API-Football"]
    for side, tid in (("home", hid), ("away", aid)):
        try:
            ana[side] = [x for x in (AT.team_view(r, tid) for r in last(tid, key)) if x][:AT.AT_LAST]
        except AFError as e:
            err.append(str(e)[:120])
        try:
            mid = str(it.get("mid") or "")
            ana["next_" + side[0]] = [x for x in nxt(tid, key) if x["mid"] != mid][:AD_NEXT]
        except AFError as e:
            err.append(str(e)[:120])
    try:
        ana["h2h"] = [dict({k: r[k] for k in ("t", "lg", "home", "away", "ft", "ht", "hdp_c", "ou_c")}, hid=r["hid"])
                      for r in h2h(hid, aid, key)]
    except AFError as e:
        err.append(str(e)[:120])
    try:
        st = standings(it.get("lgid"), it.get("season"), key)
        ana["rank"] = {k: v for k, v in (("home", st.get(hid)), ("away", st.get(aid))) if v}
    except AFError as e:
        err.append(str(e)[:120])
    return ana, err


CTX_LOOK = 14                     # วัน: นับนัดที่เล่นย้อนหลัง
CTX_REST_MAX = 14                 # วันพักสูงสุดที่บันทึก (พักนานกว่านี้ = 14)


def injuries(fid, key):
    """-> {รหัสทีม: [ขาดแน่ (Missing Fixture), ไม่แน่ (Questionable)]}"""
    out = {}
    for x in _get("/injuries", {"fixture": fid}, key):
        tid = str((x.get("team") or {}).get("id") or "")
        typ = str((x.get("player") or {}).get("type") or "")
        if not tid:
            continue
        v = out.setdefault(tid, [0, 0])
        v[0 if typ == "Missing Fixture" else 1] += 1
    return out


def match_ctx(it, ana, key):
    """😴 วันพัก + นัดใน 14 วัน (จากนัดล่าสุดที่ดึงแล้ว ไม่เสียโควตาเพิ่ม) + ตัวเจ็บ/แบน (injuries 1 ครั้ง) · 24 ธ.ค. 2026
    -> {"rest": [เหย้า, เยือน] วัน, "n14": [..], "inj": [ขาดแน่ เหย้า, เยือน], "q": [ไม่แน่ ..], "inj_ok": bool} หรือ None"""
    try:
        ko = datetime.strptime(str(it.get("ko"))[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None
    out = {"rest": [None, None], "n14": [None, None]}
    for i, side in enumerate(("home", "away")):
        ts = [t for t in (_th(r.get("ts")) for r in (ana or {}).get(side) or []) if t and t < ko]
        if ts:
            out["rest"][i] = round(min((ko - max(ts)).total_seconds() / 86400, CTX_REST_MAX), 1)
            out["n14"][i] = sum(1 for t in ts if (ko - t).days < CTX_LOOK)
    fid = str(it.get("mid") or "")[2:]
    out["inj_ok"] = False
    if fid.isdigit():
        try:
            inj = injuries(fid, key)
            h, a = inj.get(str(it.get("hid")), [0, 0]), inj.get(str(it.get("aid")), [0, 0])
            out.update(inj=[h[0], a[0]], q=[h[1], a[1]], inj_ok=True)
        except AFError:
            pass
    return out if (out["inj_ok"] or None not in out["rest"]) else None


def lineups(fid, key):
    """-> แบบ apiteam.parse_lineups หรือ None (ยังไม่ประกาศ)"""
    rs = _get("/fixtures/lineups", {"fixture": fid}, key)
    if len(rs) < 2:
        return None
    nm = lambda lst: [f'{(p.get("player") or {}).get("number") or ""} {(p.get("player") or {}).get("name") or ""}'.strip()   # noqa: E731
                      for p in lst or [] if isinstance(p, dict)]
    h, a = rs[0], rs[1]
    out = {"homeLineup": nm(h.get("startXI")), "awayLineup": nm(a.get("startXI")),
           "homeBackup": nm(h.get("substitutes")), "awayBackup": nm(a.get("substitutes")),
           "homeFormation": h.get("formation") or "", "awayFormation": a.get("formation") or ""}
    return out if out["homeLineup"] or out["awayLineup"] else None


_LOADED_AT = time.time()

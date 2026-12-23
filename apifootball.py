"""ทดสอบ API-Football (v3.football.api-sports.io) เทียบกับ iSports ที่ใช้อยู่ (21 ธ.ค. 2026 · เจ้าของขอปุ่มทดสอบในแอป)
ปุ่มในตั้งค่าขั้นสูง · key จาก Streamlit Secrets APIFOOTBALL_KEY (ไม่บันทึกที่ไหน) · กดหนึ่งครั้งใช้โควตา API-Football ไม่เกิน AF_CALLS ครั้ง
(ไม่แตะโควตา iSports) · ผลสรุปแบบย่อเก็บใน state["apifb_probe"] (ซิงก์ขึ้นชีต) ไว้ดูย้อนหลัง · ยังไม่ต่อเข้าระบบใด ๆ"""
import collections as C
import json
import time
import urllib.error
import urllib.parse
import urllib.request

AF_URL = "https://v3.football.api-sports.io"
AF_KEY_NAME = "APIFOOTBALL_KEY"
AF_CALLS = 7                     # status · bookmakers · fixtures วันนี้ · odds 1 คู่ · injuries 1 คู่ · lineups 1 คู่ · odds คู่ที่ 2 (ถ้ามี)
AF_GAP = 1.2                     # วินาทีระหว่างครั้ง (แพ็กเกจฟรีจำกัด ~10 ครั้ง/นาที)
AF_TZ = "Asia/Bangkok"
SHARP = {"pinnacle": "Pinnacle", "sbobet": "Sbobet", "bet365": "Bet365", "188bet": "188Bet", "1xbet": "1xBet"}


AF_OFF = False  # 23 ธ.ค. 2026: เคยงดใช้ (แผนฟรี) -> เจ้าของซื้อแผน 7,500 ครั้ง/วัน ทุก endpoint ทุกลีก -> เปิดใช้
AF_OFF_MSG = "งดใช้ API-Football (แผนฟรีดึงข้อมูลปัจจุบันไม่ได้)"
AF_PLAN_DAY = 7500               # ครั้ง/วัน ตามแผนที่ซื้อ (ไว้แสดงผล · ตัวเลขจริงอ่านจาก header ของ API)
AF_RESERVE = 300                 # เหลือน้อยกว่านี้ (จาก header) -> งานเบื้องหลังหยุดเรียกจนวันใหม่ (UTC)
QUOTA = {}                       # {"day": วันที่ UTC, "limit", "left", "at", "n": จำนวนที่แอปเรียกวันนี้}


def _utc_day():
    import datetime as _dt
    return _dt.datetime.utcnow().strftime("%Y-%m-%d")


def quota_low():
    return QUOTA.get("day") == _utc_day() and QUOTA.get("left") is not None and QUOTA["left"] < AF_RESERVE


def _get(path, params, key):
    if AF_OFF:
        return None, AF_OFF_MSG
    if quota_low():
        return None, f"โควตา API-Football เหลือ {QUOTA.get('left')} (< {AF_RESERVE}) · หยุดจนวันใหม่"
    day = _utc_day()
    if QUOTA.get("day") != day:
        QUOTA.clear()
        QUOTA.update(day=day, n=0)
    QUOTA["n"] = QUOTA.get("n", 0) + 1
    url = AF_URL + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"x-apisports-key": key, "User-Agent": "football-quant-test"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r_:
            for hk, qk in (("x-ratelimit-requests-limit", "limit"), ("x-ratelimit-requests-remaining", "left")):
                try:
                    QUOTA[qk] = int(r_.headers.get(hk))
                except (TypeError, ValueError):
                    pass
            QUOTA["at"] = time.strftime("%H:%M")
            d = json.loads(r_.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}"
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
        return None, type(e).__name__
    errs = d.get("errors") if isinstance(d, dict) else None
    if errs:                                             # API-Football ตอบ 200 แต่ใส่ข้อผิดพลาดใน errors (key ผิด/โควตาหมด/แพ็กเกจไม่รองรับ)
        return d, "; ".join(f"{k}: {v}" for k, v in (errs.items() if isinstance(errs, dict) else enumerate(errs)))[:200]
    return d, None


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _ah_main(bets):
    """[{value: "Home -0.5", odd}] -> (เส้นมุมเจ้าบ้าน ลบ = เจ้าบ้านต่อ, น้ำเจ้าบ้าน HK, น้ำทีมเยือน HK, แบบเครื่องหมาย)
    ทดสอบจริงครั้งแรก (21 ธ.ค. 2026) จับคู่ "Home x" กับ "Away -x" แล้วได้น้ำผิดรูป (เช่น 1.06/1.38) จึงลองทั้งสองแบบ:
    "neg" = Away เขียนเส้นมุมตัวเอง (Home -0.5 คู่ Away +0.5) · "same" = Away เขียนเส้นเดียวกับ Home (มุมเจ้าบ้าน)
    เลือกแบบที่ค่าต๋ง (1/ราคา + 1/ราคา) อยู่ในช่วงปกติ 1.00–1.15 มากที่สุด แล้วเอาเส้นที่ราคาสองฝั่งใกล้กันที่สุด"""
    h, a = {}, {}
    for v in bets or []:
        s = str(v.get("value") or "").split()
        if len(s) != 2 or _f(s[1]) is None or not _f(v.get("odd")):
            continue
        (h if s[0] == "Home" else a if s[0] == "Away" else {})[round(_f(s[1]), 2)] = _f(v["odd"])
    best_c = None
    for conv in ("neg", "same"):
        prs = [(ln, oh, a.get(round(-ln if conv == "neg" else ln, 2))) for ln, oh in h.items()]
        prs = [x for x in prs if x[2]]
        ok = [x for x in prs if 1.0 <= 1 / x[1] + 1 / x[2] <= 1.15]
        if prs and (best_c is None or len(ok) > len(best_c[1])):
            best_c = (conv, ok)
    if not best_c or not best_c[1]:
        return None
    ln, oh, oa = min(best_c[1], key=lambda x: abs(x[1] - x[2]))
    return ln, round(oh - 1, 3), round(oa - 1, 3), best_c[0]


def _ou_main(bets):
    o, u = {}, {}
    for v in bets or []:
        s = str(v.get("value") or "").split()
        if len(s) != 2 or _f(s[1]) is None or not _f(v.get("odd")):
            continue
        (o if s[0] == "Over" else u if s[0] == "Under" else {})[_f(s[1])] = _f(v["odd"])
    best = None
    for ln, oo in o.items():
        uu = u.get(ln)
        if uu and (best is None or abs(oo - uu) < best[3]):
            best = (ln, round(oo - 1, 3), round(uu - 1, 3), abs(oo - uu))
    return best[:3] if best else None


def odds_view(resp):
    """odds?fixture= -> {"books": n, "ah": [(เจ้า, เส้น, น้ำ, น้ำ)], "ou": [...], "sharp": [ชื่อ], "upd": เวลาอัปเดต, "bets": [ชื่อตลาด]}"""
    r0 = (resp or [None])[0] or {}
    out = {"books": 0, "ah": [], "ou": [], "sharp": [], "upd": r0.get("update"), "bets": set(), "raw": []}
    for bk in r0.get("bookmakers") or []:
        out["books"] += 1
        nm = str(bk.get("name") or "")
        if nm.lower().replace(" ", "") in SHARP:
            out["sharp"].append(nm)
        for b in bk.get("bets") or []:
            bn = str(b.get("name") or "")
            out["bets"].add(bn)
            if bn in ("Asian Handicap", "Goals Over/Under") and nm in ("Pinnacle", "Bet365") and len(out["raw"]) < 2:
                out["raw"].append({"book": nm, "bet": bn, "values": (b.get("values") or [])[:16]})   # ไว้ดูรูปแบบจริง
            if bn == "Asian Handicap":
                m = _ah_main(b.get("values"))
                if m:
                    out["ah"].append((nm,) + m)
            elif bn == "Goals Over/Under":
                m = _ou_main(b.get("values"))
                if m:
                    out["ou"].append((nm,) + m)
    out["bets"] = sorted(out["bets"])
    return out


def _mode(xs):
    return C.Counter(xs).most_common(1)[0][0] if xs else None


def isp_view(snap):
    """snapshot iSports (apiodds.LAST_SNAPS) -> (จำนวนเจ้า HDP, เส้น HDP ส่วนใหญ่, จำนวนเจ้า OU, เส้น OU ส่วนใหญ่)"""
    if not snap:
        return None
    hd, ou = snap.get("hdp") or [], snap.get("ou") or []
    return len(hd), _mode([r[4] for r in hd]), len(ou), _mode([r[4] for r in ou])


def _match(fx, ours, sim):
    """จับคู่ fixture ของ API-Football กับคู่ของเรา (ชื่อทีม + เวลาเตะ ±3 ชม.) -> [(rec, fixture, คะแนนชื่อ)]"""
    out = []
    for rec, ko in ours:
        f = rec.get("features") or {}
        best = None
        for x in fx:
            try:
                ts = x["fixture"]["timestamp"]
            except (KeyError, TypeError):
                continue
            if ko is not None and abs(ts - ko) > 3 * 3600:
                continue
            a, b = sim(f.get("home"), x["teams"]["home"]["name"]), sim(f.get("away"), x["teams"]["away"]["name"])
            if min(a, b) >= 0.45 and (best is None or a + b > best[1]):
                best = (x, a + b)
        if best:
            out.append((rec, best[0], round(best[1] / 2, 2)))
    return out


def probe(key, today, ours, sim, isp_snaps=None, now_ts=None):
    """-> dict ผลทดสอบ (ไม่มี key) · ours = [(rec, เวลาเตะเป็น epoch วินาที หรือ None)]
    ไม่ใช้ livescore._get_paced เพราะเป็นคนละ API คนละโควตา"""
    now_ts = now_ts or time.time()
    res = {"steps": [], "calls": 0}

    def call(name, path, params):
        if res["calls"]:
            time.sleep(AF_GAP)
        res["calls"] += 1
        d, err = _get(path, params, key)
        n = (d or {}).get("results") if isinstance(d, dict) else None
        res["steps"].append({"name": name, "path": path + ("?" + urllib.parse.urlencode(params) if params else ""),
                             "ok": err is None, "note": err or "ใช้ได้", "n": n})
        return (d or {}).get("response") if err is None else None, d

    st_, raw = call("สถานะบัญชี/โควตา", "/status", {})
    if isinstance(st_, dict):
        res["plan"] = (st_.get("subscription") or {}).get("plan")
        res["end"] = (st_.get("subscription") or {}).get("end")
        rq = st_.get("requests") or {}
        res["req"] = (rq.get("current"), rq.get("limit_day"))
    elif res["steps"][-1]["ok"] is False:
        return res                                        # key ใช้ไม่ได้ -> ไม่เปลืองครั้งต่อ
    bk, _ = call("รายชื่อเจ้ามือที่มีราคา", "/odds/bookmakers", {})
    if isinstance(bk, list):
        names = [str(b.get("name")) for b in bk]
        res["bookmakers"] = len(names)
        res["bk_sharp"] = [n for n in names if n.lower().replace(" ", "") in SHARP]
    fx, _ = call("ตารางแข่งวันนี้", "/fixtures", {"date": today, "timezone": AF_TZ})
    fx = fx if isinstance(fx, list) else []
    st_c = C.Counter(((x.get("fixture") or {}).get("status") or {}).get("short") for x in fx)
    res["fixtures"] = len(fx)
    res["leagues"] = len({(x.get("league") or {}).get("id") for x in fx})
    res["status"] = dict(st_c.most_common(8))
    done = [x for x in fx if ((x.get("fixture") or {}).get("status") or {}).get("short") in ("FT", "AET", "PEN")]
    res["ht_ok"] = sum(1 for x in done if ((x.get("score") or {}).get("halftime") or {}).get("home") is not None)
    res["ft_n"] = len(done)
    mt = _match(fx, ours, sim)
    res["ours"], res["ours_hit"] = len(ours), len(mt)
    res["pairs"] = []
    up = sorted([m for m in mt if m[1]["fixture"]["timestamp"] > now_ts], key=lambda m: m[1]["fixture"]["timestamp"])
    if up:
        tgt = [(m[0], m[1]) for m in up[:2]]
    else:                                                 # ไม่มีคู่ของเราที่ยังไม่เตะ -> ใช้คู่ที่ใกล้เตะที่สุดในตาราง
        ns = sorted([x for x in fx if x["fixture"]["timestamp"] > now_ts], key=lambda x: x["fixture"]["timestamp"])
        tgt = [(None, x) for x in ns[:2]]
    for i, (rec, x) in enumerate(tgt):
        if i and res["calls"] >= AF_CALLS - 2:
            break
        od, _ = call(f"ราคา คู่ที่ {i + 1}", "/odds", {"fixture": x["fixture"]["id"]})
        v = odds_view(od if isinstance(od, list) else [])
        mid = str(((rec or {}).get("api_auto") or {}).get("mid") or ((rec or {}).get("ls") or {}).get("mid") or "")
        res["pairs"].append({
            "name": f'{x["teams"]["home"]["name"]} v {x["teams"]["away"]["name"]}', "ko": x["fixture"]["date"],
            "league": (x.get("league") or {}).get("name"), "ours": bool(rec), "books": v["books"], "sharp": v["sharp"],
            "upd": v["upd"], "bets": v["bets"][:25], "ah_n": len(v["ah"]), "ou_n": len(v["ou"]),
            "ah_line": _mode([a[1] for a in v["ah"]]), "ou_line": _mode([a[1] for a in v["ou"]]),
            "ah": v["ah"][:12], "ou": v["ou"][:12], "raw": v["raw"], "isp": isp_view((isp_snaps or {}).get(mid)) if mid else None,
            "fid": x["fixture"]["id"]})
        if i == 0:
            inj, _ = call("ผู้เล่นเจ็บ/แบน (คู่ที่ 1)", "/injuries", {"fixture": x["fixture"]["id"]})
            res["injuries"] = [f'{(j.get("team") or {}).get("name")}: {(j.get("player") or {}).get("name")} ({(j.get("player") or {}).get("reason")})'
                               for j in (inj or [])][:20] if isinstance(inj, list) else None
    ours_ids = {m[1]["fixture"]["id"] for m in mt}
    live = sorted([x for x in fx if now_ts - 3 * 3600 <= x["fixture"]["timestamp"] <= now_ts],   # คู่ของเราก่อน (ลีกเล็กมักไม่มีตัวจริง)
                  key=lambda x: (x["fixture"]["id"] not in ours_ids, -x["fixture"]["timestamp"]))
    if live and res["calls"] < AF_CALLS:                 # รายชื่อตัวจริงของคู่ที่เพิ่งเตะ (ประกาศแล้วแน่นอน)
        x = live[0]
        lu, _ = call("รายชื่อตัวจริง (คู่ที่เพิ่งเตะ)", "/fixtures/lineups", {"fixture": x["fixture"]["id"]})
        res["lineup"] = {"name": f'{x["teams"]["home"]["name"]} v {x["teams"]["away"]["name"]}',
                         "teams": [{"team": (t.get("team") or {}).get("name"), "formation": t.get("formation"),
                                    "xi": len(t.get("startXI") or []), "sub": len(t.get("substitutes") or [])}
                                   for t in (lu or [])] if isinstance(lu, list) else None}
    return res


def summary(res, at):
    """เก็บย่อลง state (ไม่มีรายชื่อเจ้าแต่ละราย)"""
    keep = {k: res.get(k) for k in ("plan", "end", "req", "bookmakers", "bk_sharp", "fixtures", "leagues", "status",
                                    "ht_ok", "ft_n", "ours", "ours_hit", "injuries", "lineup", "calls")}
    keep["at"] = at
    keep["steps"] = [(s["name"], s["ok"], s["note"], s["n"]) for s in res.get("steps") or []]
    keep["pairs"] = [{k: p.get(k) for k in ("name", "ko", "league", "ours", "books", "sharp", "upd", "ah_n", "ou_n",
                                             "ah_line", "ou_line", "isp", "bets", "ah", "ou", "raw")} for p in res.get("pairs") or []]
    return keep

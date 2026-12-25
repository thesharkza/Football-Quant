"""ตารางจับคู่ทีม iSports ↔ API-Football (21 ธ.ค. 2026 · เจ้าของสั่ง เตรียมย้ายไป API-Football ในอนาคต)

· ไม่ใช้โควตา iSports: ใช้ตารางแข่ง iSports ที่อยู่ในแคชแล้ว (livescore._CACHE จากปุ่ม/งานเบื้องหลังเดิม)
· API-Football: fixtures?date= (เวลาไทย) วันละ 1 ครั้งต่อวันที่ · วันที่ผ่านไปแล้วดึงครั้งเดียว · วันนี้/อนาคตดึงซ้ำทุก TM_REFRESH ชม.
  ไม่เกิน TM_AF_DAY ครั้ง/วัน (จากโควตาฟรี 100/วัน)
· จับคู่นัด: เวลาเตะตรงกัน (±TM_TS นาที) + ชื่อทีมคล้าย (livescore.sim) หรือรหัสทีมที่จับคู่ไว้แล้ว
  ชัดเจน = ทั้งสองทีม ≥ TM_TEAM และเฉลี่ย ≥ TM_AVG และนำตัวเลือกถัดไป ≥ TM_MARGIN
  ไม่ชัด (เวลาตรงแต่ชื่อต่าง เช่น Al Ahli Jeddah / Al-Ahli Saudi) -> ให้ Gemini เลือก (ไม่ค้นเว็บ) ครั้งละไม่เกิน TM_GEM_BATCH คู่
  ไม่เกิน TM_GEM_DAY ครั้ง/วัน · Gemini เลือกได้เฉพาะในตัวเลือกที่เวลาเตะตรงกันเท่านั้น
· ได้นัด -> ได้ทีม 2 ทีม + ลีก · ทีมที่เคยจับคู่ไว้แล้วแต่ได้ค่าใหม่ไม่ตรง = ไม่เขียนทับ นับเป็น "ขัดกัน"
· ไฟล์ team_map.json (มีชื่อทีม) · state["team_map"] เก็บแบบย่อ {รหัส iSports: [รหัส API-Football, ที่มา]} (ซิงก์ขึ้นชีต · กู้คืนหลังรีบูต)"""
import json
import os
import time
from datetime import datetime, timedelta

import football_quant_v58 as q

TM_FILE = "team_map.json"
TM_GAP = 30 * 60                 # วินาทีระหว่างรอบ
TM_AF_DAY = 300                  # แผน 7,500/วัน (23 ธ.ค. 2026 · เดิม 20 ตอนแผนฟรี)
TM_AF_STEP = 12                  # ครั้งต่อรอบ
TM_REFRESH = 6                   # ชม.: วันนี้/อนาคต ดึง fixtures ซ้ำ
TM_TS = 10                       # นาที
TM_TEAM, TM_AVG, TM_MARGIN = 0.6, 0.72, 0.15
TM_GEM_MIN = 0.3                 # ส่งให้ Gemini เมื่อคะแนนชื่อดีที่สุด ≥ เท่านี้
TM_GEM_BATCH = 40
TM_GEM_DAY = 10
TM_KEEP_DAYS = 4                 # fixtures ของ API-Football ที่เก็บในไฟล์
# ช่วงโควตาพิเศษของ iSports (ถึง 31 ธ.ค. 2026): จับคู่ทีมให้มากที่สุด
# ดึงตาราง iSports ย้อนหลัง TM_BACK วันเพิ่ม (วันละ 1 ครั้งต่อวันที่ · ผ่าน livescore นับโควตา) และใช้ API-Football ได้ TM_AF_BOOST ครั้ง/วัน
TM_BACK = 14
TM_ISP_STEP = 2                  # วันที่ย้อนหลังที่ดึงต่อรอบ
TM_AF_BOOST = 300                # แผน 7,500/วัน (23 ธ.ค. 2026)
TM_KEEP_BOOST = TM_BACK + 2
# 25 ธ.ค. 2026 เจ้าของขอ: ระหว่างที่ iSports ยังใช้ได้ ผูกรหัสคู่ iSports -> fixture API-Football ให้ครบย้อนถึง TM_BACK_FROM
# (ระเบียน/ไม้ที่ใช้รหัส iSports เริ่ม 1 ธ.ค.) และสำรองคู่ที่ระเบียน/ไม้อ้างถึงขึ้น state["team_map"]["p"] -> หลัง iSports หมดสิทธิ์/รีบูตยังหาผลได้
TM_BACK_FROM = "2026-12-01"
TM_PAIRS_MAX = 40000             # นัดที่จับแล้วในไฟล์ (เดิม 6000 ≈ 1 สัปดาห์)


def back_days(now):
    """จำนวนวันย้อนหลังที่ดึงตาราง iSports/ fixtures API-Football (ถึง TM_BACK_FROM แต่ไม่น้อยกว่า TM_BACK)"""
    try:
        return max(TM_BACK, (now - datetime.strptime(TM_BACK_FROM, "%Y-%m-%d")).days)
    except ValueError:
        return TM_BACK


def _boost():
    try:
        import livescore as LS
        return LS.boost_on()
    except Exception:  # noqa
        return False


def isp_back(isp_key, now):
    """ดึงตาราง iSports ของวันที่ย้อนหลังที่ยังไม่อยู่ในแคช (ใหม่ก่อน) -> จำนวนวันที่ดึง"""
    import livescore as LS
    if not isp_key or not _boost() or LS.calls_today() >= LS.cap(120):
        return 0
    n = 0
    for i in range(1, back_days(now) + 1):
        ds = (now - timedelta(days=i)).strftime("%Y-%m-%d")
        if ds in LS._CACHE:
            continue
        if n >= TM_ISP_STEP:
            break
        try:
            LS.fetch_day(ds, isp_key, LS.TTL_OLD)
        except LS.LSError:
            pass
        n += 1
    return n
SRC = {"name": "n", "id": "i", "gemini": "g"}
SRC_TH = {"n": "ชื่อ+เวลา", "i": "รหัสทีมเดิม", "g": "Gemini"}


def _now():
    return datetime.strptime(q.now_th("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M")


def load(data_dir):
    try:
        with open(os.path.join(data_dir, TM_FILE), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    for k in ("teams", "leagues", "afx", "af_at", "pairs", "day", "gem_tried"):
        d.setdefault(k, {})
    d.setdefault("conf", 0)
    return d


def save(data_dir, d):
    p = os.path.join(data_dir, TM_FILE)
    tmp = q.tmp_name(p)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, p)


def _used(d, kind, now):
    return d["day"].get(f"{kind}|{now:%Y-%m-%d}", 0)


def _bump(d, kind, now):
    k = f"{kind}|{now:%Y-%m-%d}"
    d["day"][k] = d["day"].get(k, 0) + 1


def _isp_rows():
    """แถวตารางแข่ง iSports ในแคช -> [(mid, ts UTC, hid, hname, aid, aname, lgid, lgname)]"""
    import livescore as LS
    out = {}
    for _d, (_t, rows) in list(LS._CACHE.items()):
        for m in rows or []:
            k = LS.kick(m)
            if not k or not m.get("matchId") or not m.get("homeId"):
                continue
            ts = int((k - timedelta(hours=7) - datetime(1970, 1, 1)).total_seconds())
            out[str(m["matchId"])] = (str(m["matchId"]), ts, str(m.get("homeId")), m.get("homeName") or "", str(m.get("awayId")),
                                      m.get("awayName") or "", str(m.get("leagueId") or ""), m.get("leagueShortName") or m.get("leagueName") or "")
    return list(out.values())


def _af_dates(rows):
    """วันที่ (เวลาไทย) ที่ต้องมี fixtures ของ API-Football"""
    return sorted({(datetime(1970, 1, 1) + timedelta(seconds=r[1] + 7 * 3600)).strftime("%Y-%m-%d") for r in rows})


def fetch_af(d, key, now, dates):
    """ดึง fixtures ของวันที่ที่ยังไม่มี/เก่า -> จำนวนครั้งที่เรียก"""
    import apifootball as AF
    n = 0
    today = now.strftime("%Y-%m-%d")
    for ds in sorted(dates, reverse=True):
        if n >= TM_AF_STEP or _used(d, "af", now) >= (TM_AF_BOOST if _boost() else TM_AF_DAY):
            break
        at = d["af_at"].get(ds)
        if at and (ds < today or (now - datetime.strptime(at, "%Y-%m-%d %H:%M")).total_seconds() < TM_REFRESH * 3600):
            continue
        _bump(d, "af", now)
        n += 1
        resp, err = AF._get("/fixtures", {"date": ds, "timezone": AF.AF_TZ}, key)
        if err or not isinstance(resp, dict):
            d["err"] = f"{ds}: {err or 'ไม่มีข้อมูล'}"
            continue
        fx = []
        for x in resp.get("response") or []:
            try:
                fx.append([x["fixture"]["id"], int(x["fixture"]["timestamp"]), x["league"]["id"], x["league"]["name"],
                           (x["league"].get("country") or ""), x["teams"]["home"]["id"], x["teams"]["home"]["name"],
                           x["teams"]["away"]["id"], x["teams"]["away"]["name"]])
            except (KeyError, TypeError, ValueError):
                continue
        d["afx"][ds] = fx
        d["af_at"][ds] = now.strftime("%Y-%m-%d %H:%M")
        d.pop("err", None)
    lim = (now - timedelta(days=back_days(now) + 2 if _boost() else TM_KEEP_DAYS)).strftime("%Y-%m-%d")
    for ds in [x for x in d["afx"] if x < lim]:
        d["afx"].pop(ds, None)
    return n


def _score(d, r, x):
    """คะแนนชื่อของนัด iSports r กับ fixture x (รหัสทีมที่จับคู่ไว้แล้วตรง = 1.0)"""
    import livescore as LS
    out = []
    for iid, inm, aid, anm in ((r[2], r[3], x[5], x[6]), (r[4], r[5], x[7], x[8])):
        t = d["teams"].get(iid)
        if t and str(t.get("af")) == str(aid):
            out.append(1.0)
        elif t and t.get("af"):
            out.append(0.0)                                # รู้แล้วว่าทีมนี้คือทีมอื่น
        else:
            out.append(LS.sim(inm, anm))
    return out


def _link(d, r, x, src, now):
    """บันทึกนัด + ทีม + ลีก -> True ถ้ามีทีมใหม่"""
    new = False
    d["pairs"][r[0]] = [x[0], SRC[src]]
    for iid, inm, aid, anm in ((r[2], r[3], x[5], x[6]), (r[4], r[5], x[7], x[8])):
        t = d["teams"].get(iid)
        if t is None:
            d["teams"][iid] = {"af": aid, "n": inm, "afn": anm, "src": SRC[src], "at": now.strftime("%Y-%m-%d"), "c": 1}
            new = True
        elif str(t.get("af")) == str(aid):
            t["c"] = t.get("c", 1) + 1
        else:
            d["conf"] = d.get("conf", 0) + 1
            t.setdefault("x", [])
            if aid not in t["x"]:
                t["x"] = (t["x"] + [aid])[-3:]
    if r[6] and r[6] not in d["leagues"]:
        d["leagues"][r[6]] = {"af": x[2], "n": r[7], "afn": f"{x[3]} ({x[4]})" if x[4] else x[3]}
    return new


def match(d, now):
    """จับคู่นัดที่ยังไม่ได้จับ -> (จำนวนที่จับได้ชัด, [รายการไม่ชัดสำหรับ Gemini])"""
    fx = [x for v in d["afx"].values() for x in v]
    by_ts = {}
    for x in fx:
        by_ts.setdefault(x[1] // 600, []).append(x)
    got, amb = 0, []
    for r in _isp_rows():
        if r[0] in d["pairs"]:
            continue
        cands = []
        for b in (r[1] // 600 - 1, r[1] // 600, r[1] // 600 + 1):
            cands += [x for x in by_ts.get(b, []) if abs(x[1] - r[1]) <= TM_TS * 60]
        if not cands:
            continue
        sc = sorted(((_score(d, r, x), x) for x in cands), key=lambda y: -sum(y[0]))
        (s0, x0) = sc[0]
        avg0 = sum(s0) / 2
        nxt = sum(sc[1][0]) / 2 if len(sc) > 1 else 0
        known = all(str((d["teams"].get(t) or {}).get("af")) == str(a) for t, a in ((r[2], x0[5]), (r[4], x0[7])))
        src = "id" if known else "name"
        if min(s0) >= TM_TEAM and avg0 >= TM_AVG and avg0 - nxt >= TM_MARGIN:
            _link(d, r, x0, src, now)
            got += 1
        elif avg0 >= TM_GEM_MIN and r[0] not in d["gem_tried"]:
            amb.append((r, [x for _s, x in sc[:4]]))
    return got, amb


GEM_PROMPT = """จับคู่นัดฟุตบอลจากสองแหล่งข้อมูล (ชื่อทีมสะกดต่างกันได้ · เวลาเตะตรงกันแล้วทุกตัวเลือก)
แต่ละข้อมีนัดจาก iSports และตัวเลือกจาก API-Football ให้เลือกตัวเลือกที่เป็นนัดเดียวกันจริง (ทีมเดียวกันทั้งเจ้าบ้านและทีมเยือน)
ถ้าไม่มีตัวเลือกไหนใช่ หรือไม่แน่ใจ ให้ตอบ null · ห้ามเดา · ระวังทีมชุดใหญ่/ทีมสำรอง/ทีมเยาวชน/ทีมหญิง ที่ชื่อคล้ายกัน
ตอบเป็น JSON อย่างเดียว: {"picks": [{"i": เลขข้อ, "pick": เลขตัวเลือก หรือ null}]}

"""


def gemini_pick(amb, opts):
    """-> {เลขข้อ: ตัวเลือกที่เลือก} · เรียก Gemini 1 ครั้ง ไม่ค้นเว็บ"""
    import askai as A
    lines = []
    for i, (r, cs) in enumerate(amb):
        lines.append(f"ข้อ {i}: iSports: {r[3]} v {r[5]} · ลีก {r[7]}")
        for j, x in enumerate(cs):
            lines.append(f"  ตัวเลือก {j}: {x[6]} v {x[8]} · ลีก {x[3]} ({x[4]})")
    model = opts.get("model_ai") or A.MODEL_AI
    with q.gem_tag("🔗 จับคู่ทีม"):
        data = q._post_json(q.GEMINI_URL.format(model=model), {"content-type": "application/json", "x-goog-api-key": opts["api_key"]},
                            {"contents": [{"role": "user", "parts": [{"text": GEM_PROMPT + "\n".join(lines)}]}],
                             "generationConfig": {"maxOutputTokens": 4096, "temperature": 0}}, tries=2, retry_timeout=False)
    cand = (data.get("candidates") or [{}])[0]
    text = "".join(pt.get("text", "") for pt in (cand.get("content") or {}).get("parts", []) if not pt.get("thought"))
    try:
        raw = q.parse_json_reply(text)
    except (SystemExit, Exception):  # noqa  # เผื่อตอบเป็น list ล้วน
        import re
        m = re.search(r"\[.*\]", text, re.S)
        raw = json.loads(m.group(0)) if m else []
    if isinstance(raw, dict):
        raw = raw.get("picks") or []
    out = {}
    for y in raw if isinstance(raw, list) else []:
        try:
            i, p = int(y.get("i")), y.get("pick")
            if p is not None and 0 <= i < len(amb) and 0 <= int(p) < len(amb[i][1]):
                out[i] = int(p)
        except (TypeError, ValueError, AttributeError):
            continue
    return out


def step(data_dir, af_key, opts, now=None, isp_key=None):
    """หนึ่งรอบ (เรียกจากเธรด aiauto ทุก TM_GAP) -> dict สรุป"""
    now = now or _now()
    d = load(data_dir)
    if time.time() - d.get("t", 0) < TM_GAP:
        return None
    d["t"] = time.time()
    n_isp = isp_back(isp_key, now) if af_key else 0
    rows = _isp_rows()
    n_af = fetch_af(d, af_key, now, _af_dates(rows)) if af_key else 0
    got, amb = match(d, now)
    g = 0
    if amb and (opts or {}).get("api_key") and _used(d, "gem", now) < TM_GEM_DAY and q.gem_job_ok("tm"):
        amb = amb[:TM_GEM_BATCH]
        _bump(d, "gem", now)
        try:
            picks = gemini_pick(amb, opts)
        except (SystemExit, Exception) as e:  # noqa
            picks = {}
            d["err"] = f"Gemini: {type(e).__name__}: {str(e)[:120]}"
        for i, (r, cs) in enumerate(amb):
            d["gem_tried"][r[0]] = now.strftime("%Y-%m-%d")
            if i in picks:
                _link(d, r, cs[picks[i]], "gemini", now)
                g += 1
    lim = (now - timedelta(days=TM_KEEP_DAYS)).strftime("%Y-%m-%d")
    for k in [k for k, v in d["gem_tried"].items() if v < lim]:
        d["gem_tried"].pop(k)
    for k in [k for k in d["day"] if k.split("|")[-1] < lim]:
        d["day"].pop(k)
    if len(d["pairs"]) > TM_PAIRS_MAX:                   # นัดที่จับแล้ว (กันจับซ้ำ) เก็บเฉพาะล่าสุด
        for k in list(d["pairs"])[:len(d["pairs"]) - TM_PAIRS_MAX]:
            d["pairs"].pop(k)
    d["last"] = {"at": now.strftime("%Y-%m-%d %H:%M"), "isp": n_isp, "af": n_af, "name": got, "gemini": g, "amb": len(amb)}
    save(data_dir, d)
    return d["last"]


def mirror(state, data_dir):
    """ไฟล์ -> state["team_map"] แบบย่อ -> True ถ้าเปลี่ยน"""
    d = load(data_dir)
    sm = state.setdefault("team_map", {"t": {}, "l": {}})
    ch = False
    for iid, t in d["teams"].items():
        v = [t["af"], t.get("src", "n")]
        if sm["t"].get(iid) != v:
            sm["t"][iid] = v
            ch = True
    for lid, lg in d["leagues"].items():
        if sm["l"].get(lid) != lg["af"]:
            sm["l"][lid] = lg["af"]
            ch = True
    if sm.get("c") != d.get("conf", 0):
        sm["c"] = d.get("conf", 0)
        ch = True
    try:
        need = needed_mids(state, q.hist_ro(data_dir))
    except Exception:  # noqa
        need = set()
    sp = sm.setdefault("p", {})
    for mid in need:
        pr = d["pairs"].get(mid)
        if isinstance(pr, list) and pr and sp.get(mid) != pr[0]:
            sp[mid] = pr[0]
            ch = True
    return ch


def _mids_in(v, out, depth=0):
    if depth > 3:
        return
    if isinstance(v, dict):
        m = v.get("mid")
        if m is not None and not isinstance(m, (dict, list)):
            out.add(str(m))
        for x in v.values():
            if isinstance(x, (dict, list)):
                _mids_in(x, out, depth + 1)
    elif isinstance(v, list):
        for x in v:
            if isinstance(x, (dict, list)):
                _mids_in(x, out, depth + 1)


def needed_mids(state, history):
    """รหัสคู่ iSports ที่ระเบียน/ไม้ในระบบอ้างถึง (ต้องหาผล/ราคาปิด/เหตุการณ์ในสนามผ่าน API-Football ต่อ)"""
    out = set()
    for r in history or []:
        for k in ("api_auto", "ls"):
            m = (r.get(k) or {}).get("mid") if isinstance(r.get(k), dict) else None
            if m:
                out.add(str(m))
    for k, v in (state or {}).items():
        if k.startswith(("api_", "fh_auto", "ai_dir", "ai_news")) and isinstance(v, (dict, list)):
            _mids_in(v, out)
    return {m for m in out if m and not m.startswith("af") and m.isdigit()}


def restore(state, data_dir):
    """หลังรีบูต: state -> ไฟล์ (ไม่มีชื่อทีม · ไม่เขียนทับ)"""
    sm = state.get("team_map") or {}
    if not (sm.get("t") or sm.get("p")):
        return
    d = load(data_dir)
    add = 0
    for iid, v in sm["t"].items():
        if iid not in d["teams"]:
            d["teams"][iid] = {"af": v[0], "src": v[1], "n": "", "afn": ""}
            add += 1
    for lid, af in (sm.get("l") or {}).items():
        if lid not in d["leagues"]:
            d["leagues"][lid] = {"af": af, "n": "", "afn": ""}
            add += 1
    for mid, fid in (sm.get("p") or {}).items():
        if mid not in d["pairs"]:
            d["pairs"][mid] = [fid, "s"]                 # s = กู้จาก state
            add += 1
    if add:
        save(data_dir, d)


def summary(state, data_dir):
    d = load(data_dir)
    sm = state.get("team_map") or {}
    t = d["teams"] or {k: {"src": v[1]} for k, v in (sm.get("t") or {}).items()}
    by = {}
    for v in t.values():
        by[v.get("src", "n")] = by.get(v.get("src", "n"), 0) + 1
    return {"teams": len(t), "by": by, "leagues": len(d["leagues"] or sm.get("l") or {}), "conf": d.get("conf", sm.get("c", 0)),
            "last": d.get("last"), "err": d.get("err"), "af_today": _used(d, "af", _now()), "gem_today": _used(d, "gem", _now())}


def csv_rows(data_dir):
    d = load(data_dir)
    lg = d["leagues"]
    return [{"iSports team id": k, "ชื่อ iSports": v.get("n", ""), "API-Football team id": v.get("af"), "ชื่อ API-Football": v.get("afn", ""),
             "ที่มา": SRC_TH.get(v.get("src"), v.get("src")), "เจอกี่นัด": v.get("c", 1), "ขัดกับ": ",".join(str(x) for x in v.get("x") or [])}
            for k, v in d["teams"].items()], [
        {"iSports league id": k, "ชื่อ iSports": v.get("n", ""), "API-Football league id": v.get("af"), "ชื่อ API-Football": v.get("afn", "")}
        for k, v in lg.items()]


_LOADED_AT = time.time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

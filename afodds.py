"""ราคาจาก API-Football แทน iSports odds/main (23 ธ.ค. 2026 · เจ้าของซื้อแผน Pro 7,500 ครั้ง/วัน แล้วสั่ง "ย้ายราคาทั้งหมดทันที")

ให้ผลรูปแบบเดียวกับ apiodds.parse (ระบบ ④–⑬ ใช้ต่อได้โดยไม่แก้กฎ):
  {mid iSports (str): {"hdp"/"ou"/"hdph"/"ouh": [[รหัสเจ้า, เรตเปิด, น้ำ, น้ำ, เรตล่าสุด, น้ำ, น้ำ]], "x12": [[รหัสเจ้า, เปิด H D A, ล่าสุด H D A]]}}
· ใช้รหัสคู่ของ iSports เป็นกุญแจ (ตารางจับคู่ทีม 🔗 teammap: pairs = นัด iSports -> fixture API-Football) เพื่อให้ระเบียน/ตารางแข่ง/ระบบเดิมใช้ได้
  นัดที่ยังจับคู่ไม่ได้ = ไม่มีราคา (ไม่ใช้ราคา iSports แทน · ไม่ปนสองแหล่ง)
· รหัสเจ้า: Pinnacle = "47" · Sbobet = "31" · Bet365 = "8" (รหัสเดียวกับ iSports ที่ระบบ ⑧ ⑨ อ้างถึง) · เจ้าอื่น = "af<รหัส API-Football>"
· ราคาเปิด: API-Football ไม่มีราคาเปิด -> ใช้ราคาแรกที่แอปเห็นของแต่ละเจ้า/ตลาด (เก็บใน api_odds.json "afopen")
  สแกนคู่ที่จะเตะภายใน AFS_AHEAD ชม. -> "ราคาเปิด" = ราคาแรกที่เห็นภายในช่วงนั้น (ต่างจาก iSports ที่ให้ราคาเปิดของเจ้ามือ)
· เรตแฮนดิแคปมุมเจ้าบ้าน ลบ = เจ้าบ้านต่อ (เหมือนหลัง apiodds.parse) · ค่าน้ำฮ่องกง = ราคายุโรป − 1
· ดึงสองแบบ: สแกนทุกคู่ (odds?date= ทีละหน้า) ทุก apiodds.AO_SCAN_GAP · ดึงเฉพาะคู่ (odds?fixture=) ช่วงใกล้เตะ/ระเบียนของเรา
"""
import time
from datetime import datetime, timedelta, timezone

AFS_AHEAD = 12                   # ชม.: สแกนเก็บราคาคู่ที่จะเตะภายในเท่านี้
AFS_MAX_PAGES = 150              # หน้าสูงสุดต่อวันที่ต่อการสแกน
AFS_DAY = 5500                   # ครั้ง/วัน (ไทย): เกินแล้วหยุดสแกนทุกคู่ ดึงเฉพาะคู่ใกล้เตะ/ระเบียนของเรา (แผน 7,500 · เผื่อตารางจับคู่ทีม/สกอร์)
AFS_FIX_DAY = 6500               # ครั้ง/วัน: เพดานรวมทั้งสแกน + ดึงเฉพาะคู่
AFS_FIX_MAX = 40                 # คู่สูงสุดที่ดึงแยกต่อรอบ
AFS_OPEN_KEEP_H = 30             # ชม.หลังเตะ: ลบราคาเปิดที่จำไว้
AFS_FX_GAP = 60                  # นาที: ตารางแข่ง API-Football (fixtures?date=) ของวันนี้/พรุ่งนี้ ดึงใหม่ทุกเท่านี้ (เมื่อวาน: จนกว่าทุกคู่จบ)
AFS_FX_KEEP = 3                  # วัน: เก็บตารางแข่งย้อนหลังไว้ใส่ผลไม้
# สถานะ API-Football -> รหัสสถานะแบบ iSports (livescore: 0 ยังไม่เตะ · 1 ครึ่งแรก · 2 พักครึ่ง · 3 ครึ่งหลัง · 4 ต่อเวลา · -1 จบ · -10..-14 เลื่อน/ยกเลิก)
ST_MAP = {"TBD": 0, "NS": 0, "1H": 1, "HT": 2, "2H": 3, "ET": 4, "BT": 4, "P": 4, "LIVE": 3, "FT": -1, "AET": -1, "PEN": -1,
          "SUSP": -10, "INT": -10, "ABD": -11, "CANC": -12, "AWD": -13, "WO": -13, "PST": -14}
BOOK_ID = {"pinnacle": "47", "sbobet": "31", "sbo": "31", "bet365": "8"}
BETS = {"Asian Handicap": "hdp", "Goals Over/Under": "ou", "Asian Handicap First Half": "hdph",
        "Goals Over/Under First Half": "ouh", "Match Winner": "x12"}
STATUS = {}


def _af():
    import apifootball as AF
    return AF


def book_code(bk):
    nm = str(bk.get("name") or "").lower().replace(" ", "")
    return BOOK_ID.get(nm) or f"af{bk.get('id')}"


def _x12(values):
    o = {}
    for v in values or []:
        try:
            o[str(v.get("value"))] = float(v.get("odd"))
        except (TypeError, ValueError):
            pass
    h, d, a = o.get("Home"), o.get("Draw"), o.get("Away")
    if not (h and d and a) or not all(1.01 <= x <= 200 for x in (h, d, a)):
        return None
    return [round(h, 3), round(d, 3), round(a, 3)]


def _o05(values):
    """ราคาสูง/ต่ำครึ่งแรกที่เรต 0.5 -> (น้ำสูง, น้ำต่ำ) ค่าน้ำฮ่องกง หรือ None"""
    o = {}
    for v in values or []:
        try:
            o[str(v.get("value")).strip()] = float(v.get("odd"))
        except (TypeError, ValueError):
            pass
    ov, un = o.get("Over 0.5"), o.get("Under 0.5")
    if not (ov and un) or not (1.03 <= ov <= 4.0 and 1.03 <= un <= 12.0):
        return None
    return round(ov - 1, 3), round(un - 1, 3)


def item_snap(item, opens):
    """หนึ่ง fixture ของ /odds -> snap รูปแบบ apiodds.parse · opens = ราคาเปิดที่จำไว้ของคู่นี้ (แก้ไขในที่)"""
    import apiodds as AO
    AF = _af()
    snap = {k: [] for k, _ in AO.KINDS}
    for bk in item.get("bookmakers") or []:
        code = book_code(bk)
        if code in AO.SKIP_BOOKS:
            continue
        for b in bk.get("bets") or []:
            kind = BETS.get(str(b.get("name") or ""))
            if not kind:
                continue
            if kind == "ouh":                            # ⑭ สูงครึ่งแรก 0.5 (25 ธ.ค. 2026) · เก็บแยก ไม่กระทบเรตหลัก
                o5 = _o05(b.get("values"))
                if o5:
                    snap.setdefault("o05", []).append([code, o5[0], o5[1]])
            if kind == "x12":
                cur = _x12(b.get("values"))
            elif kind in ("hdp", "hdph"):
                m = AF._ah_main(b.get("values"))
                cur = [m[0], m[1], m[2]] if m else None
            else:
                m = AF._ou_main(b.get("values"))
                cur = [m[0], m[1], m[2]] if m else None
            if not cur:
                continue
            if kind != "x12" and not all(AO.W_MIN <= w <= AO.W_MAX for w in (cur[1], cur[2])):
                continue
            op = opens.setdefault(kind, {}).setdefault(code, list(cur))
            snap.setdefault(kind, []).append([code] + [round(float(x), 3) for x in op] + [round(float(x), 3) for x in cur])
    return snap


def note_upd(db, mid, item, now):
    """⏱️ ความสดของราคา (26 ธ.ค. 2026 เจ้าของสั่ง): จำเวลาที่ API-Football อัปเดตราคาครั้งล่าสุดของคู่นี้ที่เห็นก่อนเตะ
    db["afupd"][mid] = [เวลาอัปเดต (ไทย "YYYY-MM-DD HH:MM"), เวลาเตะ] · ดูอย่างเดียว ไม่เปลี่ยนกฎหรือการนับของระบบใด"""
    ko = _ko(item)
    try:
        u = datetime.fromisoformat(str(item.get("update"))).astimezone(timezone.utc).replace(tzinfo=None) + timedelta(hours=7)
    except (TypeError, ValueError):
        return
    if ko is None or now.replace(tzinfo=None) >= ko:
        return
    db.setdefault("afupd", {})[mid] = [u.strftime("%Y-%m-%d %H:%M"), ko.strftime("%Y-%m-%d %H:%M")]


def note_early(db, mid, item, ko):
    """⑬ รุ่น 2 (26 ธ.ค. 2026 เจ้าของเลือก): ราคาแรกสุดที่แอปเห็นของแต่ละเจ้า/ตลาด จากทุกคู่ในหน้าที่สแกนอยู่แล้ว
    (ไม่จำกัด AFS_AHEAD 12 ชม. -> ราว 12–36 ชม. ก่อนเตะ · ไม่เรียก API เพิ่ม) -> db["afearly"][mid][kind][book] = [เรต, น้ำ a, น้ำ b]
    ใช้เป็นราคาเปิดของ ⑬ (hdp/ou) และ ⑫ v3 (ouh/hdph · 27 ธ.ค. 2026) · ⑦ ยังใช้ afopen เดิม"""
    o = _opens({"afopen": db.setdefault("afearly", {})}, mid, ko)
    item_snap(item, o)
    for k in [k for k in o if k not in ("hdp", "ou", "ouh", "hdph", "_ko")]:   # เก็บเฉพาะตลาดที่ ⑬ ⑫ ใช้ (ไฟล์เล็ก)
        o.pop(k, None)


def _ko(item):
    try:
        return datetime(1970, 1, 1) + timedelta(seconds=int(item["fixture"]["timestamp"]) + 7 * 3600)
    except (KeyError, TypeError, ValueError):
        return None


def mid_of(fid, f2m=None):
    """fixture API-Football -> รหัสคู่ที่ระบบใช้ = "af<fid>" (24 ธ.ค. 2026 ย้ายทุกอย่างมา API-Football · ระเบียน/ไม้เดิมที่ใช้รหัส iSports
    หาเจอผ่าน alias() จากตารางจับคู่ทีม 🔗)"""
    return f"af{fid}"


def is_af(mid):
    return str(mid or "").startswith("af")


def alias(mid, m2f):
    """รหัสคู่ใดก็ได้ -> รหัส "af…" (รหัส iSports แปลงผ่านตารางจับคู่ทีม) หรือ None"""
    mid = str(mid or "")
    if is_af(mid):
        return mid
    f = m2f.get(mid)
    return f"af{f}" if f else None


ROWS = globals().get("ROWS", {})          # {รหัสคู่: แถวแบบ iSports} ในหน่วยความจำ (ปุ่มดึงสกอร์/บันทึกผลอัตโนมัติใช้) · อัปเดตทุกรอบ apiodds.cycle


def rows_all(db, tm):
    """แถวตาราง API-Football + alias รหัส iSports ของคู่ที่จับคู่แล้ว (ใช้ค้นทีละคู่เท่านั้น ห้ามวนสร้างไม้ซ้ำ)"""
    out = sched(db, tm)
    _f2m, m2f = fid_index(tm)
    for imid, fid in m2f.items():
        m = out.get(f"af{fid}")
        if m and imid not in out:
            out[imid] = m
    ROWS.clear()
    ROWS.update(out)
    return out


def fixtures(db, key, now):
    """ตารางแข่ง API-Football ของเมื่อวาน (ถ้ายังมีคู่ไม่จบ)/วันนี้/พรุ่งนี้ -> จำนวนครั้งที่เรียก (ไม่พึ่งตาราง iSports · 23 ธ.ค. 2026 iSports หมดโควตา)
    เก็บใน db["afsx"] = {วันที่: [[fid, ts, ลีก, ประเทศ, เจ้าบ้าน, เยือน, สถานะ, ft_h, ft_a, ht_h, ht_a]]}"""
    AF = _af()
    fx, at = db.setdefault("afsx", {}), db.setdefault("afsx_at", {})
    n = 0
    days = [(now + timedelta(days=k)).strftime("%Y-%m-%d") for k in (-1, 0, 1)]
    for ds in days:
        t = at.get(ds)
        if t and (now - datetime.strptime(t, "%Y-%m-%d %H:%M")).total_seconds() < AFS_FX_GAP * 60:
            continue
        if ds == days[0] and ds in fx and all(r[6] not in ("NS", "TBD", "1H", "HT", "2H", "ET", "BT", "P", "LIVE") for r in fx[ds]):
            continue                                   # เมื่อวานจบหมดแล้ว
        if used(db, now) >= AFS_FIX_DAY:
            break
        resp, err = AF._get("/fixtures", {"date": ds, "timezone": AF.AF_TZ}, key)
        n += 1
        _count(db, now)
        if err or not isinstance(resp, dict):
            STATUS["err"] = f"ตารางแข่ง {ds}: {err or 'ไม่มีข้อมูล'}"
            continue
        rows = []
        for x in resp.get("response") or []:
            try:
                sc, ht = x.get("score") or {}, (x.get("score") or {}).get("halftime") or {}
                ft = sc.get("fulltime") or {}
                g = x.get("goals") or {}
                rows.append([x["fixture"]["id"], int(x["fixture"]["timestamp"]), x["league"]["name"], x["league"].get("country") or "",
                             x["teams"]["home"]["name"], x["teams"]["away"]["name"], (x["fixture"].get("status") or {}).get("short") or "",
                             ft.get("home") if ft.get("home") is not None else g.get("home"),
                             ft.get("away") if ft.get("away") is not None else g.get("away"), ht.get("home"), ht.get("away"),
                             x["league"].get("id"), x["league"].get("season"), x["teams"]["home"].get("id"), x["teams"]["away"].get("id")])
            except (KeyError, TypeError, ValueError):
                continue
        fx[ds] = rows
        at[ds] = now.strftime("%Y-%m-%d %H:%M")
    lim = (now - timedelta(days=AFS_FX_KEEP)).strftime("%Y-%m-%d")
    for ds in [x for x in fx if x < lim]:
        fx.pop(ds, None)
        at.pop(ds, None)
    STATUS["fx_n"] = sum(len(v) for v in fx.values())
    return n


def row_is(r, mid):
    """แถวตาราง API-Football -> แถวแบบตาราง iSports (ที่ระบบราคา/apiresult ใช้)"""
    ko = datetime(1970, 1, 1) + timedelta(seconds=int(r[1]) + 7 * 3600)
    st_ = ST_MAP.get(r[6], 0)
    m = {"matchId": mid, "matchTime": ko.strftime("%d-%m-%Y %H:%M:%S"), "leagueName": lg_name(r[2], r[3]),
         "leagueShortName": r[2], "homeName": r[4], "awayName": r[5], "status": st_, "_src": "af", "_fid": r[0]}
    if len(r) > 14:
        m.update({"leagueId": r[11], "season": r[12], "homeId": r[13], "awayId": r[14]})
    if r[7] is not None and r[8] is not None:
        m["homeScore"], m["awayScore"] = int(r[7]), int(r[8])
    if r[9] is not None and r[10] is not None:
        m["homeHalfScore"], m["awayHalfScore"] = int(r[9]), int(r[10])
    elif st_ in (2, 3, 4, -1):
        m["status"] = 1 if st_ != -1 else st_          # ไม่มีสกอร์ครึ่งแรก -> ไม่ให้ถือว่าครึ่งแรกจบ (กันได้ 0-0 ปลอม)
        m["_noht"] = True
    return m


def lg_name(name, country):
    """ชื่อลีก + ประเทศ -> แบบเดียวกับที่ระบบเทียบลีก (apiauto.lg_key): "England Premier League" · ทวีป/โลก = ชื่อลีกอย่างเดียว"""
    c = str(country or "").replace("-", " ").strip()
    if not c or c.lower() in ("world", "europe", "asia", "africa", "south america", "north america") or c.lower() in str(name).lower():
        return str(name or "")
    return f"{c} {name}"


def sched(db, tm):
    """{รหัสคู่: แถวแบบ iSports} จากตาราง API-Football ทุกวันที่เก็บไว้"""
    f2m, _ = fid_index(tm)
    out = {}
    for rows in (db.get("afsx") or {}).values():
        for r in rows:
            mid = mid_of(r[0], f2m)
            out[mid] = row_is(r, mid)
    return out


def fid_index(tm):
    """ตารางจับคู่ทีม -> ({fid: mid}, {mid: fid})"""
    f2m, m2f = {}, {}
    for mid, pr in (tm.get("pairs") or {}).items():
        fid = str((pr or [None])[0] or "")
        if fid:
            f2m[fid] = str(mid)
            m2f[str(mid)] = fid
    return f2m, m2f


def _opens(db, mid, ko):
    o = db.setdefault("afopen", {}).setdefault(mid, {})
    if ko:
        o["_ko"] = ko.strftime("%Y-%m-%d %H:%M")
    return o


def prune(db, now):
    op = db.get("afopen") or {}
    for mid in [m for m, v in op.items() if v.get("_ko") and
                (now - datetime.strptime(v["_ko"], "%Y-%m-%d %H:%M")).total_seconds() > AFS_OPEN_KEEP_H * 3600]:
        op.pop(mid, None)
    ea = db.get("afearly") or {}
    for mid in [m for m, v in ea.items() if v.get("_ko") and
                (now - datetime.strptime(v["_ko"], "%Y-%m-%d %H:%M")).total_seconds() > AFS_OPEN_KEEP_H * 3600]:
        ea.pop(mid, None)
    lf = db.get("af_last") or {}
    for mid in [m for m in lf if m not in op]:
        lf.pop(mid, None)
    up = db.get("afupd") or {}                         # ⏱️ เก็บ 2 วันหลังเตะ (สำเนาที่จบแล้วอยู่ใน state["af_upd"])
    lim = (now - timedelta(days=2)).strftime("%Y-%m-%d %H:%M")
    for mid in [m for m, v in up.items() if str(v[1]) < lim]:
        up.pop(mid, None)


def used(db, now):
    return int((db.get("af_calls") or {}).get(now.strftime("%Y-%m-%d"), 0))


def _count(db, now, n=1):
    d = now.strftime("%Y-%m-%d")
    db["af_calls"] = {d: used(db, now) + n}
    STATUS["calls_today"] = db["af_calls"][d]


def scan(db, key, now, f2m):
    """สแกนทุกคู่ที่จับคู่แล้วและจะเตะภายใน AFS_AHEAD ชม. -> (snaps, จำนวนครั้งที่เรียก)"""
    AF = _af()
    snaps, calls = {}, 0
    days = sorted({(now + timedelta(hours=h)).strftime("%Y-%m-%d") for h in (0, AFS_AHEAD)})
    unmapped = 0
    for ds in days:
        page, total = 1, 1
        while page <= total and page <= AFS_MAX_PAGES:
            if used(db, now) >= AFS_DAY:
                STATUS["err"] = f"สแกนครบเพดานวันนี้ {AFS_DAY} ครั้ง · ดึงเฉพาะคู่ใกล้เตะ"
                break
            resp, err = AF._get("/odds", {"date": ds, "timezone": AF.AF_TZ, "page": page}, key)
            calls += 1
            _count(db, now)
            if err or not isinstance(resp, dict):
                STATUS["err"] = f"สแกน {ds} หน้า {page}: {err or 'ไม่มีข้อมูล'}"
                break
            try:
                total = int((resp.get("paging") or {}).get("total") or 1)
            except (TypeError, ValueError):
                total = 1
            for it in resp.get("response") or []:
                fid = str((it.get("fixture") or {}).get("id") or "")
                ko = _ko(it)
                if not ko or ko <= now:
                    continue
                mid = mid_of(fid, f2m)
                note_early(db, mid, it, ko)                 # ⑬ ราคาเปิดที่เห็นเร็วขึ้น (ทุกคู่ในหน้า)
                if ko > now + timedelta(hours=AFS_AHEAD):
                    continue
                if fid not in f2m:
                    unmapped += 1
                s = item_snap(it, _opens(db, mid, ko))
                if s.get("hdp") or s.get("ou") or s.get("hdph") or s.get("ouh"):
                    snaps[mid] = s
                    note_upd(db, mid, it, now)
                    db.setdefault("af_last", {})[mid] = now.strftime("%Y-%m-%d %H:%M")
            page += 1
    STATUS.update(scan_at=now.strftime("%Y-%m-%d %H:%M"), scan_calls=calls, scan_n=len(snaps), unmapped=unmapped)
    return snaps, calls


def fetch_fixtures(db, key, now, want):
    """want = {mid: fid} -> (snaps, จำนวนครั้งที่เรียก) · ดึงทีละคู่"""
    AF = _af()
    snaps, calls = {}, 0
    for mid, fid in list(want.items())[:AFS_FIX_MAX]:
        if used(db, now) >= AFS_FIX_DAY:
            STATUS["err"] = f"ครบเพดานวันนี้ {AFS_FIX_DAY} ครั้ง"
            break
        resp, err = AF._get("/odds", {"fixture": fid}, key)
        calls += 1
        _count(db, now)
        if err or not isinstance(resp, dict):
            STATUS["err"] = f"คู่ {fid}: {err or 'ไม่มีข้อมูล'}"
            continue
        for it in resp.get("response") or []:
            if _ko(it):
                note_early(db, mid, it, _ko(it))
            s = item_snap(it, _opens(db, mid, _ko(it)))
            if s.get("hdp") or s.get("ou") or s.get("hdph") or s.get("ouh"):
                snaps[mid] = s
                note_upd(db, mid, it, now)
        db.setdefault("af_last", {})[mid] = now.strftime("%Y-%m-%d %H:%M")
    STATUS.update(fix_at=now.strftime("%Y-%m-%d %H:%M"), fix_calls=calls, fix_n=len(snaps))
    return snaps, calls


def close_need(db, now, tm, close_min, every_s):
    """คู่ที่จับคู่แล้ว เตะภายใน close_min นาที และไม่ได้ดึงมา ≥ every_s วินาที -> {mid: fid} (เก็บราคาปิดทุกคู่ ราว 12/7/2 นาทีก่อนเตะ)"""
    f2m, _m2f = fid_index(tm)
    seen = db.get("afopen") or {}
    out = {}
    for x in [x for xs in (db.get("afsx") or {}).values() for x in xs]:
        fid = str(x[0])
        mid = mid_of(fid, f2m)
        if mid not in seen:                            # เฉพาะคู่ที่เคยมีราคา (สแกนเจอ)
            continue
        ko = datetime(1970, 1, 1) + timedelta(seconds=int(x[1]) + 7 * 3600)
        if not (0 < (ko - now).total_seconds() <= close_min * 60):
            continue
        last = (db.get("af_last") or {}).get(mid)
        if last and (now - datetime.strptime(last, "%Y-%m-%d %H:%M")).total_seconds() < every_s:
            continue
        out[mid] = fid
    return out


def snap_for(data_dir, mid, key, now, max_age_min):
    """ราคาคู่เดียว (apiauto) -> (snap, เวลา) · ใช้ LAST_SNAPS ถ้าคู่นี้ไม่เก่ากว่า max_age_min ไม่งั้นดึงใหม่ทีละคู่"""
    import apiodds as AO
    import teammap as TM
    ls_ = getattr(AO, "LAST_SNAPS", None) or {}
    t = (ls_.get("ats") or {}).get(str(mid))
    s = (ls_.get("snaps") or {}).get(str(mid))
    if s and t and (now - t).total_seconds() <= max_age_min * 60:
        return s, t
    tm = TM.load(data_dir)
    _f2m, m2f = fid_index(tm)
    am = alias(mid, m2f)
    if am and am != str(mid):
        t, s = (ls_.get("ats") or {}).get(am), (ls_.get("snaps") or {}).get(am)
        if s and t and (now - t).total_seconds() <= max_age_min * 60:
            return s, t
    fid = am[2:] if am else None
    if not fid or not key:
        return {}, None
    with AO._LOCK:
        db = AO.load(data_dir)
    sn, _n = fetch_fixtures(db, key, now, {am: fid})
    with AO._LOCK:
        cur = AO.load(data_dir)
        cur.setdefault("afopen", {}).update({k: v for k, v in (db.get("afopen") or {}).items() if k not in cur.get("afopen", {})})
        cur.setdefault("af_last", {}).update(db.get("af_last") or {})
        for k_ in ("afearly", "afupd"):
            cur.setdefault(k_, {}).update({k: v for k, v in (db.get(k_) or {}).items() if k_ == "afupd" or k not in cur.get(k_, {})})
        cur["af_calls"] = {k: max(v, (cur.get("af_calls") or {}).get(k, 0)) for k, v in (db.get("af_calls") or {}).items()}
        AO.save(data_dir, cur)
    merge_last(sn, now)
    return sn.get(am) or {}, now


def merge_last(snaps, now):
    """รวมเข้า apiodds.LAST_SNAPS พร้อมเวลาต่อคู่ ("ats") · ตัดคู่ที่เก่ากว่า 13 ชม."""
    import apiodds as AO
    ls_ = getattr(AO, "LAST_SNAPS", None) or {}
    old, ats = dict(ls_.get("snaps") or {}), dict(ls_.get("ats") or {})
    for mid, s in snaps.items():
        old[mid] = s
        ats[mid] = now
    for mid in [m for m, t in ats.items() if (now - t).total_seconds() > 13 * 3600]:
        ats.pop(mid, None)
        old.pop(mid, None)
    AO.LAST_SNAPS = {"at": now, "snaps": old, "ats": ats, "src": "af"}


def key():
    try:
        import afb as AFB
        return AFB.af_key()
    except Exception:  # noqa
        return None


_LOADED_AT = time.time()

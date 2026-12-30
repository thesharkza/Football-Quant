"""⑬ ราคาไหลต่อเนื่อง + น้ำฝั่งที่ราคาไหลไปต่ำกว่าราคาเปิด (22 ธ.ค. 2026 เจ้าของขอ · เขียนเกณฑ์ไว้ก่อนเริ่มนับ ห้ามแก้ตัวเลข)

กฎของเจ้าของ (ทุกคู่ที่ API มีราคา):
- แฮนดิแคปไหลลง (ทีมต่อตอนเปิดต่อน้อยลง) ต่อเนื่อง ≥ 1 ช่วง + น้ำทีมรองตอนนี้ < น้ำทีมรองตอนเปิด -> แทงทีมรอง
- แฮนดิแคปไหลขึ้น (ทีมต่อต่อมากขึ้น) ต่อเนื่อง ≥ 1 ช่วง + น้ำทีมต่อตอนนี้ < น้ำทีมต่อตอนเปิด -> แทงทีมต่อ
- สูง/ต่ำไหลลง ต่อเนื่อง ≥ 1 ช่วง + น้ำต่ำตอนนี้ < น้ำต่ำตอนเปิด -> แทงต่ำ
- สูง/ต่ำไหลขึ้น ต่อเนื่อง ≥ 1 ช่วง + น้ำสูงตอนนี้ < น้ำสูงตอนเปิด -> แทงสูง
  1 ช่วง = 0.25 (เช่น 0/0.5 > 0.5 · 2 ช่วง = 0/0.5 > 0.5 > 0.5/1 หรือ 3/3.5 > 3 > 2.5/3)
  เจ้าของเลือก: ≥ 1 ช่วง · ตัดสิน 30–90 นาทีก่อนเตะ · ผ่าน = 60 ไม้/ตลาด CLV ≥ +1% และ z ≥ 2

นิยามที่ใช้ (เขียนก่อนนับ):
- ราคาเปิด = เรตเปิดที่เจ้าส่วนใหญ่ใช้ (ฐานนิยม) + ค่ากลางน้ำ (เหมือน ⑦ apiflow.opening)
- ฝั่งที่ราคาไหลไป = ฝั่งที่แพงขึ้น (แฮนดิแคปมุมเจ้าบ้าน: เรตลดลง = เจ้าบ้านแพงขึ้น · สูง/ต่ำ: เส้นสูงขึ้น = สูง)
  เปิดเสมอ (0) แล้วไหลไปฝั่งไหน = ไหลขึ้นของฝั่งนั้น
- ต่อเนื่อง = เรตค่ากลางทุกรอบดึง (ตั้งแต่ 8 ชม. ก่อนเตะ) เริ่มจากเรตเปิด ไม่เคยถอยกลับทางเดิมเลย (ถอย = bounce ข้าม)
- น้ำตอนนี้ = ค่ากลางน้ำของฝั่งนั้นที่เรตค่ากลาง (ทุกเจ้าที่อยู่เรตนั้น) · ต้องน้อยกว่าน้ำเปิดของฝั่งเดียวกัน (เท่ากัน = ข้าม)
- เจ้าในค่ากลางตอนตัดสินน้อยกว่า TR_MIN_BOOKS -> ข้าม
- ตัดสินครั้งเดียวต่อคู่ต่อตลาด ที่รอบดึง odds/main แรกในช่วง 30–90 นาทีก่อนเตะ · แทงราคาดีที่สุดในเรตค่ากลาง
- ราคาปิด = รอบสุดท้าย ≤ 15 นาทีก่อนเตะ (ดึงเพิ่ม 1 ครั้ง ≤ 12 นาทีก่อนเตะถ้ายังไม่มี) · CLV = (1 + น้ำที่แทง) × โอกาสยุติธรรมตอนปิด − 1
  เรตปิดเปลี่ยน = ดูทิศอย่างเดียว ไม่นับ

รุ่น 2 (TR_RV 2 · 26 ธ.ค. 2026 เจ้าของเลือก "ทำต่อ ⑬ ที่มีไม้น้อย" -> "เฉพาะ ⑬" · เขียนก่อนเริ่มนับ · นับใหม่ทั้งสองตลาดตั้งแต่ TR_FROM
2026-12-26 13:00 · ไม้รุ่น 1 ไม่นับ · เกณฑ์ผ่านเดิม):
- ราคาเปิด = ราคาแรกสุดที่แอปเห็นของแต่ละเจ้าจาก API-Football (afodds.note_early: ทุกคู่ในหน้าสแกน odds?date= ที่ดึงอยู่แล้ว
  ไม่จำกัด 12 ชม. -> ราว 12–36 ชม. ก่อนเตะ · ไม่เรียก API เพิ่ม) แล้วใช้ฐานนิยม/ค่ากลางน้ำแบบเดิม · ไม่มีข้อมูลนี้ = ราคาแรกที่เห็นเดิม (afopen)
  เหตุ: API-Football ไม่มีราคาเปิดของเจ้ามือ ราคาเปิดเดิม = ราคาแรกที่เห็นภายใน 12 ชม. -> 25 ธ.ค. เรตเท่าเปิดแทบทุกคู่ ไม้ 0
  (ยุค iSports ราคาเปิดจริง 22 ธ.ค. เรตเท่าเปิด 54% ได้ 15 ไม้) · กฎอื่นทุกข้อเหมือนเดิม · ⑦ ⑫ ยังใช้ราคาเปิดเดิม
"""
import math
import statistics as _st
from datetime import datetime, timedelta

TR_RV = 2                          # รุ่น 2 = ราคาเปิดที่เห็นเร็วขึ้น (26 ธ.ค. 2026) · ไม้ที่ rv ไม่ตรงไม่นับ
TR_FROM = "2026-12-26 13:00"   # 26 ธ.ค. 2026 รุ่น 2 นับใหม่ · ก่อนนั้น "2026-12-24 00:00" (ยุค API-Football รุ่น 1) · 23 ธ.ค. 2026 ย้ายราคาไป API-Football -> นับใหม่ (เกณฑ์เดิม) · เดิม "2026-12-22 11:00"
TR_DEC = (30, 90)                  # นาทีก่อนเตะที่ตัดสิน
TR_AHEAD = 8 * 60                  # เก็บเส้นทางเรตคู่ที่จะเตะภายในกี่นาที
TR_PATH_MAX = 24
TR_STEP = 1                        # ไหลอย่างน้อยกี่ช่วง (0.25 ต่อช่วง) · เจ้าของเลือก 1
TR_MIN_BOOKS = 4
TR_CLOSE_MAX = 15
TR_CLOSE_FETCH = 12
TR_NEED = 60
TR_CLV = 0.01
TR_Z = 2.0
RULE_TH = {"hdp_down": "แฮนดิแคปไหลลง → ทีมรอง", "hdp_up": "แฮนดิแคปไหลขึ้น → ทีมต่อ",
           "ou_down": "สูง/ต่ำไหลลง → ต่ำ", "ou_up": "สูง/ต่ำไหลขึ้น → สูง"}
RULES = {"hdp": ("hdp_up", "hdp_down"), "ou": ("ou_up", "ou_down")}
SKIP_TH = {"flat": "เรตเท่าเปิด", "bounce": "ไหลแล้วถอยกลับ", "water": "น้ำไม่ต่ำกว่าเปิด", "fewbooks": "เจ้าน้อย",
           "noprice": "ไม่มีน้ำ", "noopen": "ไม่มีราคาเปิด"}
SIDE_TH = {("hdp", "a"): "เจ้าบ้าน", ("hdp", "b"): "ทีมเยือน", ("ou", "a"): "สูง", ("ou", "b"): "ต่ำ"}
KEEP_KEYS = ("pe", "rv", "osrc", "mid", "kind", "side", "rule", "steps", "line", "w", "book", "n", "open", "w_open", "w_now", "p", "at", "ko", "lead",
             "name", "league", "close", "res")


def _t(now):
    return now.strftime("%Y-%m-%d %H:%M")


def _parse(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return datetime(2000, 1, 1)


def flow_side(kind, Lo, Lc):
    """ฝั่งที่ราคาไหลไป (แพงขึ้น) หรือ None ถ้าเรตเท่าเปิด"""
    if abs(Lc - Lo) < 1e-9:
        return None
    if kind == "ou":
        return "a" if Lc > Lo else "b"
    return "a" if Lc < Lo else "b"                     # มุมเจ้าบ้าน: ลบมากขึ้น = เจ้าบ้านต่อมากขึ้น


def _pos(kind, side, L):
    """ตำแหน่งเรตในทิศของฝั่ง side (มากขึ้น = ไหลไปทาง side)"""
    if kind == "ou":
        return L if side == "a" else -L
    return -L if side == "a" else L


def rule_of(kind, side, Lo):
    """ไหลขึ้น/ลงตามคำของเจ้าของ: แฮนดิแคปขึ้น = ทีมต่อตอนเปิด (หรือฝั่งที่ไหลไปถ้าเปิด 0) ต่อมากขึ้น"""
    if kind == "ou":
        return "ou_up" if side == "a" else "ou_down"
    giver = "a" if Lo < -1e-9 else ("b" if Lo > 1e-9 else side)
    return "hdp_up" if side == giver else "hdp_down"


def judge(kind, op, lines, rows, c):
    """op = [เรตเปิด, น้ำ a, น้ำ b, เจ้า] · lines = เรตค่ากลางแต่ละรอบ (เก่า -> ใหม่ รวมรอบตัดสิน) · c = ค่ากลางตอนนี้ [เรต, p_a, เจ้า]
    -> (กฎ, ฝั่ง, รายละเอียด) · ฝั่ง None = ข้าม (กฎ = เหตุ)"""
    import apiflow as FL
    Lo, Lc = op[0], c[0]
    side = flow_side(kind, Lo, Lc)
    steps = round(abs(Lc - Lo) / 0.25)
    if side is None or steps < TR_STEP:
        return "flat", None, {}
    seq = [_pos(kind, side, Lo)] + [_pos(kind, side, x) for x in lines]
    if any(b < a - 1e-9 for a, b in zip(seq, seq[1:])):
        return "bounce", None, {"steps": steps}
    wo = op[1] if side == "a" else op[2]
    wn = FL._water(rows, Lc, side)
    info = {"steps": steps, "w_open": wo, "w_now": None if wn is None else round(wn, 3)}
    if wn is None or wo is None:
        return "noprice", None, info
    if not wn < wo - 1e-9:
        return "water", None, info
    return rule_of(kind, side, Lo), side, info


def early_open(early, mid, kind):
    """⑬ รุ่น 2: ราคาแรกสุดที่เห็น (afodds afearly) -> [เรตเปิด, น้ำ a, น้ำ b, จำนวนเจ้า] หรือ None"""
    import apiflow as FL
    e = ((early or {}).get(mid) or {}).get(kind) or {}
    rows = [[b] + list(v) + list(v) for b, v in e.items() if isinstance(v, list) and len(v) == 3]
    return FL.opening(rows) if rows else None


def update(tr, snaps, sched, now, early=None):
    """เรียกทุกครั้งที่ apiodds ดึง odds/main -> tr (dict ใน api_odds.json) {"path", "flags", "skips"} · ไม่ใช้โควตาเพิ่ม"""
    import apiflow as FL
    import apimove as MV
    import livescore as LS
    path, flags, skips = tr.setdefault("path", {}), tr.setdefault("flags", {}), tr.setdefault("skips", {})
    t = _t(now)
    for mid, s in snaps.items():
        m = sched.get(mid)
        ko = LS.kick(m) if m else None
        if ko is None:
            continue
        lead = (ko - now).total_seconds() / 60
        if not (0 < lead <= TR_AHEAD):
            continue
        for kind in ("hdp", "ou"):
            rows = s.get(kind) or []
            c = MV.cons(rows)
            k = f"{mid}|{kind}"
            if not c or k in flags or k in skips:
                continue
            pe = path.setdefault(k, {"ko": _t(ko), "pts": []})
            if not pe.get("open"):
                op = FL.opening(rows)
                if op:
                    pe["open"] = op
            pts = pe["pts"]
            ld = int(lead)
            if not pts or pts[-1][0] != ld:
                pts.append([ld, c[0]])
                del pts[:-TR_PATH_MAX]
            if not (TR_DEC[0] <= lead <= TR_DEC[1]):
                continue
            path.pop(k, None)
            eo = early_open(early, mid, kind)              # รุ่น 2: ราคาแรกสุดที่เห็น
            if eo:
                pe["open"], pe["osrc"] = eo, "early"
            if not pe.get("open"):
                skips[k] = {"why": "noopen", "at": t, "ko": _t(ko)}
                continue
            if c[2] < TR_MIN_BOOKS:
                skips[k] = {"why": "fewbooks", "at": t, "ko": _t(ko)}
                continue
            rule, side, info = judge(kind, pe["open"], [p[1] for p in pts], rows, c)
            if side is None:
                skips[k] = {"why": rule, "at": t, "ko": _t(ko), **({"steps": info["steps"]} if info.get("steps") else {})}
                continue
            w, bk = MV._best(rows, c[0], side)
            if w is None:
                skips[k] = {"why": "noprice", "at": t, "ko": _t(ko)}
                continue
            flags[k] = {"rv": TR_RV, "osrc": pe.get("osrc", "first"), "mid": mid, "kind": kind, "side": side, "rule": rule, "line": c[0], "w": w, "book": bk, "n": c[2],
                        "open": pe["open"][:3], "p": round(c[1], 4), "at": t, "ko": _t(ko), "lead": ld,
                        "name": f'{m.get("homeName", "")} v {m.get("awayName", "")}',
                        "league": m.get("leagueShortName") or m.get("leagueName") or "", **info}
    for f in flags.values():                           # ราคาล่าสุดก่อนเตะ = ราคาปิด (เหมือน ⑦)
        if f.get("close_final"):
            continue
        if f["ko"] <= t:
            cl = f.get("close") or {}
            ok = cl.get("at") and (_parse(f["ko"]) - _parse(cl["at"])).total_seconds() / 60 <= TR_CLOSE_MAX
            f["close_final"] = True
            if not ok:
                f["close"] = None
            continue
        c = MV.cons(((snaps.get(f["mid"]) or {}).get(f["kind"])) or [])
        if not c:
            continue
        cl = {"at": t, "line": c[0], "n": c[2]}
        if abs(c[0] - f["line"]) < 1e-9:
            pc = c[1] if f["side"] == "a" else 1 - c[1]
            cl.update(p=round(pc, 4), clv=round((1 + f["w"]) * pc - 1, 4))
        else:
            up = c[0] > f["line"]
            cl["dir"] = "for" if (f["kind"], f["side"], up) in (("hdp", "b", True), ("hdp", "a", False), ("ou", "a", True), ("ou", "b", False)) else "against"
        f["close"] = cl
    lim = _t(now - timedelta(days=2))
    for k in [k for k, v in path.items() if v.get("ko", "") <= t]:
        path.pop(k, None)
    for d in (flags, skips):
        for k in [k for k, v in d.items() if v.get("ko", "") < lim]:
            d.pop(k, None)
    return tr


def counted(f):
    return f.get("at", "") >= TR_FROM and f.get("rv") == TR_RV


def watch_kos(tr, now):
    """เวลาเตะของไม้ที่นับและยังไม่มีราคาปิดในช่วง TR_CLOSE_MAX นาที -> apiodds ดึงเพิ่มครั้งเดียวก่อนเตะ"""
    t = _t(now)
    out = set()
    for f in (tr.get("flags") or {}).values():
        if f.get("close_final") or f.get("ko", "") <= t or not counted(f):
            continue
        cl = (f.get("close") or {}).get("at")
        if cl and (_parse(f["ko"]) - _parse(cl)).total_seconds() / 60 <= TR_CLOSE_MAX:
            continue
        out.add(f["ko"])
    return sorted(out)


def keep(state, tr):
    """ไม้ที่นับและเตะแล้ว -> state["api_trend"] (รวมไม้ไม่มีราคาปิด = noclose) · ผลจริงที่มาทีหลังอัปเดต
    · สรุปคู่ที่ข้ามรายวัน -> state["api_trend_skip"] -> True ถ้ามีของใหม่"""
    import football_quant_v58 as q
    kept = state.setdefault("api_trend", [])
    have = {(x.get("mid"), x.get("kind")): x for x in kept}
    new = False
    for f in (tr.get("flags") or {}).values():
        k2 = (f["mid"], f["kind"])
        if f.get("close_final") and counted(f) and k2 not in have:
            kept.append({k: f.get(k) for k in KEEP_KEYS} | ({"noclose": True} if not f.get("close") else {}))
            new = True
        elif k2 in have and f.get("res") is not None and have[k2].get("res") is None:
            have[k2]["res"] = f["res"]
            new = True
    today = q.now_th("%Y-%m-%d")
    sk = state.setdefault("api_trend_skip", {})
    days = {}
    for k, v in (tr.get("skips") or {}).items():
        d, kind = v.get("ko", "")[:10], k.rsplit("|", 1)[-1]
        if d and TR_FROM[:10] <= d < today and d not in sk and v.get("at", "") >= TR_FROM:
            c = days.setdefault(d, {}).setdefault(kind, {})
            c[v.get("why", "?")] = c.get(v.get("why", "?"), 0) + 1
    for f in (tr.get("flags") or {}).values():
        d = f.get("ko", "")[:10]
        if d and d < today and d not in sk and counted(f):
            c = days.setdefault(d, {}).setdefault(f["kind"], {})
            c["bet"] = c.get("bet", 0) + 1
    for d, c in days.items():
        sk[d] = c
        new = True
    for d in sorted(sk)[:-60]:
        sk.pop(d, None)
    return new


def _calc(xs):
    n = len(xs)
    mean = sum(xs) / n if n else None
    sd = _st.pstdev(xs) if n > 1 else None
    z = mean / (sd / math.sqrt(n)) if n > 1 and sd else None
    return n, mean, z


def stats(done):
    """done = state["api_trend"] -> {"hdp": {...}, "ou": {...}, "verdict"} · ตัดสินแยกตลาด"""
    done = [f for f in done if counted(f) and f.get("close")]
    out = {}
    for kind in ("hdp", "ou"):
        rows = [f for f in done if f["kind"] == kind]
        n, mean, z = _calc([f["close"]["clv"] for f in rows if f["close"].get("clv") is not None])
        crit = [("ไม้ที่ราคาปิดเรตเดิม", f"≥ {TR_NEED}", str(n), n >= TR_NEED),
                ("CLV เฉลี่ย (ราคาดีที่สุดตอนตัดสิน เทียบราคายุติธรรมตอนปิด)", f"≥ {TR_CLV:+.1%}", "—" if mean is None else f"{mean:+.2%}",
                 None if mean is None else mean >= TR_CLV),
                ("z", f"≥ {TR_Z:g}", "—" if z is None else f"{z:.2f}", None if z is None else z >= TR_Z)]
        v = f"รอข้อมูล: {n}/{TR_NEED} ไม้" if n < TR_NEED else ("ผ่าน" if all(c[3] for c in crit) else "ไม่ผ่าน")
        by = {r: _calc([f["close"]["clv"] for f in rows if f.get("rule") == r and f["close"].get("clv") is not None]) for r in RULES[kind]}
        by_step = {}
        for f in rows:
            if f["close"].get("clv") is not None:
                by_step.setdefault("1 ช่วง" if (f.get("steps") or 1) <= 1 else "≥ 2 ช่วง", []).append(f["close"]["clv"])
        moved = [f["close"]["dir"] for f in rows if "dir" in f["close"]]
        out[kind] = {"n": n, "mean": mean, "z": z, "crit": crit, "verdict": v, "rows": rows, "by_rule": by,
                     "by_step": {k: _calc(x) for k, x in sorted(by_step.items())}, "moved": (moved.count("for"), moved.count("against"))}
    out["verdict"] = f"แฮนดิแคป {out['hdp']['verdict']} · สูง/ต่ำ {out['ou']['verdict']}"
    return out


def all_flags(state, tr=None):
    """ไม้ทั้งหมด: ในชีต (state["api_trend"]) + ในเครื่อง (ยังไม่เตะ/ไม่นับ) · ใหม่ก่อน"""
    out = {(f.get("mid"), f.get("kind")): f for f in ((tr or {}).get("flags") or {}).values()}
    for f in (state or {}).get("api_trend") or []:
        out[(f.get("mid"), f.get("kind"))] = f
    return sorted(out.values(), key=lambda f: f.get("at", ""), reverse=True)


def skip_counts(tr):
    out = {}
    for v in (tr.get("skips") or {}).values():
        out[v.get("why", "?")] = out.get(v.get("why", "?"), 0) + 1
    return out


def line_of(f):
    return f["kind"], f["line"]


_LOADED_AT = __import__("time").time()

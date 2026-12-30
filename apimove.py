"""ตามราคาขยับแรงจาก iSportsAPI (เริ่ม 18 ธ.ค. 2026 · ผู้ใช้สั่ง · ทาง ก: ใช้ odds/main ที่ดึงอยู่แล้ว ไม่ใช้ odds/main/changes)
odds/main/changes ให้แค่ราคาที่เปลี่ยนใน ~30 วินาทีล่าสุด (ทดสอบจริง 18 ธ.ค.) แต่ API เรียกได้ ~1 ครั้ง/นาที 200 ครั้ง/วัน -> พลาดเกือบหมด
จึงเทียบค่ากลางของตลาดระหว่างรอบที่ apiodds ดึง odds/main (ทุกคู่ในครั้งเดียว) ไม่ใช้โควตาเพิ่ม
· ค่ากลาง: เรต = เรตที่เจ้าส่วนใหญ่อยู่ · โอกาสยุติธรรม = ค่ากลางค่าน้ำของเจ้าที่เรตนั้น (ตัดค่าต๋ง) · ต้องมี ≥ MV_MIN_BOOKS เจ้า
· "ขยับแรง" เทียบกับรอบก่อน (ห่างไม่เกิน MV_MAX_GAP นาที): เรตเปลี่ยน ≥ 0.25 หรือเรตเดิมแต่โอกาสยุติธรรมเปลี่ยน ≥ MV_P
  ฝั่งที่ตลาดหนุน (แฮนดิแคป: เรตเจ้าบ้านลดลง/โอกาสเจ้าบ้านเพิ่ม = เจ้าบ้าน · สูงต่ำ: เส้นขึ้น/โอกาสสูงเพิ่ม = สูง)
· คู่ละตลาดละ 1 ไม้ (ครั้งแรกที่ขยับแรง) · ติดตามจนราคาปิด (รอบสุดท้ายก่อนเตะ ต้องไม่เกิน MV_CLOSE_MAX นาทีก่อนเตะ)
  ไม่ดึงราคาเพิ่มเพื่อไม้เหล่านี้ (โควตา): ได้ราคาปิดเฉพาะคู่ที่บังเอิญมีรอบดึงช่วงใกล้เตะ (รอบของคู่เรา/ตัวหาราคาหลุด)
· ทดสอบ "ตามราคาที่ขยับแรง" (เขียนไว้ก่อนเริ่มนับ 18 ธ.ค. 2026 ห้ามขยับ): แทงฝั่งที่ตลาดหนุนทันทีที่เห็น ที่ราคาดีที่สุดในเรตนั้น
  นับเฉพาะที่เห็นก่อนเตะ MV_LEAD นาทีขึ้นไป และราคาปิดเรตเดิม · ผ่าน = ครบ MV_NEED ไม้ · CLV เฉลี่ย ≥ +1.0% · z ≥ 2
  (เรตปิดเปลี่ยน: นับทิศทาง ขยับต่อ/ย้อนกลับ แยกไว้ดู)
· แสดงในแท็บราคาเท่านั้น ไม่เปลี่ยนไม้ของระบบใด · คู่ของเรา (วิเคราะห์ไว้) ระบุว่าตลาดขยับเข้าข้าง/สวนไม้ของเรา
· ไม้ที่ปิดแล้วเก็บใน store.state["api_move"] (ซิงก์ขึ้นชีต) ผ่าน apiodds.apply"""
import math
import statistics as _st
from datetime import timedelta

MV_FROM = "2026-12-24 00:00"   # 23 ธ.ค. 2026 ย้ายราคาไป API-Football -> นับใหม่ (เกณฑ์เดิม) · เดิม "2026-12-19 00:00"
MV_MIN_BOOKS = 4
MV_P = 0.05
MV_MAX_GAP = 180                  # นาที: รอบก่อนต้องไม่เก่ากว่านี้
MV_LEAD = (60, 12 * 60)           # นาทีก่อนเตะ ที่นับเข้าการทดสอบ
MV_CLOSE_MAX = 15
MV_NEED, MV_CLV, MV_Z = 60, 0.010, 2.0
MV_SHOW = 40
MV_DAY_MAX = 30                   # ไม้ที่นับเข้าการทดสอบต่อวัน (ตั้ง 18 ธ.ค. 2026 ก่อนเริ่มนับ 19 ธ.ค.)
MV_KEEP = 500                     # ไม้ที่เก็บในไฟล์ (รวมที่ยังไม่เตะ)                      # แถวที่เก็บไว้แสดง (ล่าสุด)
SIDE_TH = {("hdp", "a"): "เจ้าบ้าน", ("hdp", "b"): "ทีมเยือน", ("ou", "a"): "สูง", ("ou", "b"): "ต่ำ"}


def _t(now):
    return now.strftime("%Y-%m-%d %H:%M")


def cons(rows):
    """แถวราคาหลายเจ้า [รหัส, เรตเปิด, a, b, เรตล่าสุด, a, b] -> [เรต, โอกาสฝั่ง a, จำนวนเจ้า, เรตเปิดค่ากลาง] หรือ None"""
    import apiscan as SC
    L = SC._mode_line(rows)
    if L is None:
        return None
    fr = SC._fair(rows, L)
    if not fr or fr[3] < MV_MIN_BOOKS:
        return None
    op = {}
    for r in rows:
        op.setdefault(round(r[1] * 4) / 4, 0)
        op[round(r[1] * 4) / 4] += 1
    return [L, round(fr[0], 4), fr[3], max(op, key=op.get) if op else None]


def _best(rows, L, side):
    ok = [r for r in rows if abs(r[4] - L) < 1e-9 and 1 / (1 + r[5]) + 1 / (1 + r[6]) >= 1.0]
    if not ok:
        return None, None
    w = [r[5] if side == "a" else r[6] for r in ok]
    i = max(range(len(w)), key=lambda j: w[j])
    return w[i], ok[i][0]


def strong(kind, prev, cur):
    """ค่ากลางรอบก่อน/รอบนี้ -> ฝั่งที่ตลาดหนุน ("a"/"b") ถ้าขยับแรง ไม่งั้น None"""
    dL = cur[0] - prev[0]
    if abs(dL) >= 0.25 - 1e-9:
        if kind == "hdp":
            return "a" if dL < 0 else "b"              # เรตมุมเจ้าบ้านลดลง (ต่อมากขึ้น) = เจ้าบ้านแรงขึ้น
        return "a" if dL > 0 else "b"                  # เส้นสูงต่ำขึ้น = สูงแรงขึ้น
    dp = cur[1] - prev[1]
    if abs(dL) < 1e-9 and abs(dp) >= MV_P:
        return "a" if dp > 0 else "b"
    return None


def update(mv, snaps, sched, now, ours=None):
    """เรียกทุกครั้งที่ apiodds ดึง odds/main -> mv (dict ใน api_odds.json) {"prev": {...}, "flags": {...}}
    ours = {matchId: (rid, ไม้ของเรา)} ระบุคู่ที่เราวิเคราะห์ไว้"""
    import livescore as LS
    prev, flags = mv.setdefault("prev", {}), mv.setdefault("flags", {})
    ours = ours or {}
    t = _t(now)
    new = {}
    for mid, s in snaps.items():
        m = sched.get(mid)
        ko = LS.kick(m) if m else None
        if ko is None or not (0 < (ko - now).total_seconds() / 60 <= 24 * 60):
            continue
        cur = {}
        for kind in ("hdp", "ou"):
            c = cons(s.get(kind) or [])
            if c:
                cur[kind] = c
        if not cur:
            continue
        new[mid] = dict(cur, at=t, ko=_t(ko))          # ko: ใช้ตัดตอนสำรองขึ้นชีต (apiodds.cache_snapshot)
        p = prev.get(mid) or {}
        pt = p.get("at")
        fresh = pt and 0 < (now - _parse(pt)).total_seconds() / 60 <= MV_MAX_GAP
        for kind, c in cur.items():
            k = f"{mid}|{kind}"
            f = flags.get(k)
            if f and not f.get("close_final"):         # ติดตามราคาล่าสุดก่อนเตะ (= ราคาปิด)
                cl = {"at": t, "line": c[0], "n": c[2]}
                if abs(c[0] - f["to"][0]) < 1e-9:
                    pc = c[1] if f["side"] == "a" else 1 - c[1]
                    cl.update(p=round(pc, 4), clv=round((1 + f["w"]) * pc - 1, 4) if f.get("w") is not None else None)
                    if f.get("wr") is not None:            # ⑤r: ฝั่งตรงข้าม (shadow.py · 23 ธ.ค. 2026)
                        cl["clv_r"] = round((1 + f["wr"]) * (1 - pc) - 1, 4)
                else:
                    cl["dir"] = "for" if strong(kind, f["to"], c) == f["side"] else "against"
                f["close"] = cl
                continue
            if f or not fresh or kind not in p:
                continue
            side = strong(kind, p[kind], c)
            if not side:
                continue
            w, bk = _best(s.get(kind) or [], c[0], side)
            wr, bkr = _best(s.get(kind) or [], c[0], "b" if side == "a" else "a")   # น้ำดีสุดฝั่งตรงข้าม (⑤r)
            rid, our_m = ours.get(mid, (None, None))
            rel = None
            if our_m:
                mine = {"HDP_HOME": ("hdp", "a"), "HDP_AWAY": ("hdp", "b"), "OU_OVER": ("ou", "a"), "OU_UNDER": ("ou", "b")}.get(our_m)
                if mine and mine[0] == kind:
                    rel = "for" if mine[1] == side else "against"
            flags[k] = {"mid": mid, "kind": kind, "side": side, "from": p[kind][:2], "to": c[:2], "n": c[2], "open": c[3],
                        "w": w, "book": bk, "wr": wr, "bookr": bkr, "at": t, "prev_at": pt, "ko": _t(ko),
                        "lead": int((ko - now).total_seconds() // 60),
                        "name": f'{m.get("homeName", "")} v {m.get("awayName", "")}',
                        "league": m.get("leagueShortName") or m.get("leagueName") or "", "rid": rid, "ours": rel}
            if counted(flags[k]):                      # นับเข้าการทดสอบไม่เกิน MV_DAY_MAX ไม้/วัน (ตามลำดับที่เห็น · คุมขนาด state)
                dd = mv.setdefault("day", {})
                if dd.get(t[:10], 0) >= MV_DAY_MAX:
                    flags[k]["cap"] = True
                else:
                    dd[t[:10]] = dd.get(t[:10], 0) + 1
    for mid, v in new.items():
        prev[mid] = v
    for mid in [x for x, v in prev.items() if (now - _parse(v.get("at"))).total_seconds() > 26 * 3600]:
        prev.pop(mid, None)
    for k, f in flags.items():                          # เลยเวลาเตะ: ราคาปิดต้องเป็นรอบที่ใกล้เตะพอ
        if f.get("ko", "") <= t and not f.get("close_final"):
            cl = f.get("close") or {}
            ok = cl.get("at") and (_parse(f["ko"]) - _parse(cl["at"])).total_seconds() / 60 <= MV_CLOSE_MAX
            f["close_final"] = True
            if not ok:
                f["close"] = None
    lim = _t(now - timedelta(days=2))
    for k in [k for k, f in flags.items() if f.get("ko", "") < lim]:
        flags.pop(k, None)
    dd = mv.get("day") or {}
    for x in [x for x in dd if x < lim[:10]]:
        dd.pop(x, None)
    if len(flags) > MV_KEEP:                           # จำกัดขนาดไฟล์: ตัดที่เตะไปนานสุดก่อน
        for k in sorted(flags, key=lambda k: flags[k].get("ko", ""))[:len(flags) - MV_KEEP]:
            flags.pop(k, None)
    return mv


def _parse(s):
    from datetime import datetime
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return datetime(2000, 1, 1)


def counted(f):
    return (f.get("at", "") >= MV_FROM and MV_LEAD[0] <= (f.get("lead") or 0) <= MV_LEAD[1] and f.get("w") is not None
            and not f.get("cap"))


def keep(state, mv, now):
    """ไม้ที่เตะแล้วและมีราคาปิด -> state["api_move"] (ซิงก์ขึ้นชีต) · ผลจริงที่มาทีหลังก็อัปเดต -> True ถ้ามีของใหม่"""
    kept = state.setdefault("api_move", [])
    have = {(x.get("mid"), x.get("kind")): x for x in kept}
    new = False
    for f in (mv.get("flags") or {}).values():
        k2 = (f["mid"], f["kind"])
        if f.get("close_final") and f.get("close") and counted(f) and k2 not in have:
            kept.append({k: f.get(k) for k in ("mid", "kind", "side", "from", "to", "n", "w", "book", "wr", "bookr", "pe", "at", "ko", "lead", "name",
                                               "league", "rid", "ours", "close", "res")})
            new = True
        elif k2 in have and f.get("res") is not None and have[k2].get("res") is None:
            have[k2]["res"] = f["res"]
            new = True
    return new


def open_rows(mv, now):
    """ราคาขยับแรงล่าสุด (ยังไม่เตะ ก่อน · แล้วที่เตะแล้ว) สำหรับแสดง"""
    fl = sorted((mv.get("flags") or {}).values(), key=lambda f: f.get("at", ""), reverse=True)
    return fl[:MV_SHOW]


def stats(done):
    done = [f for f in done if f.get("at", "") >= MV_FROM and f.get("close")]
    same = [f["close"]["clv"] for f in done if f["close"].get("clv") is not None]
    moved = [f["close"]["dir"] for f in done if "dir" in f["close"]]
    n = len(same)
    mean = sum(same) / n if n else None
    sd = _st.pstdev(same) if n > 1 else None
    z = mean / (sd / math.sqrt(n)) if n > 1 and sd else None
    crit = [("ไม้ที่ราคาปิดเรตเดิม", f"≥ {MV_NEED}", str(n), n >= MV_NEED),
            ("CLV เฉลี่ย (ราคาดีที่สุดตอนเห็น เทียบราคายุติธรรมตอนปิด)", f"≥ {MV_CLV:+.1%}", "—" if mean is None else f"{mean:+.2%}",
             None if mean is None else mean >= MV_CLV),
            ("z", f"≥ {MV_Z:g}", "—" if z is None else f"{z:.2f}", None if z is None else z >= MV_Z)]
    if n < MV_NEED:
        verdict = f"รอข้อมูล: {n}/{MV_NEED} ไม้"
    else:
        verdict = "ผ่าน: ตามราคาที่ขยับแรงได้เปรียบถึงราคาปิด" if all(c[3] for c in crit) else "ไม่ผ่าน: ตามราคาที่ขยับแรงไม่ได้เปรียบ"
    ours = [f for f in done if f.get("ours")]
    return {"n": n, "mean": mean, "z": z, "moved": (moved.count("for"), moved.count("against")), "crit": crit,
            "verdict": verdict, "rows": done, "ours": (sum(f["ours"] == "for" for f in ours), sum(f["ours"] == "against" for f in ours))}


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

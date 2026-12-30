"""⑧ เจ้าคมนำตลาด (19 ธ.ค. 2026 · ผู้ใช้สั่ง "ตั้งการทดสอบ" หลังวัดย้อนหลังว่าการขยับของเจ้าเดียวบอกทิศราคาปิดได้ไหม)
ใช้ odds/main ที่ apiodds ดึงอยู่แล้ว (ทุกคู่ในครั้งเดียว) เทียบกับรอบก่อน (ห่างไม่เกิน SH_MAX_GAP นาที) · ไม่ใช้โควตาเพิ่ม
ยกเว้นดึงราคาปิด 1 ครั้งก่อนเตะสำหรับไม้ที่นับและยังไม่มีราคาปิด (เหมือน ⑦ · หยุดที่ apiodds.SCAN_BUDGET)

เกณฑ์ (เขียนไว้ก่อนเริ่มนับ 19 ธ.ค. 2026 ห้ามขยับ) · แยกนับต่อเจ้า: Sbobet (31) และ Pinnacle (47)
· เจ้าคมขยับแรง (เทียบราคาของเจ้านั้นรอบก่อน): เรตเปลี่ยน ≥ 0.25 หรือเรตเดิมแต่โอกาส (ตัดค่าต๋งของเจ้านั้น) เปลี่ยน ≥ SH_P 3 จุด
  ฝั่งที่เจ้าคมหนุน: แฮนดิแคป เรตเจ้าบ้านลดลง/โอกาสเจ้าบ้านเพิ่ม = เจ้าบ้าน · สูงต่ำ เส้นขึ้น/โอกาสสูงเพิ่ม = สูง
· ตลาดยังไม่ตาม: ค่ากลางของเจ้าอื่น (ไม่รวมเจ้าคม · ≥ SH_MIN_BOOKS เจ้า) เรตเดิมเทียบรอบก่อน และโอกาสขยับไปฝั่งนั้น < SH_LAG 1.5 จุด
· แทงฝั่งที่เจ้าคมหนุน ที่ราคาดีที่สุดในเรตค่ากลางตอนนั้น · เห็นก่อนเตะ 1–12 ชม. · คู่ละตลาดละเจ้าละ 1 ไม้ · ไม่เกิน SH_DAY_MAX ไม้/เจ้า/วัน
· ราคาปิด = รอบดึงสุดท้ายก่อนเตะ (≤ SH_CLOSE_MAX นาที) · CLV = (1 + น้ำที่แทง) × โอกาสยุติธรรมตอนปิด − 1 (เรตปิดเดียวกัน)
· ผ่าน (แยกต่อเจ้า) = ครบ SH_NEED ไม้ที่ราคาปิดเรตเดิม · CLV เฉลี่ย ≥ +1.0% · z ≥ 2 · เรตปิดเปลี่ยน/ผลจริง ดูประกอบเท่านั้น
· แสดงในแท็บราคาเท่านั้น ไม่เปลี่ยนไม้ของระบบใด · ไม้ที่ปิดแล้วเก็บใน store.state["api_sharp"] (ผ่าน apiodds.apply)"""
import math
import statistics as _st
from datetime import datetime, timedelta

SH_FROM = "2026-12-24 00:00"   # 23 ธ.ค. 2026 ย้ายราคาไป API-Football -> นับใหม่ (เกณฑ์เดิม) · เดิม "2026-12-19 00:00"
SH_BOOKS = {"31": "Sbobet", "47": "Pinnacle"}
SH_P = 0.03
SH_LAG = 0.015
SH_MIN_BOOKS = 4
SH_MAX_GAP = 180                 # นาที
SH_LEAD = (60, 12 * 60)          # นาทีก่อนเตะ ที่นับ
SH_CLOSE_MAX = 15
SH_CLOSE_FETCH = 12              # นาทีก่อนเตะ: ไม้ที่นับยังไม่มีราคาปิด -> apiodds ดึงเพิ่ม 1 ครั้ง
SH_NEED, SH_CLV, SH_Z = 60, 0.010, 2.0
SH_DAY_MAX = 30                  # ไม้ที่นับต่อเจ้าต่อวัน
SH_KEEP = 500
SH_SHOW = 40
SIDE_TH = {("hdp", "a"): "เจ้าบ้าน", ("hdp", "b"): "ทีมเยือน", ("ou", "a"): "สูง", ("ou", "b"): "ต่ำ"}


def _t(now):
    return now.strftime("%Y-%m-%d %H:%M")


def _parse(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return datetime(2000, 1, 1)


def book_p(row):
    """แถว [รหัส, เรตเปิด, a, b, เรตล่าสุด, a, b] -> [เรตล่าสุด, โอกาสฝั่ง a ตัดค่าต๋งของเจ้านั้น] หรือ None"""
    try:
        a, b = float(row[5]), float(row[6])
        if not (0.2 < a < 3 and 0.2 < b < 3):
            return None
        ia, ib = 1 / (1 + a), 1 / (1 + b)
        return [float(row[4]), round(ia / (ia + ib), 4)]
    except (TypeError, ValueError, IndexError):
        return None


def strong(kind, prev, cur):
    """ราคาเจ้าคมรอบก่อน/รอบนี้ [เรต, โอกาส a] -> ฝั่งที่หนุน ("a"/"b") ถ้าขยับแรง ไม่งั้น None"""
    dL = cur[0] - prev[0]
    if abs(dL) >= 0.25 - 1e-9:
        if kind == "hdp":
            return "a" if dL < 0 else "b"
        return "a" if dL > 0 else "b"
    dp = cur[1] - prev[1]
    if abs(dL) < 1e-9 and abs(dp) >= SH_P - 1e-9:
        return "a" if dp > 0 else "b"
    return None


def lagging(prev_c, cur_c, side):
    """ค่ากลางเจ้าอื่น [เรต, โอกาส a, ...] รอบก่อน/รอบนี้ -> True ถ้ายังไม่ตามไปฝั่งนั้น"""
    if not prev_c or not cur_c or abs(cur_c[0] - prev_c[0]) > 1e-9:
        return False
    toward = (cur_c[1] - prev_c[1]) * (1 if side == "a" else -1)
    return toward < SH_LAG


def update(sh, snaps, sched, now):
    """เรียกทุกครั้งที่ apiodds ดึง odds/main -> sh (dict ใน api_odds.json) {"prev": {...}, "flags": {...}, "day": {...}}"""
    import apimove as MV
    import livescore as LS
    prev, flags = sh.setdefault("prev", {}), sh.setdefault("flags", {})
    t = _t(now)
    new = {}
    for mid, s in snaps.items():
        m = sched.get(mid)
        ko = LS.kick(m) if m else None
        if ko is None or not (0 < (ko - now).total_seconds() / 60 <= 24 * 60):
            continue
        p = prev.get(mid) or {}
        pt = p.get("at")
        fresh = pt and 0 < (now - _parse(pt)).total_seconds() / 60 <= SH_MAX_GAP
        cur = {}
        for kind in ("hdp", "ou"):
            rows = s.get(kind) or []
            allc = MV.cons(rows)
            for f in [f for f in flags.values() if f["mid"] == mid and f["kind"] == kind and not f.get("close_final")]:
                if allc:                                # ติดตามราคาล่าสุดก่อนเตะ (= ราคาปิด) ด้วยค่ากลางทุกเจ้า
                    cl = {"at": t, "line": allc[0], "n": allc[2]}
                    if abs(allc[0] - f["line"]) < 1e-9:
                        pc = allc[1] if f["side"] == "a" else 1 - allc[1]
                        cl.update(p=round(pc, 4), clv=round((1 + f["w"]) * pc - 1, 4) if f.get("w") is not None else None)
                    else:
                        dL = allc[0] - f["line"]
                        up = (dL < 0) if kind == "hdp" else (dL > 0)
                        cl["dir"] = "for" if up == (f["side"] == "a") else "against"
                    f["close"] = cl
            kc = {}
            for bid in SH_BOOKS:
                row = next((r for r in rows if str(r[0]) == bid), None)
                bp = book_p(row) if row else None
                if bp:
                    kc[bid] = bp
            oth = MV.cons([r for r in rows if str(r[0]) not in SH_BOOKS])
            if oth and oth[2] < SH_MIN_BOOKS:
                oth = None
            cur[kind] = {"b": kc, "c": oth[:2] if oth else None}
            pk = p.get(kind) or {}
            if not fresh or not oth:
                continue
            for bid, bp in kc.items():
                k = f"{mid}|{kind}|{bid}"
                if k in flags or bid not in (pk.get("b") or {}):
                    continue
                side = strong(kind, pk["b"][bid], bp)
                if not side or not lagging(pk.get("c"), oth, side):
                    continue
                w, bk = MV._best(rows, oth[0], side)
                f = {"mid": mid, "kind": kind, "bid": bid, "side": side, "from": pk["b"][bid], "to": bp,
                     "cons": oth[:2], "line": oth[0], "w": w, "book": bk, "at": t, "prev_at": pt, "ko": _t(ko),
                     "lead": int((ko - now).total_seconds() // 60),
                     "name": f'{m.get("homeName", "")} v {m.get("awayName", "")}',
                     "league": m.get("leagueShortName") or m.get("leagueName") or ""}
                flags[k] = f
                if counted(f):
                    dd = sh.setdefault("day", {})
                    dk = f"{t[:10]}|{bid}"
                    if dd.get(dk, 0) >= SH_DAY_MAX:
                        f["cap"] = True
                    else:
                        dd[dk] = dd.get(dk, 0) + 1
        if cur:
            new[mid] = dict(cur, at=t, ko=_t(ko))      # ko: ใช้ตัดตอนสำรองขึ้นชีต (apiodds.cache_snapshot)
    for mid, v in new.items():
        prev[mid] = v
    for mid in [x for x, v in prev.items() if (now - _parse(v.get("at"))).total_seconds() > 26 * 3600]:
        prev.pop(mid, None)
    for f in flags.values():                            # เลยเวลาเตะ: ราคาปิดต้องเป็นรอบที่ใกล้เตะพอ
        if f.get("ko", "") <= t and not f.get("close_final"):
            cl = f.get("close") or {}
            ok = cl.get("at") and (_parse(f["ko"]) - _parse(cl["at"])).total_seconds() / 60 <= SH_CLOSE_MAX
            f["close_final"] = True
            if not ok:
                f["close"] = None
    lim = _t(now - timedelta(days=2))
    for k in [k for k, f in flags.items() if f.get("ko", "") < lim]:
        flags.pop(k, None)
    dd = sh.get("day") or {}
    for x in [x for x in dd if x[:10] < lim[:10]]:
        dd.pop(x, None)
    if len(flags) > SH_KEEP:
        for k in sorted(flags, key=lambda k: flags[k].get("ko", ""))[:len(flags) - SH_KEEP]:
            flags.pop(k, None)
    return sh


def counted(f):
    return (f.get("at", "") >= SH_FROM and SH_LEAD[0] <= (f.get("lead") or 0) <= SH_LEAD[1] and f.get("w") is not None
            and not f.get("cap"))


def watch_kos(sh, now):
    """เวลาเตะของไม้ที่นับและยังไม่มีราคาปิดในช่วง SH_CLOSE_MAX นาที -> ให้ apiodds ดึงเพิ่มครั้งเดียวก่อนเตะ"""
    t = _t(now)
    out = set()
    for f in (sh.get("flags") or {}).values():
        if f.get("close_final") or f.get("ko", "") <= t or not counted(f):
            continue
        cl = (f.get("close") or {}).get("at")
        if cl and (_parse(f["ko"]) - _parse(cl)).total_seconds() / 60 <= SH_CLOSE_MAX:
            continue
        out.add(f["ko"])
    return sorted(out)


def keep(state, sh):
    """ไม้ที่เตะแล้วและมีราคาปิด -> state["api_sharp"] · ผลจริงที่มาทีหลังก็อัปเดต -> True ถ้ามีของใหม่"""
    kept = state.setdefault("api_sharp", [])
    have = {(x.get("mid"), x.get("kind"), x.get("bid")): x for x in kept}
    new = False
    for f in (sh.get("flags") or {}).values():
        k3 = (f["mid"], f["kind"], f["bid"])
        if f.get("close_final") and f.get("close") and counted(f) and k3 not in have:
            kept.append({k: f.get(k) for k in ("mid", "kind", "bid", "side", "from", "to", "cons", "line", "w", "book", "pe", "at",
                                               "ko", "lead", "name", "league", "close", "res")})
            new = True
        elif k3 in have and f.get("res") is not None and have[k3].get("res") is None:
            have[k3]["res"] = f["res"]
            new = True
    return new


def line_sharp(f):
    return f["kind"], f.get("line")


def open_rows(sh):
    fl = sorted((sh.get("flags") or {}).values(), key=lambda f: f.get("at", ""), reverse=True)
    return fl[:SH_SHOW]


def stats_one(done, bid):
    done = [f for f in done if f.get("at", "") >= SH_FROM and f.get("close") and str(f.get("bid")) == bid]
    same = [f["close"]["clv"] for f in done if f["close"].get("clv") is not None]
    moved = [f["close"]["dir"] for f in done if "dir" in f["close"]]
    n = len(same)
    mean = sum(same) / n if n else None
    sd = _st.pstdev(same) if n > 1 else None
    z = mean / (sd / math.sqrt(n)) if n > 1 and sd else None
    crit = [("ไม้ที่ราคาปิดเรตเดิม", f"≥ {SH_NEED}", str(n), n >= SH_NEED),
            ("CLV เฉลี่ย (ราคาดีที่สุดตอนเห็น เทียบราคายุติธรรมตอนปิด)", f"≥ {SH_CLV:+.1%}", "—" if mean is None else f"{mean:+.2%}",
             None if mean is None else mean >= SH_CLV),
            ("z", f"≥ {SH_Z:g}", "—" if z is None else f"{z:.2f}", None if z is None else z >= SH_Z)]
    nm = SH_BOOKS.get(bid, bid)
    if n < SH_NEED:
        verdict = f"รอข้อมูล: {n}/{SH_NEED} ไม้"
    else:
        verdict = f"ผ่าน: ตาม {nm} ก่อนตลาดได้เปรียบถึงราคาปิด" if all(c[3] for c in crit) else f"ไม่ผ่าน: ตาม {nm} ไม่ได้เปรียบ"
    return {"n": n, "mean": mean, "z": z, "moved": (moved.count("for"), moved.count("against")), "crit": crit,
            "verdict": verdict, "rows": done}


def stats(done):
    """-> {รหัสเจ้า: ผล} + "verdict" รวม"""
    out = {bid: stats_one(done, bid) for bid in SH_BOOKS}
    out["verdict"] = " · ".join(f"{SH_BOOKS[b]} {out[b]['verdict']}" for b in SH_BOOKS)
    return out


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

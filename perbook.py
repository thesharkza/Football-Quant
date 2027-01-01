"""⑮ ราคาไหลรายเจ้า (perbook.py · 29 ธ.ค. 2026 เจ้าของขอ: "ก่อนยกเลิกระบบที่ไม่เข้าเกณฑ์ ลองใช้กับราคาเจ้าอื่นดูว่าผลเหมือนกันไหม
หรือดีกว่า เพราะแต่ละระบบไม่เหมือนกัน และแต่ละเจ้าราคาไหลต่างกัน")

เจ้าของเลือก (29 ธ.ค. 2026): ระบบ ⑤ ⑦ ⑬ ⑧ · เจ้า Pinnacle (47) Bet365 (8) Sbobet (31) 1xBet (af11) · วัดด้วยราคาปิด Pinnacle
ตัวนับคู่ขนาน 16 ตัว (ระบบ × เจ้า) · ⑤ ⑦ ⑬ ⑧ เดิมนับต่อไม่เปลี่ยน · ไม่ดึงราคาเพิ่ม (ใช้ snapshot ที่ apiodds ดึงอยู่แล้ว)

กฎ (เขียนไว้ก่อนเริ่มนับ ห้ามขยับ) · ใช้กฎของระบบแม่ทุกข้อ ต่างกันแค่ "ราคาของใคร":
· ⑤×เจ้า: เทียบราคาของเจ้านั้นเองกับรอบก่อนของเจ้านั้น (≤ MV_MAX_GAP 180 นาที) · ขยับแรง = เรตเปลี่ยน ≥ 0.25 หรือเรตเดิม
  โอกาสยุติธรรม (ตัดค่าต๋งของเจ้านั้น) เปลี่ยน ≥ MV_P 5 จุด -> แทงฝั่งที่ขยับไป ที่เรตและน้ำของเจ้านั้น · เห็น 60 นาที – 12 ชม. ก่อนเตะ
· ⑦×เจ้า: ราคาเปิด = ราคาแรกที่เห็นของเจ้านั้น (afopen เหมือน ⑦) · เส้นทาง = ราคาเจ้านั้นแต่ละรอบ · ตัดสินรอบแรก 30–90 นาทีก่อนเตะ
  ด้วยกฎ ⑦ รุ่น 5 ทุกข้อ (evaluate + water_gate + อีกตลาดยืนยัน โดยใช้เรตเปิด/ตอนนี้ของเจ้านั้นในอีกตลาด) ยกเว้นเงื่อนไขจำนวนเจ้า
  -> แทงที่เรตและน้ำของเจ้านั้น
· ⑬×เจ้า: ราคาเปิด = ราคาแรกสุดของเจ้านั้น (afearly เหมือน ⑬ รุ่น 2 · ไม่มี = ราคาแรกที่เห็น) · เส้นทางเรตของเจ้านั้น · ตัดสิน 30–90 นาที
  ด้วยกฎ ⑬ (judge: ไหล ≥ 1 ช่วง ไม่ถอย น้ำฝั่งที่ไหลต่ำกว่าเปิด) ยกเว้นเงื่อนไขจำนวนเจ้า -> แทงที่เรตและน้ำของเจ้านั้น
· ⑧×เจ้า: เจ้านั้นเป็น "เจ้านำ" (เทียบกับตัวเองรอบก่อน: เรต ≥ 0.25 หรือโอกาส ≥ SH_P 3 จุด) และค่ากลางเจ้าอื่น (ไม่รวมเจ้านั้น
  ≥ SH_MIN_BOOKS 4 เจ้า) เรตเดิมและขยับตาม < SH_LAG 1.5 จุด -> แทงฝั่งที่เจ้านำขยับไป ที่ราคาดีที่สุดในเรตค่ากลาง (เหมือน ⑧)
· ราคาปิด = รอบสุดท้ายก่อนเตะ ≤ PB_CLOSE_MAX 15 นาที · CLV = (1 + น้ำที่แทง) × โอกาสยุติธรรม Pinnacle ตอนปิด (ตัดค่าต๋ง) − 1
  เฉพาะเรต Pinnacle ตอนปิด = เรตที่แทง · เรต Pinnacle เปลี่ยน = ดูทิศอย่างเดียว · ไม่มี Pinnacle ตอนปิด = ไม่มีราคาปิด
  (clv_c เทียบค่ากลางทุกเจ้า = ดูประกอบ)
· นับไม้ที่เห็นตั้งแต่ PB_FROM · ไม่เกิน PB_DAY_MAX 30 ไม้ ต่อ (ระบบ, เจ้า) ต่อวัน · คู่ละตลาดละ 1 ไม้ ต่อ (ระบบ, เจ้า)
· ผ่าน ต่อ (ระบบ, เจ้า) รวมทุกตลาด: ครบ PB_NEED 60 ไม้ที่ราคาปิดเรตเดิม · CLV เฉลี่ย ≥ +1.0% · z ≥ 2 (ตัดสินจาก 60 ไม้แรก)
  ครบ 60 แล้วไม่ถึงทั้งคู่ = ไม่ผ่าน · แยกตลาด/ผลจริง = ดูประกอบ · มี 16 ตัวนับ: ผ่านโดยบังเอิญได้ง่ายกว่าตัวนับเดียว ควรดูรวมกับระบบแม่
· ไม้ที่เตะแล้วเก็บใน state["api_pb"] (แถวย่อ) · ตัวนับไหนครบ 60 แล้วไม่เก็บแถวเพิ่ม (คุมขนาด state)
· หลังรีบูต: ไม้ที่ยังไม่เตะคืนจาก state["api_open"]["pb"] · เส้นทาง/รอบก่อนเริ่มเก็บใหม่"""
import math
import statistics as _st
from datetime import datetime, timedelta

PB_FROM = "2026-12-29 10:00"                  # เจ้าของเลื่อนจาก 30 ธ.ค. 00:00 (29 ธ.ค. 2026 · ก่อนมีไม้ใด)
PB_BOOKS = {"47": "Pinnacle", "8": "Bet365", "31": "Sbobet", "af11": "1xBet"}
PB_SYS = {"mv": "⑤ ราคาขยับแรง", "fl": "⑦ ราคาไหล", "tr": "⑬ ราคาไหลต่อเนื่อง", "sh": "⑧ เจ้านำตลาด"}
PB_STOP = "2027-01-01 12:00"     # หยุดสร้างไม้ใหม่ (เจ้าของสั่ง 1 ม.ค. 2027: 16 ตัวนับติดลบทุกตัว) · ไม้ที่เปิดอยู่ยังได้ราคาปิด/ผลจนจบ
PB_PIN = "47"
PB_CLOSE_MAX = 15
PB_DAY_MAX = 30
PB_NEED, PB_CLV, PB_Z = 60, 0.010, 2.0
PB_AHEAD = 8 * 60                 # เก็บเส้นทาง (⑦ ⑬) คู่ที่เตะภายในกี่นาที
PB_PATH_MAX = 24
SIDE_TH = {("hdp", "a"): "เจ้าบ้าน", ("hdp", "b"): "ทีมเยือน", ("ou", "a"): "สูง", ("ou", "b"): "ต่ำ"}
COLS = ("k", "s", "b", "mid", "kind", "side", "line", "w", "wb", "at", "ko", "rule", "clv", "dir", "clv_c", "res", "name")


def _t(now):
    return now.strftime("%Y-%m-%d %H:%M")


def _parse(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return datetime(2000, 1, 1)


def row_of(rows, book):
    return next((r for r in rows or [] if str(r[0]) == book), None)


def bc(row):
    """แถวเจ้าเดียว -> [เรตล่าสุด, โอกาส a ตัดค่าต๋ง, 1] หรือ None (น้ำผิดรูป/ค่าต๋งติดลบ = None)"""
    import apisharp as SH
    if not row:
        return None
    try:
        if 1 / (1 + float(row[5])) + 1 / (1 + float(row[6])) < 1.0:
            return None
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    p = SH.book_p(row)
    return [p[0], p[1], 1] if p else None


def _w(row, side):
    return float(row[5] if side == "a" else row[6])


def _dirc(kind, side, up):
    """เรตปิดสูงกว่าเรตที่แทง (up) -> ตลาดเข้าข้าง ("for") หรือสวน ("against")"""
    return "for" if (kind, side, up) in (("hdp", "b", True), ("hdp", "a", False), ("ou", "a", True), ("ou", "b", False)) else "against"


def cross1(kind, rule, snap, book):
    """⑦ อีกตลาดยืนยัน ใช้เรตเปิด/ตอนนี้ของเจ้านั้น -> (None = ผ่าน | เหตุ, ข้อมูล)"""
    import apiflow as FL
    other = "ou" if kind == "hdp" else "hdp"
    row = row_of((snap or {}).get(other), book)
    op = FL.opening([row]) if row else None
    if not op:
        return "cross_none", {}
    Lo, Lc = op[0], float(row[4])
    s = FL.main_side(other, Lo, Lc)
    d = 0 if s is None else FL.pos(other, s, Lc) - FL.pos(other, s, Lo)
    x = 1 if d > 1e-9 else (-1 if d < -1e-9 else 0)
    info = {"x_open": Lo, "x_now": Lc, "x_dir": x}
    if x == 0:
        return "cross_flat", info
    return (None if x == (-1 if rule == "down" else 1) else "cross_against"), info


def _early(early, mid, kind, book):
    import apiflow as FL
    v = (((early or {}).get(mid) or {}).get(kind) or {}).get(book)
    return FL.opening([[book] + list(v) + list(v)]) if isinstance(v, list) and len(v) == 3 else None


def _skip(pb, t, s, b, why):
    d = pb.setdefault("skip", {}).setdefault(t[:10], {}).setdefault(f"{s}|{b}", {})
    d[why] = d.get(why, 0) + 1


def _add(pb, f, t):
    """ไม้ใหม่ -> True ถ้าเพิ่ม (ไม่เกิน PB_DAY_MAX ต่อ (ระบบ, เจ้า) ต่อวัน)"""
    dd = pb.setdefault("day", {})
    dk = f'{t[:10]}|{f["s"]}|{f["b"]}'
    if dd.get(dk, 0) >= PB_DAY_MAX:
        _skip(pb, t, f["s"], f["b"], "cap")
        return False
    dd[dk] = dd.get(dk, 0) + 1
    pb.setdefault("flags", {})[f'{f["s"]}|{f["b"]}|{f["mid"]}|{f["kind"]}'] = f
    return True


def update(pb, snaps, sched, now, early=None):
    """เรียกทุกรอบที่ apiodds ได้ snapshot -> pb (dict ใน api_odds.json) {"prev", "path", "done", "flags", "day", "skip"}"""
    import apiflow as FL
    import apimove as MV
    import apisharp as SH
    import apitrend as TR
    import livescore as LS
    prev, path = pb.setdefault("prev", {}), pb.setdefault("path", {})
    done, flags = pb.setdefault("done", {}), pb.setdefault("flags", {})
    t = _t(now)
    new = {}
    for mid, s in (snaps.items() if t < PB_STOP else ()):   # ⛔ หยุดตั้งแต่ PB_STOP
        m = sched.get(mid)
        ko = LS.kick(m) if m else None
        if ko is None:
            continue
        lead = (ko - now).total_seconds() / 60
        if not (0 < lead <= 24 * 60):
            continue
        base = {"mid": mid, "at": t, "ko": _t(ko), "lead": int(lead),
                "name": f'{m.get("homeName", "")} v {m.get("awayName", "")}'[:60],
                "league": (m.get("leagueShortName") or m.get("leagueName") or "")[:40]}
        p = prev.get(mid) or {}
        fresh = p.get("at") and 0 < (now - _parse(p["at"])).total_seconds() / 60 <= MV.MV_MAX_GAP
        cur = {}
        for kind in ("hdp", "ou"):
            rows = s.get(kind) or []
            for b in PB_BOOKS:
                row = row_of(rows, b)
                c = bc(row)
                oth = MV.cons([r for r in rows if str(r[0]) != b])
                if oth and oth[2] < SH.SH_MIN_BOOKS:
                    oth = None
                cur.setdefault(b, {})[kind] = {"c": c[:2] if c else None, "o": oth[:2] if oth else None}
                pk = ((p.get(b) or {}).get(kind)) or {}
                # ⑤×เจ้า: ราคาเจ้านั้นขยับแรงเทียบตัวเองรอบก่อน
                k5 = f"mv|{b}|{mid}|{kind}"
                if c and fresh and pk.get("c") and k5 not in flags and MV.MV_LEAD[0] <= lead <= MV.MV_LEAD[1]:
                    side = MV.strong(kind, pk["c"], c)
                    if side:
                        _add(pb, dict(base, s="mv", b=b, kind=kind, side=side, line=c[0], w=_w(row, side), wb=b,
                                      rule="move", frm=pk["c"], to=c[:2]), t)
                # ⑧×เจ้า: เจ้านั้นนำ ค่ากลางเจ้าอื่นยังไม่ตาม
                k8 = f"sh|{b}|{mid}|{kind}"
                if c and oth and fresh and pk.get("c") and k8 not in flags and SH.SH_LEAD[0] <= lead <= SH.SH_LEAD[1]:
                    side = SH.strong(kind, pk["c"], c)
                    if side and SH.lagging(pk.get("o"), oth, side):
                        w, bk = MV._best(rows, oth[0], side)
                        if w is not None:
                            _add(pb, dict(base, s="sh", b=b, kind=kind, side=side, line=oth[0], w=w, wb=bk,
                                          rule="lead", frm=pk["c"], to=c[:2]), t)
                # ⑦ ⑬ ×เจ้า: เส้นทางราคาเจ้านั้น -> ตัดสินรอบแรก 30–90 นาทีก่อนเตะ
                if not c or lead > PB_AHEAD:
                    continue
                kp = f"{b}|{mid}|{kind}"
                need = [x for x in ("fl", "tr") if f"{x}|{kp}" not in done]
                if not need:
                    continue
                pe = path.setdefault(kp, {"ko": _t(ko), "pts": []})
                if not pe.get("open"):
                    op = FL.opening([row])
                    if op:
                        pe["open"] = op
                pts = pe["pts"]
                ld = int(lead)
                if not pts or pts[-1][0] != ld:
                    pts.append([ld, c[0], round(c[1], 4)])
                    del pts[:-PB_PATH_MAX]
                if not (FL.FL_DEC[0] <= lead <= FL.FL_DEC[1]):
                    continue
                path.pop(kp, None)
                for x in need:
                    done[f"{x}|{kp}"] = _t(ko)
                if "fl" in need:
                    if not pe.get("open"):
                        _skip(pb, t, "fl", b, "noopen")
                    else:
                        rule, side, info = FL.evaluate(kind, [row], pe["open"], pts, c, ld)
                        why = rule if side is None else None
                        if not why:
                            why, info = FL.water_gate(kind, [row], pe["open"], c, info)
                        if not why:
                            why, xi = cross1(kind, rule, s, b)
                            info = {**info, **xi}
                        if why:
                            _skip(pb, t, "fl", b, why)
                        else:
                            _add(pb, dict(base, s="fl", b=b, kind=kind, side=side, line=c[0], w=_w(row, side), wb=b,
                                          rule=rule, open=pe["open"][:3]), t)
                if "tr" in need:
                    op, osrc = _early(early, mid, kind, b), "early"
                    if not op:
                        op, osrc = pe.get("open"), "first"
                    if not op:
                        _skip(pb, t, "tr", b, "noopen")
                    else:
                        rule, side, info = TR.judge(kind, op, [x[1] for x in pts], [row], c)
                        if side is None:
                            _skip(pb, t, "tr", b, rule)
                        else:
                            _add(pb, dict(base, s="tr", b=b, kind=kind, side=side, line=c[0], w=_w(row, side), wb=b,
                                          rule=rule, open=op[:3], osrc=osrc), t)
        new[mid] = dict(cur, at=t, ko=_t(ko))
    for mid, v in new.items():
        prev[mid] = v
    for f in flags.values():                               # ราคาปิด = รอบสุดท้ายก่อนเตะ · วัดด้วย Pinnacle
        if f.get("close_final"):
            continue
        if f["ko"] <= t:
            cl = f.get("close") or {}
            ok = cl.get("at") and (_parse(f["ko"]) - _parse(cl["at"])).total_seconds() / 60 <= PB_CLOSE_MAX
            f["close_final"] = True
            if not ok:
                f["close"] = None
            continue
        rows = (snaps.get(f["mid"]) or {}).get(f["kind"])
        if not rows:
            continue
        pin = bc(row_of(rows, PB_PIN))
        if not pin:
            f["close"] = {"at": t, "nopin": True}
            continue
        cl = {"at": t, "line": pin[0]}
        if abs(pin[0] - f["line"]) < 1e-9:
            pc = pin[1] if f["side"] == "a" else 1 - pin[1]
            cl.update(p=round(pc, 4), clv=round((1 + f["w"]) * pc - 1, 4))
            co = MV.cons(rows)
            if co and abs(co[0] - f["line"]) < 1e-9:
                cl["clv_c"] = round((1 + f["w"]) * (co[1] if f["side"] == "a" else 1 - co[1]) - 1, 4)
        else:
            cl["dir"] = _dirc(f["kind"], f["side"], pin[0] > f["line"])
        f["close"] = cl
    lim = _t(now - timedelta(days=2))
    for mid in [x for x, v in prev.items() if (now - _parse(v.get("at"))).total_seconds() > 26 * 3600]:
        prev.pop(mid, None)
    for k in [k for k, v in path.items() if v.get("ko", "") <= t]:
        path.pop(k, None)
    for k in [k for k, v in done.items() if v < lim]:
        done.pop(k, None)
    for k in [k for k, f in flags.items() if f.get("ko", "") < lim]:
        flags.pop(k, None)
    for d in (pb.setdefault("day", {}), pb.setdefault("skip", {})):
        for x in [x for x in d if x[:10] < lim[:10]]:
            d.pop(x, None)
    return pb


def counted(f):
    return f.get("at", "") >= PB_FROM and f.get("w") is not None


def to_row(f):
    cl = f.get("close") or {}
    v = dict(f, k=f'{f["s"]}|{f["b"]}|{f["mid"]}|{f["kind"]}', clv=cl.get("clv"), dir=cl.get("dir"), clv_c=cl.get("clv_c"))
    return [v.get(k) for k in COLS]


def of_row(r):
    return dict(zip(COLS, r))


def rows_of(state):
    """state["api_pb"] -> [dict]"""
    return [of_row(r) for r in (state or {}).get("api_pb") or [] if isinstance(r, list)]


def _full(kept):
    """(ระบบ, เจ้า) ที่ครบ PB_NEED ไม้ราคาปิดเรตเดิมแล้ว"""
    n = {}
    for r in kept:
        if r.get("clv") is not None:
            n[(r["s"], r["b"])] = n.get((r["s"], r["b"]), 0) + 1
    return {k for k, v in n.items() if v >= PB_NEED}


def keep(state, pb):
    """ไม้ที่เตะแล้วและมีราคาปิด -> state["api_pb"] (แถวย่อ) · ผลจริงที่มาทีหลังอัปเดต -> True ถ้ามีของใหม่"""
    kept = state.setdefault("api_pb", [])
    have = {r[0]: r for r in kept if isinstance(r, list) and r}   # แถวแรก = คีย์ไม่ซ้ำ (q._item_id ใช้รวมสองฉบับ)
    full = _full(rows_of(state))
    new = False
    for f in sorted((pb.get("flags") or {}).values(), key=lambda x: x.get("at", "")):
        k = f'{f["s"]}|{f["b"]}|{f["mid"]}|{f["kind"]}'
        if k in have:
            r = have[k]
            if f.get("res") is not None and r[COLS.index("res")] is None:
                r[COLS.index("res")] = f["res"]
                new = True
            continue
        if f.get("close_final") and f.get("close") and not f["close"].get("nopin") and counted(f) and (f["s"], f["b"]) not in full:
            r = to_row(f)
            kept.append(r)
            have[k] = r
            new = True
            if r[COLS.index("clv")] is not None:
                full = _full(rows_of(state))
    return new


def open_part(pb, now):
    """ไม้ที่ยังไม่เตะ + ตัวนับรายวัน -> state["api_open"]["pb"] (คืนหลังรีบูต)"""
    t = _t(now)
    return {"flags": {k: {x: y for x, y in f.items() if x != "close"} for k, f in (pb.get("flags") or {}).items()
                      if f.get("ko", "") > t and counted(f)},
            "day": {d: n for d, n in (pb.get("day") or {}).items() if d[:10] >= t[:10]}}


def restore(state, db, now, giveup=8):
    """เติมไม้ที่ไฟล์ไม่มี (หลังรีบูต) -> จำนวนที่เติม"""
    t, lim = _t(now), _t(now - timedelta(hours=giveup))
    pb = db.setdefault("pb", {})
    flags, dd = pb.setdefault("flags", {}), pb.setdefault("day", {})
    op = ((state.get("api_open") or {}).get("pb")) or {}
    n = 0
    for k, f in (op.get("flags") or {}).items():
        if k not in flags and f.get("ko", "") > t:
            flags[k] = dict(f)
            n += 1
    for d, c in (op.get("day") or {}).items():
        if c > dd.get(d, 0):
            dd[d] = c
    for r in rows_of(state):                                # เตะแล้ว ผลยังไม่มา -> ให้ apiresult เติมผลต่อ
        k = f'{r["s"]}|{r["b"]}|{r["mid"]}|{r["kind"]}'
        if k not in flags and r.get("res") is None and lim <= (r.get("ko") or "") <= t:
            f = {x: y for x, y in r.items() if x not in ("k", "clv", "dir", "clv_c")}
            f.update(close={k2: r[k2] for k2 in ("clv", "dir", "clv_c") if r.get(k2) is not None} or {"restored": True}, close_final=True)
            flags[k] = f
            n += 1
    return n


def _mzn(v):
    n = len(v)
    if not n:
        return 0, None, None
    m = sum(v) / n
    sd = _st.pstdev(v) if n > 1 else None
    return n, m, (m / (sd / math.sqrt(n)) if sd else None)


def line_of(r):
    return r["kind"], r["line"]


def stats(state):
    """-> [{"s", "b", "name", "n", "mean", "z", "status", "verdict", "dir", "mk", "rows"}] ต่อ (ระบบ, เจ้า) · ตัดสินจาก 60 ไม้แรก"""
    rows = [r for r in rows_of(state) if (r.get("at") or "") >= PB_FROM]
    out = []
    for s, sn in PB_SYS.items():
        for b, bn in PB_BOOKS.items():
            rs = sorted([r for r in rows if r["s"] == s and r["b"] == b], key=lambda r: r.get("at") or "")
            same = [r for r in rs if r.get("clv") is not None][:PB_NEED]
            n, m, z = _mzn([r["clv"] for r in same])
            if n < PB_NEED:
                st, verdict = "wait", f"รอข้อมูล: {n}/{PB_NEED} ไม้"
            elif m is not None and z is not None and m >= PB_CLV and z >= PB_Z:
                st, verdict = "pass", "ผ่าน"
            else:
                st, verdict = "fail", "ไม่ผ่าน"
            dirs = [r["dir"] for r in rs if r.get("dir")]
            mk = {k: _mzn([r["clv"] for r in same if r["kind"] == k]) for k in ("hdp", "ou")}
            out.append({"s": s, "b": b, "name": f"⑮ {sn} × {bn}", "n": n, "mean": m, "z": z, "status": st, "verdict": verdict,
                        "dir": (dirs.count("for"), dirs.count("against")), "mk": mk, "rows": rs})
    return out


def gate_rows(state):
    """แถวใน 🏁 (gate.table)"""
    out = []
    for x in stats(state):
        if not x["rows"]:
            continue
        out.append({"name": x["name"] + " (API · วัดด้วย Pinnacle)", "kind": "ราคาจาก API",
                    "crit": f"≥{PB_NEED} ไม้ · CLV เทียบ Pinnacle ≥ {PB_CLV:+.1%} · z ≥ {PB_Z:g}", "n": x["n"], "need": PB_NEED,
                    "mean": x["mean"], "z": x["z"], "status": x["status"], "ref": "ตัวนับคู่ขนานรายเจ้า (⑮)",
                    "_rows": x["rows"]})
    return out


def lines(state):
    """บรรทัดสั้นสำหรับ askai._sec_systems"""
    xs = [x for x in stats(state) if x["n"]]
    if not xs:
        return []
    best = sorted(xs, key=lambda x: -(x["mean"] or -9))[:3]
    return ["⑮ ราคาไหลรายเจ้า (⑤ ⑦ ⑬ ⑧ × Pinnacle/Bet365/Sbobet/1xBet · วัดด้วย Pinnacle): "
            + " · ".join(f'{x["name"][2:]} {x["n"]}/{PB_NEED} ไม้ CLV {x["mean"]:+.2%}' for x in best)]


_LOADED_AT = __import__("time").time()

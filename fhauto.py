"""⑫ สูงครึ่งแรกอัตโนมัติจาก API (21 ธ.ค. 2026 · เจ้าของสั่ง: แท็บครึ่งแรกให้ API หาคู่เอง ราคาปิด/สกอร์ครึ่งแรกเติมเอง)
ใช้ odds/main ที่ apiodds ดึงอยู่แล้ว (ราคาสูง/ต่ำครึ่งแรก "ouh" ทุกคู่ในครั้งเดียว) · ไม่ใช้โควตาเพิ่ม
ยกเว้นดึงราคาปิด 1 ครั้งก่อนเตะสำหรับคู่ที่ตอนนี้เข้าเงื่อนไข (เหมือน ⑦ ⑧ ⑨) · สกอร์ครึ่งแรกจาก apiresult

เกณฑ์ (เขียนไว้ก่อนเริ่มนับ 21 ธ.ค. 2026 ห้ามขยับ)
· จักรวาล = ทุกคู่ที่ API มีราคาสูง/ต่ำครึ่งแรก ≥ FHA_MIN_BOOKS เจ้า (ทั้งตอนเปิดและตอนปิด)
· ราคาเปิด = เรตเปิดของแต่ละเจ้า (เรตที่เจ้าส่วนใหญ่อยู่) + ค่ากลางน้ำสูง/ต่ำที่เรตนั้น (apiodds.summary)
· ราคาปิด = รอบดึงสุดท้ายก่อนเตะ ≤ FHA_CLOSE_MAX นาที (ค่ากลางที่เรตส่วนใหญ่) · ไม่มีรอบในช่วงนี้ = ข้าม (noclose)
· เงื่อนไขแทง (ทั้งหมด):
  1) เรตปิด ≥ เรตเปิด (เท่าเดิมหรือไหลขึ้น) · ไหลลง = ข้าม (down)
  2) น้ำสูงตอนปิด < น้ำสูงตอนเปิด และ น้ำต่ำตอนปิด > น้ำต่ำตอนเปิด (เทียบตรง ๆ ไม่มีระยะเผื่อ) · ไม่เข้า = ข้าม (water)
· แทง = สูงครึ่งแรก ที่เรตปิด ราคา = ค่ากลางน้ำสูงตอนปิด (นับจริง) · ราคาดีสุดในเรตนั้นเก็บไว้ดูประกอบ
· ผล = สกอร์ครึ่งแรกจาก API (apiresult เติมเอง) · ยกเลิก/ไม่มีผล ไม่นับ
· ผ่าน = ครบ FHA_NEED 150 ไม้ · กำไร > 0 · z ≥ 2 (เทียบคนแทงสุ่มที่ราคาตลาด q._vs_noskill · เหมือนแท็บครึ่งแรก)
· นับคู่ที่เตะตั้งแต่ FHA_FROM · ไม้ที่เตะแล้วเก็บใน state["fh_auto"] · ข้ามรายวันใน state["fh_auto_skip"]"""
from datetime import datetime, timedelta

FHA_RV = 1
FHA_FROM = "2026-12-22 00:00"
FHA_MIN_BOOKS = 4
FHA_WATCH = 180              # นาทีก่อนเตะ: เริ่มติดตามคู่ (เก็บรอบล่าสุดไว้ตัดสินตอนเตะ)
FHA_CLOSE_MAX = 15           # นาที: รอบสุดท้ายก่อนเตะต้องใกล้เตะพอถึงเป็นราคาปิด
FHA_CLOSE_FETCH = 12         # นาทีก่อนเตะ: คู่ที่ตอนนี้เข้าเงื่อนไขแต่ยังไม่มีรอบในช่วงปิด -> apiodds ดึงเพิ่ม 1 ครั้ง
FHA_NEED, FHA_Z = 150, 2.0
FHA_KEEP_DAYS = 60
SKIP_TH = {"few": "เจ้าไม่ถึง 4", "down": "เรตไหลลง", "water": "น้ำไม่เข้า", "noclose": "ไม่มีราคาปิด"}


def _t(now):
    return now.strftime("%Y-%m-%d %H:%M")


def _parse(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None


def judge(rows):
    """แถวราคาสูง/ต่ำครึ่งแรกทุกเจ้า -> (ok, เหตุผล, open, close, (น้ำดีสุด, เจ้า))"""
    import apiodds as AO
    sm = AO.summary(rows or [])
    op, cl = sm.get("open"), sm.get("close")
    if not op or not cl or op[3] < FHA_MIN_BOOKS or cl[3] < FHA_MIN_BOOKS:
        return False, "few", op, cl, None
    best = max(((float(r[5]), str(r[0])) for r in rows if abs(round(float(r[4]) * 4) / 4 - cl[0]) < 1e-9), default=None)
    if cl[0] < op[0] - 1e-9:
        return False, "down", op, cl, best
    if not (cl[1] < op[1] and cl[2] > op[2]):
        return False, "water", op, cl, best
    return True, "", op, cl, best


def _hcp(rows):
    """แฮนดิแคปทุกเจ้า -> {"o": [เรต, น้ำเหย้า, น้ำเยือน, เจ้า], "c": [...]} (เรตมุมเจ้าบ้าน ลบ = เจ้าบ้านต่อ) หรือ None
    · 23 ธ.ค. 2026 เจ้าของสั่ง: เก็บไว้ดูเทียบ + ตัวนับคู่ขนาน ⑫h (shadow.py) · ไม่เปลี่ยนกฎ ⑫"""
    import apiodds as AO
    sm = AO.summary(rows or [])
    return {"o": sm["open"], "c": sm["close"]} if sm.get("open") and sm.get("close") else None


def update(fa, snaps, sched, now):
    """เรียกทุกครั้งที่ apiodds ดึง odds/main -> fa (dict ใน api_odds.json) {"cand", "flags", "skip"}"""
    import livescore as LS
    cand = fa.setdefault("cand", {})
    t = _t(now)
    for mid, s in snaps.items():
        m = sched.get(mid)
        ko = LS.kick(m) if m else None
        if ko is None:
            continue
        lead = (ko - now).total_seconds() / 60
        if not (0 < lead <= FHA_WATCH):
            continue
        rows = s.get("ouh") or []
        if not rows:
            continue
        ok, why, op, cl, best = judge(rows)
        cand[mid] = {"mid": mid, "ko": _t(ko), "at": t, "ok": ok, "why": why, "open": op, "close": cl, "best": best,
                     "hh": _hcp(s.get("hdph")), "hf": _hcp(s.get("hdp")),
                     "name": f'{m.get("homeName", "")} v {m.get("awayName", "")}',
                     "league": m.get("leagueShortName") or m.get("leagueName") or ""}
    finalize(fa, now)
    return fa


def finalize(fa, now):
    """คู่ที่เลยเวลาเตะ -> ไม้ (เข้าเงื่อนไขด้วยราคาปิดจริง) หรือนับข้ามรายวัน"""
    cand, flags = fa.setdefault("cand", {}), fa.setdefault("flags", {})
    skip = fa.setdefault("skip", {})
    t = _t(now)
    for mid in [k for k, c in cand.items() if c.get("ko", "") <= t]:
        c = cand.pop(mid)
        near = (_parse(c["ko"]) - _parse(c["at"])).total_seconds() / 60 <= FHA_CLOSE_MAX
        why = c["why"] if near else "noclose"
        if c["ko"] < FHA_FROM:
            continue
        if near and c["ok"]:
            op, cl = c["open"], c["close"]
            flags[mid] = {"rv": FHA_RV, "mid": mid, "ko": c["ko"], "at": c["at"], "name": c["name"], "league": c["league"],
                          "open": op, "line": cl[0], "w": cl[1], "wu": cl[2], "n": cl[3], "best": c.get("best"),
                          "kind": "ou", "side": "a", "half": True, "hh": c.get("hh"), "hf": c.get("hf")}
        else:
            d = skip.setdefault(c["ko"][:10], {})
            d[why] = d.get(why, 0) + 1
    lim = _t(now - timedelta(days=2))
    for k in [k for k, f in flags.items() if f.get("ko", "") < lim]:
        flags.pop(k, None)
    lim_d = (now - timedelta(days=FHA_KEEP_DAYS)).strftime("%Y-%m-%d")
    for d in [d for d in skip if d < lim_d]:
        skip.pop(d, None)


def counted(f):
    return f.get("rv") == FHA_RV and f.get("ko", "") >= FHA_FROM


def watch_kos(fa, now):
    """เวลาเตะของคู่ที่รอบล่าสุดเข้าเงื่อนไข แต่ยังไม่มีรอบในช่วงปิด -> apiodds ดึงเพิ่มครั้งเดียวก่อนเตะ"""
    t = _t(now)
    out = set()
    for c in (fa.get("cand") or {}).values():
        if not c.get("ok") or c.get("ko", "") <= t or c["ko"] < FHA_FROM:
            continue
        if (_parse(c["ko"]) - _parse(c["at"])).total_seconds() / 60 <= FHA_CLOSE_MAX:
            continue
        out.add(c["ko"])
    return sorted(out)


KEEP_KEYS = ("rv", "mid", "ko", "at", "name", "league", "open", "line", "w", "wu", "n", "best", "half", "res", "ft", "hh", "hf")


def keep(state, fa, now=None):
    """ไม้ที่เตะแล้ว -> state["fh_auto"] · ผลที่มาทีหลังก็อัปเดต · ข้ามรายวัน (วันที่จบแล้ว) -> state["fh_auto_skip"] -> True ถ้ามีของใหม่"""
    kept = state.setdefault("fh_auto", [])
    have = {x.get("mid"): x for x in kept}
    new = False
    for f in (fa.get("flags") or {}).values():
        if not counted(f):
            continue
        if f["mid"] not in have:
            x = {k: f.get(k) for k in KEEP_KEYS if f.get(k) is not None}
            kept.append(x)
            have[f["mid"]] = x
            new = True
        elif f.get("res") is not None and have[f["mid"]].get("res") is None:
            have[f["mid"]]["res"] = f["res"]
            if f.get("ft") is not None:
                have[f["mid"]]["ft"] = f["ft"]
            new = True
    today = (now or datetime.now()).strftime("%Y-%m-%d")
    sk = state.setdefault("fh_auto_skip", {})
    for d, v in (fa.get("skip") or {}).items():
        if d < today and sk.get(d) != v:
            sk[d] = dict(v)
            new = True
    lim_d = ((now or datetime.now()) - timedelta(days=FHA_KEEP_DAYS)).strftime("%Y-%m-%d")
    for d in [d for d in sk if d < lim_d]:
        sk.pop(d, None)
    return new


def bet(f):
    """-> (halves, กำไรต่อหน่วย) หรือ None"""
    import football_quant_v58 as q
    res = f.get("res")
    if not isinstance(res, list) or f.get("w") is None:
        return None
    hv = q.halves_ou("over", f["line"], res[0], res[1])
    return hv, q.profit(hv, f["w"])


def stats(done):
    import football_quant_v58 as q
    done = [f for f in done if counted(f)]
    items, open_ = [], 0
    for f in done:
        b = bet(f)
        if b:
            items.append((b[0], f["w"], f["wu"]))
        elif f.get("res") is None:
            open_ += 1
    m = q._vs_noskill(items)
    n = m["n"]
    crit = [("ไม้ที่มีสกอร์ครึ่งแรก", f"≥ {FHA_NEED}", str(n), n >= FHA_NEED),
            ("กำไร (น้ำสูงค่ากลางตอนปิด)", "> 0", f'{m["profit"]:+.2f} หน่วย' if n else "—", (m["profit"] > 0) if n else None),
            ("z เทียบคนแทงสุ่ม", f"≥ {FHA_Z:g}", f'{m["z"]:.2f}' if n else "—", (m["z"] >= FHA_Z) if n else None)]
    if n < FHA_NEED:
        verdict = f"รอข้อมูล: {n}/{FHA_NEED} ไม้"
    else:
        verdict = "ผ่าน: สูงครึ่งแรกตามเงื่อนไขนี้ได้กำไรเกินโชค" if all(c[3] for c in crit) else "ไม่ผ่าน: กำไรไม่เกินโชค"
    return {"n": n, "w": m["w"], "l": m["l"], "profit": m["profit"], "roi": (m["profit"] / n) if n else None,
            "z": m["z"] if n else None, "mean": None, "crit": crit, "verdict": verdict, "rows": done, "wait": open_,
            "void": sum(1 for f in done if f.get("res") in ("void", "none"))}


def open_rows(fa, now):
    """คู่ที่ยังไม่เตะและรอบล่าสุดเข้าเงื่อนไข (ยังไม่ใช่ไม้จนกว่าราคาปิดจะยืนยัน)"""
    t = _t(now)
    return sorted([c for c in (fa.get("cand") or {}).values() if c.get("ok") and c.get("ko", "") > t], key=lambda c: c["ko"])


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

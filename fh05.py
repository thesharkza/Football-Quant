"""⑭ สูงครึ่งแรก 0.5 ราคาดีกว่ายุติธรรม (25 ธ.ค. 2026 · เจ้าของสั่งหลังวิเคราะห์คลังย้อนหลัง 17,688 นัด)

ที่มา: คลังย้อนหลัง (apihist) พบว่าโอกาสมีประตูครึ่งแรกขึ้นกับเรตสูง/ต่ำเต็มเวลาตอนปิดแทบทั้งหมด
(การไหลของราคา ความต่อ ราคาเสมอ ลีก ไม่ได้บอกเพิ่ม) -> ใช้ตารางนี้เป็นราคายุติธรรม แล้วหาเจ้าที่ให้ราคาสูงครึ่งแรก 0.5 ดีกว่า

เกณฑ์ (เขียนไว้ก่อนเริ่มนับ 25 ธ.ค. 2026 · เจ้าของเลือก 3% และ 150 ไม้ · ห้ามขยับ)
· จักรวาล = ทุกคู่ API-Football ที่มีราคาสูงครึ่งแรก 0.5 (เจ้าใดก็ได้ ≥ 1) และราคาสูง/ต่ำเต็มเวลา ≥ F5_MIN_BOOKS เจ้า
· ราคาปิด = รอบดึงสุดท้ายก่อนเตะ ≤ F5_CLOSE_MAX นาที · ไม่มีรอบในช่วงนี้ = ข้าม (noclose)
· โอกาสยุติธรรม = FAIR[เรตสูง/ต่ำเต็มเวลาตอนปิด (ค่ากลางที่เรตส่วนใหญ่)] · เรตนอกตาราง = ข้าม (range)
· แทงเมื่อ ราคาดีสุดของสูงครึ่งแรก 0.5 ตอนปิด (ยุโรป) × โอกาสยุติธรรม − 1 ≥ F5_EV (3%) · ไม่ถึง = ข้าม (ev)
· แทง = สูงครึ่งแรก 0.5 ที่ราคาดีสุดนั้น (เก็บเจ้า/น้ำต่ำของเจ้าเดียวกันไว้คำนวณ z)
· ผล = สกอร์ครึ่งแรกจาก API (apiresult เติมเอง) · ยกเลิก/ไม่มีผล ไม่นับ
· ผ่าน = ครบ F5_NEED 150 ไม้ · กำไร > 0 · z ≥ 2 (เทียบคนแทงสุ่มที่ราคาเจ้านั้น q._vs_noskill · เหมือน ⑫)
· นับคู่ที่เตะตั้งแต่ F5_FROM · ไม้ที่เตะแล้วเก็บใน state["fh05"] · ข้ามรายวันใน state["fh05_skip"]

⑭u ต่ำครึ่งแรก 0.5 = ไม่มีประตูครึ่งแรก (25 ธ.ค. 2026 เจ้าของสั่ง "หาในส่วนไม่มีประตูครึ่งแรกด้วย" · เขียนก่อนนับ ห้ามขยับ):
  กฎเดียวกันทุกข้อ แต่ฝั่งต่ำ · โอกาสยุติธรรม = 1 − FAIR[เรต] · แทงต่ำครึ่งแรก 0.5 ที่ราคาต่ำดีสุด เมื่อ (1 + น้ำต่ำ) × (1 − FAIR) − 1 ≥ 3%
  · ผ่าน = 150 ไม้ กำไร > 0 z ≥ 2 · นับคู่ที่เตะตั้งแต่ F5_FROM · ไม้ใน state["fh05u"] · ข้ามรายวันใน state["fh05u_skip"] · ไฟล์ api_odds.json "fh05u"
  · ทั้งสองฝั่งเป็นตัวนับแยกกัน (คู่เดียวกันเข้าได้ทั้งสองฝั่งถ้าเจ้าต่างกันให้ราคาหลุดคนละฝั่ง)

⑭p ⑭up ราคายุติธรรมจาก Pinnacle (26 ธ.ค. 2026 เจ้าของสั่ง หลังพบว่าตารางจาก iSports ที่เรต 1.75–2.0 ให้โอกาสไม่มีประตู
  สูงกว่าตลาด API-Football ราว 2–3 จุด · ตัวนับคู่ขนาน ⑭/⑭u นับต่อไม่เปลี่ยน · เขียนก่อนนับ ห้ามขยับ):
  · จักรวาล = คู่ API-Football ที่มีราคาครึ่งแรก 0.5 ของ Pinnacle (FP_BOOK "47") ตอนปิด · ไม่มี = ข้าม (nopin) · ไม่ใช้เรตเต็มเวลา/ตาราง
  · โอกาสยุติธรรม = ราคา Pinnacle ครึ่งแรก 0.5 ตัดค่าต๋ง (1/ราคา ÷ ผลรวมสองฝั่ง) ของฝั่งนั้น
  · แทง (สูง ⑭p / ต่ำ ⑭up) ที่ราคาดีสุดของทุกเจ้าเมื่อ (1 + น้ำ) × โอกาสยุติธรรม − 1 ≥ 3% · ไม่ถึง = ข้าม (ev)
  · ราคาปิด ผล และเกณฑ์ผ่านเหมือน ⑭: 150 ไม้ที่มีสกอร์ครึ่งแรก · กำไร > 0 · z ≥ 2 · นับคู่ที่เตะตั้งแต่ FP_FROM
  · เก็บ evt (ค่าได้เปรียบตามตาราง ⑭) ไว้ดูเทียบเท่านั้น"""
from pmark import pm as _pm
from datetime import datetime, timedelta

F5_FROM = "2026-12-26 00:00"     # เวลาเตะ (ไทย)
F5_EV = 0.03
F5_NEED, F5_Z = 150, 2.0
F5_MIN_BOOKS = 4                 # เจ้าขั้นต่ำของราคาสูง/ต่ำเต็มเวลา (ค่ากลาง)
F5_WATCH = 180                   # นาทีก่อนเตะ: เริ่มติดตาม
F5_CLOSE_MAX = 15                # นาที: รอบสุดท้ายก่อนเตะ = ราคาปิด
F5_KEEP_DAYS = 60
FP_FROM = "2026-12-26 09:00"     # ⑭p ⑭up เวลาเตะ (ไทย)
FP_BOOK = "47"                   # Pinnacle
# โอกาสมีประตูครึ่งแรก ≥ 1 ลูก ตามเรตสูง/ต่ำเต็มเวลาตอนปิด (คลังย้อนหลัง 17,688 นัด · เรตที่มี ≥ 150 นัด: 1.75–4.0 · 4.0 มี 159 นัด) · ห้ามแก้หลังเริ่มนับ
FAIR = {1.75: 0.548, 2.0: 0.579, 2.25: 0.651, 2.5: 0.688, 2.75: 0.718, 3.0: 0.763,
        3.25: 0.778, 3.5: 0.814, 3.75: 0.823, 4.0: 0.868}
SKIP_TH = {"few": "ราคาเต็มเวลาเจ้าไม่ถึง 4", "range": "เรตเต็มเวลานอกตาราง (1.75–4)", "ev": "ราคาไม่ดีกว่ายุติธรรม 3%",
           "noclose": "ไม่มีราคาปิด", "nopin": "ไม่มีราคา Pinnacle ครึ่งแรก 0.5"}
SIDES = {"o": {"db": "fh05", "st": "fh05", "sk": "fh05_skip", "name": "⑭ สูงครึ่งแรก 0.5 ราคาดีกว่ายุติธรรม", "bet": "over"},
         "u": {"db": "fh05u", "st": "fh05u", "sk": "fh05u_skip", "name": "⑭u ต่ำครึ่งแรก 0.5 (ไม่มีประตูครึ่งแรก) ราคาดีกว่ายุติธรรม",
               "bet": "under"},
         "po": {"db": "fh05p", "st": "fh05p", "sk": "fh05p_skip", "name": "⑭p สูงครึ่งแรก 0.5 ดีกว่าราคายุติธรรม Pinnacle",
                "bet": "over", "pin": True},
         "pu": {"db": "fh05pu", "st": "fh05pu", "sk": "fh05pu_skip", "bet": "under", "pin": True,
                "name": "⑭up ต่ำครึ่งแรก 0.5 (ไม่มีประตูครึ่งแรก) ดีกว่าราคายุติธรรม Pinnacle"}}
KEEP_KEYS = ("su", "mid", "ko", "at", "name", "league", "line", "ftl", "n", "p", "w", "wu", "book", "ev", "nb", "half", "res", "ft", "evt")


def is_over(side):
    return SIDES.get(side, SIDES["o"])["bet"] == "over"


def start_of(side):
    return FP_FROM if SIDES.get(side, {}).get("pin") else F5_FROM


def _t(now):
    return now.strftime("%Y-%m-%d %H:%M")


def _parse(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None


def judge(o05, ou_rows, side="o"):
    """แถวราคาครึ่งแรก 0.5 [[เจ้า, น้ำสูง, น้ำต่ำ]] + แถวสูง/ต่ำเต็มเวลา -> dict (ok, why, ftl, n, p, w, wu, book, ev, nb)
    side "o" = สูง (w = น้ำสูง, wu = น้ำต่ำเจ้าเดียวกัน, p = โอกาสมีประตู) · "u" = ต่ำ (w = น้ำต่ำ, wu = น้ำสูงเจ้าเดียวกัน, p = โอกาสไม่มีประตู)"""
    import apiodds as AO
    cl = (AO.summary(ou_rows or []) or {}).get("close")
    a, b = (1, 2) if is_over(side) else (2, 1)
    best = max(((float(r[a]), float(r[b]), str(r[0])) for r in o05 or []), default=None)
    out = {"ok": False, "why": "", "ftl": cl[0] if cl else None, "n": cl[3] if cl else 0, "nb": len(o05 or []),
           "p": None, "w": None, "wu": None, "book": None, "ev": None}
    if best:
        out.update(w=round(best[0], 3), wu=round(best[1], 3), book=best[2])
    if SIDES.get(side, {}).get("pin"):                 # ⑭p ⑭up: ยุติธรรม = Pinnacle ตัดค่าต๋ง
        pt = FAIR.get(round(cl[0] * 4) / 4) if cl and cl[3] >= F5_MIN_BOOKS else None
        if pt is not None and best:
            out["evt"] = round((1 + best[0]) * (pt if is_over(side) else 1 - pt) - 1, 4)
        pin = next((r for r in o05 or [] if str(r[0]) == FP_BOOK), None)
        if not pin or not best:
            out["why"] = "nopin"
            return out
        io, iu = 1 / (1 + float(pin[1])), 1 / (1 + float(pin[2]))
        p = round((io if is_over(side) else iu) / (io + iu), 4)
        ev = (1 + best[0]) * p - 1
        out.update(p=p, ev=round(ev, 4), ok=ev >= F5_EV - 1e-12)
        out["why"] = "" if out["ok"] else "ev"
        return out
    if not cl or cl[3] < F5_MIN_BOOKS:
        out["why"] = "few"
        return out
    p = FAIR.get(round(cl[0] * 4) / 4)
    if p is not None and not is_over(side):
        p = round(1 - p, 4)
    if p is None:
        out["why"] = "range"
        return out
    ev = (1 + best[0]) * p - 1
    out.update(p=p, ev=round(ev, 4))
    out["ok"] = ev >= F5_EV - 1e-12
    out["why"] = "" if out["ok"] else "ev"
    return out


def update(f5, snaps, sched, now, side="o"):
    """เรียกทุกครั้งที่ apiodds ได้ราคาชุดใหม่ -> f5 (dict ใน api_odds.json) {"cand", "flags", "skip"}"""
    import livescore as LS
    cand = f5.setdefault("cand", {})
    t = _t(now)
    for mid, s in snaps.items():
        rows = s.get("o05") or []
        if not rows:
            continue
        m = sched.get(mid)
        ko = LS.kick(m) if m else None
        if ko is None or not (0 < (ko - now).total_seconds() / 60 <= F5_WATCH):
            continue
        j = judge(rows, s.get("ou"), side)
        cand[mid] = dict(j, su=side, mid=mid, ko=_t(ko), at=t, name=f'{m.get("homeName", "")} v {m.get("awayName", "")}',
                         league=m.get("leagueShortName") or m.get("leagueName") or "")
    finalize(f5, now)
    return f5


def finalize(f5, now):
    """คู่ที่เลยเวลาเตะ -> ไม้ (ด้วยราคาปิดจริง) หรือนับข้ามรายวัน"""
    cand, flags, skip = f5.setdefault("cand", {}), f5.setdefault("flags", {}), f5.setdefault("skip", {})
    t = _t(now)
    for mid in [k for k, c in cand.items() if c.get("ko", "") <= t]:
        c = cand.pop(mid)
        if c["ko"] < start_of(c.get("su", "o")):
            continue
        near = (_parse(c["ko"]) - _parse(c["at"])).total_seconds() / 60 <= F5_CLOSE_MAX
        if near and c.get("ok"):
            flags[mid] = {k: c.get(k) for k in KEEP_KEYS if c.get(k) is not None}
            flags[mid].update(kind="ouh05", side="a" if is_over(c.get("su", "o")) else "b", half=True, line=0.5, at=c["at"])
        else:
            why = c.get("why") if near else "noclose"
            d = skip.setdefault(c["ko"][:10], {})
            d[why] = d.get(why, 0) + 1
    lim = _t(now - timedelta(days=2))
    for k in [k for k, f in flags.items() if f.get("ko", "") < lim]:
        flags.pop(k, None)
    lim_d = (now - timedelta(days=F5_KEEP_DAYS)).strftime("%Y-%m-%d")
    for d in [d for d in skip if d < lim_d]:
        skip.pop(d, None)


def counted(f):
    return f.get("ko", "") >= start_of(f.get("su", "o")) and f.get("w") is not None


def keep(state, f5, now=None, side="o"):
    """ไม้ที่เตะแล้ว -> state[SIDES[side]["st"]] · ผลที่มาทีหลังก็อัปเดต · ข้ามรายวัน (วันที่จบแล้ว) -> state[...sk] -> True ถ้ามีของใหม่"""
    kept = state.setdefault(SIDES[side]["st"], [])
    have = {x.get("mid"): x for x in kept}
    new = False
    for f in (f5.get("flags") or {}).values():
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
    now = now or datetime.now()
    today = now.strftime("%Y-%m-%d")
    sk = state.setdefault(SIDES[side]["sk"], {})
    for d, v in (f5.get("skip") or {}).items():
        if d < today and sk.get(d) != v:
            sk[d] = dict(v)
            new = True
    lim_d = (now - timedelta(days=F5_KEEP_DAYS)).strftime("%Y-%m-%d")
    for d in [d for d in sk if d < lim_d]:
        sk.pop(d, None)
    return new


def bet(f):
    """-> (halves, กำไรต่อหน่วย) หรือ None"""
    import football_quant_v58 as q
    res = f.get("res")
    if not isinstance(res, list) or f.get("w") is None:
        return None
    hv = q.halves_ou("under" if not is_over(f.get("su", "o")) or f.get("side") == "b" else "over", 0.5, res[0], res[1])
    return hv, q.profit(hv, f["w"])


def stats(done):
    import football_quant_v58 as q
    done = [f for f in done if counted(f)]
    items, open_ = [], 0
    for f in done:
        b = bet(f)
        if b:
            items.append((b[0], f["w"], f.get("wu") or f["w"]))
        elif f.get("res") is None:
            open_ += 1
    m = q._vs_noskill(items)
    n = m["n"]
    crit = [("ไม้ที่มีสกอร์ครึ่งแรก", f"≥ {F5_NEED}", str(n), n >= F5_NEED),
            ("กำไร (ราคาดีสุดตอนปิด)", "> 0", f'{_pm(m["profit"], 2)} หน่วย' if n else "—", (m["profit"] > 0) if n else None),
            ("z เทียบคนแทงสุ่ม", f"≥ {F5_Z:g}", f'{m["z"]:.2f}' if n else "—", (m["z"] >= F5_Z) if n else None)]
    if n < F5_NEED:
        verdict = f"รอข้อมูล: {n}/{F5_NEED} ไม้"
    else:
        verdict = "ผ่าน: ครึ่งแรก 0.5 ราคาดีกว่ายุติธรรมได้กำไรเกินโชค" if all(c[3] for c in crit) else "ไม่ผ่าน: กำไรไม่เกินโชค"
    return {"n": n, "w": m["w"], "l": m["l"], "profit": m["profit"], "roi": (m["profit"] / n) if n else None,
            "z": m["z"] if n else None, "mean": None, "crit": crit, "verdict": verdict, "rows": done, "wait": open_,
            "void": sum(1 for f in done if f.get("res") in ("void", "none"))}


def open_rows(f5, now):
    """คู่ที่ยังไม่เตะและรอบล่าสุดเข้าเงื่อนไข (ยังไม่ใช่ไม้จนกว่าราคาปิดยืนยัน)"""
    t = _t(now)
    return sorted([c for c in (f5.get("cand") or {}).values() if c.get("ok") and c.get("ko", "") > t], key=lambda c: c["ko"])

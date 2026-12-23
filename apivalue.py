"""⑨ ราคาดีกว่าเจ้าคม (20 ธ.ค. 2026 · ผู้ใช้สั่ง "รื้อระบบ ขั้นแรก": เลิกทายผล หาราคาที่ดีกว่าราคายุติธรรมแทน)
ใช้ odds/main ที่ apiodds ดึงอยู่แล้ว (ทุกคู่ในครั้งเดียว) · ไม่ใช้โควตาเพิ่ม ยกเว้นดึงราคาปิด 1 ครั้งก่อนเตะ (เหมือน ⑦ ⑧)

เกณฑ์ (เขียนไว้ก่อนเริ่มนับ 20 ธ.ค. 2026 ห้ามขยับ)
· ราคายุติธรรม = ราคาของ Pinnacle (VAL_SHARP) ตัดค่าต๋งแบบสัดส่วน · ต้องอยู่เรตเดียวกับเจ้าที่แทง
· เจ้าที่แทงได้จริง (VAL_BET, ผู้ใช้เลือก: Sbobet) ให้ค่าน้ำฝั่งหนึ่งจนได้เปรียบ (1 + น้ำ) × โอกาสยุติธรรม − 1 ≥ VAL_EV 2%
  (ตัดแถวที่ค่าต๋งติดลบ/น้ำผิดรูป) · เห็นก่อนเตะ VAL_LEAD 20 นาที – 12 ชม. · คู่ละตลาดละ 1 ไม้ · ไม่เกิน VAL_DAY_MAX ไม้/วัน
· ราคาปิด = รอบดึงสุดท้ายก่อนเตะ (≤ VAL_CLOSE_MAX นาที) · CLV = (1 + น้ำที่แทง) × โอกาสยุติธรรมของ Pinnacle ตอนปิด − 1 (เรตเดิม)
  Pinnacle เปลี่ยนเรต = นับทิศ (เข้าข้าง/สวน) แยก · CLV เทียบค่ากลางทุกเจ้า (clv_c) เก็บไว้ดูประกอบ
· ผ่าน = ครบ VAL_NEED ไม้ที่ราคาปิดเรตเดิม · CLV เฉลี่ย ≥ +1.0% · z ≥ 2 · ผลจริงดูประกอบเท่านั้น
· ไม้ที่ปิดแล้วเก็บใน store.state["api_value"] (ผ่าน apiodds.apply) · ไม้ที่ยังไม่เตะสำรองใน api_open["value"]"""
import math
import statistics as _st
from datetime import datetime, timedelta

VAL_RV = 1
VAL_FROM = "2026-12-20 00:00"
VAL_SHARP = "47"                         # Pinnacle
VAL_BET = {"31": "Sbobet"}               # เจ้าที่ผู้ใช้แทงได้จริง (20 ธ.ค. 2026)
# ⑨b Bet365 (22 ธ.ค. 2026 เจ้าของสั่ง: ตัวนับแยกอีกชุด กฎเดียวกันทุกข้อ เกณฑ์เดียวกัน · เขียนไว้ก่อนเริ่มนับ)
VAL365_BET = {"8": "Bet365"}
VAL365_FROM = "2026-12-22 00:00"
# ชุดไม้: คีย์ใน api_odds.json -> (เจ้าที่แทง, คีย์ใน state, ชื่อ)
SETS = {"value": (VAL_BET, "api_value", "⑨ Sbobet"), "value365": (VAL365_BET, "api_value365", "⑨b Bet365")}
VAL_EV = 0.02
VAL_LEAD = (20, 12 * 60)                 # นาทีก่อนเตะ
VAL_CLOSE_MAX = 15
VAL_CLOSE_FETCH = 12                     # นาทีก่อนเตะ: ไม้ที่นับยังไม่มีราคาปิด -> apiodds ดึงเพิ่ม 1 ครั้ง
VAL_NEED, VAL_CLV, VAL_Z = 60, 0.010, 2.0
VAL_DAY_MAX = 30
VAL_STOP = "2026-12-23 12:00"            # เจ้าของสั่งหยุดนับ ⑨ และ ⑨b (23 ธ.ค. 2026): ไม่สร้างไม้ใหม่ ไม้ที่เปิดอยู่ติดตามราคาปิด/ผลจนจบ
VAL_KEEP = 500
SIDE_TH = {("hdp", "a"): "เจ้าบ้าน", ("hdp", "b"): "ทีมเยือน", ("ou", "a"): "สูง", ("ou", "b"): "ต่ำ"}


def _t(now):
    return now.strftime("%Y-%m-%d %H:%M")


def _parse(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return datetime(2000, 1, 1)


def _row(rows, bid):
    """แถวของเจ้า bid -> (เรต, น้ำ a, น้ำ b) ที่ใช้ได้ หรือ None"""
    r = next((x for x in rows if str(x[0]) == bid), None)
    try:
        L, a, b = float(r[4]), float(r[5]), float(r[6])
    except (TypeError, ValueError, IndexError):
        return None
    if not (0.2 < a < 3 and 0.2 < b < 3) or 1 / (1 + a) + 1 / (1 + b) < 1.0:
        return None
    return L, a, b


def fair(rows):
    """Pinnacle -> (เรต, โอกาสยุติธรรมฝั่ง a) หรือ None"""
    r = _row(rows, VAL_SHARP)
    if not r:
        return None
    ia, ib = 1 / (1 + r[1]), 1 / (1 + r[2])
    return r[0], ia / (ia + ib)


def find(rows, books=None):
    """แถวราคาทุกเจ้าของตลาดหนึ่ง -> [(เจ้า, ฝั่ง, เรต, น้ำ, โอกาสยุติธรรม, ได้เปรียบ)] ที่ได้เปรียบ ≥ VAL_EV"""
    fp = fair(rows)
    if not fp:
        return []
    out = []
    for bid in (books or VAL_BET):
        r = _row(rows, bid)
        if not r or abs(r[0] - fp[0]) > 1e-9:
            continue
        for side, w, p in (("a", r[1], fp[1]), ("b", r[2], 1 - fp[1])):
            ev = (1 + w) * p - 1
            if ev >= VAL_EV - 1e-12:
                out.append((bid, side, r[0], w, round(p, 4), round(ev, 4)))
    return sorted(out, key=lambda x: -x[5])


def update(vl, snaps, sched, now, books=None):
    """เรียกทุกครั้งที่ apiodds ดึง odds/main -> vl (dict ใน api_odds.json) {"flags": {...}, "day": {...}}"""
    import apimove as MV
    import livescore as LS
    flags = vl.setdefault("flags", {})
    t = _t(now)
    for mid, s in snaps.items():
        m = sched.get(mid)
        ko = LS.kick(m) if m else None
        if ko is None:
            continue
        lead = (ko - now).total_seconds() / 60
        if lead <= 0:
            continue
        for kind in ("hdp", "ou"):
            rows = s.get(kind) or []
            k = f"{mid}|{kind}"
            f = flags.get(k)
            if f:
                if not f.get("close_final"):               # ติดตามราคาล่าสุดก่อนเตะ (= ราคาปิด)
                    fp = fair(rows)
                    if fp:
                        cl = {"at": t, "line": fp[0]}
                        if abs(fp[0] - f["line"]) < 1e-9:
                            pc = fp[1] if f["side"] == "a" else 1 - fp[1]
                            cl.update(p=round(pc, 4), clv=round((1 + f["w"]) * pc - 1, 4))
                        else:
                            dL = fp[0] - f["line"]
                            up = (dL < 0) if kind == "hdp" else (dL > 0)
                            cl["dir"] = "for" if up == (f["side"] == "a") else "against"
                        c = MV.cons(rows)
                        if c and abs(c[0] - f["line"]) < 1e-9:
                            pc = c[1] if f["side"] == "a" else 1 - c[1]
                            cl["clv_c"] = round((1 + f["w"]) * pc - 1, 4)
                        f["close"] = cl
                continue
            if t >= VAL_STOP or not (VAL_LEAD[0] <= lead <= VAL_LEAD[1]):
                continue
            hit = find(rows, books)
            if not hit:
                continue
            bid, side, L, w, p, ev = hit[0]
            c = MV.cons(rows)
            f = {"rv": VAL_RV, "mid": mid, "kind": kind, "bid": bid, "side": side, "line": L, "w": w, "p": p, "ev": ev,
                 "cons": c[:3] if c else None, "at": t, "ko": _t(ko), "lead": int(lead),
                 "name": f'{m.get("homeName", "")} v {m.get("awayName", "")}',
                 "league": m.get("leagueShortName") or m.get("leagueName") or ""}
            flags[k] = f
            if counted(f):
                dd = vl.setdefault("day", {})
                if dd.get(t[:10], 0) >= VAL_DAY_MAX:
                    f["cap"] = True
                else:
                    dd[t[:10]] = dd.get(t[:10], 0) + 1
    for f in flags.values():                            # เลยเวลาเตะ: ราคาปิดต้องเป็นรอบที่ใกล้เตะพอ
        if f.get("ko", "") <= t and not f.get("close_final"):
            cl = f.get("close") or {}
            ok = cl.get("at") and (_parse(f["ko"]) - _parse(cl["at"])).total_seconds() / 60 <= VAL_CLOSE_MAX
            f["close_final"] = True
            if not ok:
                f["close"] = None
    lim = _t(now - timedelta(days=2))
    for k in [k for k, f in flags.items() if f.get("ko", "") < lim]:
        flags.pop(k, None)
    dd = vl.get("day") or {}
    for x in [x for x in dd if x < lim[:10]]:
        dd.pop(x, None)
    if len(flags) > VAL_KEEP:
        for k in sorted(flags, key=lambda k: flags[k].get("ko", ""))[:len(flags) - VAL_KEEP]:
            flags.pop(k, None)
    return vl


def counted(f):
    frm = VAL365_FROM if str(f.get("bid")) in VAL365_BET else VAL_FROM
    return f.get("rv") == VAL_RV and frm <= f.get("at", "") < VAL_STOP and not f.get("cap")


def watch_kos(vl, now):
    """เวลาเตะของไม้ที่นับและยังไม่มีราคาปิดในช่วง VAL_CLOSE_MAX นาที -> ให้ apiodds ดึงเพิ่มครั้งเดียวก่อนเตะ"""
    t = _t(now)
    out = set()
    for f in (vl.get("flags") or {}).values():
        if f.get("close_final") or f.get("ko", "") <= t or not counted(f):
            continue
        cl = (f.get("close") or {}).get("at")
        if cl and (_parse(f["ko"]) - _parse(cl)).total_seconds() / 60 <= VAL_CLOSE_MAX:
            continue
        out.add(f["ko"])
    return sorted(out)


KEEP_KEYS = ("rv", "mid", "kind", "bid", "side", "line", "w", "p", "ev", "cons", "at", "ko", "lead", "name", "league", "close", "res")


def keep(state, vl, key="api_value"):
    """ไม้ที่นับและเตะแล้ว -> state["api_value"] (ไม่มีราคาปิดก็เก็บ: noclose) · ผลจริงที่มาทีหลังก็อัปเดต -> True ถ้ามีของใหม่"""
    kept = state.setdefault(key, [])
    have = {(x.get("mid"), x.get("kind")): x for x in kept}
    new = False
    for f in (vl.get("flags") or {}).values():
        k2 = (f["mid"], f["kind"])
        if f.get("close_final") and counted(f) and k2 not in have:
            x = {k: f.get(k) for k in KEEP_KEYS}
            if not f.get("close"):
                x["noclose"] = True
            kept.append(x)
            new = True
        elif k2 in have and f.get("res") is not None and have[k2].get("res") is None:
            have[k2]["res"] = f["res"]
            new = True
    return new


def line_value(f):
    return f["kind"], f.get("line")


def open_rows(vl, now):
    t = _t(now)
    return sorted([f for f in (vl.get("flags") or {}).values() if f.get("ko", "") > t and counted(f)], key=lambda f: f["ko"])


def stats(done, book="Sbobet"):
    done = [f for f in done if counted(f)]
    closed = [f for f in done if f.get("close")]
    same = [f["close"]["clv"] for f in closed if f["close"].get("clv") is not None]
    moved = [f["close"]["dir"] for f in closed if "dir" in f["close"]]
    n = len(same)
    mean = sum(same) / n if n else None
    sd = _st.pstdev(same) if n > 1 else None
    z = mean / (sd / math.sqrt(n)) if n > 1 and sd else None
    crit = [("ไม้ที่ราคาปิดเรตเดิม", f"≥ {VAL_NEED}", str(n), n >= VAL_NEED),
            (f"CLV เฉลี่ย (น้ำ {book} ตอนเจอ เทียบราคายุติธรรม Pinnacle ตอนปิด)", f"≥ {VAL_CLV:+.1%}",
             "—" if mean is None else f"{mean:+.2%}", None if mean is None else mean >= VAL_CLV),
            ("z", f"≥ {VAL_Z:g}", "—" if z is None else f"{z:.2f}", None if z is None else z >= VAL_Z)]
    if n < VAL_NEED:
        verdict = (f"หยุดนับ {VAL_STOP[:10]} (เจ้าของสั่ง) · ได้ {n}/{VAL_NEED} ไม้"
                   + ("" if mean is None else f" · CLV {mean:+.2%}") + " · ไม่ได้ตัดสิน")
    else:
        verdict = f"ผ่าน: ราคา {book} ที่ดีกว่า Pinnacle ได้เปรียบจริงถึงราคาปิด" if all(c[3] for c in crit) else "ไม่ผ่าน: ได้เปรียบตอนเจอไม่คงถึงราคาปิด"
    return {"n": n, "mean": mean, "z": z, "moved": (moved.count("for"), moved.count("against")), "crit": crit,
            "verdict": verdict, "rows": done, "noclose": sum(1 for f in done if not f.get("close"))}


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

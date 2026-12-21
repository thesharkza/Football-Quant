"""กรอบ 🧭 CLV อัตโนมัติ 2 กฎ นับไปข้างหน้า (20 ธ.ค. 2026 · ผู้ใช้สังเกตจากการ์ด แล้วสั่งนับ)

อ่านจากกรอบบนการ์ด (app.flow_lean_view) แบบเดียวกันทุกอย่าง:
· ไล่ระบบ สวนต่อ → มิกซ์ → ตัดสินใจสุดท้าย → ระบบหลัก (ระบบหลักนับด้วยแม้ข้าม เพราะกรอบแสดง)
  แต่ละระบบที่มีไม้: ราคาเปิด → ราคาตอนวิเคราะห์ ไหลเข้าฝั่งของระบบ (≥ CLV_LEAN_FLAT) = ✅ · ไหลสวน = ⚠️ · น้อยกว่านั้น = ➖
  ระบบแรกที่วัดได้ = ตัวกำหนดสี (✅ เขียว · ⚠️ เหลือง)

กฎ (เขียนไว้ก่อนเริ่มนับ ห้ามขยับ)
· "green" 🟩 เขียวไม่มี ⚠️ และทุกระบบที่วัดได้เลือกตลาด/ฝั่งเดียวกัน → ตาม · นับตั้งแต่ GF_FROM
  (รุ่น 2 · 20 ธ.ค. 2026 16:45 ผู้ใช้เพิ่ม "ไม้ไม่เหมือนกัน = ข้าม" เช่น มิกซ์ทีมต่อ แต่ระบบหลักต่ำ · นับใหม่ ไม้รุ่น 1 ไม่นับ)
· "fade"  🟨 เหลืองและทุกระบบที่วัดได้เป็น ⚠️ (ไม่มี ✅ ไม่มี ➖) และเลือกตลาด/ฝั่งเดียวกัน → แทงอีกฝั่ง · นับตั้งแต่ YF_FROM
  (ไม้ต่างกัน = ข้าม · ผู้ใช้เพิ่ม 20 ธ.ค. 2026 16:50 ก่อนเริ่มนับ 18:00)
· วัดด้วย CLV ที่ราคาดีสุด (gate.clv_best ของตลาดนั้น · ถ้าไม่มี ใช้ rec["gf"][ตลาด] ที่ apiodds คำนวณจากราคาปิด API)
· ผ่าน (แยกต่อกฎ) = ครบ GF_NEED ไม้ · CLV เฉลี่ย ≥ +1.0% · z ≥ 2 · ครบแล้วไม่ถึง = ไม่ผ่าน · ผลแพ้ชนะดูประกอบเท่านั้น
· ย้อนหลังก่อนเริ่มนับ (5 พ.ย. – 20 ธ.ค. เช้า):
  green: 733 ไม้ กำไร +4.2 หน่วย · CLV ราคาดีสุด −1.18% (355 ไม้ z −3.6)
  fade : 440 ไม้ กำไร −5.8% (ทุกช่วงติดลบ) · CLV ฝั่งที่สวนวัดย้อนหลังไม่ได้ (ฝั่งของระบบ −0.97%)
· "one"   🟨 เหลือง ✅ 1 ระบบ ที่เหลือ ⚠️ 2–3 ระบบ (ไม่มี ➖) และทุก ⚠️ เลือกฝั่งตรงข้ามของ ✅ ในตลาดเดียวกัน → ตามระบบที่ ✅
  (ผู้ใช้สั่ง 20 ธ.ค. 2026 21:10 · ไม้คนละตลาด = ข้าม · นับตั้งแต่ OF_FROM)
· "warn1" 🟩 เขียว ⚠️ 1 ระบบ ที่เหลือ ✅ 2–3 ระบบ (ไม่มี ➖) และทุก ✅ เลือกฝั่งตรงข้ามของ ⚠️ ในตลาดเดียวกัน → สวนระบบที่ ⚠️ (= ตาม ✅)
  (ผู้ใช้สั่ง 20 ธ.ค. 2026 · ไม้คนละตลาด = ข้าม · รุ่นแรกตาม ⚠️ นับ 21:30 · 21 ธ.ค. 2026 00:29 ผู้ใช้เปลี่ยนเป็นสวน ⚠️ นับใหม่ตั้งแต่ WF_FROM)
· "mfol" / "mfade" ดูระบบหลักในกรอบอย่างเดียว (ผู้ใช้สั่ง 21 ธ.ค. 2026 00:10 · นับตั้งแต่ MF_FROM · แยกเกณฑ์ต่อขา)
  ระบบหลัก ✅ → ตามระบบหลัก ("mfol") · ⚠️ → แทงอีกฝั่งของตลาดเดียวกัน ("mfade") · ➖ / ไม่มีราคาเปิด = ข้าม
  ระบบอื่นในกรอบที่มีไม้เลือกคนละตลาด (แฮนดิแคป vs สูง/ต่ำ) = ข้าม · ตลาดเดียวกันคนละฝั่งยังนับ (ผู้ใช้เพิ่ม 21 ธ.ค. 2026 ก่อนเริ่มนับ)
  นับซ้อนกับ 4 กฎบนได้ (คู่เดียวอาจเข้าทั้ง "green" และ "mfol") · ระบบหลักนับแม้ข้ามเหมือนกรอบ
  ย้อนหลัง 5 พ.ย. – 20 ธ.ค. เช้า: ✅ตาม 1,238 ไม้ −49.6 หน่วย (−4.0%) CLV ราคาดีสุด −1.26% (684 ไม้ z −5.1)
  ⚠️สวน 693 ไม้ +2.3 หน่วย (+0.3%) · CLV ราคาดีสุดวัดย้อนหลังไม่ได้ (ราคากลาง −3.21% 338 ไม้ ฝั่งตามราคากลาง −3.01%)"""
import math
import statistics as _st

import football_quant_v58 as q

GF_VER = 8
GF_FROM = "2026-12-20 17:30"            # รุ่น 1 เริ่ม 16:00 · รุ่น 2 (ไม้ต้องเหมือนกัน) นับใหม่
YF_FROM = "2026-12-20 18:00"
OF_FROM = "2026-12-20 21:30"            # กฎ "one" (✅ 1 เสียง)
WF_FROM = "2026-12-21 01:00"         # กฎ "warn1" (⚠️ 1 เสียง) · รุ่น 2 สวน ⚠️ (รุ่น 1 ตาม ⚠️ เริ่ม 20 ธ.ค. 21:30 ไม่นับ)
MF_FROM = "2026-12-21 01:00"         # กฎ "mfol"/"mfade" (ระบบหลักอย่างเดียว)
GF_NEED, GF_CLV, GF_Z = 60, 0.010, 2.0
ORDER = (("fade", "ระบบสวนต่อ"), ("mix", "ระบบมิกซ์"), ("final", "ตัดสินใจสุดท้าย"), ("main", "ระบบหลัก"))
RULES = {"green": {"name": "🟩 กรอบเขียวไม่มี ⚠️ ไม้เหมือนกัน → ตาม", "from": GF_FROM, "ref": "ย้อนหลัง 355 ไม้ · CLV ราคาดีสุด −1.18% · z −3.6"},
         "fade": {"name": "🟨 กรอบเหลือง ⚠️ ทุกระบบ ไม้เหมือนกัน → แทงสวน", "from": YF_FROM, "ref": "ย้อนหลัง 440 ไม้ · กำไร −5.8% (CLV วัดย้อนหลังไม่ได้)"},
         "warn1": {"name": "🟩 กรอบเขียว ⚠️ 1 เสียง ✅ ที่เหลือ → สวน ⚠️", "from": WF_FROM, "ref": "ย้อนหลัง 112 ไม้ · กำไร +8.0 หน่วย (+7.1%) ชนะ 58 แพ้ 50 · CLV ราคาดีสุดวัดย้อนหลังไม่ได้ (ราคากลาง −2.85% 109 ไม้ z −5.8)"},
         "one": {"name": "🟨 กรอบเหลือง ✅ 1 เสียง ⚠️ ที่เหลือ → ตาม ✅", "from": OF_FROM, "ref": "ย้อนหลัง 212 ไม้ · กำไร −20.6 หน่วย (−9.7%) · CLV ราคาดีสุด −2.09% (200 ไม้ z −4.6)"},
         "mfol": {"name": "🧭 ระบบหลัก ✅ → ตามระบบหลัก", "from": MF_FROM, "ref": "ย้อนหลัง 1,238 ไม้ · กำไร −49.6 หน่วย (−4.0%) · CLV ราคาดีสุด −1.26% (684 ไม้ z −5.1)"},
         "mfade": {"name": "🧭 ระบบหลัก ⚠️ → แทงสวนระบบหลัก", "from": MF_FROM, "ref": "ย้อนหลัง 693 ไม้ · กำไร +2.3 หน่วย (+0.3%) · CLV ราคาดีสุดวัดย้อนหลังไม่ได้ (ราคากลาง −3.21%)"}}
MAIN_RULES = ("mfol", "mfade")


def signal(r):
    """-> {"color": "green"/"yellow"/"flat", "who", "m", "warn": [ระบบที่ ⚠️], "rels": [(ระบบ, ตลาด, ✅/⚠️/➖)]} หรือ None"""
    try:
        ms = q.sys_markets(r)
    except Exception:  # noqa
        return None
    rels = []
    for k, nm in ORDER:
        mk = ms.get(k)
        if not mk:
            continue
        try:
            v = q.flow_move(r, mk) if mk in q._PAIR4 else None
        except Exception:  # noqa
            v = None
        if v is None:
            continue
        rels.append((nm, mk, "flat" if abs(v) < q.CLV_LEAN_FLAT else "green" if v > 0 else "yellow"))
    if not rels:
        return None
    return {"color": rels[0][2], "who": rels[0][0], "m": rels[0][1], "warn": [x[0] for x in rels if x[2] == "yellow"], "rels": rels,
            "mks": [ms.get(k) for k, _ in ORDER if ms.get(k)]}


def rule_of(s):
    """สัญญาณ -> ("green"/"fade"/"one"/"warn1", ตลาดที่แทง) หรือ (None, None)"""
    if not s:
        return None, None
    if s["color"] == "green" and not s["warn"] and len({x[1] for x in s["rels"]}) == 1:
        return "green", s["m"]
    if s["color"] == "yellow" and all(x[2] == "yellow" for x in s["rels"]) and len({x[1] for x in s["rels"]}) == 1:
        return "fade", q._PAIR4[s["m"]]
    g = [x for x in s["rels"] if x[2] == "green"]
    y = [x for x in s["rels"] if x[2] == "yellow"]
    if (s["color"] == "yellow" and len(g) == 1 and len(y) >= 2 and len(g) + len(y) == len(s["rels"])
            and all(x[1] == q._PAIR4.get(g[0][1]) for x in y)):
        return "one", g[0][1]
    if (s["color"] == "green" and len(y) == 1 and len(g) >= 2 and len(g) + len(y) == len(s["rels"])
            and all(x[1] == q._PAIR4.get(y[0][1]) for x in g)):
        return "warn1", q._PAIR4[y[0][1]]
    return None, None


def main_rule(s):
    """สัญญาณ -> ("mfol"/"mfade", ตลาดที่แทง) จากระบบหลักอย่างเดียว หรือ (None, None)"""
    x = next((x for x in (s or {}).get("rels") or () if x[0] == "ระบบหลัก"), None)
    if not x or x[2] == "flat":
        return None, None
    if any(str(m).split("_")[0] != str(x[1]).split("_")[0] for m in s.get("mks") or ()):
        return None, None                                # มีระบบในกรอบเลือกคนละตลาด (แฮนดิแคป vs สูง/ต่ำ) = ข้าม
    if x[2] == "green":
        return "mfol", x[1]
    return "mfade", q._PAIR4[x[1]]


def bets_of(r):
    """-> [(กฎ, ตลาด)] ที่นับเข้าการทดสอบ (กฎ 4 ข้อแรกได้ข้อเดียว + กฎระบบหลักได้ข้อเดียว)"""
    s = signal(r)
    out = []
    for rule, m in (rule_of(s), main_rule(s)):
        if rule and str(r.get("created") or "") >= RULES[rule]["from"]:
            out.append((rule, m))
    return out


def follows(r):
    """ตลาดที่กฎแทง (นับแล้ว ไม่ซ้ำ) · ใช้ให้ apiodds คำนวณ CLV จากราคาปิด"""
    return list(dict.fromkeys(m for _, m in bets_of(r)))


def clv_of(r, m):
    import gate as G
    v = G.clv_best(r, m)
    if v is None:
        g = (r.get("gf") or {}).get(m) or {}
        if g.get("clv_best") is not None:
            v = float(g["clv_best"])
    return v


def _one(history, rule):
    bets = []
    for r in history:
        if r.get("status") not in ("pending", "settled"):
            continue
        m = next((m_ for ru, m_ in bets_of(r) if ru == rule), None)
        if not m:
            continue
        x = {"m": m, "clv": clv_of(r, m), "p": None}
        if r.get("status") == "settled" and r.get("score"):
            try:
                w, _ = q._mk_waters(r.get("features") or {}, m)
                x["p"] = q.profit(q.settle_all(r, *r["score"])[m][1], w)
            except Exception:  # noqa
                pass
        bets.append(x)
    cl = [b["clv"] for b in bets if b["clv"] is not None]
    n = len(cl)
    mean = sum(cl) / n if n else None
    sd = _st.pstdev(cl) if n > 1 else None
    z = mean / (sd / math.sqrt(n)) if n > 1 and sd else None
    pr = [b["p"] for b in bets if b["p"] is not None]
    crit = [("ไม้ที่วัด CLV ได้", f"≥ {GF_NEED}", str(n), n >= GF_NEED),
            ("CLV เฉลี่ย (ราคาดีสุด)", f"≥ {GF_CLV:+.1%}", "—" if mean is None else f"{mean:+.2%}", None if mean is None else mean >= GF_CLV),
            ("z", f"≥ {GF_Z:g}", "—" if z is None else f"{z:.2f}", None if z is None else z >= GF_Z)]
    if n < GF_NEED:
        verdict = f"รอข้อมูล: {n}/{GF_NEED} ไม้"
    else:
        verdict = "ผ่าน: ได้ราคาดีกว่าราคาปิด" if all(c[3] for c in crit) else "ไม่ผ่าน: ไม่ชนะราคาปิด"
    return {"n": n, "mean": mean, "z": z, "crit": crit, "verdict": verdict, "bets": len(bets),
            "settled": len(pr), "profit": sum(pr), "w": sum(1 for p in pr if p > 0), "l": sum(1 for p in pr if p < 0)}


def stats(history):
    """-> {กฎ: ผล} ทุกกฎใน RULES"""
    return q._hist_memo("greenflow_stats", history, lambda: {k: _one(history, k) for k in RULES}, GF_VER)


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)


def close_signal(r, ms, ln):
    """ตารางกฎเดียวกัน แต่อ่านจากราคาปิด (การ์ด 🧭 ราคาปิด · ผู้ใช้สั่ง 21 ธ.ค. 2026 · แสดงเท่านั้น ไม่นับ)
    ระบบในตลาดเดียวกับราคาปิด: ราคาปิดเข้าข้างฝั่งของระบบ = ✅ · เข้าอีกฝั่ง = ⚠️ · แทบไม่ขยับ = ➖ · อีกตลาด = ไม่วัด
    ms = q.sys_markets(r, ไม้มิกซ์) · ln = q.clv_lean(r) -> โครงเดียวกับ signal() หรือ None"""
    if not ln or ln.get("suspect"):
        return None
    sysm = ln.get("sys") or (r.get("pick") or {}).get("market")
    rels = []
    for k, nm in ORDER:
        mk = ms.get(k)
        if not mk or mk not in (sysm, q._PAIR4.get(sysm)):
            continue
        rels.append((nm, mk, "flat" if not ln.get("market") else "green" if ln["market"] == mk else "yellow"))
    if not rels:
        return None
    return {"color": rels[0][2], "who": rels[0][0], "m": rels[0][1], "warn": [x[0] for x in rels if x[2] == "yellow"], "rels": rels,
            "mks": [ms.get(k) for k, _ in ORDER if ms.get(k)]}


def close_bets(r, ms, ln):
    """-> [(กฎ, ตลาด)] ตามตารางกฎที่อ่านจากราคาปิด (กฎ 4 ข้อได้ข้อเดียว + กฎระบบหลักได้ข้อเดียว)"""
    s = close_signal(r, ms, ln)
    return [(ru, m) for ru, m in (rule_of(s), main_rule(s)) if ru]


def close_stats(history):
    """ย้อนหลังของกฎที่อ่านจากราคาปิด (ดูประกอบ · รู้ราคาปิดหลังเตะเท่านั้น แทงจริงไม่ได้)
    -> {กฎ: {"n", "w", "l", "profit", "clv_n", "clv"}} · กำไรที่น้ำตอนวิเคราะห์"""
    def calc():
        import blend as B
        try:
            mm = B.mix_map(history)
        except Exception:  # noqa
            mm = {}
        out = {k: {"n": 0, "w": 0, "l": 0, "profit": 0.0, "cl": []} for k in RULES}
        for r in history:
            if r.get("status") != "settled" or not r.get("score") or q.clv_suspect(r):
                continue
            try:
                ln = q.clv_lean(r)
                if not ln or not ln.get("market"):
                    continue
                ms = q.sys_markets(r, mm.get(r.get("id"), False))
                for ru, m in close_bets(r, ms, ln):
                    w, _ = q._mk_waters(r.get("features") or {}, m)
                    p = q.profit(q.settle_all(r, *r["score"])[m][1], w)
                    o = out[ru]
                    o["n"] += 1
                    o["profit"] += p
                    o["w"] += p > 0
                    o["l"] += p < 0
                    v = clv_of(r, m)
                    if v is not None:
                        o["cl"].append(v)
            except Exception:  # noqa
                continue
        for o in out.values():
            cl = o.pop("cl")
            o["clv_n"], o["clv"] = len(cl), (sum(cl) / len(cl) if cl else None)
        return out
    return q._hist_memo("gf_close_stats", history, calc, GF_VER)


def _res(r, m):
    w, _ = q._mk_waters(r.get("features") or {}, m)
    return q.profit(q.settle_all(r, *r["score"])[m][1], w)


def auto_vs_close(history):
    """ตัวชี้วัด: ตารางกฎเดียวกัน อ่านจาก CLV Auto (ก่อนแข่ง) vs อ่านจากราคาปิด แบบไหนแม่นกว่า (ผู้ใช้สั่ง 21 ธ.ค. 2026 · ดูประกอบ)
    ใช้คู่เดียวกัน: จบแล้ว มีราคาปิดที่ไม่น่าสงสัยและขยับชัด · วัดด้วยผลจริงที่น้ำตอนวิเคราะห์ (CLV ของฝั่งราคาปิดเข้าข้างเป็นบวกเสมอ ใช้วัดไม่ได้)
    -> {"rules": {กฎ: {"auto": {...}, "close": {...}}}, "all": {...}, "clash": {"n", "auto", "close"}, "N": คู่}"""
    def blank():
        return {"n": 0, "w": 0, "l": 0, "profit": 0.0}

    def add(o, p):
        o["n"] += 1
        o["profit"] += p
        o["w"] += p > 0
        o["l"] += p < 0

    def calc():
        import blend as B
        try:
            mm = B.mix_map(history)
        except Exception:  # noqa
            mm = {}
        out = {"rules": {k: {"auto": blank(), "close": blank()} for k in RULES},
               "all": {"auto": blank(), "close": blank()}, "clash": {"auto": blank(), "close": blank()}, "N": 0}
        for r in history:
            if r.get("status") != "settled" or not r.get("score") or q.clv_suspect(r):
                continue
            try:
                ln = q.clv_lean(r)
                if not ln or not ln.get("market"):
                    continue
                ms = q.sys_markets(r, mm.get(r.get("id"), False))
                s = signal(r)
                ab = [(ru, m) for ru, m in (rule_of(s), main_rule(s)) if ru]
                cb = close_bets(r, ms, ln)
            except Exception:  # noqa
                continue
            out["N"] += 1
            for key, bets in (("auto", ab), ("close", cb)):
                for ru, m in bets:
                    try:
                        p = _res(r, m)
                    except Exception:  # noqa
                        continue
                    add(out["rules"][ru][key], p)
                    add(out["all"][key], p)
            am = {m for _, m in ab}
            cm = {m for _, m in cb}
            for m in am:                                   # ขัดกัน: Auto แทงฝั่งหนึ่ง ราคาปิดแทงอีกฝั่งของตลาดเดียวกัน
                if q._PAIR4.get(m) in cm and m not in cm:
                    try:
                        add(out["clash"]["auto"], _res(r, m))
                        add(out["clash"]["close"], _res(r, q._PAIR4[m]))
                    except Exception:  # noqa
                        pass
        return out
    return q._hist_memo("gf_auto_vs_close", history, calc, GF_VER)

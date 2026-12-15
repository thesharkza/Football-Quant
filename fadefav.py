"""ระบบสวนต่อ (เริ่มทดสอบ 7 ธ.ค. 2026)
กติกาเดียว: ถ้าระบบหลักเลือกทีมต่อ (แฮนดิแคป) -> แทงทีมรองฝั่งตรงข้าม ที่ราคาดีที่สุด · ถ้าไม่ใช่ -> ข้ามคู่นี้
- ไม่สนว่าระบบหลักให้ "ข้าม" หรือไม่ (ทดสอบย้อนหลังนับทุกคู่ที่ระบบหลักเลือกต่อ)
- ทดสอบย้อนหลัง 1,477 คู่ (ถึง 7 ธ.ค.): 462 ไม้ +31.1 ที่ราคาดีสุด (+24.1 ที่ราคากลาง) z 1.90 · บวกครบ 5 ช่วงเวลา
  (เลือกหลังเห็นข้อมูล จึงต้องพิสูจน์ด้วยผลไปข้างหน้า 150 ไม้)
- ระบบอื่น (มิกซ์ ตัดสินใจสุดท้าย ระบบหลัก) ยังทำงานและเก็บผลเทียบตามเดิม
"""
import football_quant_v58 as q
import blend as B

FADE_VER = 1
FADE_FROM = "2026-12-07 10:00"      # นับผลจริงเฉพาะไม้ที่บันทึกตอนวิเคราะห์ตั้งแต่เวลานี้
FADE_NEED = 150
FADE_Z = 2.0
# 15 ธ.ค. 2026 (ผู้ใช้สั่งล่วงหน้า): ตัดสินจาก 150 ไม้แรกเท่านั้น (ไม่ขยายเส้นชัย) · เกณฑ์: กำไรบวก · z ≥ 2 · ราคาไหลไม่ติดลบ
# ไม่ผ่าน -> หัวการ์ดวิเคราะห์เปลี่ยนเป็น "ไม้ต่อไม้ V2" อัตโนมัติ · ระบบสวนต่อย้ายเป็นบรรทัดเทียบ · เก็บผลต่อแบบดูอย่างเดียว
REF = {"n": 462, "profit": 31.1, "z": 1.90, "median": 24.1}


def fade_pick(f, pick):
    """-> {"ver", "m": ตลาดที่แทง/None, "why"}"""
    m = (pick or {}).get("market")
    if m in q._PAIR4 and m.startswith("HDP") and q.side_of(f, m) == "FAV":
        return {"ver": FADE_VER, "m": q._PAIR4[m], "why": "ระบบหลักเลือกทีมต่อ → แทงสวนเป็นทีมรอง"}
    return {"ver": FADE_VER, "m": None, "why": "ระบบหลักไม่ได้เลือกทีมต่อ → ข้ามคู่นี้"}


def for_record(rec):
    p = rec.get("pick") or {}
    x = p.get("fade")
    if isinstance(x, dict) and x.get("ver") == FADE_VER:
        return x
    return fade_pick(rec.get("features") or {}, p)


def _wdl(its):
    xs = [sum(h) / len(h) for h, _, _ in its]
    return sum(x > 0 for x in xs), sum(x == 0 for x in xs), sum(x < 0 for x in xs)


def _sum(its):
    v = q._vs_noskill(its) if its else {"n": 0, "profit": 0.0, "z": 0.0}
    w, d, l = _wdl(its)
    return {"n": len(its), "w": w, "d": d, "l": l, "profit": v["profit"], "z": v["z"]}


def stats(history):
    return q._hist_memo("fadefav_stats", history, lambda: _calc(history), (FADE_VER, 2))


def _calc(history):
    """fwd = ไม้ที่บันทึกตอนวิเคราะห์ตั้งแต่ FADE_FROM (ราคาดีสุด/ราคากลาง) + ระบบอื่นในคู่ชุดเดียวกัน · walk = ย้อนหลังทุกคู่"""
    rs = sorted([r for r in history if r.get("status") == "settled" and r.get("score")], key=lambda r: str(r.get("created", "")))
    fb, fm, mix, fin, main, clv, series, clv150 = [], [], [], [], [], [], [], []
    wb, wm = [], []
    for r in rs:
        f, p = r.get("features") or {}, r.get("pick") or {}
        try:
            out = q.settle_all(r, *r["score"])
        except Exception:  # noqa
            continue
        x = for_record(r)
        m = x.get("m")
        if m:
            a, b = B._item_best(r, m, out), B._item(r, m, out)
            if a and b:
                wb.append(a)
                wm.append(b)
        if str(r.get("created", "")) < FADE_FROM or not isinstance(p.get("fade"), dict):
            continue
        row = [str(r.get("created", ""))[:16], 0.0, 0.0, 0.0, 0.0]
        if m:
            a, b = B._item_best(r, m, out), B._item(r, m, out)
            if a and b:
                fb.append(a)
                fm.append(b)
                row[1] = q.profit(a[0], a[1])
                try:
                    if r.get("clv") and not q.clv_suspect(r):
                        ln = q.clv_lean(r)
                        if ln and m in (p.get("market"), q._PAIR4.get(p.get("market"))):
                            clv.append(ln["clv"] if m == p.get("market") else -ln["clv"])
                            if len(fb) <= FADE_NEED:
                                clv150.append(clv[-1])
                except Exception:  # noqa
                    pass
        bl = p.get("blend")
        bm = bl.get("m") if isinstance(bl, dict) else None
        if bm:
            it = B._item(r, bm, out)
            if it:
                mix.append(it)
                row[2] = q.profit(it[0], it[1])
        try:
            fv = q.final_apply(p.get("final"), f) if p.get("final") else None
        except Exception:  # noqa
            fv = None
        if (fv or {}).get("market"):
            it = B._item(r, fv["market"], out)
            if it:
                fin.append(it)
                row[3] = q.profit(it[0], it[1])
        if p.get("market") in q._PAIR4 and not p.get("skip"):
            it = B._item(r, p["market"], out)
            if it:
                main.append(it)
                row[4] = q.profit(it[0], it[1])
        series.append(tuple(row))
    n = len(wb)
    per = []
    for j in range(5):
        seg = wb[j * n // 5:(j + 1) * n // 5]
        per.append(q._vs_noskill(seg)["profit"] if seg else 0.0)
    f150 = _sum(fb[:FADE_NEED])
    c150 = (sum(clv150) / len(clv150)) if clv150 else None
    if len(fb) < FADE_NEED:
        verdict = "pending"
    else:
        verdict = "pass" if (f150["profit"] > 0 and f150["z"] >= FADE_Z and (c150 or 0) >= 0) else "fail"
    return {"verdict": verdict, "f150": f150, "clv150": c150, "fwd": _sum(fb), "fwd_med": _sum(fm), "mix": _sum(mix), "fin": _sum(fin), "main": _sum(main),
            "clv": (sum(clv) / len(clv)) if clv else None, "clv_n": len(clv), "series": series,
            "walk": _sum(wb), "walk_med": _sum(wm), "walk_per": per}

_LOADED_AT = __import__("time").time()  # เวลาที่โหลดโมดูลนี้เสร็จ · app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

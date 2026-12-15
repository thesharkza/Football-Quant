"""การ์ดตัดสินไม้ต่อไม้ (เริ่ม 15 ธ.ค. 2026 · ผู้ใช้ขอ: ตัดสินจากเหตุผลของแต่ละระบบ ไม่ใช้อัตราชนะของระบบ)
แต่ละระบบเสนอไม้ได้ก็ต่อเมื่อ "เงื่อนไขตามตรรกะของมัน" ครบในคู่นี้ (ไม่ดูผลงานในอดีตของระบบ):
- ตัวจับราคาหลุด: มีเจ้าที่ราคาดีกว่าราคากลางเกินเกณฑ์ และไม่ใช่ราคาค้าง/น่าอ่านผิด (กำไรมาจากราคา ไม่ใช่การทายผล)
- 1X2 ไม่ยืนยัน: แฮนดิแคปขยับแต่ 1X2 ไม่ขยับตาม = การไหลไม่มีข้อมูลรองรับ -> ทีมรอง
- ระบบสวนต่อ: มหาชนชอบแทงทีมต่อจนราคาเกินจริง -> ทีมรอง · ใช้ไม่ได้ถ้าการไหลเข้าทีมต่อมีข่าวรองรับ (🟢)
- ระบบหลัก: อ่านข้อมูลทีม · ใช้ไม่ได้ถ้าสวนการไหลที่มีข่าวรองรับ หรือเลือกทีมต่อโดยไม่มีข่าวรองรับ (ซ้ำกับข้อเสียที่มหาชนทำ)
ระบบที่เลือกด้วยผลงานในอดีต (ระบบมิกซ์ · มิกซ์ V2 · ตัดสินใจสุดท้าย) ไม่ได้เสนอไม้ในการ์ดนี้
จากไม้ที่เงื่อนไขครบ เลือกไม้ที่ผลตอบแทนคาดหมาย (EV) ที่ราคาดีที่สุดสูงสุด · ไม่มีระบบไหนเงื่อนไขครบ = ข้าม
วัดผล: แทง 1 หน่วยที่ราคาดีที่สุด · ตัวตรวจหลักคือ CLV (ราคาปิดเข้าข้างไม้ไหม) ไม่ใช่อัตราชนะ
เกณฑ์ (ตั้งไว้ก่อนเห็นผลไปข้างหน้า): ครบ 150 ไม้ · CLV เฉลี่ยเป็นบวก · กำไรเป็นบวก
ย้อนหลัง 1,794 คู่ (กติกาตั้งก่อนดูผล): 1,133 ไม้ +36.6 z 1.79 ที่ราคาดีสุด · CLV −0.25% (609 ไม้) · ข้าม 661 คู่
  แยกผู้เสนอ: ราคาหลุด 83 ไม้ +24.0 · 1X2 ไม่ยืนยัน 198 ไม้ +26.1 · สวนต่อ 105 ไม้ +4.8 · ระบบหลัก 747 ไม้ −18.3
"""
import football_quant_v58 as q

DP_VER = 1
DP_FROM = "2026-12-15 11:00"
DP_NEED = 150
# v2 (15 ธ.ค. 2026 ผู้ใช้สั่ง): เหมือน v1 แต่ระบบหลักไม่ได้เสนอไม้ (ไม้จากระบบหลักไม่มีหลักฐาน value แม้เงินไหลเข้า)
# คิดหลังเห็นว่าระบบหลักติดลบ -> ย้อนหลังดูดีเกินจริง (414 ไม้ +66.7 z 3.65 · CLV −0.64% 156 ไม้) · ตัดสินด้วยผลไปข้างหน้าเท่านั้น
# เกณฑ์เดียวกับ v1: ครบ 150 ไม้ · CLV เฉลี่ยเป็นบวก · กำไรเป็นบวก
DP2_FROM = "2026-12-15 11:30"
NO_VALUE = "ระบบหลัก"
SOURCES = ("ตัวจับราคาหลุด", "1X2 ไม่ยืนยัน", "ระบบสวนต่อ", "ระบบหลัก")


def evaluate(rec):
    """-> {"rows": [{sys, m, ok, why, ev, book, price}], "pick": แถวที่เลือก/None, "news_side"}"""
    import blend as B
    import fadefav as FF
    import flowsrc as FS
    import outlier as OL
    f, p = rec.get("features") or {}, rec.get("pick") or {}
    try:
        d = FS.classify(rec)
    except Exception:  # noqa
        d = {"tag": None, "lm": None}
    lm, tag = d.get("lm"), d.get("tag")
    news_side = q.side_of(f, lm) if (tag == "news" and lm and lm.startswith("HDP")) else None
    rows = []

    def add(sys_, m, ok, why, b=None):
        if m and ok and b is None:
            b = B.best_of(f, m)
        rows.append({"sys": sys_, "m": m, "ok": bool(ok and m and b), "why": why,
                     "ev": (b or {}).get("ev_best"), "book": (b or {}).get("book"), "price": (b or {}).get("price")})
    # ตัวจับราคาหลุด
    try:
        dl = OL.detect(rec)
    except Exception:  # noqa
        dl = []
    o = next((x for x in dl if not x["stale"]), None)
    if o and not o["suspect"]:
        add(SOURCES[0], o["m"], True, f"{o['book']} ให้ราคาดีกว่าราคากลาง {o['ev_best']:+.1%}", o)
    elif o:
        add(SOURCES[0], o["m"], False, "ราคาหลุดเกิน 6% น่าจะอ่านผิด")
    elif dl:
        add(SOURCES[0], None, False, "มีแต่ราคาค้าง (ราคากลางกำลังหนี)")
    else:
        add(SOURCES[0], None, False, "ไม่มีเจ้าไหนหลุดเกินเกณฑ์")
    # 1X2 ไม่ยืนยัน
    if tag == "unbacked" and d.get("m"):
        add(SOURCES[1], d["m"], True, "แฮนดิแคปขยับโดยไม่มี 1X2 รองรับ → ทีมรอง")
    else:
        add(SOURCES[1], None, False, "การไหลมี 1X2 รองรับ" if tag == "news" else "แฮนดิแคปไม่ขยับ / ไม่มี 1X2 ให้เทียบ")
    # ระบบสวนต่อ
    fm = (FF.for_record({"features": f, "pick": p}) or {}).get("m")
    if not fm:
        add(SOURCES[2], None, False, "ระบบหลักไม่ได้เลือกทีมต่อ")
    elif news_side == "FAV":
        add(SOURCES[2], fm, False, "การไหลเข้าทีมต่อมีข่าวรองรับ (🟢) ราคาทีมต่อไม่ได้เกินจริงจากมหาชน")
    else:
        add(SOURCES[2], fm, True, "ทีมต่อไม่มีข่าวรองรับ มหาชนน่าจะดันราคาเกินจริง → ทีมรอง")
    # ระบบหลัก
    pm = p.get("market")
    if pm not in q._PAIR4 or p.get("skip"):
        add(SOURCES[3], None, False, "ระบบหลักให้ข้าม")
    else:
        sd = q.side_of(f, pm) if pm.startswith("HDP") else None
        if tag == "news" and lm and pm == q._PAIR4.get(lm):
            add(SOURCES[3], pm, False, "สวนการไหลที่มีข่าวรองรับ")
        elif sd == "FAV" and news_side != "FAV":
            add(SOURCES[3], pm, False, "เลือกทีมต่อโดยไม่มีข่าวรองรับ (ซ้ำกับมหาชน)")
        else:
            add(SOURCES[3], pm, True, "ข้อมูลทีมไม่ขัดกับการไหลที่มีข่าว")
    ok = [r for r in rows if r["ok"] and r["ev"] is not None]
    pk = max(ok, key=lambda r: r["ev"]) if ok else None
    ok2 = [r for r in ok if r["sys"] != NO_VALUE]
    pk2 = max(ok2, key=lambda r: r["ev"]) if ok2 else None
    return {"rows": rows, "pick": pk, "pick2": pk2, "news_side": news_side}


def stats(history):
    return q._hist_memo("dpick_stats", history, lambda: _calc(history), (DP_VER, 2))


def _calc(history):
    import blend as B
    import flowsrc as FS
    rs = sorted([r for r in history if r.get("status") == "settled" and r.get("score")], key=lambda r: str(r.get("created", "")))
    acc = {k: {"walk": [], "fwd": [], "cw": [], "cf": []} for k in ("all", "v2") + SOURCES}
    series, series2, skip_w, skip_f = [], [], 0, 0
    for r in rs:
        is_f = str(r.get("created", "")) >= DP_FROM
        try:
            ev = evaluate(r)
        except Exception:  # noqa
            continue
        p2 = ev.get("pick2")
        if p2:
            try:
                it2 = B._item_best(r, p2["m"], q.settle_all(r, *r["score"]))
            except Exception:  # noqa
                it2 = None
            if it2:
                v2 = FS._clv(r, p2["m"])
                a = acc["v2"]
                a["walk"].append(it2)
                if v2 is not None:
                    a["cw"].append(v2)
                if str(r.get("created", "")) >= DP2_FROM:
                    a["fwd"].append(it2)
                    if v2 is not None:
                        a["cf"].append(v2)
                series2.append((str(r.get("created", ""))[:16], q.profit(it2[0], it2[1])))
        pk = ev["pick"]
        if not pk:
            skip_w += 1
            skip_f += is_f
            continue
        try:
            it = B._item_best(r, pk["m"], q.settle_all(r, *r["score"]))
        except Exception:  # noqa
            it = None
        if not it:
            continue
        v = FS._clv(r, pk["m"])
        for k in ("all", pk["sys"]):
            a = acc[k]
            a["walk"].append(it)
            if v is not None:
                a["cw"].append(v)
            if is_f:
                a["fwd"].append(it)
                if v is not None:
                    a["cf"].append(v)
        series.append((str(r.get("created", ""))[:16], q.profit(it[0], it[1])))

    def clv(xs):
        if not xs:
            return (0, None, None)
        m = sum(xs) / len(xs)
        sd = (sum((x - m) ** 2 for x in xs) / len(xs)) ** .5
        return (len(xs), m, m / (sd / len(xs) ** .5) if sd > 0 else None)
    out = {k: {"walk": q._vs_noskill(a["walk"]), "fwd": q._vs_noskill(a["fwd"]),
               "clv_walk": clv(a["cw"]), "clv_fwd": clv(a["cf"])} for k, a in acc.items()}
    def ok_(k):
        x = out[k]
        return x["fwd"]["n"] >= DP_NEED and x["clv_fwd"][1] is not None and x["clv_fwd"][1] > 0 and x["fwd"]["profit"] > 0
    return {"by": out, "series": series, "series2": series2, "skip_walk": skip_w, "skip_fwd": skip_f,
            "pass": ok_("all"), "pass2": ok_("v2")}


_LOADED_AT = __import__("time").time()  # เวลาที่โหลดโมดูลนี้เสร็จ · app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

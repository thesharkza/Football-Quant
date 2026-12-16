"""บทสรุปไม้เดียวของคู่ (16 ธ.ค. 2026 · ผู้ใช้ขอ: รวมข้อความและคำเตือนในการ์ดทั้งหมดของคู่นั้น สรุปเหลือคำตอบเดียวพร้อมเหตุผล
และถ้ามีระบบใหม่ ต้องมาเพิ่มในบทสรุปนี้ด้วย -> ดู SOURCES ด้านล่าง และกติกาใน CLAUDE.md)

ลำดับการตัดสิน (ตั้งก่อนเห็นผลไปข้างหน้า ห้ามเลื่อน · ใช้เหตุผลและราคา ไม่ใช้อัตราชนะในอดีต):
  1. ตัวแยกสถานการณ์ราคา (regime) บอกว่าคู่นี้ใช้ระบบไหน: ช่อง ①②④ = ไม้ของช่อง · ช่อง ③⑤ = ไม่มีไม้จากช่อง
  2. ช่องให้ข้าม แต่เกรด A (หลักฐานราคาแข็ง) -> ใช้ไม้ของเกรด A
  3. หลักฐานขัดกัน (เกรด A/B ชี้อีกฝั่งของตลาดเดียวกัน) -> ข้าม
  4. ไม่มีราคาให้แทง -> ข้าม
  5. ตรวจข้อมูล: เหย้า/เยือนอาจสลับ · มีข้อผิดปกติร้ายแรง · ราคาดีสุดมาจากเจ้าที่อาจอ่านผิด -> "ตรวจราคาก่อนแทง"
ความหนักแน่น: ช่องกับเกรด A/B ชี้ไม้เดียวกัน = หนักแน่น · มีหลักฐานทางเดียว = ปกติ
ระบบอื่นทั้งหมด (ระบบหลัก มิกซ์ ตัดสินใจสุดท้าย สวนต่อ ไม้ต่อไม้ ...) แสดงเป็น "เห็นด้วย/ไม่เห็นด้วย" ไม่ได้ใช้ตัดสิน
วัดผล: แทง 1 หน่วยที่ราคาดีที่สุด · ผ่าน = ครบ 150 ไม้ · กำไรเป็นบวก · CLV เฉลี่ยเป็นบวก
"""
import football_quant_v58 as q

VERD_VER = 1
VERD_FROM = "2026-12-16 09:00"
VERD_NEED = 150


# ----------------------------------------------------------------------------- แหล่งที่บทสรุปอ่าน
# ทุกระบบ/ตัวกรองที่แสดงในการ์ดวิเคราะห์ต้องอยู่ในรายการนี้ (เพิ่มระบบใหม่ = เพิ่มฟังก์ชันที่นี่)
# แต่ละตัวคืน {"name", "role", "m" (ตลาดที่ชี้/None), "note"}
#   role: "router" = ตัดสินว่าใช้ระบบไหน · "evidence" = หลักฐาน value · "compare" = แสดงเทียบ (ไม่ใช้ตัดสิน)
def _src_regime(rec, ctx):
    import regime as G
    c = G.classify(rec)
    ctx["regime"] = c
    nm, sy, why = G.REGIMES[c["k"]]
    return {"name": f"ตัวแยกสถานการณ์ราคา (ช่อง {G.NUM[c['k']]})", "role": "router", "m": c["m"],
            "note": f"{nm} → {sy} · {why}"}


def _src_grade(rec, ctx):
    import rank as R
    g = R.score(rec)
    ctx["grade"] = g
    t = g["tier"]
    return {"name": f"เกรด {t}" if t != "D" else "เกรด (ข้าม)", "role": "evidence" if t in ("A", "B") else "compare",
            "m": g["m"], "note": R.TIERS[t] + (" · ระบบที่เสนอ: " + ", ".join(g["why"]) if g.get("why") else "")}


def _src_dpick(rec, ctx):
    import dpick as DP
    d = DP.evaluate(rec)
    ctx["dpick"] = d
    out = []
    for r in d["rows"]:
        if r["sys"] == DP.NO_VALUE:                  # ระบบหลักแสดงจาก _src_main แล้ว
            continue
        out.append({"name": r["sys"], "role": "compare", "m": r["m"] if r["ok"] else None, "note": r["why"]})
    p1, p2 = d.get("pick"), d.get("pick2")
    out.append({"name": "ตัดสินไม้ต่อไม้", "role": "compare", "m": p1["m"] if p1 else None,
                "note": f"EV {p1['ev']:+.1%} ที่ {p1['book']}" if p1 else "ไม่มีระบบไหนเงื่อนไขครบ"})
    out.append({"name": "ไม้ต่อไม้ V2", "role": "compare", "m": p2["m"] if p2 else None,
                "note": f"EV {p2['ev']:+.1%} ที่ {p2['book']}" if p2 else "ไม่มีระบบไหนเงื่อนไขครบ (ไม่นับระบบหลัก)"})
    return out


def _src_main(rec, ctx):
    p = rec.get("pick") or {}
    m = p.get("market") if (p.get("market") in q._PAIR4 and not p.get("skip")) else None
    return {"name": "ระบบหลัก", "role": "compare", "m": m,
            "note": "ไม่มีหลักฐาน value (ย้อนหลังติดลบราวค่าต๋ง)" if m else "ให้ข้าม"}


def _src_mix(rec, ctx):
    p = rec.get("pick") or {}
    out = []
    bl = p.get("blend")
    if isinstance(bl, dict):
        out.append({"name": "ระบบมิกซ์", "role": "compare", "m": bl.get("m"), "note": bl.get("why", "")})
    try:
        fv = q.final_apply(p.get("final"), rec.get("features") or {}) if p.get("final") else None
    except Exception:  # noqa
        fv = None
    if p.get("final"):
        out.append({"name": "ตัดสินใจสุดท้าย (โหวต)", "role": "compare", "m": (fv or {}).get("market"),
                    "note": (p.get("final") or {}).get("rule", "")})
    try:
        import mix2 as M2
        d = M2.decide(rec, bl.get("m") if isinstance(bl, dict) else None)
        out.append({"name": "ระบบมิกซ์ V2", "role": "compare", "m": d.get("m"), "note": d.get("why", "")})
    except Exception:  # noqa
        pass
    return out


def _src_flow(rec, ctx):
    import flowsrc as FS
    d = FS.classify(rec)
    tag = d.get("tag")
    txt = {"news": "การไหลมี 1X2 รองรับ (น่าจะมีข้อมูลจริง)", "unbacked": "แฮนดิแคปขยับแต่ 1X2 ไม่ตาม (ไม่มีข้อมูลรองรับ)"}.get(tag, "ราคานิ่ง / ไม่มีสัญญาณการไหล")
    return {"name": "ที่มาการไหล", "role": "compare", "m": None, "note": txt}


SOURCES = (_src_regime, _src_grade, _src_dpick, _src_main, _src_mix, _src_flow)


# ----------------------------------------------------------------------------- ตรวจข้อมูล
def _data_problems(rec, ctx):
    p, m = rec.get("pick") or {}, rec.get("match") or {}
    out = []
    if p.get("verify_fail"):
        out.append("เหย้า/เยือนอาจสลับกัน")
    for c in (m.get("critical") or [])[:2]:
        out.append(str(c))
    return out


def _book_flag(rec, book):
    import story_pages as SP
    for w in rec.get("warns") or []:
        if SP.warn_level(w) == "red" and book and SP._same_book(book, SP._warn_book(w)):
            return f"ราคา {book} อาจอ่านผิด ({str(w)[:60]})"
    return None


def _lab(rec, m):
    """ชื่อไม้ไม่มีราคา (ราคาที่แทงแสดงแยก = ราคาดีที่สุด)"""
    import re
    try:
        t = q.pick_label(None, rec.get("features") or {}, m)[1]
    except Exception:  # noqa
        t = m
    return re.sub(r"\s*@\s*[0-9.]+\s*$", "", str(t))


def decide(rec):
    """-> {"act": "bet"/"skip"/"check", "m", "label", "book", "price", "ev", "conf", "why": [..], "against": [..],
           "checks": [..], "agree": [...], "disagree": [...], "silent": [...], "sources": [...]}"""
    ctx = {}
    srcs = []
    for fn in SOURCES:
        try:
            r = fn(rec, ctx)
        except Exception:  # noqa
            continue
        srcs += r if isinstance(r, list) else [r]
    c, g = ctx.get("regime") or {}, ctx.get("grade") or {}
    out = {"act": "skip", "m": None, "label": "ข้าม", "book": None, "price": None, "ev": None, "conf": None,
           "why": [], "against": [], "checks": [], "sources": srcs}
    import regime as G
    k = c.get("k")
    gm = g.get("m") if g.get("tier") in ("A", "B") else None
    # 1-2 ช่องตัดสิน / เกรด A
    if c.get("m"):
        m, book, price, ev = c["m"], c.get("book"), c.get("price"), c.get("ev")
        out["why"].append(f"คู่นี้อยู่ช่อง {G.NUM[k]} ({G.REGIMES[k][0]}) → ใช้{G.REGIMES[k][1]}: {G.REGIMES[k][2]}")
    elif g.get("tier") == "A" and gm:
        m, book, price, ev = gm, g.get("book"), g.get("price"), g.get("ev")
        out["why"].append(f"ช่อง {G.NUM.get(k, '?')} ให้ข้าม แต่เป็นเกรด A (หลักฐานราคาแข็ง: {', '.join(g.get('why') or [])})")
    else:
        m = None
        if k:
            out["why"].append(f"คู่นี้อยู่ช่อง {G.NUM[k]} ({G.REGIMES[k][0]}) → {G.REGIMES[k][1]}: {G.REGIMES[k][2]}")
        if g.get("tier") == "B" and gm:
            out["why"].append(f"เกรด B ({', '.join(g.get('why') or [])}) มีเหตุผลข้อเดียว ไม่พอให้แทงเมื่อช่องให้ข้าม")
        elif g.get("tier") == "C":
            out["why"].append("มีแค่ระบบหลักเลือก ไม่มีหลักฐาน value" + (f" (EV {g['ev']:+.1%} ที่ราคาดีสุด)" if g.get("ev") is not None else ""))
    # 3 หลักฐานขัดกัน
    if m and gm and gm != m and q._PAIR4.get(gm) == m:
        out["against"].append(f"เกรด {g['tier']} ชี้อีกฝั่ง ({_lab(rec, gm)}) หลักฐานขัดกัน")
        m = None
    # 4 ราคา
    if m and not price:
        out["against"].append("ไม่มีราคาให้แทง")
        m = None
    agree, disagree, silent = [], [], []          # ข้าม: ระบบที่ยังเสนอไม้ = "ไม่เห็นด้วย" (ถูกตัดสินให้ข้าม)
    for s in srcs:
        if s["role"] == "router" or not s["m"]:
            silent.append(s)
        elif m and s["m"] == m:
            agree.append(s)
        else:
            disagree.append(s)
    out.update(agree=agree, disagree=disagree, silent=silent)
    if not m:
        return out
    out.update(act="bet", m=m, label=_lab(rec, m), book=book, price=price, ev=ev,
               conf="หนักแน่น" if (gm == m and c.get("m") == m) else "ปกติ")
    if gm == m and c.get("m") == m:
        out["why"].append(f"เกรด {g['tier']} ชี้ไม้เดียวกัน ({', '.join(g.get('why') or [])})")
    if ev is not None:
        out["why"].append(f"แทงที่ {book} @{price:.2f} (ราคาดีที่สุด) · EV {ev:+.1%}")
    # 5 ตรวจข้อมูล
    out["checks"] = _data_problems(rec, ctx)
    bf = _book_flag(rec, book)
    if bf:
        out["checks"].append(bf)
    if out["checks"]:
        out["act"] = "check"
    return out


# ----------------------------------------------------------------------------- ผลไปข้างหน้า
def stats(history):
    return q._hist_memo("verdict_stats", history, lambda: _calc(history), (VERD_VER, 1))


def _calc(history):
    import blend as B
    import flowsrc as FS
    rs = sorted([r for r in history if r.get("status") == "settled" and r.get("score")], key=lambda r: str(r.get("created", "")))
    walk, fwd, cw, cf = [], [], [], []
    for r in rs:
        try:
            d = decide(r)
        except Exception:  # noqa
            continue
        if d["act"] != "bet":
            continue
        try:
            it = B._item_best(r, d["m"], q.settle_all(r, *r["score"]))
        except Exception:  # noqa
            it = None
        if not it:
            continue
        v = FS._clv(r, d["m"])
        is_f = str(r.get("created", "")) >= VERD_FROM
        walk.append(it)
        if v is not None:
            cw.append(v)
        if is_f:
            fwd.append(it)
            if v is not None:
                cf.append(v)
    mean = lambda xs: (len(xs), sum(xs) / len(xs) if xs else None)
    F = q._vs_noskill(fwd)
    cfm = mean(cf)
    verdict = ("pending" if F["n"] < VERD_NEED else
               "pass" if (F["profit"] > 0 and cfm[1] is not None and cfm[1] > 0) else "fail")
    return {"walk": q._vs_noskill(walk), "fwd": F, "clv_walk": mean(cw), "clv_fwd": cfm, "verdict": verdict}


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

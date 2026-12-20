"""ระบบมิกซ์ (เริ่ม 4 ธ.ค. 2026 · ผู้ใช้ให้ใช้แทนระบบหลักบนการ์ด เพื่อทดลอง ไม่ได้ลงเงินจริง)

แนวคิด: แบ่งคู่เป็นกลุ่มตาม "ฝั่งที่ระบบหลักเลือก × กลุ่มลีก" แล้วในแต่ละกลุ่มใช้ระบบที่ผลดีที่สุดจนถึงตอนนี้
(ดูจากผลที่จบแล้วเท่านั้น · ระบบต้องมี >= BLEND_MIN ไม้ในกลุ่มก่อนถูกเลือก · ไม่มีระบบไหนเกินมาตรฐาน = ข้าม)
ระบบหลักยังทำงานและเรียนรู้เบื้องหลังตามเดิม (pick["market"] ไม่เปลี่ยน) · ไม้ของระบบมิกซ์บันทึกใน pick["blend"]

ทดสอบแบบไม่รู้อนาคต (วอร์มอัป 300 คู่ ทดสอบ 1,004 คู่ ถึง 3 ธ.ค.): +29.4 หน่วย z +1.98 · ระบบหลักช่วงเดียวกัน −19.1
(เลือกค่าตั้งจาก 6 แบบที่ลอง จึงดูดีเกินจริง) · ค่าตั้งแช่แข็งตาม BLEND_VER
"""
import football_quant_v58 as q

BLEND_VER = 1
BLEND_FROM = "2026-12-04 00:00"
BLEND_MIN = 60
MAIN = "ระบบหลัก"
_OPP = q._PAIR4


def _sysm(f, p):
    m = (p or {}).get("market")
    return m if m in _OPP else None


SYSTEMS = {       # ชื่อ: fn(f, pick) -> ตลาด หรือ None
    MAIN: _sysm,
    "ระบบหลักเฉพาะที่เล่น": lambda f, p: _sysm(f, p) if not p.get("skip") else None,
    "สวนระบบหลัก": lambda f, p: _OPP[_sysm(f, p)] if _sysm(f, p) else None,
    "แทงรองทุกคู่": lambda f, p: f.get("dog_hdp"),
    "แทงต่อทุกคู่": lambda f, p: f.get("fav_hdp"),
    "แทงต่ำทุกคู่": lambda f, p: "OU_UNDER" if f.get("has_ou") else None,
    "แทงสูงทุกคู่": lambda f, p: "OU_OVER" if f.get("has_ou") else None,
}
GROUP_TH = {"cup": "บอลถ้วย/กระชับมิตร", "senior": "ลีกผู้ใหญ่", "women": "หญิง/ลีกรอง", "youth": "เยาวชน/ทีมสำรอง"}


def seg_of(f, p):
    m = _sysm(f, p)
    sd = q.side_of(f, m) if m else None
    try:
        g = q.league_group(f)
    except Exception:  # noqa
        g = None
    return f"{sd or 'X'}|{g}"


def seg_th(seg):
    sd, g = seg.split("|", 1)
    return f'ระบบหลักเลือก{q.SIDE_TH.get(sd, "ตลาดอื่น")} · {GROUP_TH.get(g, g)}'


def _item(rec, m, out=None):
    if not m:
        return None
    f = rec["features"]
    wm, wo = q._mk_waters(f, m)
    if not (wm and wo):
        return None
    out = out or q.settle_all(rec, *rec["score"])
    return (out[m][1], wm, wo) if m in out else None


def best_of(f, m):
    """ราคาดีที่สุดของตลาด m จากรูปตอนวิเคราะห์ (เฉพาะเจ้าที่อยู่เรตเดียวกับเรตรวม) -> dict หรือ None
    {book, price, median, ev_med, ev_best, gain} · ev = ผลตอบแทนคาดหมายต่อหน่วย ถ้าราคากลาง (ตัดค่าต๋ง) คือราคายุติธรรม"""
    if not m:
        return None
    wm, wo = q._mk_waters(f, m)
    if not (wm and wo):
        return None
    b = (f.get("best_price") or {}).get(m)
    if not isinstance(b, dict) or not b.get("price"):
        return None
    p = q._devig_p(wm, wo)
    bp = max(float(b["price"]), wm)
    return {"book": b.get("book", "?"), "price": bp, "median": wm, "gain": bp - wm,
            "ev_med": p * wm - (1 - p), "ev_best": p * bp - (1 - p)}


def _item_best(rec, m, out):
    """เหมือน _item แต่ใช้ราคาดีที่สุด (ไม่มีข้อมูลราคาดีสุด = ใช้ราคากลาง)"""
    it = _item(rec, m, out)
    if not it:
        return None
    b = best_of(rec["features"], m)
    return (it[0], b["price"], it[2]) if b else it


def _new():
    return {"n": 0, "w": 0, "l": 0, "profit": 0.0, "excess": 0.0}


def _upd(a, it):
    hv, wm, wo = it
    p = q._devig_p(wm, wo)
    pr = q.profit(hv, wm)
    r = sum(hv) / len(hv)
    a["n"] += 1
    a["w"] += r > 0
    a["l"] += r < 0
    a["profit"] += pr
    a["excess"] += pr - (p * wm - (1 - p))


def choose(table, seg, avail):
    """เลือกระบบ: ระบบที่มีไม้ในกลุ่ม >= BLEND_MIN และกำไรเกินมาตรฐานต่อไม้สูงสุด
    ยังไม่มีระบบไหนครบ -> ระบบหลัก · มีแต่ติดลบ -> ข้าม (None) · คืน (ชื่อระบบ/None, เหตุผล)"""
    t = table.get(seg) or {}
    cand = [(v["excess"] / v["n"], k) for k, v in t.items() if v["n"] >= BLEND_MIN and avail.get(k)]
    if not cand:
        return MAIN, f"กลุ่มนี้ยังไม่มีระบบไหนครบ {BLEND_MIN} ไม้ → ใช้ระบบหลัก"
    sc, k = max(cand)
    if sc <= 0:
        return None, "ทุกระบบในกลุ่มนี้ผลต่ำกว่ามาตรฐาน → ข้าม"
    return k, "ระบบที่ผลดีที่สุดในกลุ่มนี้"


def _walk_calc(history):
    """เดินตามเวลา: แต่ละคู่เลือกระบบจากผลก่อนหน้าเท่านั้น แล้วค่อยเอาผลคู่นั้นไปอัปเดตตาราง"""
    rs = sorted((r for r in history if r.get("status") == "settled" and r.get("score")), key=lambda r: str(r.get("created", "")))
    table, walk = {}, []
    for r in rs:
        f, p = r.get("features") or {}, r.get("pick") or {}
        try:
            out = q.settle_all(r, *r["score"])
        except Exception:  # noqa
            continue
        seg = seg_of(f, p)
        mk = {k: fn(f, p) for k, fn in SYSTEMS.items()}
        its = {k: _item(r, m, out) for k, m in mk.items()}
        k, _ = choose(table, seg, {a: b for a, b in its.items() if b})
        walk.append({"id": r.get("id"), "created": str(r.get("created", ""))[:16], "seg": seg, "sys": k,
                     "m": mk.get(k) if k else None, "it": its.get(k) if k else None, "main": its.get(MAIN)})
        t = table.setdefault(seg, {})
        for name, it in its.items():
            if it:
                _upd(t.setdefault(name, _new()), it)
    return {"table": table, "walk": walk}


def walk(history):
    full = q.full_of(history)
    w = q._hist_memo("blend_walk", full, lambda: _walk_calc(full), BLEND_VER)
    if full is history:
        return w
    ids = {r.get("id") for r in history}                 # ประวัติที่กรองไว้นับสถิติ: เดินด้วยทั้งหมด แล้วแสดงเฉพาะคู่ในชุดที่กรอง
    return {"table": w["table"], "walk": [x for x in w["walk"] if x["id"] in ids]}


def blend_pick(f, pick, history):
    """ไม้ของระบบมิกซ์สำหรับคู่ใหม่ (ใช้ผลที่จบแล้วทั้งหมด ณ ตอนนี้)"""
    table = walk(history)["table"]
    seg = seg_of(f, pick)
    mk = {k: fn(f, pick) for k, fn in SYSTEMS.items()}
    avail = {k: m for k, m in mk.items() if m and all(q._mk_waters(f, m))}
    k, why = choose(table, seg, avail)
    t = table.get(seg) or {}
    rnd = lambda a: {x: (round(v, 2) if isinstance(v, float) else v) for x, v in (a or _new()).items()}
    return {"ver": BLEND_VER, "m": mk.get(k) if k else None, "sys": k, "seg": seg, "why": why,
            "rec": rnd(t.get(k)) if k else None, "main_rec": rnd(t.get(MAIN))}


def mix_map(history):
    """{id: ไม้มิกซ์} ของทุกรายการ: ที่บันทึกไว้ (รุ่นเดียวกัน) > จากการเดินตามเวลา · ไม่มี = ไม่อยู่ใน dict"""
    history = q.full_of(history)
    def calc():
        out = {w["id"]: w["m"] for w in walk(history)["walk"]}
        for r in history:
            p = r.get("pick") or {}
            if isinstance(p.get("blend"), dict) and p["blend"].get("ver") == BLEND_VER:
                out[r.get("id")] = p["blend"].get("m")
        return out
    return q._hist_memo("blend_mix_map", history, calc, BLEND_VER)


def for_record(history, rec):
    """ไม้ของระบบมิกซ์สำหรับรายการเก่า: ที่บันทึกไว้ / จากการเดินตามเวลา / คำนวณสด (รายการรอผล)"""
    p = rec.get("pick") or {}
    if isinstance(p.get("blend"), dict) and p["blend"].get("ver") == BLEND_VER:
        return p["blend"]
    for w in walk(history)["walk"]:
        if w["id"] == rec.get("id"):
            return {"ver": BLEND_VER, "m": w["m"], "sys": w["sys"], "seg": w["seg"], "why": "คำนวณย้อนหลัง (ใช้ผลก่อนคู่นี้เท่านั้น)",
                    "rec": None, "main_rec": None, "replay": True}
    return blend_pick(rec.get("features") or {}, p, [r for r in history if str(r.get("created", "")) < str(rec.get("created", ""))])


def _clv_of(rec, m):
    c = rec.get("clv") or {}
    if c.get("clv") is None or q.clv_suspect(rec):
        return None
    cv = {(rec.get("pick") or {}).get("market"): c.get("clv"), **(c.get("alt") or {})}
    return cv.get(m)


def stats(history):
    return q._hist_memo("blend_stats", history, lambda: _stats_calc(history), BLEND_VER)


def _stats_calc(history):
    """fwd = ไม้ที่บันทึกตอนวิเคราะห์ (ตั้งแต่ BLEND_FROM) · walk = เดินตามเวลาทั้งหมด (ไม่รู้อนาคต) ใช้วาดกราฟ"""
    fwd, fwd_main, fwd_fin, clv = [], [], [], []
    bfw, bfm, bff = [], [], []                        # เหมือนกัน แต่แทงที่ราคาดีที่สุด
    series = []                                       # (เวลา, กำไรมิกซ์, กำไรระบบหลัก, กำไรตัดสินใจสุดท้าย) ต่อคู่
    for r in sorted(history, key=lambda r: str(r.get("created", ""))):
        if r.get("status") != "settled" or not r.get("score") or str(r.get("created", "")) < BLEND_FROM:
            continue
        b = (r.get("pick") or {}).get("blend")
        if not isinstance(b, dict) or b.get("ver") != BLEND_VER:
            continue
        try:
            out = q.settle_all(r, *r["score"])
        except Exception:  # noqa
            continue
        it = _item(r, b.get("m"), out)
        im = _item(r, _sysm(r["features"], r["pick"]), out)
        fv = q.final_apply(r["pick"].get("final"), r["features"]) if r["pick"].get("final") else None
        ifn = _item(r, (fv or {}).get("market"), out)
        for lst, m_ in ((bfw, b.get("m")), (bfm, _sysm(r["features"], r["pick"])), (bff, (fv or {}).get("market"))):
            x_ = _item_best(r, m_, out)
            if x_:
                lst.append(x_)
        if it:
            fwd.append(it)
            c = _clv_of(r, b["m"])
            if c is not None:
                clv.append(c)
        if im:
            fwd_main.append(im)
        if ifn:
            fwd_fin.append(ifn)
        series.append((str(r.get("created", ""))[:16],
                       q.profit(it[0], it[1]) if it else 0.0, q.profit(im[0], im[1]) if im else 0.0,
                       q.profit(ifn[0], ifn[1]) if ifn else 0.0, bool(it)))
    wk = walk(history)["walk"]
    rid = {r.get("id"): r for r in history}
    wbest, wbest_main = [], []
    for w in wk:
        r = rid.get(w["id"])
        if not r:
            continue
        try:
            out = q.settle_all(r, *r["score"])
        except Exception:  # noqa
            continue
        x_ = _item_best(r, w["m"], out) if w["m"] else None
        y_ = _item_best(r, _sysm(r["features"], r["pick"]), out)
        if x_:
            wbest.append(x_)
        if y_:
            wbest_main.append(y_)
    wsys = {}
    for w in wk:
        wsys[w["sys"] or "ข้าม"] = wsys.get(w["sys"] or "ข้าม", 0) + 1
    return {"fwd": q._vs_noskill(fwd), "fwd_main": q._vs_noskill(fwd_main), "fwd_fin": q._vs_noskill(fwd_fin),
            "clv": (sum(clv) / len(clv)) if clv else None, "clv_n": len(clv), "series": series,
            "walk": [(w["created"], q.profit(w["it"][0], w["it"][1]) if w["it"] else 0.0,
                      q.profit(w["main"][0], w["main"][1]) if w["main"] else 0.0, bool(w["it"])) for w in wk],
            "walk_stat": q._vs_noskill([w["it"] for w in wk if w["it"]]),
            "walk_main": q._vs_noskill([w["main"] for w in wk if w["main"]]),
            "walk_sys": wsys,
            "best": {"fwd": q._vs_noskill(bfw), "fwd_main": q._vs_noskill(bfm), "fwd_fin": q._vs_noskill(bff),
                     "walk": q._vs_noskill(wbest), "walk_main": q._vs_noskill(wbest_main)}}


# ---------------------------------------------------------------- ราคาไหล (CLV อัตโนมัติ) × ระบบ (เพิ่ม 5 ธ.ค. 2026 · เปลี่ยนเป็นอัตโนมัติ 6 ธ.ค. 2026)
REL_SYS = ("ระบบสวนต่อ (ย้อนหลังทุกคู่)", "ระบบมิกซ์", "ระบบมิกซ์ (เดินตามเวลา)", "ตัดสินใจสุดท้าย", "ระบบหลัก")
REL_KEYS = ("ตรง", "สวน", "ไม่ขยับ")


def _fade_m(r):
    try:
        import fadefav as _FF
        return _FF.for_record(r).get("m")
    except Exception:  # noqa
        return None


def clv_rel_stats(history):
    return q._hist_memo("blend_flow_rel", history, lambda: _clv_rel_calc(history), (BLEND_VER, 2))


def _clv_rel_calc(history):
    """ไม้ของแต่ละระบบ แยกตามราคาไหล (ราคาเปิด -> ปัจจุบัน จากรูปตอนวิเคราะห์) "ตรง/สวน/แทบไม่ขยับ" กับฝั่งที่เลือก · ผลที่ราคาตอนวิเคราะห์
    มิกซ์ = ไม้ที่บันทึกไว้ตั้งแต่ BLEND_FROM · มิกซ์ (เดินตามเวลา) = จำลองย้อนหลังแบบไม่รู้อนาคตทุกคู่ · แต่ละระบบเทียบในตลาดของตัวเอง"""
    acc = {s: {k: [] for k in REL_KEYS} for s in REL_SYS}
    mv = {s: [] for s in REL_SYS}
    since = {}
    wk = {w["id"]: w["m"] for w in walk(history)["walk"] if w.get("m")}
    for r in sorted(history, key=lambda r: str(r.get("created", ""))):
        if r.get("status") != "settled" or not r.get("score"):
            continue
        p, f = r.get("pick") or {}, r.get("features") or {}
        try:
            out = q.settle_all(r, *r["score"])
        except Exception:  # noqa
            continue
        b = p.get("blend")
        fv = q.final_apply(p.get("final"), f) if p.get("final") else None
        mk = {"ระบบหลัก": p.get("market"), "ตัดสินใจสุดท้าย": (fv or {}).get("market"),
              "ระบบมิกซ์": b.get("m") if isinstance(b, dict) and b.get("ver") == BLEND_VER and str(r.get("created", "")) >= BLEND_FROM else None,
              "ระบบมิกซ์ (เดินตามเวลา)": wk.get(r.get("id")),
              "ระบบสวนต่อ (ย้อนหลังทุกคู่)": _fade_m(r)}
        for s, m in mk.items():
            if not m or m not in _OPP:
                continue
            rel = q.flow_rel(r, m)
            if not rel:
                continue
            it = _item(r, m, out)
            if not it:
                continue
            acc[s][rel].append(it)
            since.setdefault(s, str(r.get("created", ""))[:10])
            v = q.flow_move(r, m)
            if v is not None:
                mv[s].append(v)
    res = {}
    for s in REL_SYS:
        rows = {}
        for k, its in acc[s].items():
            xs = [sum(h) / len(h) for h, _, _ in its]
            v = q._vs_noskill(its) if its else {"n": 0, "profit": 0.0, "z": 0.0}
            rows[k] = {"n": len(its), "w": sum(x > 0 for x in xs), "d": sum(x == 0 for x in xs), "l": sum(x < 0 for x in xs),
                       "profit": v["profit"], "z": v["z"]}
        res[s] = {"rows": rows, "clv": (sum(mv[s]) / len(mv[s])) if mv[s] else None, "clv_n": len(mv[s]), "since": since.get(s)}
    return res

_LOADED_AT = __import__("time").time()  # เวลาที่โหลดโมดูลนี้เสร็จ · app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

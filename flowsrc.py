"""ที่มาของการไหล + ตัวนับ "1X2 ไม่ยืนยัน → รอง" (เริ่ม 14 ธ.ค. 2026)
แฮนดิแคปขยับ (ราคาเปิด -> ตอนวิเคราะห์) แล้วดูว่า 1X2 ขยับตามไหม:
- 🟢 1X2 ขยับทางเดียวกัน = น่าจะมีข้อมูลจริง (ข่าว/ตัวเจ็บ/เงินมืออาชีพ) · ราคาย่อยข่าวไปแล้ว
- 🟡 1X2 นิ่งหรือสวน = การไหลไม่มีข้อมูลรองรับ (เงินเฉพาะตลาดแฮนดิแคป / มหาชน) -> ตัวนับแทงทีมรอง
+ จำนวนเจ้าที่ขยับทางเดียวกัน (จากราคารายเจ้า เก็บตั้งแต่ 14 ธ.ค.) + ราคาค้าง (จากตัวจับราคาหลุด)
ย้อนหลัง 1,794 คู่: 1X2 ไม่ยืนยัน -> แทงรอง 283 ไม้ +39.9 z 2.96 (ครึ่งแรก +23.1 · ครึ่งหลัง +16.8)
  เทียบแทงรองในคู่อื่น 1,511 ไม้ −32.5 · 1X2 ยืนยัน: แทงตาม/สวน ≈ เสียค่าต๋ง
  (เลือกแบบนี้หลังเห็นตาราง 12 ช่อง -> ต้องพิสูจน์ด้วยผลไปข้างหน้า)
ไม่เปลี่ยนไม้ของระบบใด · เกณฑ์ (ตั้งไว้ก่อนเห็นผลไปข้างหน้า): ครบ 150 ไม้ · กำไรบวก · z ≥ 2 (ราคาตอนวิเคราะห์)
"""
import football_quant_v58 as q

FS_VER = 3
FS_FROM = "2026-12-14 17:00"
FS_NEED, FS_Z = 150, 2.0
_UNBACKED = ("1X2 นิ่ง", "1X2 สวน")
# ตารางเก็บสถิติทุกกลุ่ม × ทุกทางแทง (ดูอย่างเดียว ไม่มีเกณฑ์ผ่าน · เพิ่ม 14 ธ.ค. 2026 ตามคำขอ "เก็บสถิติทั้งหมด")
GRID_GROUPS = (("unbacked", "🟡 1X2 ไม่ยืนยัน"), ("news", "🟢 1X2 ขยับตาม"), ("nox12", "ไหล · ไม่มี 1X2 ให้เทียบ"),
               ("nomove", "แฮนดิแคปไม่ขยับ"))
SUB_X12 = ("1X2 เห็นด้วย", "1X2 นิ่ง", "1X2 สวน")       # หมวดย่อย: สถานะ 1X2 -> ทิศที่ไหล -> ความแรง
SUB_SIDES = ("ต่อ", "รอง")
SUB_BANDS = ("เล็กน้อย", "แรง", "แรงมาก")
GRID_BETS = (("follow", "ตามการไหล"), ("fade", "สวนการไหล"), ("dog", "ทีมรอง"), ("fav", "ทีมต่อ"))


def _book_dirs(rec, lm):
    """จากราคารายเจ้า: (ขยับทางเดียวกัน, สวน, นิ่ง) ของแฮนดิแคป เทียบทิศ lm · None = ไม่มีข้อมูลรายเจ้า"""
    mt = rec.get("match") or {}
    rows = mt.get("books_c")
    if rows is None and mt.get("books"):
        rows = q.compact_books(mt)
    if not rows or lm not in ("HDP_HOME", "HDP_AWAY"):
        return None
    same = opp = flat = 0
    for row in rows:
        o, c = (row[1], row[2]) if len(row) > 2 else (None, None)
        if not o or not c:
            continue
        if abs(c[0] - o[0]) > 1e-9:
            to_home = c[0] < o[0]                          # เรตเจ้าบ้านติดลบมากขึ้น = เจ้าบ้านแข็งขึ้น
        elif c[1] < o[1] - 0.01:
            to_home = True
        elif c[2] < o[2] - 0.01:
            to_home = False
        else:
            flat += 1
            continue
        if to_home == (lm == "HDP_HOME"):
            same += 1
        else:
            opp += 1
    return (same, opp, flat) if same + opp + flat else None


def classify(rec):
    """-> {"tag": "news" | "unbacked" | None, "lm", "x12", "books", "stale", "m" (ไม้ของตัวนับ), "text"}"""
    import pricestate as PS
    f = rec.get("features") or {}
    try:
        e = (PS.classify(rec) or {}).get("HDP") or {}
    except Exception:  # noqa
        e = {}
    lm, x12 = e.get("lm"), e.get("x12")
    out = {"tag": None, "lm": lm, "x12": x12, "books": None, "stale": [], "m": None, "text": ""}
    if not lm:
        out["text"] = "แฮนดิแคปไม่ขยับจากราคาเปิด"
        return out
    side = q.SIDE_TH.get(q.side_of(f, lm) or "", "")
    if x12 is None:
        out["text"] = f"แฮนดิแคปไหลเข้า{side} · ไม่มีราคา 1X2 เปิด/ปัจจุบันให้เทียบ"
        return out
    if x12 in _UNBACKED:
        out.update(tag="unbacked", m=f.get("dog_hdp"))
        out["text"] = f"🟡 แฮนดิแคปไหลเข้า{side} แต่ {x12} · ไม่มีข้อมูลรองรับ"
    else:
        out["tag"] = "news"
        out["text"] = f"🟢 แฮนดิแคปไหลเข้า{side} และ 1X2 ขยับตาม · น่าจะมีข้อมูลจริง"
    bd = _book_dirs(rec, lm)
    if bd:
        out["books"] = bd
        out["text"] += f" · เจ้าขยับทางเดียวกัน {bd[0]}/{sum(bd)} (สวน {bd[1]} · นิ่ง {bd[2]})"
    try:
        import outlier as OL
        out["stale"] = [x for x in OL.detect(rec) if x.get("stale")]
    except Exception:  # noqa
        out["stale"] = []
    for x in out["stale"][:1]:
        out["text"] += f" · ⏳ ราคาค้างที่ {x.get('book')}"
    return out


def stats(history):
    return q._hist_memo("flowsrc_stats", history, lambda: _calc(history), FS_VER)


def _clv(r, m):
    if q.needs_alt_clv(r, m):                       # ไม้คนละตลาดกับระบบหลัก -> ราคาปิดของตลาดนั้น (clv_alt)
        if not (r.get("clv_alt") or {}).get("m"):
            return None
        a = r["clv_alt"]["m"]
        r = q.alt_view(r, a)
        if r.get("clv") is None:
            return None
    c = r.get("clv") or {}
    if c.get("clv") is None or q.clv_suspect(r):
        return None
    ln = q.clv_lean(r)
    mk = (r.get("pick") or {}).get("market")
    if not ln or ln.get("clv") is None or mk not in q._PAIR4:
        return None
    v = float(ln["clv"])
    return v if m == mk else -v if m == q._PAIR4[mk] else None


def sub_keys(rec):
    """หมวดย่อยของคู่นี้ [(1X2, ทิศ, ความแรง), (1X2, ทิศ, None)] · แฮนดิแคปไม่ขยับ -> [("ไม่ขยับ", None, None)] · ไม่มีข้อมูล -> []"""
    import pricestate as PS
    try:
        e_ = (PS.classify(rec) or {}).get("HDP") or {}
    except Exception:  # noqa
        return []
    if not e_.get("lm"):
        return [("ไม่ขยับ", None, None)]
    if not e_.get("x12"):
        return []
    x_, sd_, bd_ = e_["x12"], e_.get("side"), e_.get("band")
    return [(x_, sd_, bd_), (x_, sd_, None)]


def group_of(d):
    if d["tag"]:
        return d["tag"]
    return "nox12" if d["lm"] else "nomove"


def bet_market(d, f, bet):
    lm = d["lm"]
    if bet == "follow":
        return lm
    if bet == "fade":
        return ("HDP_AWAY" if lm == "HDP_HOME" else "HDP_HOME") if lm in ("HDP_HOME", "HDP_AWAY") else None
    return f.get("dog_hdp") if bet == "dog" else f.get("fav_hdp")


def _calc(history):
    """fwd = ผลจริงตั้งแต่ FS_FROM · walk = ย้อนหลังทุกคู่ (+ ครึ่งแรก/หลัง) · clv = CLV ตัดค่าต๋งของไม้ตัวนับ · series = กำไรสะสมย้อนหลัง"""
    import blend as B
    rs = sorted([r for r in history if r.get("status") == "settled" and r.get("score")], key=lambda r: str(r.get("created", "")))
    walk, fwd, series, cw, cf = [], [], [], [], []
    grid = {(g, b): {"walk": [], "fwd": [], "cw": [], "cf": []} for g, _ in GRID_GROUPS for b, _ in GRID_BETS}
    gser = {k: [] for k in (("unbacked", "dog"), ("news", "follow"), ("news", "fade"), ("nomove", "dog"))}
    sub = {}

    def _sub_add(key, which, it_, fwd_):
        c = sub.setdefault(key, {"follow": {"walk": [], "fwd": []}, "fade": {"walk": [], "fwd": []}})
        c[which]["walk"].append(it_)
        if fwd_:
            c[which]["fwd"].append(it_)
    import pricestate as PS
    for r in rs:
        d = classify(r)
        g = group_of(d)
        try:
            e_ = (PS.classify(r) or {}).get("HDP") or {}
        except Exception:  # noqa
            e_ = {}
        is_f = str(r.get("created", "")) >= FS_FROM
        try:
            out_ = q.settle_all(r, *r["score"])
        except Exception:  # noqa
            out_ = None
        for b, _ in GRID_BETS:
            mk = bet_market(d, r.get("features") or {}, b)
            if not mk or not out_:
                continue
            try:
                it_ = B._item(r, mk, out_)
            except Exception:  # noqa
                it_ = None
            if not it_:
                continue
            cell = grid[(g, b)]
            cell["walk"].append(it_)
            v_ = _clv(r, mk)
            if v_ is not None:
                cell["cw"].append(v_)
            if is_f:
                cell["fwd"].append(it_)
                if v_ is not None:
                    cell["cf"].append(v_)
            if (g, b) in gser:
                gser[(g, b)].append((str(r.get("created", ""))[:16], q.profit(it_[0], it_[1])))
            if d["lm"] and e_.get("x12") and b in ("follow", "fade"):
                x_, sd_, bd_ = e_["x12"], e_.get("side"), e_.get("band")
                for key in ((x_, None, None), (x_, sd_, None), (x_, sd_, bd_)):
                    _sub_add(key, b, it_, is_f)
            elif not d["lm"] and b in ("fav", "dog"):
                _sub_add(("ไม่ขยับ", None, None), "follow" if b == "fav" else "fade", it_, is_f)
        if not d["m"]:
            continue
        try:
            it = B._item(r, d["m"], q.settle_all(r, *r["score"]))
        except Exception:  # noqa
            it = None
        if not it:
            continue
        walk.append(it)
        series.append((str(r.get("created", ""))[:16], q.profit(it[0], it[1])))
        v = _clv(r, d["m"])
        if v is not None:
            cw.append(v)
        if str(r.get("created", "")) >= FS_FROM:
            fwd.append(it)
            if v is not None:
                cf.append(v)
    h = len(walk) // 2
    st_f = q._vs_noskill(fwd)
    mean = lambda xs: sum(xs) / len(xs) if xs else None
    gout = {k: {"walk": q._vs_noskill(c["walk"]), "fwd": q._vs_noskill(c["fwd"]),
                "clv_walk": (len(c["cw"]), mean(c["cw"])), "clv_fwd": (len(c["cf"]), mean(c["cf"]))} for k, c in grid.items()}
    sout = {k: {w: {"walk": q._vs_noskill(v[w]["walk"]), "fwd": q._vs_noskill(v[w]["fwd"])} for w in v} for k, v in sub.items()}
    return {"sub": sout, "grid": gout, "gseries": gser, "fwd": st_f, "walk": q._vs_noskill(walk), "h1": q._vs_noskill(walk[:h]), "h2": q._vs_noskill(walk[h:]),
            "clv_walk": (len(cw), mean(cw)), "clv_fwd": (len(cf), mean(cf)), "series": series,
            "pass": st_f["n"] >= FS_NEED and st_f["profit"] > 0 and st_f["z"] >= FS_Z}


_LOADED_AT = __import__("time").time()  # เวลาที่โหลดโมดูลนี้เสร็จ · app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

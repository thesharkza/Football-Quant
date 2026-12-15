"""ตัวแยกสถานการณ์ราคา (15 ธ.ค. 2026 · ผู้ใช้ขอ: ให้แต่ละคู่เข้าช่องระบบที่เหตุผลตรงกับราคาแบบนั้น ไม่ใช่ทุกคู่เข้าทุกระบบ)
1 คู่ = 1 ช่อง = 1 ระบบ · ช่องตัดสินตามลำดับ ①→⑤ (ช่องแรกที่เข้าเงื่อนไข) · ระบบของแต่ละช่องกำหนดจากเหตุผล ไม่ใช่ผลงาน
  ① มีเจ้าราคาหลุด (ไม่ใช่ราคาค้าง/น่าอ่านผิด)     -> ตัวจับราคาหลุด (กำไรมาจากราคา)
  ② แฮนดิแคปขยับ ไม่มี 1X2 รองรับ                 -> ทีมรองแฮนดิแคป (การไหลไม่มีข้อมูลจริง ไม่ว่าจะไหลไปทางไหน)
  ③ แฮนดิแคปขยับ มี 1X2 รองรับ                     -> ข้าม (ตลาดรู้ข้อมูลแล้ว ไม่มีช่องว่าง)
  ④ ราคานิ่ง + ระบบหลักเลือกทีมต่อ                   -> ระบบสวนต่อ (มหาชนดันราคาทีมต่อเกินจริง)
  ⑤ ราคานิ่ง อื่น ๆ                                  -> ข้าม
ย้อนหลัง 1,878 คู่ (ดูก่อนตั้งช่อง · การจับคู่ช่อง ② ตั้งหลังเห็นตาราง จึงดูดีเกินจริง):
  ① 89 คู่ ตามการไหล +12.5 · ② เข้ารอง 152 คู่ ทีมรอง +29.1 z 2.66 · ② เข้าต่อ 130 คู่ ทีมรอง +11.5
  ③ 1,389 คู่ (74%) ตาม +16.4 / สวน −49.8 / ระบบหลัก −34.3 (≈ ค่าต๋ง) · ④ 20 คู่ · ⑤ 98 คู่
เกณฑ์ (ตั้งก่อนเห็นผลไปข้างหน้า ห้ามเลื่อน): แทง 1 หน่วยที่ราคาดีที่สุด · ผ่าน = ครบจำนวนไม้ · กำไรเป็นบวก · CLV เฉลี่ยเป็นบวก
  รวมทุกช่องที่แทง 150 ไม้ · ① 100 · ② 150 · ④ 100 (เกิดน้อย) · ช่องข้ามเก็บผล "ถ้าแทง" ไว้ดูอย่างเดียว
"""
import football_quant_v58 as q

REG_VER = 1
REG_FROM = "2026-12-15 21:05"
REG_NEED = {"all": 150, "1": 100, "2": 150, "4": 100}
REGIMES = {
    "1": ("มีเจ้าราคาหลุด", "ตัวจับราคาหลุด", "กำไรมาจากราคาที่ดีกว่าตลาด ไม่ใช่การทายผล"),
    "2": ("แฮนดิแคปขยับ ไม่มี 1X2 รองรับ", "ทีมรองแฮนดิแคป", "การไหลไม่มีข้อมูลจริงรองรับ ตลาดดันราคาเกิน → ทีมรองได้เปรียบ"),
    "3": ("แฮนดิแคปขยับ มี 1X2 รองรับ", "ข้าม", "การไหลมีข้อมูลจริง ตลาดตั้งราคาถูกแล้ว ไม่มีระบบไหนได้เปรียบ"),
    "4": ("ราคานิ่ง · ระบบหลักเลือกทีมต่อ", "ระบบสวนต่อ", "ไม่มีข่าวหนุนทีมต่อ มหาชนน่าจะดันราคาทีมต่อเกินจริง → ทีมรอง"),
    "5": ("ราคานิ่ง · ไม่มีสัญญาณ", "ข้าม", "ไม่มีเหตุผลด้านราคาที่ได้เปรียบ"),
}
NUM = {"1": "①", "2": "②", "3": "③", "4": "④", "5": "⑤"}
BET = ("1", "2", "4")


def classify(rec):
    """-> {k, m (ไม้ที่แทง/None), book, price, ev, flow_m (ฝั่งที่เงินไหลเข้า), main_m}"""
    import blend as B
    import fadefav as FF
    import flowsrc as FS
    import outlier as OL
    f, p = rec.get("features") or {}, rec.get("pick") or {}
    try:
        d = FS.classify(rec)
    except Exception:  # noqa
        d = {}
    tag, lm = d.get("tag"), d.get("lm")
    pm = p.get("market") if (p.get("market") in q._PAIR4 and not p.get("skip")) else None
    out = {"k": "5", "m": None, "book": None, "price": None, "ev": None, "flow_m": lm if lm in q._PAIR4 else None, "main_m": pm}
    try:
        dl = [x for x in (OL.detect(rec) or []) if not x["stale"] and not x["suspect"]]
    except Exception:  # noqa
        dl = []
    if dl:
        o = dl[0]
        out.update(k="1", m=o["m"], book=o.get("book"), price=o.get("price"), ev=o.get("ev_best"))
        return out
    if tag == "unbacked":
        out.update(k="2", m=d.get("m") or f.get("dog_hdp"))
    elif tag == "news":
        out["k"] = "3"
    else:
        fm = (FF.for_record({"features": f, "pick": p}) or {}).get("m")
        if fm and pm and pm.startswith("HDP") and q.side_of(f, pm) == "FAV":
            out.update(k="4", m=fm)
    if out["m"]:
        b = B.best_of(f, out["m"])
        if b:
            out.update(book=b["book"], price=b["price"], ev=b["ev_best"])
        else:
            out["m"] = None                         # ไม่มีราคาให้แทง
    return out


def label(rec, c):
    if not c.get("m"):
        return "ข้าม"
    try:
        return q.pick_label(None, rec.get("features") or {}, c["m"])[1]
    except Exception:  # noqa
        return c["m"]


def stats(history):
    return q._hist_memo("regime_stats", history, lambda: _calc(history), (REG_VER, 1))


def _calc(history):
    import blend as B
    import flowsrc as FS
    rs = sorted([r for r in history if r.get("status") == "settled" and r.get("score")], key=lambda r: str(r.get("created", "")))
    keys = ["all"] + list(REGIMES) + ["3_follow", "3_main", "5_main"]
    acc = {k: {"walk": [], "fwd": [], "cw": [], "cf": []} for k in keys}
    cnt = {k: {"walk": 0, "fwd": 0} for k in REGIMES}
    series = []

    def add(k, r, m, is_f):
        try:
            it = B._item_best(r, m, q.settle_all(r, *r["score"]))
        except Exception:  # noqa
            it = None
        if not it:
            return None
        v = FS._clv(r, m)
        a = acc[k]
        a["walk"].append(it)
        if v is not None:
            a["cw"].append(v)
        if is_f:
            a["fwd"].append(it)
            if v is not None:
                a["cf"].append(v)
        return it
    for r in rs:
        is_f = str(r.get("created", "")) >= REG_FROM
        try:
            c = classify(r)
        except Exception:  # noqa
            continue
        k = c["k"]
        cnt[k]["walk"] += 1
        cnt[k]["fwd"] += is_f
        if c["m"]:
            it = add(k, r, c["m"], is_f)
            if it:
                add("all", r, c["m"], is_f)
                series.append((str(r.get("created", ""))[:16], k, q.profit(it[0], it[1])))
        elif k == "3":                              # ช่องข้าม: เก็บผล "ถ้าแทง" ไว้ดูอย่างเดียว
            if c["flow_m"]:
                add("3_follow", r, c["flow_m"], is_f)
            if c["main_m"]:
                add("3_main", r, c["main_m"], is_f)
        elif k == "5" and c["main_m"]:
            add("5_main", r, c["main_m"], is_f)

    def clv(xs):
        if not xs:
            return (0, None, None)
        m = sum(xs) / len(xs)
        sd = (sum((x - m) ** 2 for x in xs) / len(xs)) ** .5
        return (len(xs), m, m / (sd / len(xs) ** .5) if sd > 0 else None)
    by = {k: {"walk": q._vs_noskill(a["walk"]), "fwd": q._vs_noskill(a["fwd"]),
              "clv_walk": clv(a["cw"]), "clv_fwd": clv(a["cf"])} for k, a in acc.items()}
    verdict = {}
    for k, need in REG_NEED.items():
        f_, c_ = by[k]["fwd"], by[k]["clv_fwd"]
        verdict[k] = ("pending" if f_["n"] < need else
                      "pass" if (f_["profit"] > 0 and c_[1] is not None and c_[1] > 0) else "fail")
    return {"by": by, "count": cnt, "series": series, "verdict": verdict}

"""ตัวจับราคาหลุด (เริ่ม 14 ธ.ค. 2026) · เจ้าที่ให้ราคาฝั่งใดฝั่งหนึ่งดีกว่าราคายุติธรรม (ราคากลางของทุกเจ้า ตัดค่าต๋ง) ≥ 2%
ไม่ต้องทายผล: ถ้าราคากลางคือราคาที่ถูก การแทงที่ราคาที่หลุดออกมาจะได้เปรียบ

แยก 2 แบบ ด้วยทิศของราคากลาง (ราคาเปิด -> ตอนวิเคราะห์):
- 🎯 ราคาหลุด = ตลาดไม่ได้เลื่อนหนีฝั่งนั้น (เลื่อนเข้า/นิ่ง) -> นับเป็นไม้
- ⏳ ราคาค้าง = ตลาดกำลังเลื่อนหนีฝั่งนั้น แต่เจ้านั้นยังไม่ขยับตาม -> ไม่นับ
เกณฑ์ 2% เท่ากับกฎ L094 ในห้องทดลอง · ย้อนหลัง 1,794 คู่ (หลุด ≥ 2% ทั้งหมด 174 ไม้ +30.3 z +2.25):
  ตลาดเลื่อนเข้า 81 ไม้ +24.5 z +2.66 (บวกทั้งสองครึ่ง) · ตลาดเลื่อนหนี 83 ไม้ +2.2 z +0.24 · นิ่ง 10 ไม้ +3.6
  (แยกด้วยกติกาที่มีอยู่แล้ว แต่ดูผลก่อนตั้ง -> ต้องพิสูจน์ด้วยผลจริง)
CLV: วัดเทียบราคากลางของทุกเจ้าตอนปิด (clv["books"] จากรูปราคาปิด) เท่านั้น
  ราคาปิดเจ้าเดียวมักเป็นเจ้าที่หลุดเอง (แก้ราคากลับ) ทำให้ CLV ดูติดลบเกินจริง จึงไม่ใช้
"""
import statistics as _st

import football_quant_v58 as q

OUT_VER = 2
OUT_FROM = "2026-12-14 00:00"     # ผลจริงนับตั้งแต่เวลานี้
OUT_TH = 0.02                     # คุ้มกว่าราคายุติธรรม ≥ 2% = หลุด
OUT_SUSPECT = 0.06                # ≥ 6% = น่าจะอ่านผิด (ยังแสดง แต่เตือน)
OUT_NEED, OUT_Z = 150, 2.0        # เกณฑ์ที่ตั้งไว้ก่อนเห็นผล: ครบ 150 ไม้ · กำไรบวก · z ≥ 2 (ราคาที่หลุด)
MK = ("HDP_HOME", "HDP_AWAY", "OU_OVER", "OU_UNDER")


def _book_row(rec, name, m):
    """ราคาเปิด/ตอนวิเคราะห์ของเจ้านั้น ฝั่ง m จาก match["books_c"] -> (เปิด, ปัจจุบัน) หรือ None"""
    mt = rec.get("match") or {}
    rows = mt.get("books_c")
    if rows is None and mt.get("books"):                # การวิเคราะห์สด (ยังไม่บันทึก): ย่อจากราคารายเจ้าในรูป
        rows = q.compact_books(mt)
    for b in (rows or []):
        if str(b[0]).replace(" ", "") != str(name).replace(" ", ""):
            continue
        hd = m.startswith("HDP")
        o, c = (b[1], b[2]) if hd else (b[3], b[4])
        i = 1 if m in ("HDP_HOME", "OU_OVER") else 2
        return (o[i] if o else None, c[i] if c else None)
    return None


def detect(rec):
    """-> รายการฝั่งที่หลุด เรียงจากคุ้มมากไปน้อย [{m, book, price, median, ev_best, suspect, stale, flow, book_move}]"""
    import blend as B
    f = rec.get("features") or {}
    out = []
    for m in MK:
        if m.startswith("OU") and not f.get("has_ou"):
            continue
        b = B.best_of(f, m)
        if not b or b["ev_best"] < OUT_TH or b["price"] <= b["median"]:
            continue
        try:
            rel = q.flow_rel(rec, m)
        except Exception:  # noqa
            rel = None
        out.append(dict(b, m=m, suspect=b["ev_best"] >= OUT_SUSPECT, flow=rel, stale=rel == "สวน",
                        book_move=_book_row(rec, b["book"], m)))
    out.sort(key=lambda x: -x["ev_best"])
    return out


def pick(rec):
    """ไม้ของตัวจับราคาหลุด = ฝั่งที่หลุดมากที่สุดที่ไม่ใช่ราคาค้าง หรือ None"""
    return next((x for x in detect(rec) if not x["stale"]), None)


def consensus_close(rec, m):
    """ราคาปิดกลางของทุกเจ้า (จากรูปราคาปิด) ฝั่ง m -> (เรตของฝั่ง m, ค่าน้ำ m, ค่าน้ำอีกฝั่ง, จำนวนเจ้า) หรือ None
    ใช้เรตที่เจ้าส่วนใหญ่อยู่ · ต้องมีอย่างน้อย 3 เจ้าที่เรตนั้น"""
    c = rec.get("clv") or {}
    mk = (rec.get("pick") or {}).get("market") or ""
    if not c.get("books") or m[:2] != mk[:2]:
        return None
    rows = [b for b in c["books"] if len(b) == 4 and 0.5 <= b[2] <= 1.35 and 0.5 <= b[3] <= 1.35]
    if not rows:
        return None
    lines = {}
    for b in rows:
        lines.setdefault(round(b[1] * 4) / 4, []).append(b)
    L, same = max(lines.items(), key=lambda kv: len(kv[1]))
    if len(same) < 3:
        return None
    a, b_ = _st.median(x[2] for x in same), _st.median(x[3] for x in same)
    if m == "HDP_HOME":
        return L, a, b_, len(same)
    if m == "HDP_AWAY":
        return -L, b_, a, len(same)
    return (L, a, b_, len(same)) if m == "OU_OVER" else (L, b_, a, len(same))


def close_clv(rec, x):
    """CLV ของไม้ราคาหลุด: ผลตอบแทนคาดหมายที่ราคาที่หลุด ถ้าราคาปิดกลางของทุกเจ้า (ตัดค่าต๋ง) คือราคายุติธรรม -> float หรือ None"""
    cc = consensus_close(rec, x["m"])
    if not cc:
        return None
    fake = dict(rec, pick={"market": x["m"], "price_win": x["median"], "best": {"price": x["price"]}})
    try:
        r = q.clv_compute(fake, cc[0], cc[1], cc[2])
    except Exception:  # noqa
        return None
    return r["clv_best"] if r else None


def stats(history):
    return q._hist_memo("outlier_stats", history, lambda: _calc(history), OUT_VER)


def _calc(history):
    """fwd = ผลจริงตั้งแต่ OUT_FROM (ราคาหลุด) · walk = ย้อนหลังทุกคู่ แยกราคาหลุด/ราคาค้าง · ที่ราคาที่หลุด"""
    rs = sorted([r for r in history if r.get("status") == "settled" and r.get("score")], key=lambda r: str(r.get("created", "")))
    acc = {k: {"it": [], "clv": []} for k in ("fwd", "walk", "stale", "stale_fwd")}
    series = []
    for r in rs:
        f = r.get("features") or {}
        try:
            d = detect(r)
            if not d:
                continue
            out = q.settle_all(r, *r["score"])
        except Exception:  # noqa
            continue
        real = next((x for x in d if not x["stale"]), None)
        x = real or d[0]
        if x["m"] not in out:
            continue
        it = (out[x["m"]][1], x["price"], q._mk_waters(f, x["m"])[1])
        c = close_clv(r, x)
        new = str(r.get("created", "")) >= OUT_FROM
        keys = (("walk", "fwd") if real else ("stale", "stale_fwd"))
        for k in (keys if new else keys[:1]):
            acc[k]["it"].append(it)
            if c is not None:
                acc[k]["clv"].append(c)
        if real:
            series.append((str(r.get("created", ""))[:16], q.profit(it[0], it[1])))
    res = {"series": series}
    for k, v in acc.items():
        res[k] = q._vs_noskill(v["it"])
        res[k + "_clv"] = sum(v["clv"]) / len(v["clv"]) if v["clv"] else None
        res[k + "_clv_n"] = len(v["clv"])
    s = res["fwd"]
    res["pass"] = s["n"] >= OUT_NEED and s["profit"] > 0 and s["z"] >= OUT_Z
    return res


_LOADED_AT = __import__("time").time()  # เวลาที่โหลดโมดูลนี้เสร็จ · app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

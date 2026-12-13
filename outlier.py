"""ตัวจับราคาหลุด (เริ่ม 14 ธ.ค. 2026) · เจ้าที่ให้ราคาฝั่งใดฝั่งหนึ่งดีกว่าราคายุติธรรม (ราคากลางของทุกเจ้า ตัดค่าต๋ง) ≥ 2%
ไม่ต้องทายผล: ถ้าราคากลางคือราคาที่ถูก การแทงที่ราคาที่หลุดออกมาจะได้เปรียบ

เกณฑ์ 2% เท่ากับกฎ L094 ในห้องทดลอง (ตั้งไว้ก่อน ไม่ได้เลือกจากผลชุดนี้)
ย้อนหลัง 1,794 คู่: ≥ 2% = 174 ไม้ +30.3 z +2.25 ที่ราคาดีสุด แต่ไม่เพิ่มตามขนาดที่หลุด (≥ 4% ติดลบ)
และราคาปิดมักไหลหนีฝั่งที่หลุด (CLV ตัดค่าต๋ง −2.9% ถึง −5.6%): ส่วนใหญ่เป็นเจ้าที่ยังไม่ขยับตามตลาด
ไม่ใช่ตั้งราคาพลาด -> ต้องพิสูจน์ด้วยผลจริงและ CLV ก่อนเชื่อ
"""
import football_quant_v58 as q

OUT_VER = 1
OUT_FROM = "2026-12-14 00:00"     # ผลจริงนับตั้งแต่เวลานี้
OUT_TH = 0.02                     # คุ้มกว่าราคายุติธรรม ≥ 2% = ราคาหลุด
OUT_SUSPECT = 0.06                # ≥ 6% = น่าจะอ่านผิด/ราคาค้าง (ยังแสดง แต่เตือน)
OUT_NEED, OUT_Z = 150, 2.0        # เกณฑ์ที่ตั้งไว้ก่อนเห็นผล: ครบ 150 ไม้ · กำไรบวก · z ≥ 2 (ราคาที่หลุด)
MK = ("HDP_HOME", "HDP_AWAY", "OU_OVER", "OU_UNDER")


def detect(f):
    """-> รายการฝั่งที่ราคาหลุด เรียงจากคุ้มมากไปน้อย [{m, book, price, median, ev_best, ev_med, suspect}]"""
    import blend as B
    out = []
    for m in MK:
        if m.startswith("OU") and not f.get("has_ou"):
            continue
        b = B.best_of(f, m)
        if b and b["ev_best"] >= OUT_TH and b["price"] > b["median"]:
            out.append(dict(b, m=m, suspect=b["ev_best"] >= OUT_SUSPECT))
    out.sort(key=lambda x: -x["ev_best"])
    return out


def pick(f):
    """ไม้ของตัวจับราคาหลุด = ฝั่งที่หลุดมากที่สุด หรือ None"""
    d = detect(f)
    return d[0] if d else None


def stats(history):
    return q._hist_memo("outlier_stats", history, lambda: _calc(history), OUT_VER)


def _side_clv(r, m):
    if not r.get("clv") or q.clv_suspect(r):
        return None
    ln = q.clv_lean(r)
    mk = (r.get("pick") or {}).get("market")
    if not ln or ln.get("clv") is None:
        return None
    return ln["clv"] if m == mk else (-ln["clv"] if m == q._PAIR4.get(mk) else None)


def _calc(history):
    """fwd = ผลจริงตั้งแต่ OUT_FROM · walk = ย้อนหลังทุกคู่ · ทั้งคู่ที่ราคาที่หลุด · clv = CLV ตัดค่าต๋งของฝั่งที่หลุด"""
    rs = sorted([r for r in history if r.get("status") == "settled" and r.get("score")], key=lambda r: str(r.get("created", "")))
    fw, wk, series, cf, cw = [], [], [], [], []
    for r in rs:
        f = r.get("features") or {}
        try:
            b = pick(f)
            if not b:
                continue
            out = q.settle_all(r, *r["score"])
        except Exception:  # noqa
            continue
        m = b["m"]
        if m not in out:
            continue
        it = (out[m][1], b["price"], q._mk_waters(f, m)[1])
        c = _side_clv(r, m)
        wk.append(it)
        series.append((str(r.get("created", ""))[:16], q.profit(it[0], it[1])))
        if c is not None:
            cw.append(c)
        if str(r.get("created", "")) >= OUT_FROM:
            fw.append(it)
            if c is not None:
                cf.append(c)
    s = q._vs_noskill(fw)
    mean = lambda v: sum(v) / len(v) if v else None
    return {"fwd": s, "walk": q._vs_noskill(wk), "series": series,
            "clv_fwd": mean(cf), "clv_fwd_n": len(cf), "clv_walk": mean(cw), "clv_walk_n": len(cw),
            "pass": s["n"] >= OUT_NEED and s["profit"] > 0 and s["z"] >= OUT_Z}


_LOADED_AT = __import__("time").time()  # เวลาที่โหลดโมดูลนี้เสร็จ · app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

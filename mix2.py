"""ระบบมิกซ์ V2 (เริ่ม 14 ธ.ค. 2026) · รวมข้อดีของแต่ละระบบด้วยกติกาที่ตายตัว ไม่เรียนรู้/ไม่จูนตามผลล่าสุด

ข้อดีที่ยืนยันซ้ำในข้อมูล -> ใช้:
- ฝั่งรอง/ต่ำ ดีกว่า ต่อ/สูง (ทุกระบบที่กำไรเป็นรอง/ต่ำ · ห้องทดลอง L286 เอนรอง/ต่ำเสมอ)
- ตัดสินใจสุดท้าย (ดีสุด) · ระบบมิกซ์ (CLV ดีสุด) · ระบบสวนต่อ (ต่อ -> รอง) เป็นผู้โหวต
- แทงที่ราคาดีที่สุดในรูป (ลดค่าต๋งที่จ่ายได้ราว 1.7%)
ข้อเสียที่ตัดออก:
- ระบบหลักเลือกต่อ/สูงบ่อยและขาดทุน -> ใช้แค่ "ทิศ" ของมัน กลับเป็นรอง/ต่ำ (เอนรอง/ต่ำ)
- ระบบมิกซ์ไล่ผลล่าสุดจนแกว่ง -> เป็นแค่หนึ่งเสียง ไม่ใช่ผู้ตัดสิน
- เสียงที่เป็นต่อ/สูง ไม่นับ

กติกา: 4 เสียง (ตัดสินใจสุดท้าย · ระบบมิกซ์ · ระบบสวนต่อ · เอนรอง/ต่ำ) นับเฉพาะฝั่งรอง/ต่ำ
ตลาดที่ได้เสียงมากสุด และ ≥ 2 เสียง -> แทง · เสียงเท่ากัน / ไม่ถึง 2 -> ข้าม

ย้อนหลัง (ตั้งกติกาหลังเห็นข้อมูล จึงดูดีเกินจริง · ต้องพิสูจน์ด้วยผลจริง):
- 1-13 ธ.ค. (มีตัดสินใจสุดท้าย): 517 ไม้ +32.4 z +2.19 (ราคาดีสุด +41.7 z +2.35)
- ทุกคู่ 5 พ.ย.-13 ธ.ค. (3 เสียง ไม่มีตัดสินใจสุดท้าย): 1,531 ไม้ +75.9 z +3.22 · ทั้ง 4 ช่วงเวลาบวก แต่ลดลง
"""
import football_quant_v58 as q

MIX2_VER = 1
MIX2_FROM = "2026-12-14 00:00"     # ผลจริงนับตั้งแต่เวลานี้ (กติกาแช่แข็งตาม MIX2_VER)
MIX2_NEED, MIX2_Z = 150, 2.0       # เกณฑ์ที่ตั้งไว้ก่อนเห็นผล: ครบ 150 ไม้ · กำไรบวก · z ≥ 2 (ราคาดีสุด)
VOTERS = ("ตัดสินใจสุดท้าย", "ระบบมิกซ์", "ระบบสวนต่อ", "เอนรอง/ต่ำ")
_DU = ("DOG", "UNDER")


def voters(rec, mix_m=False):
    """ตลาดของผู้โหวตแต่ละตัว -> {ชื่อ: ตลาด/None} · mix_m=False = ใช้ไม้มิกซ์ที่บันทึกไว้"""
    f = rec.get("features") or {}
    ms = q.sys_markets(rec, mix_m)
    main = ms.get("main")
    lean = (q._PAIR4[main] if q.side_of(f, main) in ("FAV", "OVER") else main) if main else None
    return {"ตัดสินใจสุดท้าย": ms.get("final"), "ระบบมิกซ์": ms.get("mix"), "ระบบสวนต่อ": ms.get("fade"), "เอนรอง/ต่ำ": lean}


def decide(rec, mix_m=False):
    """-> {"ver", "m", "votes": [ชื่อ], "why"}"""
    f = rec.get("features") or {}
    vs = voters(rec, mix_m)
    cnt = {}
    for nm, m in vs.items():
        if m in q._PAIR4 and q.side_of(f, m) in _DU and all(q._mk_waters(f, m)):
            cnt.setdefault(m, []).append(nm)
    if not cnt:
        return {"ver": MIX2_VER, "m": None, "votes": [], "why": "ไม่มีเสียงฝั่งรอง/ต่ำ → ข้าม"}
    rank = sorted(cnt.items(), key=lambda kv: -len(kv[1]))
    m, who = rank[0]
    if len(rank) > 1 and len(rank[1][1]) == len(who):
        return {"ver": MIX2_VER, "m": None, "votes": [], "why": "เสียงรอง/ต่ำแตกเท่ากันสองตลาด → ข้าม"}
    if len(who) < 2:
        return {"ver": MIX2_VER, "m": None, "votes": who, "why": "เสียงรอง/ต่ำไม่ถึง 2 → ข้าม"}
    return {"ver": MIX2_VER, "m": m, "votes": who, "why": f"{len(who)} เสียงเห็นตรงกัน"}


def for_record(history, rec):
    """ไม้มิกซ์ V2 ของระเบียน: ใช้ไม้มิกซ์ที่บันทึกไว้ ถ้าไม่มี (คู่เก่า) ใช้มิกซ์แบบเดินตามเวลา (ไม่รู้อนาคต)"""
    import blend as B
    b = (rec.get("pick") or {}).get("blend")
    if isinstance(b, dict) and b.get("ver") == B.BLEND_VER and str(rec.get("created", "")) >= B.BLEND_FROM:
        return decide(rec, b.get("m"))
    wk = _walk_map(history)
    return decide(rec, wk.get(rec.get("id")))


def _walk_map(history):
    import blend as B
    history = q.full_of(history)
    return q._hist_memo("mix2_walkmap", history,
                        lambda: {w["id"]: w["m"] for w in B.walk(history)["walk"] if w.get("m")}, MIX2_VER)


def stats(history):
    return q._hist_memo("mix2_stats", history, lambda: _calc(history), MIX2_VER)


def _agg(its):
    s = q._vs_noskill([i for i in its if i])
    return s


def _calc(history):
    """fwd = ผลจริงตั้งแต่ MIX2_FROM (ราคาดีสุด/ราคากลาง) · walk = ย้อนหลังทุกคู่ · series = กำไรสะสมย้อนหลัง V2/มิกซ์/หลัก"""
    import blend as B
    rs = sorted([r for r in history if r.get("status") == "settled" and r.get("score")], key=lambda r: str(r.get("created", "")))
    wk = _walk_map(history)
    fb, fm, wb, wm, series = [], [], [], [], []
    per = [[] for _ in range(4)]
    for i, r in enumerate(rs):
        b = (r.get("pick") or {}).get("blend")
        mix_m = (b.get("m") if isinstance(b, dict) and b.get("ver") == B.BLEND_VER and str(r.get("created", "")) >= B.BLEND_FROM
                 else wk.get(r.get("id")))
        try:
            out = q.settle_all(r, *r["score"])
        except Exception:  # noqa
            continue
        d = decide(r, mix_m)
        m = d["m"]
        itm = B._item(r, m, out) if m else None
        itb = B._item_best(r, m, out) if m else None
        mi = B._item(r, mix_m, out) if mix_m else None
        mn = (r.get("pick") or {}).get("market")
        ma = B._item(r, mn, out) if mn in q._PAIR4 else None
        pf = lambda it: q.profit(it[0], it[1]) if it else 0.0
        series.append((str(r.get("created", ""))[:16], pf(itm), pf(mi), pf(ma)))   # ราคากลางทุกเส้น (เทียบกันได้)
        if itb:
            wb.append(itb)
            wm.append(itm)
            per[i * 4 // len(rs)].append(itb)
            if str(r.get("created", "")) >= MIX2_FROM:
                fb.append(itb)
                fm.append(itm)
    fw = _agg(fb)
    return {"fwd": fw, "fwd_med": _agg(fm), "walk": _agg(wb), "walk_med": _agg(wm),
            "per": [round(_agg(x)["profit"], 1) for x in per], "series": series,
            "pass": fw["n"] >= MIX2_NEED and fw["profit"] > 0 and fw["z"] >= MIX2_Z}


_LOADED_AT = __import__("time").time()  # เวลาที่โหลดโมดูลนี้เสร็จ · app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

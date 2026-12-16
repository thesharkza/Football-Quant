"""บทเรียนนัดต่อนัด (16 ธ.ค. 2026 · ผู้ใช้ขอ: เรียนรู้ทีละนัด ไม่ใช่ผลเทียบเรตที่ขึ้นลงตลอด) · ดูอย่างเดียว ไม่เปลี่ยนไม้ของระบบใด

แบบ ข · ทบทวนการตัดสินใจ (หลัก): แยก "ตัดสินใจดีไหม" ออกจาก "ผลออกมาดีไหม"
  ตัดสินใจดีไหม = ราคาปิด (CLV) ของไม้บทสรุป: ราคาปิดเข้าข้างไม้ = ได้ราคาดีกว่าตลาด (มีโชคปนน้อย)
  ผลออกมาดีไหม = ได้/เสียเทียบเรตที่แทง (มีโชคปนมาก)
  4 แบบ: ตัดสินใจถูก+ได้ · ตัดสินใจถูก แพ้เพราะโชค · ชนะเพราะโชค · ตัดสินใจพลาด  (ไม่มีราคาปิด = ตัดสินคุณภาพไม่ได้)
  บทสรุปให้ข้าม: ดูราคาปิดของไม้ระบบหลัก ถ้าราคาปิดสวนไม้นั้น = ข้ามถูก

แบบ ก · สกอร์จริงเทียบสกอร์ที่ตลาดคาด (ไม่ผูกกับเรต):
  ตลาดคาดประตูแต่ละทีมจากราคา (score_model lh/la ที่ปรับให้ตรง 1X2 + แฮนดิแคป + สูง/ต่ำ)
  พลาดประตูรวม = (ประตูจริงรวม) − (คาดรวม) · พลาดความเหนือกว่า = (เจ้าบ้าน − เยือน จริง) − (คาด)
  สะสมแยกลีก (≥ 20 นัด) หรือกลุ่มรายการ -> ตลาดประเมินพลาดไปทางไหนสม่ำเสมอไหม
  ย้อนหลัง 1,539 นัด (16 ธ.ค. 2026): ประตูรวม −0.05 (z −1.0) · ความเหนือกว่า −0.05 (z −1.2) · ทุกกลุ่ม |z| < 1.5 = ตลาดคาดสกอร์แม่น
เกณฑ์ (ตั้งก่อนเห็นผลไปข้างหน้า): ตัวชี้วัดสกอร์ในบทสรุปขึ้น "เข้าข้าง/สวน" เมื่อกลุ่มนั้นมี ≥ BIAS_N นัด และ |z| ≥ BIAS_Z
"""
import football_quant_v58 as q

REV_VER = 1
REV_FROM = "2026-12-16 12:00"
BIAS_N = 20
BIAS_Z = 2.0
LEAGUE_N = 20
QUAD = {
    "good_win": ("ตัดสินใจถูก + ได้ผล", "ราคาปิดเข้าข้างไม้ และชนะ"),
    "good_loss": ("ตัดสินใจถูก · ผลไม่ออกเพราะโชค", "ได้ราคาดีกว่าราคาปิด แต่แพ้/เจ๊า · ไม่ต้องเปลี่ยนอะไร"),
    "bad_win": ("ชนะเพราะโชค", "ราคาปิดสวนไม้ · อย่าเรียนรู้จากผลนัดนี้"),
    "bad_loss": ("ตัดสินใจพลาด", "ราคาปิดสวนไม้ และแพ้ · ดูว่าระบบไหนพาไป และราคาอ่านถูกไหม"),
    "flat": ("ราคาแทบไม่ขยับ", "ราคาปิดใกล้ราคาที่แทง · ผลนัดนี้คือโชคล้วน"),
    "none": ("ยังไม่มีราคาปิด", "ตัดสินคุณภาพการตัดสินใจไม่ได้ · ส่งรูปราคาปิดได้แม้จบเกมแล้ว"),
}
SKIPQ = {"skip_right": ("ข้ามถูก", "ราคาปิดสวนไม้ระบบหลัก (ตลาดไม่เห็นด้วย)"),
         "skip_miss": ("ข้ามแล้วพลาดราคาดี", "ราคาปิดเข้าข้างไม้ระบบหลัก"),
         "skip_flat": ("ข้าม · ราคาแทบไม่ขยับ", ""), "skip_none": ("ข้าม · ไม่มีราคาปิด", "")}


# ----------------------------------------------------------------------------- แบบ ก: สกอร์จริงเทียบตลาด
def score_resid(rec):
    """-> {"lh","la","hg","ag","dt" (พลาดประตูรวม),"ds" (พลาดความเหนือกว่า มุมเจ้าบ้าน)} หรือ None"""
    sm = (rec.get("features") or {}).get("score_model") or {}
    sc = rec.get("score")
    if not sm.get("lh") or not sc:
        return None
    try:
        hg, ag = int(sc[0]), int(sc[1])
        lh, la = float(sm["lh"]), float(sm["la"])
    except (TypeError, ValueError, IndexError):
        return None
    return {"lh": lh, "la": la, "hg": hg, "ag": ag, "dt": (hg + ag) - (lh + la), "ds": (hg - ag) - (lh - la)}


def _keys(rec):
    import blend as B
    f = rec.get("features") or {}
    lg = (rec.get("match") or {}).get("league") or f.get("league") or ""
    try:
        seg = B.seg_of(f, rec.get("pick") or {}).split("|")[-1]
    except Exception:  # noqa
        seg = "?"
    return ("lg:" + lg if lg else None), "seg:" + seg


def bias_new():
    return {}


def bias_add(acc, rec):
    x = score_resid(rec)
    if not x:
        return
    for k in _keys(rec):
        if not k:
            continue
        a = acc.setdefault(k, [0, 0.0, 0.0, 0.0, 0.0])
        a[0] += 1
        a[1] += x["dt"]
        a[2] += x["dt"] ** 2
        a[3] += x["ds"]
        a[4] += x["ds"] ** 2


def _ms(n, s, ss):
    m = s / n
    sd = max(ss / n - m * m, 1e-9) ** .5
    return m, m / (sd / n ** .5)


def bias_get(acc, rec):
    """กลุ่มที่ใช้ของคู่นี้: ลีก (≥ LEAGUE_N นัด) ไม่งั้นกลุ่มรายการ -> {"key","name","n","dt","zt","ds","zs"} หรือ None"""
    import blend as B
    lk, sk = _keys(rec)
    for k in (lk, sk):
        a = acc.get(k) if k else None
        if a and a[0] >= (LEAGUE_N if k.startswith("lg:") else BIAS_N):
            dt, zt = _ms(a[0], a[1], a[2])
            ds, zs = _ms(a[0], a[3], a[4])
            nm = k[3:] if k.startswith("lg:") else B.GROUP_TH.get(k[4:], k[4:])
            return {"key": k, "name": nm, "n": a[0], "dt": dt, "zt": zt, "ds": ds, "zs": zs}
    return None


def bias_map(history):
    return q._hist_memo("score_bias", history, lambda: _bias_calc(history), (REV_VER, 1))


def _bias_calc(history):
    acc = bias_new()
    for r in history:
        if r.get("status") == "settled":
            bias_add(acc, r)
    return acc


def score_ind(rec, m, acc):
    """ตัวชี้วัดในบทสรุป: กลุ่มของคู่นี้ สกอร์จริงพลาดจากที่ตลาดคาดไปทางเดียวกับไม้ m ไหม -> {"k": for/against/none, "txt"}"""
    if not m or acc is None:
        return {"k": "none", "txt": "ไม่มีข้อมูล"}
    b = bias_get(acc, rec)
    if not b:
        return {"k": "none", "txt": "กลุ่มของคู่นี้ยังมีนัดไม่พอ"}
    if m.startswith("OU"):
        v, z, what = b["dt"], b["zt"], "ประตูรวม"
        sg = 1 if m == "OU_OVER" else -1
    else:
        v, z, what = b["ds"], b["zs"], "เจ้าบ้านเหนือกว่า"
        sg = 1 if m == "HDP_HOME" else -1
    txt = f'{b["name"]} ({b["n"]} นัด): {what}จริงต่างจากที่ตลาดคาดเฉลี่ย {v:+.2f} ลูก (z {z:+.1f})'
    if abs(z) < BIAS_Z:
        return {"k": "none", "txt": txt + " · ไม่ต่างจากโชค = ตลาดคาดแม่น"}
    return {"k": "for" if v * sg > 0 else "against", "txt": txt}


# ----------------------------------------------------------------------------- แบบ ข: ทบทวนการตัดสินใจ
def _flat():
    return getattr(q, "CLV_LEAN_FLAT", 0.01)


def review(rec):
    """-> dict ทบทวนนัดที่จบแล้ว (หรือ None ถ้ายังไม่จบ)"""
    import flowsrc as FS
    import verdict as V
    if rec.get("status") != "settled" or not rec.get("score"):
        return None
    hg, ag = rec["score"]
    out = {"score": (hg, ag), "resid": score_resid(rec)}
    try:
        d = V.decide(rec)
    except Exception:  # noqa
        return out
    out["verdict"] = d
    try:
        res = q.settle_all(rec, hg, ag)
    except Exception:  # noqa
        res = {}
    fl = _flat()
    if d["act"] != "skip" and d["m"]:
        r_ = (res.get(d["m"]) or (None,))[0]
        v = FS._clv(rec, d["m"])
        out.update(m=d["m"], label=d["label"], r=r_, clv=v)
        if v is None:
            k = "none"
        elif abs(v) < fl:
            k = "flat"
        else:                                             # เจ๊า = ผลไม่ออก (นับเป็นฝั่ง loss)
            k = ("good_" if v > 0 else "bad_") + ("win" if (r_ or 0) > 0 else "loss")
        out["q"] = k
    else:
        pm = (rec.get("pick") or {}).get("market")
        v = FS._clv(rec, pm) if pm in q._PAIR4 else None
        out.update(m=None, main_m=pm if pm in q._PAIR4 else None, clv=v,
                   r=(res.get(pm) or (None,))[0] if pm in q._PAIR4 else None)
        out["q"] = ("skip_none" if v is None else "skip_flat" if abs(v) < fl else "skip_right" if v < 0 else "skip_miss")
    sysr = []                                            # ระบบที่เสนอไม้: ผล + ราคาปิด
    seen = set()
    for s in d.get("sources") or []:
        if not s.get("m") or s["name"] in seen:
            continue
        seen.add(s["name"])
        sysr.append({"name": s["name"], "m": s["m"], "r": (res.get(s["m"]) or (None,))[0], "clv": FS._clv(rec, s["m"])})
    out["systems"] = sysr
    out["checks"] = list(d.get("checks") or [])
    sus = q.clv_suspect(rec) if rec.get("clv") else None
    if sus:
        out["checks"].append(f"ราคาปิดน่าสงสัย: {sus}")
    return out


def stats(history):
    return q._hist_memo("review_stats", history, lambda: _calc(history), (REV_VER, 1))


def _calc(history):
    rs = sorted([r for r in history if r.get("status") == "settled" and r.get("score")], key=lambda r: str(r.get("created", "")))
    cnt = {k: {"walk": 0, "fwd": 0} for k in list(QUAD) + list(SKIPQ)}
    last = []
    for r in rs:
        try:
            x = review(r)
        except Exception:  # noqa
            continue
        if not x or "q" not in x:
            continue
        is_f = str(r.get("created", "")) >= REV_FROM
        cnt[x["q"]]["walk"] += 1
        cnt[x["q"]]["fwd"] += is_f
        last.append((r, x))
    acc = _bias_calc(history)
    import blend as B
    segs = []
    for k, a in acc.items():
        if (k.startswith("seg:") and a[0] >= BIAS_N) or (k.startswith("lg:") and a[0] >= LEAGUE_N):
            dt, zt = _ms(a[0], a[1], a[2])
            ds, zs = _ms(a[0], a[3], a[4])
            segs.append({"key": k, "name": k[3:] if k.startswith("lg:") else B.GROUP_TH.get(k[4:], k[4:]),
                         "n": a[0], "dt": dt, "zt": zt, "ds": ds, "zs": zs})
    segs.sort(key=lambda s: (not s["key"].startswith("seg:"), -max(abs(s["zt"]), abs(s["zs"]))))
    return {"count": cnt, "last": [(r["id"], r["features"]["home"], r["features"]["away"], x) for r, x in last[-15:]][::-1],
            "segs": segs}


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

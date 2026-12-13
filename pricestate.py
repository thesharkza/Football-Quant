"""แผนที่สถานะราคา (เริ่ม 7 ธ.ค. 2026) · ชั้น 3-4 ของสายพานราคา
ทุกคู่ถูกจัดเข้า "สถานะราคา" อัตโนมัติ แยกแฮนดิแคป / สูงต่ำ แล้วนับผลจริงของแต่ละฝั่งและแต่ละระบบในแต่ละสถานะ
- ช่วงแรก = ราคาเปิด -> ราคาตอนวิเคราะห์ (CLV อัตโนมัติ, ทุกคู่ที่มีราคาเปิด)
- ช่วงท้าย = ราคาตอนวิเคราะห์ -> ราคาปิดที่กรอก (เฉพาะตลาดของระบบหลัก และราคาปิดไม่น่าสงสัย)
- ป้ายย่อย: วิธีขยับ (ค่าน้ำ / เรต / เรตกับค่าน้ำสวนกัน) และ 1X2 เห็นด้วยไหม (แฮนดิแคป)
ไม่มีผลต่อการตัดสินใจของระบบใด · ทุกตารางเป็นผลย้อนหลังทั้งหมด + แยกนับผลไปข้างหน้าตั้งแต่ PS_FROM
"""
import math
import football_quant_v58 as q

PS_VER = 1
PS_FROM = "2026-12-07 15:00"           # ผลไปข้างหน้า (สถานะกำหนดตายตัวแล้วตั้งแต่เวลานี้)
X12_FLAT = 0.005                       # ความน่าจะเป็น 1X2 ของทีมต่อขยับน้อยกว่า 0.5 จุด = นิ่ง

SIDE_NM = {"FAV": "ต่อ", "DOG": "รอง", "OVER": "สูง", "UNDER": "ต่ำ"}
MKT_NM = {"HDP": "แฮนดิแคป", "OU": "สูง/ต่ำ"}
SYS = ("ระบบหลัก", "ระบบมิกซ์", "ตัดสินใจสุดท้าย", "ระบบสวนต่อ")


def _band(v):
    v = abs(v)
    if v < q.CLV_LEAN_FLAT:
        return None
    return "เล็กน้อย" if v < 0.03 else "แรง" if v < 0.10 else "แรงมาก"


def _side(f, m):
    return SIDE_NM.get(q.side_of(f, m) or "", "")


def _ab(f, k):
    """ตลาด (ฝั่ง A, ฝั่ง B) ของแต่ละหมวด: แฮนดิแคป = (ต่อ, รอง) · สูงต่ำ = (สูง, ต่ำ)"""
    if k == "HDP":
        return f.get("fav_hdp"), f.get("dog_hdp")
    return "OU_OVER", "OU_UNDER"


def _move_type(rec, k, lm):
    """ค่าน้ำ / เรต / สวนกัน (เรตขยับไปทางหนึ่ง แต่รวมแล้วไหลอีกทาง)"""
    blk = (rec.get("match") or {}).get("hdp" if k == "HDP" else "ou") or {}
    try:
        lo, lc = float(blk["open"]["line"]), float(blk["current"]["line"])
    except Exception:  # noqa
        return None
    if abs(lo - lc) < 1e-9:
        return "ค่าน้ำ"
    if k == "HDP":
        line_m = "HDP_HOME" if lc < lo else "HDP_AWAY"          # เรตเจ้าบ้านติดลบมากขึ้น = เจ้าบ้านแข็งขึ้น
    else:
        line_m = "OU_OVER" if lc > lo else "OU_UNDER"
    return "เรต" if line_m == lm else "สวนกัน"


def _x12_tag(rec, f, lm):
    x = (rec.get("match") or {}).get("x12") or {}
    try:
        po, pc = q.implied(x["open"]), q.implied(x["current"])
    except Exception:  # noqa
        return None
    i = 0 if f.get("fav") == "home" else 2
    d = pc[i] - po[i]
    if abs(d) < X12_FLAT:
        return "1X2 นิ่ง"
    to_fav = d > 0
    return "1X2 เห็นด้วย" if to_fav == (q.side_of(f, lm) == "FAV") else "1X2 สวน"


def classify(rec):
    """-> {"HDP": {...}, "OU": {...}} · แต่ละหมวด: early (ป้าย), side (ฝั่งที่ไหลเข้า), band, mtype, x12, late (ถ้ามีราคาปิดในตลาดนี้)"""
    f = rec.get("features") or {}
    try:
        fl = q.flow_lean(rec)
    except Exception:  # noqa
        fl = {}
    out = {}
    for k in ("HDP", "OU"):
        x = fl.get(k)
        if not x:
            continue
        lm = x["market"]
        if not lm:
            out[k] = {"early": "นิ่ง", "side": None, "lm": None, "band": None, "mtype": None, "x12": None, "late": None}
        else:
            sd = _side(f, lm)
            b = _band(x["move"])
            out[k] = {"early": f"เข้า{sd} · {b}", "side": sd, "lm": lm, "band": b,
                      "mtype": _move_type(rec, k, lm), "x12": _x12_tag(rec, f, lm) if k == "HDP" else None, "late": None}
    # ช่วงท้าย: ราคาปิดที่กรอก (ตลาดของระบบหลัก)
    p, c = rec.get("pick") or {}, rec.get("clv") or {}
    mk = p.get("market", "")
    if c.get("clv") is not None and mk in q._PAIR4 and not q.clv_suspect(rec):
        k = "HDP" if mk.startswith("HDP") else "OU"
        try:
            ln = q.clv_lean(rec)
        except Exception:  # noqa
            ln = None
        if ln and k in out:
            e = out[k]
            if not ln["market"]:
                tag = "ช่วงท้ายนิ่ง"
            else:
                ls = _side(f, ln["market"])
                st = "แรง" if abs(ln["clv"]) >= q.CLV_LEAN_STRONG else "เล็กน้อย"
                if not e["lm"]:
                    tag = f"ท้ายเข้า{ls} · {st}"
                elif ln["market"] == e["lm"]:
                    tag = f"ไหลต่อ · {st}"
                else:
                    tag = f"กลับทิศ · {st}"
            e["late"] = {"tag": tag, "lm": ln["market"]}
    return out


def _acc():
    return {"n": 0, "w": 0, "d": 0, "l": 0, "profit": 0.0, "exp": 0.0, "var": 0.0, "fn": 0, "fp": 0.0}


def _add(a, hv, w, wo, fwd):
    p = q._devig_p(w, wo)
    r = sum(hv) / len(hv)
    a["n"] += 1
    a["w"] += r > 0
    a["d"] += r == 0
    a["l"] += r < 0
    pr = q.profit(hv, w)
    a["profit"] += pr
    e_ = p * w - (1 - p)
    a["exp"] += e_
    a["var"] += p * w * w + (1 - p) - e_ * e_
    if fwd:
        a["fn"] += 1
        a["fp"] += pr


def _fin(a):
    z = (a["profit"] - a["exp"]) / math.sqrt(a["var"]) if a["var"] > 0 else 0.0
    return {"n": a["n"], "w": a["w"], "d": a["d"], "l": a["l"], "profit": a["profit"], "z": z, "fn": a["fn"], "fp": a["fp"]}


def _sys_markets(rec):
    f, p = rec.get("features") or {}, rec.get("pick") or {}
    out = {}
    if p.get("market") in q._PAIR4 and not p.get("skip"):
        out["ระบบหลัก"] = p["market"]
    bl = p.get("blend")
    if isinstance(bl, dict) and bl.get("m"):
        out["ระบบมิกซ์"] = bl["m"]
    try:
        fv = q.final_apply(p.get("final"), f) if p.get("final") else None
    except Exception:  # noqa
        fv = None
    if (fv or {}).get("market"):
        out["ตัดสินใจสุดท้าย"] = fv["market"]
    try:
        import fadefav as FF
        fm = FF.for_record(rec).get("m")
    except Exception:  # noqa
        fm = None
    if fm:
        out["ระบบสวนต่อ"] = fm
    return out


def stats(history):
    return q._hist_memo("pricestate_stats", history, lambda: _calc(history), PS_VER)


def _calc(history):
    """ตาราง: early / mtype / x12 (ราคาตอนวิเคราะห์) และ late (แทงที่ราคาปิด)
    แต่ละแถว = สถานะ · คอลัมน์ = แทงฝั่ง A, ฝั่ง B, และแต่ละระบบ (เฉพาะไม้ที่ระบบนั้นเลือกในตลาดนี้)"""
    T = {"early": {}, "mtype": {}, "x12": {}, "late": {}}
    cnt = {"matches": 0, "fwd": 0, "late": 0}
    for r in history:
        if r.get("status") != "settled" or not r.get("score"):
            continue
        f = r.get("features") or {}
        try:
            out = q.settle_all(r, *r["score"])
            cl = classify(r)
        except Exception:  # noqa
            continue
        if not cl:
            continue
        fwd = str(r.get("created", "")) >= PS_FROM
        cnt["matches"] += 1
        cnt["fwd"] += fwd
        sysm = _sys_markets(r)
        for k, e in cl.items():
            A, B = _ab(f, k)
            keys = [("early", (k, e["early"]))]
            if e["mtype"]:
                keys.append(("mtype", (k, f"เข้า{e['side']} · {e['mtype']}")))
            if e["x12"]:
                keys.append(("x12", (k, f"เข้า{e['side']} · {e['x12']}")))
            for tb, key in keys:
                row = T[tb].setdefault(key, {})
                for col, m in (("A", A), ("B", B)):
                    w, wo = q._mk_waters(f, m)
                    if m in out and w and wo:
                        _add(row.setdefault(col, _acc()), out[m][1], w, wo, fwd)
                for s_, m in sysm.items():
                    if m in (A, B) and m in out:
                        w, wo = q._mk_waters(f, m)
                        if w and wo:
                            _add(row.setdefault(s_, _acc()), out[m][1], w, wo, fwd)
            # ช่วงท้าย: แทงที่ราคาปิด (เรต/ค่าน้ำปิดที่กรอก)
            if e["late"]:
                c, mk = r["clv"], r["pick"]["market"]
                hg, ag = r["score"]
                L = float(c["line"])
                if mk.startswith("HDP"):
                    hl = L if mk == "HDP_HOME" else -L
                    hv = {mk: q.halves_hdp("home" if mk == "HDP_HOME" else "away", hl, hg, ag),
                          q._PAIR4[mk]: q.halves_hdp("away" if mk == "HDP_HOME" else "home", hl, hg, ag)}
                else:
                    hv = {mk: q.halves_ou("over" if mk == "OU_OVER" else "under", L, hg, ag),
                          q._PAIR4[mk]: q.halves_ou("under" if mk == "OU_OVER" else "over", L, hg, ag)}
                wt = {mk: float(c["w_mine"]), q._PAIR4[mk]: float(c["w_other"])}
                cnt["late"] += 1
                pre = f"แรกเข้า{e['side']}" if e["side"] else "แรกนิ่ง"
                row = T["late"].setdefault((k, f"{pre} → {e['late']['tag']}"), {})
                for col, m in (("A", A), ("B", B)):
                    if m in hv:
                        _add(row.setdefault(col, _acc()), hv[m], wt[m], wt[q._PAIR4[m]], fwd)
    res = {}
    for tb, rows in T.items():
        res[tb] = {key: {col: _fin(a) for col, a in cols.items()} for key, cols in rows.items()}
    return {"tables": res, **cnt}


_BAND_ORD = {"นิ่ง": 0, "เล็กน้อย": 1, "แรง": 2, "แรงมาก": 3}


def sort_key(label):
    """เรียงแถว: ฝั่ง แล้วความแรง"""
    s = str(label)
    b = next((v for k_, v in _BAND_ORD.items() if s.endswith(k_)), 9)
    return (s.split(" · ")[0], b, s)


def now_state(rec):
    """ข้อความสถานะราคาของคู่นี้ (ใช้บนการ์ดวิเคราะห์) -> [str]"""
    out = []
    for k, e in classify(rec).items():
        t = f"{MKT_NM[k]}: {e['early']}"
        tags = [x for x in (e.get("mtype"), e.get("x12")) if x]
        if tags:
            t += f" ({' · '.join(tags)})"
        if e.get("late"):
            t += f" → ช่วงท้าย {e['late']['tag']}"
        out.append(t)
    return out

_LOADED_AT = __import__("time").time()  # เวลาที่โหลดโมดูลนี้เสร็จ · app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

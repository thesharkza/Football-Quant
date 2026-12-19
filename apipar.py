"""วิเคราะห์คู่ขนานด้วยราคาจาก API (เริ่ม 18 ธ.ค. 2026 · ผู้ใช้สั่ง "ใช้ราคาจาก API เป็นการเก็บข้อมูลใหม่ และเก็บแบบเดิมไว้")
ผู้ใช้ยังส่งรูปเหมือนเดิม (ระเบียนหลักไม่เปลี่ยน) · ทุกคู่ที่วิเคราะห์ตั้งแต่ PAR_FROM และมีราคา API ตอนวิเคราะห์ (rec["api_ana"])
-> ระบบวิเคราะห์ซ้ำทั้งชุด (validate_match + analyze_match + บทสรุป) โดยใช้ข้อมูลอื่นของการ์ดเดิม (ทีม บริบท ฟอร์ม ข่าว)
   แต่ราคาทุกตลาด (แฮนดิแคป สูงต่ำ 1X2 รายเจ้า เปิด/ปัจจุบัน) มาจาก API แทนรูป
-> เก็บใน rec["api_par"] (ชุดข้อมูลใหม่ ไม่ปนกับระบบเดิม · ไม่เปลี่ยนไม้ของการ์ด)
เทียบสองแบบด้วยราคาปิดชุดเดียวกัน (ราคาปิดจาก API: rec["api_odds"]) และผลจริงชุดเดียวกัน
เกณฑ์ (เขียนไว้ก่อนเริ่มนับ 18 ธ.ค. 2026 ห้ามขยับ): ครบ PAR_NEED คู่ที่จบแล้วและมีทั้งสองแบบ
  ① บทสรุปตัดสินเหมือนกัน (แทง/ข้าม/ตรวจ และไม้เดียวกัน) ≥ PAR_SAME
  ② CLV เฉลี่ยของไม้ "แทง" แบบ API ≥ CLV เฉลี่ยของแบบรูป − PAR_CLV_GAP (วัดกับราคาปิด API ชุดเดียวกัน)
  ผ่านทั้งสองข้อ = วิเคราะห์ด้วยราคา API แทนรูปได้โดยไม่เสียคุณภาพ"""

import copy
import statistics as _st

import football_quant_v58 as q

PAR_VER = 1
PAR_FROM = "2026-12-18 00:00"
PAR_NEED = 60
PAR_SAME = 0.80
PAR_CLV_GAP = 0.005
PAR_MAX_RUN = 4          # วิเคราะห์ใหม่ไม่เกินกี่คู่ต่อการเปิดแอปหนึ่งครั้ง (กันหน้าโหลดช้า)
PRICE_KEYS = ("books", "books_c", "hdp", "ou", "x12", "best_price", "hdp_agree", "water_chg", "n_books", "critical",
              "warnings", "_need_research")
KEEP_M = ("hdp", "ou", "x12", "best_price", "hdp_agree", "water_chg", "n_books", "critical", "books_c")


def _book_name(cid):
    try:
        import apiodds as AO
        return AO.book_label(cid)
    except Exception:  # noqa
        return f"API-{cid}"


def books_from_snap(snap):
    """snapshot ของ API {"hdp"/"ou": [[รหัส, เรตเปิด, a, b, เรตล่าสุด, a, b]], "x12": [[รหัส, เปิด H D A, ล่าสุด H D A]]}
    -> m["books"] รูปแบบเดียวกับที่อ่านจากรูป (เรตแฮนดิแคปมุมเจ้าบ้าน ลบ = เจ้าบ้านต่อ · apiodds.parse กลับเครื่องหมายแล้ว)"""
    by = {}
    for kind, f1, f2 in (("hdp", "home_water", "away_water"), ("ou", "over", "under")):
        for r in (snap or {}).get(kind) or []:
            b = by.setdefault(str(r[0]), {"name": _book_name(r[0])})
            b[kind] = {"open": {"line": r[1], f1: r[2], f2: r[3]}, "current": {"line": r[4], f1: r[5], f2: r[6]}}
    for r in (snap or {}).get("x12") or []:
        if len(r) >= 7:
            b = by.setdefault(str(r[0]), {"name": _book_name(r[0])})
            b["x12"] = {"open": [r[1], r[2], r[3]], "current": [r[4], r[5], r[6]]}
    return list(by.values())


def build_m(rec, snap):
    """การ์ดเดิม (ทีม บริบท ฟอร์ม ข่าว) + ราคาจาก API -> m สำหรับ validate_match/analyze_match"""
    m = copy.deepcopy(rec.get("match") or {})
    for k in PRICE_KEYS:
        m.pop(k, None)
    m["books"] = books_from_snap(snap)
    if not (snap or {}).get("x12"):                    # ราคาตอนวิเคราะห์ที่เก็บก่อน 18 ธ.ค. ยังไม่มี 1X2 -> ใช้ 1X2 จากรูป (ระบุไว้ใน x12_img)
        x = (rec.get("match") or {}).get("x12")
        if x:
            m["x12"] = copy.deepcopy(x)
            m["_x12_img"] = True
    m["id"] = rec.get("id")
    if m.get("home"):
        m["ah_left_team"] = m["home"]                  # เรตจาก API เป็นมุมเจ้าบ้านอยู่แล้ว
    return m


def analyze(store, rec, snap):
    """-> dict สำหรับ rec["api_par"] · ข้อมูลไม่ครบ -> {"err": ...}"""
    base = {"ver": PAR_VER, "at": q.now_th("%Y-%m-%d %H:%M"), "snap_at": (rec.get("api_ana") or {}).get("at")}
    m = build_m(rec, snap)
    if m.pop("_x12_img", False):
        base["x12_img"] = True
    if len(m["books"]) < 2:
        return dict(base, err="ราคา API มีน้อยกว่า 2 เจ้า")
    try:
        m, warns = q.validate_match(m)
        f, _, pick = q.analyze_match(m, store)
    except (ValueError, KeyError, TypeError) as e:
        return dict(base, err=f"วิเคราะห์ด้วยราคา API ไม่ได้: {str(e)[:160]}")
    m["books_c"] = q.compact_books(m)
    crit = ["ร้ายแรง: " + x for x in (m.get("critical") or [])]
    out = dict(base, f=f, pick=pick, m={k: m.get(k) for k in KEEP_M}, warns=(crit + list(warns))[:12])
    try:
        import verdict as V
        d = V.decide(view(rec, out))
        out["vd"] = {k: d.get(k) for k in ("act", "m", "label", "book", "price", "ev", "conf")}
    except Exception as e:  # noqa
        out["vd"] = {"act": None, "err": f"{type(e).__name__}"}
    return out


def view(rec, par=None):
    """ระเบียนแบบ API (ใช้กับ verdict/settle) · ข้อมูลอื่นจากระเบียนเดิม ราคา/ไม้/คุณลักษณะจากแบบ API"""
    par = par or rec.get("api_par") or {}
    v = {k: rec.get(k) for k in ("id", "created", "status", "score", "ls", "api_odds", "api_ana")}
    v["features"], v["pick"] = par.get("f") or {}, par.get("pick") or {}
    v["match"] = dict({k: x for k, x in (rec.get("match") or {}).items() if k not in PRICE_KEYS}, **(par.get("m") or {}))
    v["warns"] = par.get("warns") or []
    return v


def due(rec):
    return (rec.get("api_ana") and not rec.get("api_par") and str(rec.get("created") or "") >= PAR_FROM
            and rec.get("status") == "pending" and rec.get("src") != "api")      # วิเคราะห์จาก API อยู่แล้ว ไม่ต้องทำคู่ขนาน


def run_due(store):
    """เรียกจาก apiodds.apply: วิเคราะห์คู่ขนานให้ระเบียนที่มีราคา API ตอนวิเคราะห์แล้ว -> จำนวนที่ทำรอบนี้ (ไม่ save)"""
    n = 0
    for rec in store.history:
        if n >= PAR_MAX_RUN:
            break
        if not due(rec):
            continue
        try:
            rec["api_par"] = analyze(store, rec, (rec.get("api_ana") or {}).get("snap") or {})
        except Exception as e:  # noqa
            rec["api_par"] = {"ver": PAR_VER, "at": q.now_th("%Y-%m-%d %H:%M"), "err": f"{type(e).__name__}: {str(e)[:120]}"}
        n += 1
    return n


# ---------------------------------------------------------------- เทียบแบบรูป vs แบบ API
def _close_fair(rec, kind, line):
    """ราคาปิดจาก API (ค่ากลางที่เรต line) -> โอกาสยุติธรรมฝั่ง a (เจ้าบ้าน/สูง) หรือ None ถ้าเรตปิดไม่ใช่ line"""
    import apiscan as SC
    rows = ((rec.get("api_odds") or {}).get("snap") or {}).get(kind) or []
    if not rows:
        return None, None
    L = SC._mode_line(rows)
    if L is None:
        return None, None
    if abs(L - line) > 1e-9:
        return None, L
    fr = SC._fair(rows, L)
    return (fr[0] if fr and fr[3] >= 2 else None), L


def bet_clv(v, d):
    """ไม้ของบทสรุป (d) ในระเบียนแบบ v -> CLV เทียบราคาปิด API ที่เรตเดียวกัน หรือ None"""
    m, price = d.get("m"), d.get("price")
    f = v.get("features") or {}
    if not m or price is None:
        return None
    if m.startswith("HDP_"):
        L = f.get("line_c")
        if L is None:
            return None
        p, _ = _close_fair(v, "hdp", L)
        p = None if p is None else (p if m == "HDP_HOME" else 1 - p)
    elif m.startswith("OU_"):
        L = f.get("ou_c")
        if L is None:
            return None
        p, _ = _close_fair(v, "ou", L)
        p = None if p is None else (p if m == "OU_OVER" else 1 - p)
    else:
        return None
    return None if p is None else (1 + float(price)) * p - 1


def _bet_profit(v, d):
    import blend as B
    if not d.get("m") or not v.get("score"):
        return None
    try:
        out = q.settle_all(v, *v["score"])
        it = B._item_best(v, d["m"], out)
    except Exception:  # noqa
        return None
    return None if not it else q.profit(it[0], d["price"] if d.get("price") is not None else it[1])


def pairs(history):
    """คู่ที่จบแล้วและมีทั้งสองแบบ -> [{rec, img, api, same, clv_i, clv_a, pf_i, pf_a}]"""
    import verdict as V
    out = []
    for r in history:
        par = r.get("api_par") or {}
        if not par.get("vd") or par.get("err") or str(r.get("created") or "") < PAR_FROM or r.get("src") == "api":
            continue
        if r.get("status") != "settled" or not r.get("score"):
            continue
        try:
            di = V.decide(r)
        except Exception:  # noqa
            continue
        va = view(r)
        da = par["vd"]
        same = di.get("act") == da.get("act") and (di.get("act") != "bet" or di.get("m") == da.get("m"))
        out.append({"rec": r, "img": di, "api": da, "same": same,
                    "clv_i": bet_clv(r, di) if di.get("act") == "bet" else None,
                    "clv_a": bet_clv(va, da) if da.get("act") == "bet" else None,
                    "pf_i": _bet_profit(r, di) if di.get("act") == "bet" else None,
                    "pf_a": _bet_profit(va, da) if da.get("act") == "bet" else None})
    return out


def stats(history):
    return q._hist_memo("apipar_stats", history, lambda: _calc(history), (PAR_VER, 1))


def _calc(history):
    ps = pairs(history)
    pend = sum(1 for r in history if (r.get("api_par") or {}).get("vd") and r.get("status") != "settled")
    errs = sum(1 for r in history if (r.get("api_par") or {}).get("err"))

    def agg(k_clv, k_pf, side):
        c = [x[k_clv] for x in ps if x[k_clv] is not None]
        pf = [x[k_pf] for x in ps if x[k_pf] is not None]
        nb = sum(1 for x in ps if x[side].get("act") == "bet")
        return {"bets": nb, "clv_n": len(c), "clv": (sum(c) / len(c)) if c else None,
                "pf_n": len(pf), "profit": sum(pf), "med_clv": _st.median(c) if c else None}
    n = len(ps)
    same = sum(x["same"] for x in ps)
    img, api = agg("clv_i", "pf_i", "img"), agg("clv_a", "pf_a", "api")
    ok1 = n and same / n >= PAR_SAME
    ok2 = img["clv"] is not None and api["clv"] is not None and api["clv"] >= img["clv"] - PAR_CLV_GAP
    verdict = "pending" if n < PAR_NEED else ("pass" if ok1 and ok2 else "fail")
    return {"n": n, "same": same, "img": img, "api": api, "pending": pend, "errs": errs, "verdict": verdict}


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

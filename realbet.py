"""💵 ขั้นตัดสินใจไม้จริง (30 ธ.ค. 2026 เจ้าของสั่ง "เริ่มทำขั้นตัดสินใจสำหรับ ④ เลยครับ")
· ใช้เฉพาะระบบที่ผ่านเกณฑ์ที่ลงทะเบียนไว้ และยังไม่โดนด่านระยะยาว ⛔ (gate.long_term) · ตอนนี้มี ④ ระบบเดียว
· ขนาดเงิน (เจ้าของเลือก): ¼ Kelly เพดาน 2% ของทุน · Kelly = ได้เปรียบเทียบ Pinnacle ÷ น้ำ (ev / w)
  เช่น ได้เปรียบ 4% น้ำ 0.90 -> Kelly 4.4% -> ¼ = 1.1% ของทุน
· ทุน (บาท) กรอกในตั้งค่า Telegram -> state["bankroll"] · ไม่กรอก = แสดงเฉพาะ %
· ไม้ ④ เลือกเจ้าที่ได้เปรียบสูงสุดของคู่นั้นอยู่แล้ว (apiscan.find4 เรียงตาม ev)
· แสดงผล/ส่งข้อความเท่านั้น ไม่เปลี่ยนกฎหรือการนับของระบบใด"""
from pmark import pm as _pm
import json
import os

RB_KELLY = 0.25
RB_CAP = 0.02
RB_ROUND = 10          # ปัดเงินเป็นหลักสิบบาท
LIVE = {}              # {"ok", "why", "bank"} (ตั้งใน load จาก state.json)
_AT = [None]


def live4(state):
    """④ ใช้เป็นไม้จริงได้ไหม -> (ok, เหตุผล)"""
    import apiscan as SC
    import gate as G
    r = SC.stats((state or {}).get("api_scan") or [])
    if not str(r.get("verdict") or "").startswith("ผ่าน"):
        return False, f'④ ยังไม่ผ่านเกณฑ์ ({r.get("n") or 0}/{SC.AS_NEED})'
    lt = G.long_term(r["rows"], SC.AS_NEED)
    if lt and lt["st"] == "stop":
        return False, f'④ โดนด่านระยะยาว ⛔ (หลังผ่าน {lt["n"]} ไม้ ROI {lt["roi"]:+.1%})'
    return True, "④ ผ่านเกณฑ์ CLV" + (f' · หลังผ่าน {lt["n"]} ไม้ {_pm(lt["profit"], 1)} หน่วย' if lt and lt["n"] else "")


def bank_of(state):
    try:
        b = float((state or {}).get("bankroll") or 0)
        return b if b > 0 else None
    except (TypeError, ValueError):
        return None


def stake(f, bank=None):
    """ไม้ ④ -> {"kelly", "frac", "baht"} หรือ None"""
    ev, w = f.get("ev"), f.get("w")
    if ev is None or not w or w <= 0 or ev <= 0:
        return None
    k = ev / w
    fr = min(RB_KELLY * k, RB_CAP)
    baht = int(round(bank * fr / RB_ROUND) * RB_ROUND) if bank else None
    return {"kelly": k, "frac": fr, "baht": baht}


def text(f, bank=None):
    s = stake(f, bank)
    if not s:
        return ""
    return (f'💰 เงินแนะนำ {s["frac"]:.1%} ของทุน' + (f' ≈ {s["baht"]:,} บาท' if s["baht"] else "")
            + f' (¼ Kelly เพดาน {RB_CAP:.0%})')


def load(data_dir):
    """อ่าน state.json เมื่อไฟล์เปลี่ยน -> LIVE (ใช้ในเธรด apiodds/telebot)"""
    p = os.path.join(data_dir, "state.json")
    try:
        mt = os.path.getmtime(p)
        if _AT[0] == mt:
            return LIVE
        with open(p, "r", encoding="utf-8") as fh:
            stt = json.load(fh)
        ok, why = live4(stt)
        LIVE.clear()
        LIVE.update(ok=ok, why=why, bank=bank_of(stt), books=books_of(stt))
        _AT[0] = mt
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        pass
    return LIVE


# ---- 🏦 เจ้าที่แทงได้จริง + 📝 บันทึกไม้ที่แทงจริง (2 ม.ค. 2027 เจ้าของสั่ง "ทำทั้ง 3 ข้อเลยครับ")
# · state["my_books"] = [รหัสเจ้า] ที่เจ้าของมีบัญชี · ไม่มีค่า/ว่าง = ทุกเจ้า · ใช้กรองการแจ้ง ④ ใน Telegram และขาสเตปเท่านั้น
#   (ระบบยังเจอ/นับทุกเจ้าเหมือนเดิม · ④ เลือกเจ้าที่ได้เปรียบสูงสุดของคู่ ถ้าเจ้านั้นแทงไม่ได้ คู่นั้นจึงไม่ถูกแจ้ง)
# · state["real_bets"] = ไม้ที่เจ้าของกดว่าแทงแล้ว พร้อมน้ำที่ได้จริง/เงิน -> วัดว่าน้ำจริงต่ำกว่าน้ำที่ระบบเจอแค่ไหน · แสดงผลเท่านั้น
REAL_SYS = (("④", "scan", "api_scan"), ("④h", "scan_h", "api_scan_h"), ("④x", "scan_x", "api_scan_x"), ("④o", "scan_o", "api_scan_o"))
REAL_KEEP = 500


def books_of(state):
    """เจ้าที่แทงได้ -> set ของรหัส หรือ None (= ทุกเจ้า)"""
    v = (state or {}).get("my_books")
    return {str(x) for x in v} if v else None


def book_ok(cid, books):
    return books is None or str(cid) in books


def _counted(nm, f):
    import apiscan as SC
    return {"④": SC.counted, "④h": SC.counted_h, "④x": SC.counted_x, "④o": SC.counted_o}[nm](f)


def fkey(f):
    return f'{f["mid"]}:{f["kind"]}:{f["side"]}'


def open_flags(db, now):
    """ไม้ที่นับและยังไม่เตะของ ④ ④h ④x ④o -> [(ระบบ, ไม้)] เรียงเวลาเตะ"""
    t = now.strftime("%Y-%m-%d %H:%M")
    out = []
    for nm, dbk, _k in REAL_SYS:
        for f in (((db or {}).get(dbk) or {}).get("flags") or {}).values():
            if f.get("ko", "") > t and _counted(nm, f):
                out.append((nm, f))
    return sorted(out, key=lambda x: x[1]["ko"])


def add_real(state, nm, f, w_real, baht, cid, now):
    """บันทึกไม้ที่แทงจริง (แก้ state ในที่) -> dict ที่บันทึก"""
    x = {"id": f'{now.strftime("%Y%m%d%H%M%S")}-{fkey(f)}', "sys": nm, "key": fkey(f), "mid": f["mid"], "kind": f["kind"],
         "side": f["side"], "line": f.get("line"), "name": f.get("name"), "ko": f["ko"], "cid": str(cid), "cid_sys": str(f.get("cid")),
         "w_sys": f["w"], "ev": f.get("ev"), "w_real": round(float(w_real), 3), "baht": float(baht) if baht else None,
         "at": now.strftime("%Y-%m-%d %H:%M")}
    lst = state.setdefault("real_bets", [])
    lst.append(x)
    state["real_bets"] = lst[-REAL_KEEP:]
    return x


def del_real(state, ids):
    ids = set(ids)
    state["real_bets"] = [x for x in state.get("real_bets") or [] if x.get("id") not in ids]


def real_rows(state, db=None):
    """ไม้ที่แทงจริง + ไม้ของระบบ (ผล/ราคาปิด) -> [dict] พร้อมกำไรที่น้ำจริง, น้ำหาย, CLV ที่น้ำจริง"""
    import gate as G
    src = {}
    for nm, dbk, stk in REAL_SYS:
        for f in list((((db or {}).get(dbk) or {}).get("flags") or {}).values()) + list((state or {}).get(stk) or []):
            try:
                k = (nm, fkey(f))
            except KeyError:
                continue
            if k not in src or (f.get("res") is not None and src[k].get("res") is None) or (f.get("close") and not src[k].get("close")):
                src[k] = f
    out = []
    for x in (state or {}).get("real_bets") or []:
        f = src.get((x["sys"], x["key"])) or {}
        r = dict(x)
        r["slip"] = round(x["w_real"] - x["w_sys"], 3)
        cl = f.get("close") or {}
        p = cl.get("p") if "clv" in cl else None
        r["clv_sys"] = cl.get("clv") if "clv" in cl else None
        r["clv_real"] = round((1 + x["w_real"]) * p - 1, 4) if p is not None else None
        r["res"] = f.get("res")
        g = G._gen_bet(dict(f, w=x["w_real"])) if f and isinstance(f.get("res"), list) else None
        r["pf"] = round(g[1], 3) if g else (0.0 if f.get("res") == "void" else None)
        r["pf_baht"] = round(r["pf"] * x["baht"]) if r["pf"] is not None and x.get("baht") else None
        out.append(r)
    return out


def real_summary(rows):
    """-> {"n", "settled", "w", "d", "l", "pf", "baht", "staked", "slip", "clv_real", "clv_sys", "n_clv"}"""
    import statistics as S
    st_ = [r for r in rows if r.get("pf") is not None]
    cr = [r["clv_real"] for r in rows if r.get("clv_real") is not None]
    cs = [r["clv_sys"] for r in rows if r.get("clv_real") is not None and r.get("clv_sys") is not None]
    return {"n": len(rows), "settled": len(st_), "w": sum(r["pf"] > 0 for r in st_), "d": sum(r["pf"] == 0 for r in st_),
            "l": sum(r["pf"] < 0 for r in st_), "pf": round(sum(r["pf"] for r in st_), 3),
            "baht": sum(r["pf_baht"] for r in st_ if r.get("pf_baht") is not None),
            "staked": sum(r["baht"] for r in st_ if r.get("baht")),
            "slip": S.median([r["slip"] for r in rows]) if rows else None,
            "clv_real": sum(cr) / len(cr) if cr else None, "clv_sys": sum(cs) / len(cs) if cs else None, "n_clv": len(cr)}


def by_book(rows):
    """ไม้ ④ ที่นับแล้ว (stats()["rows"]) -> [(รหัสเจ้า, [ไม้])] เรียงจำนวนไม้"""
    g = {}
    for f in rows:
        g.setdefault(str(f.get("cid")), []).append(f)
    return sorted(g.items(), key=lambda kv: -len(kv[1]))

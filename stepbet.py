"""🧩 สเตปประจำวัน (31 ธ.ค. 2026 เจ้าของสั่ง "เอาแบบรวมเลยครับ ทั้งสูงต่ำ แรกและเต็มเวลา ทั้งแฮนดิแคป")
เจ้าของเลือก: ไม้ครึ่งแรกมาจาก ④h (ราคาหลุดครึ่งแรก ตัวนับใหม่ · เข้าสเตปเมื่อผ่านเกณฑ์) · รวมทุกเจ้า (แสดงเจ้าของแต่ละคู่)
· ขาของสเตป = ไม้ที่ยังไม่เตะของระบบที่ผ่านเกณฑ์และยังไม่โดนด่านระยะยาว ⛔ เท่านั้น: ④ (แฮนดิแคป/สูงต่ำเต็มเวลา) และ ④h (ครึ่งแรก)
  ระบบที่ยังไม่ผ่านไม่มีหลักฐานว่าได้เปรียบ เข้าสเตปแล้วขาดทุนคูณกัน จึงไม่ใส่
· คู่ละ 1 ขา (เลือกได้เปรียบสูงสุด) · ไม่เกิน STEP_MAX ขา (ได้เปรียบสูงสุดก่อน) · อย่างน้อย STEP_MIN ขา
· บันทึกสเตปเมื่อมีขาใหม่ที่ยังไม่เคยอยู่ในสเตปใด (≤ STEP_DAY_MAX สเตป/วัน) -> api_odds.json "step" -> state["step_log"]
· อัตราจ่ายรวม = ∏(1 + น้ำ) · ได้เปรียบรวม = ∏(1 + ได้เปรียบเทียบ Pinnacle) − 1
· เงินแนะนำ ¼ Kelly เพดาน 2% (realbet): Kelly = ได้เปรียบรวม ÷ (อัตราจ่ายรวม − 1)
· ผลจริง: แต่ละขา ชนะเต็ม ×(1 + น้ำ) · ชนะครึ่ง ×(1 + น้ำ/2) · เจ๊า/ยกเลิก ×1 · เสียครึ่ง ×0.5 · แพ้ ×0
· แสดงผล/ส่งข้อความเท่านั้น ไม่มีเกณฑ์ผ่านแยก (ผลขึ้นกับไม้ ④/④h ที่นับอยู่แล้ว) ไม่เปลี่ยนกฎหรือการนับของระบบใด"""
import json
import os

STEP_MIN = 2
STEP_MAX = 4
STEP_DAY_MAX = 8
STEP_KEEP = 200                 # สเตปที่เก็บใน state["step_log"]
SYS = (("④", "scan", "api_scan", False), ("④h", "scan_h", "api_scan_h", True), ("④x", "scan_x", "api_scan_x", "x"),
       ("④o", "scan_o", "api_scan_o", "o"))   # ④x 1X2 (1 ม.ค. 2027) · ④o ครึ่งแรก 0.5 (2 ม.ค. 2027)
LIVE = {}                       # {"④": (ok, why), "④h": (ok, why)}
_AT = [None]


def live_of(state):
    """ระบบไหนใช้เป็นขาสเตปได้ -> {ชื่อ: (ok, เหตุผล)}"""
    import apiscan as SC
    import gate as G
    out = {}
    for nm, _db, key, half in SYS:
        try:
            r = SC.stats((state or {}).get(key) or [], half=half is True, x=half == "x", o=half == "o")
            if not str(r.get("verdict") or "").startswith("ผ่าน"):
                out[nm] = (False, f'{nm} ยังไม่ผ่านเกณฑ์ ({r.get("n") or 0}/{SC.AS_NEED})')
                continue
            lt = G.long_term(r["rows"], SC.AS_NEED)
            out[nm] = (False, f"{nm} โดนด่านระยะยาว ⛔") if lt and lt["st"] == "stop" else (True, f"{nm} ผ่านเกณฑ์")
        except Exception as e:  # noqa
            out[nm] = (False, f"{nm} คำนวณไม่ได้ ({type(e).__name__})")
    return out


def load(data_dir):
    """อ่าน state.json เมื่อไฟล์เปลี่ยน -> LIVE (เธรด apiodds)"""
    p = os.path.join(data_dir, "state.json")
    try:
        mt = os.path.getmtime(p)
        if _AT[0] != mt:
            with open(p, "r", encoding="utf-8") as fh:
                stt = json.load(fh)
            LIVE.clear()
            LIVE.update(live_of(stt))
            LIVE["_bank"] = _bank(stt)
            LIVE["_books"] = {str(x) for x in stt.get("my_books") or []} or None   # 🏦 เจ้าที่แทงได้ (2 ม.ค. 2027)
            _AT[0] = mt
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    return LIVE


def _bank(state):
    try:
        b = float((state or {}).get("bankroll") or 0)
        return b if b > 0 else None
    except (TypeError, ValueError):
        return None


def _ok(live, nm):
    v = (live or {}).get(nm)
    return bool(v and v[0])


def legs(db, now, live, books=None):
    """ไม้ที่ยังไม่เตะของระบบที่ใช้ได้ -> [ขา] คู่ละ 1 ขา เรียงได้เปรียบมากสุด · books = เจ้าที่แทงได้ (None = ทุกเจ้า · 2 ม.ค. 2027)"""
    import apiscan as SC
    t = now.strftime("%Y-%m-%d %H:%M")
    best = {}
    for nm, dbk, _k, half in SYS:
        if not _ok(live, nm):
            continue
        for f in ((db.get(dbk) or {}).get("flags") or {}).values():
            if f.get("ko", "") <= t or f.get("ev") is None or not f.get("w"):
                continue
            if books is not None and str(f.get("cid")) not in books:
                continue
            if not (SC.counted_o(f) if half == "o" else SC.counted_x(f) if half == "x" else SC.counted_h(f) if half else SC.counted(f)):
                continue
            x = {"sys": nm, "key": f'{f["mid"]}:{f["kind"]}:{f["side"]}', "mid": f["mid"], "kind": f["kind"], "side": f["side"],
                 "line": f["line"], "w": f["w"], "ev": f["ev"], "cid": f.get("cid"), "ko": f["ko"], "name": f.get("name"),
                 "league": f.get("league"), **({"half": True} if half in (True, "o") else {})}
            if f["mid"] not in best or x["ev"] > best[f["mid"]]["ev"]:
                best[f["mid"]] = x
    return sorted(best.values(), key=lambda x: -x["ev"])


def combo(lg):
    """ขาที่เลือก -> {"odds", "ev", "kelly", "frac"}"""
    import realbet as RB
    od, ev = 1.0, 1.0
    for x in lg:
        od *= 1 + x["w"]
        ev *= 1 + x["ev"]
    ev -= 1
    k = ev / (od - 1) if od > 1 else 0
    return {"odds": round(od, 3), "ev": round(ev, 4), "kelly": k, "frac": max(0.0, min(RB.RB_KELLY * k, RB.RB_CAP))}


def fresh(db, now, live, books=None):
    """ขาที่ยังไม่เคยอยู่ในสเตปใด (เจ้าของสั่ง 1 ม.ค. 2027: คู่หนึ่งอยู่ได้สเตปเดียว ไม่ใช้คู่ซ้ำข้ามใบ) · ≤ STEP_MAX"""
    used = set((db.get("step") or {}).get("used") or [])
    return [x for x in legs(db, now, live, books) if x["key"] not in used][:STEP_MAX]


def note(db, now, live, books=None):
    """ขาใหม่ที่ยังไม่อยู่ในสเตปใด ≥ STEP_MIN -> บันทึกสเตปใหม่จากขาใหม่ล้วน (แก้ db ในที่) -> สเตปใหม่หรือ None"""
    lg = fresh(db, now, live, books)
    if len(lg) < STEP_MIN:
        return None
    sp = db.setdefault("step", {})
    log = sp.setdefault("log", [])
    used = set(sp.setdefault("used", []))
    day = now.strftime("%Y-%m-%d")
    if sum(1 for s in log if s.get("at", "")[:10] == day) >= STEP_DAY_MAX:
        return None
    c = combo(lg)
    s = {"id": f'{now.strftime("%Y%m%d%H%M")}-{len(log)}', "at": now.strftime("%Y-%m-%d %H:%M"),
         "legs": sorted(lg, key=lambda x: x["ko"]), "odds": c["odds"], "ev": c["ev"], "frac": round(c["frac"], 4)}
    log.append(s)
    sp["used"] = sorted(used | {x["key"] for x in lg})[-400:]
    sp["log"] = [x for x in log if x.get("at", "") >= _days_ago(now, 3)]
    return s


def _days_ago(now, d):
    from datetime import timedelta
    return (now - timedelta(days=d)).strftime("%Y-%m-%d")


def leg_factor(x, res):
    """ขา + ผลจริง ([ประตูเจ้าบ้าน, เยือน] หรือ "void"/"none") -> ตัวคูณ (None = ยังไม่รู้)"""
    if res == "void":
        return 1.0
    if not isinstance(res, list):
        return None
    import apiresult as AR
    b = AR.bet({"res": res, "w": x["w"], "side": x["side"]}, (x["kind"], x["line"]))
    if not b:
        return None
    hv = b[0]
    return sum((1 + x["w"]) if h == 1 else 1.0 if h == 0 else 0.0 for h in hv) / len(hv)


def settle(s, results):
    """สเตป + {key: res} -> (ตัวคูณรวม, กำไรต่อหน่วย) หรือ None ถ้ายังไม่ครบ"""
    tot = 1.0
    for x in s["legs"]:
        f = leg_factor(x, results.get((x["sys"], x["key"])))
        if f is None:
            return None
        tot *= f
    return tot, tot - 1


def results_of(state):
    """ผลของไม้ ④/④h ใน state -> {(ระบบ, key): res}"""
    out = {}
    for nm, _d, key, _h in SYS:
        for f in (state or {}).get(key) or []:
            try:
                out[(nm, f'{f["mid"]}:{f["kind"]}:{f["side"]}')] = f.get("res")
            except KeyError:
                continue
    return out


def mirror(state, db):
    """สเตปใน api_odds.json -> state["step_log"] (เพิ่มเฉพาะที่ยังไม่มี) + ใส่ผล -> True ถ้า state เปลี่ยน"""
    cur = state.setdefault("step_log", [])
    have = {s.get("id") for s in cur}
    ch = False
    for s in ((db.get("step") or {}).get("log") or []):
        if s.get("id") not in have:
            cur.append(dict(s))
            ch = True
    res = results_of(state)
    for s in cur:
        if s.get("pf") is not None:
            continue
        r = settle(s, res)
        if r:
            s["pay"], s["pf"] = round(r[0], 4), round(r[1], 4)
            ch = True
    if len(cur) > STEP_KEEP:
        del cur[:len(cur) - STEP_KEEP]
        ch = True
    return ch


def summary(log):
    """state["step_log"] -> {"n", "win", "lose", "part", "profit", "roi", "wait"}"""
    done = [s for s in log or [] if s.get("pf") is not None]
    n = len(done)
    pf = sum(s["pf"] for s in done)
    return {"n": n, "win": sum(1 for s in done if s["pf"] > 0), "lose": sum(1 for s in done if s["pf"] <= -0.999),
            "part": sum(1 for s in done if -0.999 < s["pf"] <= 0), "profit": pf, "roi": pf / n if n else None,
            "wait": len(log or []) - n}


def text(s, bank=None, now=None):
    """ข้อความ Telegram ของสเตป"""
    import telebot as TB
    import apiscan as SC
    lines = [f'🧩 สเตป {len(s["legs"])} คู่ · ระบบผ่านเกณฑ์', TB.LINE]
    for i, x in enumerate(s["legs"], 1):
        p = (1 + x["ev"]) / (1 + x["w"])
        mw = 1 / p - 1
        lines += [f'{i}) {x["sys"]} {TB._pick(x, SC.SIDE_TH)} @{x["w"]:.2f} ({TB._book(x.get("cid"))})',
                  f'   ⚽ {x.get("name")} · ⏰ {TB._left(x.get("ko"), now)}',
                  f'   ได้เปรียบ {x["ev"]:+.1%} · น้ำต่ำสุดที่ยังคุ้ม {mw:.2f}']
    frac = s.get("frac") or 0
    baht = int(round(bank * frac / 10) * 10) if bank and frac else None
    lines += [TB.LINE, f'อัตราจ่ายรวม ×{s["odds"]:.2f} · ได้เปรียบรวม {s["ev"]:+.1%}',
              (f'💰 เงินแนะนำ {frac:.2%} ของทุน' + (f' ≈ {baht:,} บาท' if baht else "") + ' (¼ Kelly เพดาน 2%)') if frac else "",
              "• แทงทุกคู่ก่อนคู่แรกเตะ · คู่ไหนน้ำต่ำกว่า \"น้ำต่ำสุดที่ยังคุ้ม\" ให้ตัดคู่นั้นออก",
              "• สเตปแพ้ง่าย (ต้องถูกทุกคู่) ผลแกว่งมาก ใช้เงินน้อยกว่าไม้เดี่ยว", TB.TAIL]
    return "\n".join(x for x in lines if x)


def tg_items(db, now):
    """สเตปที่ยังไม่เตะคู่แรก -> {คีย์: (เวลาเตะคู่แรก, ข้อความ)} (telebot.items)"""
    t = now.strftime("%Y-%m-%d %H:%M")
    out = {}
    for s in ((db.get("step") or {}).get("log") or []):
        ko = min(x["ko"] for x in s["legs"])
        if ko > t:
            out[f'st|{s["id"]}'] = (ko, text(s, LIVE.get("_bank"), now))
    return out

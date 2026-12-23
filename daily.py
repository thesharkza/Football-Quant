"""📰 สรุปรายวันภาษาไทย (21 ธ.ค. 2026 เจ้าของสั่ง: ใช้โควตา Gemini ที่เหลือ ข้อ 7 "สรุปรายวัน ลง Google Sheet ทุกเช้า")

· ทุกเช้าหลัง DS_HOUR (เวลาไทย) เธรด aiauto สรุปของ "เมื่อวาน" ครั้งเดียว
· ตัวเลขทั้งหมดคำนวณจากข้อมูลในแอป (facts) · Gemini (ไม่ค้นเว็บ) แค่เรียบเรียงเป็นภาษาไทย ห้ามเพิ่มตัวเลขเอง
  ถ้า Gemini ล้ม/ไม่มีคีย์ ใช้สรุปแบบตารางที่สร้างจาก facts แทน (ไม่มีวันว่าง)
· เก็บในไฟล์ daily_sum.json · mirror -> state["daily_sum"] (ซิงก์ขึ้นชีต + แท็บ "สรุปรายวัน") · restore หลังรีบูต
· ดูอย่างเดียว ไม่เปลี่ยนไม้ ไม่เปลี่ยนเกณฑ์ใด ๆ
"""
import json
import os
import threading
from datetime import datetime, timedelta

import football_quant_v58 as q

DS_FILE = "daily_sum.json"
DS_HOUR = 8                       # สรุปของเมื่อวานหลังเวลานี้ (เวลาไทย)
DS_KEEP = 21                      # วันที่เก็บไว้ใน state/ชีต
DS_TRIES = 2                      # Gemini ล้มกี่ครั้งแล้วใช้สรุปแบบตาราง
DS_TEXT_MAX = 3500                # ตัวอักษรต่อวัน (state ซิงก์ขึ้นชีต)
SHEET_TAB = "สรุปรายวัน"

_LOCK = globals().get("_LOCK") or threading.Lock()


def _now():
    return datetime.strptime(q.now_th("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M")


def load(data_dir):
    p = os.path.join(data_dir, DS_FILE)
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.setdefault("days", {})
    d.setdefault("tries", {})
    return d


def save(data_dir, d):
    p = os.path.join(data_dir, DS_FILE)
    tmp = q.tmp_name(p)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, p)


# ----------------------------------------------------------------------------- facts (ตัวเลขจริงทั้งหมด)
def _r2(x, k=2):
    return round(float(x), k) if x is not None else None


def _pct(x):
    return f"{x:+.2%}" if x is not None else "-"


def _gate_rows(history, state):
    import gate as G
    out = []
    for x in G.table(q.stat_history(history, state), state):
        out.append({"name": x["name"], "status": x["status"], "n": x["n"], "need": x["need"],
                    "mean": _r2(x["mean"], 4), "z": _r2(x["z"])})
    return out


def _day_recs(history, day):
    import rank
    out = []
    for r in history:
        if r.get("src") != "api" or r.get("status") not in ("pending", "settled"):
            continue
        ko = rank.kickoff(r)
        if ko and ko.strftime("%Y-%m-%d") == day:
            out.append((r, ko))
    return out


def _flag_day(state, day):
    """ไม้ราคาจาก API ที่เตะเมื่อวาน: จำนวน / มีราคาปิด / CLV เฉลี่ย / ผลจริง"""
    out = {}
    names = {"api_scan": "④", "api_move": "⑤", "api_flow": "⑦", "api_sharp": "⑧", "api_value": "⑨", "api_value365": "⑨b", "fh_auto": "⑫", "api_trend": "⑬"}
    for k, nm in names.items():
        fl = [f for f in state.get(k) or [] if str(f.get("ko") or "")[:10] == day]
        if not fl:
            continue
        cl = [float(f["close"]["clv"]) for f in fl if (f.get("close") or {}).get("clv") is not None]
        out[nm] = {"n": len(fl), "clv_n": len(cl), "clv_mean": _r2(sum(cl) / len(cl), 4) if cl else None}
    return out


def facts(history, state, day, now=None):
    """-> dict ตัวเลขของวัน day (YYYY-MM-DD) ที่ใช้สรุป · ไม่เรียก API"""
    import gate as G
    import verdict as V
    now = now or _now()
    recs = _day_recs(history, day)
    rows, n_set, prof, n_bet, bet_prof, clvs, no_close, no_score = [], 0, 0.0, 0, 0.0, [], [], []
    for r, ko in recs:
        fe, pk = r.get("features") or {}, r.get("pick") or {}
        name = f'{fe.get("home", "")} v {fe.get("away", "")}'
        try:
            v = V.decide(r)
        except Exception:  # noqa
            v = {}
        c = G.clv_best(r, pk.get("market"))
        if c is not None:
            clvs.append((c, name, pk.get("label", "")))
        elif r.get("clv") is None:
            no_close.append(name)
        if r.get("status") == "settled":
            n_set += 1
            prof += float(r.get("pick_profit") or 0)
            if v.get("act") == "bet":
                n_bet += 1
                bet_prof += float(r.get("pick_profit") or 0)
        elif now - ko > timedelta(hours=6):
            no_score.append(name)
        rows.append(name)
    clvs.sort(key=lambda x: x[0])
    cm = sum(x[0] for x in clvs) / len(clvs) if clvs else None
    ai = {}
    try:
        import aiauto as AIA
        ai = {"why": {k: v for k, v in AIA.why_stats([r for r, _ in recs]).items()},
              "status": AIA.STATUS.get("state"), "err": AIA.STATUS.get("err")}
    except Exception:  # noqa
        pass
    trials = {}
    try:
        import apiodds as AO
        for k, fn in (("ราคาปิด API เทียบรูป", AO.compare), ("② ราคาตอนวิเคราะห์", AO.compare_ana), ("③ ราคาครึ่งแรก", AO.compare_fh)):
            try:
                trials[k] = fn(history, now).get("verdict")
            except Exception:  # noqa
                continue
    except Exception:  # noqa
        pass
    gate_rows = []
    try:
        gate_rows = _gate_rows(history, state)
    except Exception:  # noqa
        pass
    prev = ((state.get("daily_sum") or {}).get((datetime.strptime(day, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")) or {}).get("g") or {}
    for g in gate_rows:                                  # เปลี่ยนจากวันก่อนแค่ไหน (เฉพาะที่มีสรุปวันก่อน)
        p = prev.get(g["name"])
        if p:
            g["n_add"] = g["n"] - p[0]
    return {
        "day": day, "made": now.strftime("%Y-%m-%d %H:%M"),
        "matches": {"n": len(recs), "settled": n_set, "profit_main": _r2(prof), "verdict_bets": n_bet, "verdict_profit": _r2(bet_prof),
                    "clv_n": len(clvs), "clv_mean": _r2(cm, 4),
                    "clv_best3": [[_r2(c, 4), n, lab] for c, n, lab in clvs[-3:][::-1]],
                    "clv_worst3": [[_r2(c, 4), n, lab] for c, n, lab in clvs[:3]]},
        "flags": _flag_day(state, day),
        "gate": gate_rows,
        "paper": not any(g["status"] == "pass" for g in gate_rows),
        "odd": {"no_close": no_close[:8], "no_close_n": len(no_close), "no_score": no_score[:8], "no_score_n": len(no_score),
                "ai_err": ai.get("err")},
        "why": ai.get("why") or {},
        "trials": trials,
    }


# ----------------------------------------------------------------------------- ข้อความ
ST_TH = {"pass": "✅ ผ่าน", "wait": "⏳ รอ", "fail": "❌ ไม่ผ่าน"}

PROMPT = """คุณคือผู้ช่วยสรุปผลรายวันของแอปวิเคราะห์ราคาฟุตบอล (เน้นราคาและ CLV ไม่ใช่อัตราชนะ)
เขียนสรุปภาษาไทยของวันที่ {day} จากข้อมูล JSON ด้านล่างเท่านั้น
กติกา:
- ใช้เฉพาะตัวเลขที่อยู่ในข้อมูล ห้ามคำนวณใหม่ ห้ามเดา ห้ามเพิ่มข้อมูลที่ไม่มี
- CLV เป็นสัดส่วน (0.012 = +1.2%) แสดงเป็น % เสมอ · เกณฑ์ผ่านของแต่ละระบบตั้งไว้ล่วงหน้าแล้ว ห้ามแนะนำให้เปลี่ยนเกณฑ์
- ถ้า "paper" เป็น true แปลว่ายังไม่มีระบบไหนผ่าน ทุกไม้ยังเป็นไม้กระดาษ ให้บอกสั้น ๆ
- ห้ามแนะนำให้แทงคู่ไหน · ห้ามสรุปจากผลแพ้ชนะของวันเดียวว่าระบบดีหรือแย่
- ยาวไม่เกิน 250 คำ ใช้หัวข้อสั้น ๆ ตามนี้:
  📊 ภาพรวมเมื่อวาน / 🏁 ระบบที่ใกล้ตัดสิน (ไม้ใกล้ครบ หรือ CLV/z ใกล้หรือห่างเกณฑ์) / 🎯 ไม้ CLV ดีสุด-แย่สุด / ⚠️ สิ่งผิดปกติ (ถ้าไม่มีให้เขียนว่าไม่มี)
- ตอบเป็นข้อความธรรมดา ไม่ต้องใส่ JSON

ข้อมูล:
{data}
"""


def plain(f):
    """สรุปแบบตาราง (ไม่ใช้ AI) จาก facts"""
    m = f["matches"]
    L = [f'📊 {f["day"]}: วิเคราะห์จาก API เตะ {m["n"]} คู่ · จบ {m["settled"]} · กำไรไม้หลัก {m["profit_main"]:+.2f} หน่วย'
         f' · บทสรุปบอกแทง {m["verdict_bets"]} ไม้ ({m["verdict_profit"]:+.2f})'
         + (f' · CLV ราคาดีสุดเฉลี่ย {_pct(m["clv_mean"])} ({m["clv_n"]} ไม้)' if m["clv_n"] else "")]
    if f["flags"]:
        L.append("📈 ไม้ราคาจาก API: " + " · ".join(f'{k} {v["n"]} ไม้' + (f' CLV {_pct(v["clv_mean"])} ({v["clv_n"]})' if v["clv_n"] else "")
                                                 for k, v in f["flags"].items()))
    near = sorted((g for g in f["gate"] if g["status"] == "wait" and g["need"]), key=lambda g: -g["n"] / g["need"])[:5]
    if near:
        L.append("🏁 ใกล้ครบ: " + " · ".join(f'{g["name"]} {g["n"]}/{g["need"]}' + (f' CLV {_pct(g["mean"])}' if g["mean"] is not None else "")
                                            + (f' z {g["z"]:+.1f}' if g["z"] is not None else "") for g in near))
    ps = [g["name"] for g in f["gate"] if g["status"] == "pass"]
    L.append("✅ ผ่านเกณฑ์: " + ", ".join(ps) if ps else "🧻 ยังไม่มีระบบผ่านเกณฑ์ ทุกไม้ยังเป็นไม้กระดาษ")
    if m["clv_best3"]:
        L.append("🎯 CLV ดีสุด: " + " · ".join(f"{n} {_pct(c)}" for c, n, _ in m["clv_best3"]))
        L.append("🎯 CLV แย่สุด: " + " · ".join(f"{n} {_pct(c)}" for c, n, _ in m["clv_worst3"]))
    o = f["odd"]
    odd = []
    if o["no_close_n"]:
        odd.append(f'ไม่มีราคาปิด {o["no_close_n"]} คู่ ({", ".join(o["no_close"][:3])})')
    if o["no_score_n"]:
        odd.append(f'ยังไม่ได้บันทึกผลเกิน 6 ชม. {o["no_score_n"]} คู่')
    if o.get("ai_err"):
        odd.append(f'AI อัตโนมัติผิดพลาด: {o["ai_err"]}')
    L.append("⚠️ " + (" · ".join(odd) if odd else "ไม่มีสิ่งผิดปกติ"))
    return "\n".join(L)


def gemini_text(f, opts):
    """Gemini ผิดพลาด -> RuntimeError (q._post_json ใช้ sys.exit ซึ่ง except Exception จับไม่ได้ และเคยทำให้เธรด aiauto หยุด)"""
    try:
        with q.gem_tag("📰 สรุปรายวัน"):
            return _gemini_text(f, opts)
    except SystemExit as e:
        raise RuntimeError(str(e) or "Gemini ผิดพลาด") from None


def _gemini_text(f, opts):
    import askai as A
    model = opts.get("model_ai") or A.MODEL_AI
    data = q._post_json(q.GEMINI_URL.format(model=model), {"content-type": "application/json", "x-goog-api-key": opts["api_key"]},
                        {"contents": [{"role": "user", "parts": [{"text": PROMPT.format(day=f["day"], data=json.dumps(f, ensure_ascii=False))}]}],
                         "generationConfig": {"maxOutputTokens": 4096, "temperature": 0.2}}, tries=2, retry_timeout=False)
    cand = (data.get("candidates") or [{}])[0]
    text = "".join(pt.get("text", "") for pt in (cand.get("content") or {}).get("parts", []) if not pt.get("thought")).strip()
    return text[:DS_TEXT_MAX] if text else None


def make(history, state, day, opts, now=None, force_plain=False):
    """-> รายการของวัน {"at", "ai", "text", "plain", "g"} (g = {ชื่อระบบ: [n, mean]} ไว้เทียบวันถัดไป)"""
    f = facts(history, state, day, now)
    txt, ai = None, False
    if not force_plain and (opts or {}).get("api_key"):
        txt = gemini_text(f, opts)
        ai = bool(txt)
    return {"at": f["made"], "ai": ai, "text": txt or "", "plain": plain(f)[:DS_TEXT_MAX],
            "g": {g["name"]: [g["n"], g["mean"]] for g in f["gate"]}}


# ----------------------------------------------------------------------------- เธรด/หน้าเว็บ
def due_day(now):
    """-> วันที่ (เมื่อวาน) ถ้าถึงเวลาสรุปแล้ว"""
    if now.hour < DS_HOUR:
        return None
    return (now - timedelta(days=1)).strftime("%Y-%m-%d")


def step(data_dir, opts, now=None):
    """เธรด aiauto เรียกทุกรอบ -> วันที่ที่เพิ่งสรุป หรือ None"""
    now = now or _now()
    day = due_day(now)
    if not day:
        return None
    with _LOCK:
        d = load(data_dir)
    if day in d["days"]:
        return None
    st = q.Store(data_dir)
    if day in (st.state.get("daily_sum") or {}):          # ทำไปแล้วก่อนรีบูต (restore ยังไม่ได้รัน)
        return None
    tries = d["tries"].get(day, 0) + 1
    d["tries"][day] = tries
    it = None
    try:
        it = make(st.history, st.state, day, opts, now, force_plain=tries > DS_TRIES)
    except Exception:  # noqa
        if tries >= DS_TRIES:                            # Gemini ล้มครบแล้ว -> สรุปแบบตาราง
            it = make(st.history, st.state, day, None, now, force_plain=True)
    if it is None:
        with _LOCK:
            dd = load(data_dir)
            dd["tries"] = d["tries"]
            save(data_dir, dd)
        return None
    with _LOCK:
        dd = load(data_dir)
        dd["days"][day] = it
        dd["tries"] = {k: v for k, v in d["tries"].items() if k >= day}
        for k in sorted(dd["days"])[:-DS_KEEP]:
            dd["days"].pop(k)
        save(data_dir, dd)
    return day


def mirror(state, data_dir):
    """ไฟล์ -> state["daily_sum"] (เฉพาะวันที่ยังไม่มี) -> True ถ้ามีการเปลี่ยน"""
    with _LOCK:
        d = load(data_dir)
    s = state.setdefault("daily_sum", {})
    ch = False
    for k, v in d["days"].items():
        if k not in s:
            s[k] = v
            ch = True
    for k in sorted(s)[:-DS_KEEP]:
        s.pop(k)
        ch = True
    return ch


def restore(state, data_dir):
    """หลังรีบูต: state -> ไฟล์ (ไม่สรุปซ้ำ)"""
    s = state.get("daily_sum") or {}
    if not s:
        return
    with _LOCK:
        d = load(data_dir)
        add = {k: v for k, v in s.items() if k not in d["days"]}
        if add:
            d["days"].update(add)
            save(data_dir, d)


def sheet_view(state):
    """แท็บ "สรุปรายวัน" บน Google Sheets (ใหม่สุดก่อน)"""
    rows = [["วันที่", "สร้างเมื่อ", "ผู้เขียน", "สรุป", "ตัวเลข (ไม่ใช้ AI)"]]
    for k in sorted(state.get("daily_sum") or {}, reverse=True):
        v = state["daily_sum"][k]
        rows.append([k, v.get("at", ""), "Gemini" if v.get("ai") else "ตาราง", v.get("text") or v.get("plain", ""), v.get("plain", "")])
    return {SHEET_TAB: rows} if len(rows) > 1 else {}

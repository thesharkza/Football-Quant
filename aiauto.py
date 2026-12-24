"""ใช้โควตา Gemini ที่เหลือ (ผู้ใช้สั่ง 21 ธ.ค. 2026) · เธรดเบื้องหลัง 1 ตัว ทำ 2 งาน

ก) 🤖 AI วิเคราะห์อัตโนมัติ: คู่ที่ปุ่ม 🤖 กดได้ (askai.eligible: บทสรุปบอกแทง/ตรวจราคาก่อนแทง ยังไม่เคยกด ยังไม่เตะ)
   กดให้เองช่วง AIA_WIN นาทีก่อนเตะ (≤ 90 นาที จึงได้ตัวจริงจาก API ด้วย) · ไม่เกิน AIA_DAY_MAX คู่/วัน · ลองซ้ำไม่เกิน AIA_TRIES
   ใช้ askai.run เดิมทุกอย่าง (ผลเก็บ rec["ai"] พร้อม "auto": True) · เกณฑ์ทดสอบ AI ไม่เปลี่ยน (askai.stats) แค่ได้ไม้เร็วขึ้น
   ข้อมูลทีมจาก iSports ใช้เมื่อโควตาวันนี้ยังต่ำกว่า AIA_ISP_STOP เท่านั้น

ข) ⑩ ข่าวอธิบายราคาขยับ: ไม้ของ ⑤ (ราคาขยับแรง) และ ⑧ (เจ้าคม) ที่นับเข้าการทดสอบ ยังไม่เตะ
   ถาม Gemini + Google Search ครั้งเดียวต่อ (คู่, ตลาด, ฝั่ง): มีข่าวที่เผยแพร่ก่อนเวลาที่เห็นราคาขยับ และหนุนฝั่งที่ราคาขยับไปไหม
   ป้าย (เขียนไว้ก่อนเริ่มนับ 21 ธ.ค. 2026 ห้ามขยับ):
   · "news" = มีข้อเท็จจริงที่มีแหล่งอ้างอิง ลงวันที่ไม่หลังเวลาที่เห็นราคาขยับ และหนุนฝั่งที่ขยับไป อย่างน้อย 1 ข้อ
   · "none" = ค้นเว็บจริงแล้วไม่พบข่าวที่หนุน
   · "unclear" = อย่างอื่นทั้งหมด (ไม่มีหลักฐานการค้น / ข่าวขัดกัน / ตอบผิดรูปแบบ) · ไม่นับ
   หน่วยนับ = (คู่, ตลาด, ฝั่ง) · CLV ใช้ของไม้ ⑤ ถ้ามีราคาปิดเรตเดิม ไม่งั้นไม้ ⑧ ที่เห็นก่อน (ไม่นับคู่ซ้ำหลายครั้ง)
   ผ่าน (แยกกลุ่ม "มีข่าว" / "ไม่มีข่าว") = ครบ AIN_NEED หน่วยที่มีราคาปิดเรตเดิม · CLV เฉลี่ย ≥ +1.0% · z ≥ 2 · ครบแล้วไม่ถึง = ไม่ผ่าน
   ส่วนต่างระหว่าง 2 กลุ่มดูประกอบเท่านั้น · ไม่เกิน AIN_DAY_MAX ครั้งค้น/วัน (ตามลำดับที่เห็น)

ไฟล์ในเครื่อง ai_auto.json (หายตอนรีบูต) · หน้าเว็บคัดลอกป้ายแบบย่อลง state["ai_news"] และผลที่ปิดแล้วลง state["ai_news_done"] (ซิงก์ขึ้นชีต)"""
import json
import math
import os
import statistics as _st
import sys
import threading
import time
from datetime import datetime, timedelta

import football_quant_v58 as q

AIA_VER = 17                     # เปลี่ยนเมื่อแก้ลูปเบื้องหลัง -> เธรดรุ่นเก่าหยุด
AIA_FILE = "ai_auto.json"
AIA_TICK = 120                  # วินาทีต่อรอบ
AIA_WIN = (30, 90)              # นาทีก่อนเตะที่กด AI ให้อัตโนมัติ
AIA_DAY_MAX = 40
AIA_TRIES = 2
AIA_PER_TICK = 3
AIA_ISP_STOP = 160              # ใช้ข้อมูลทีมจาก iSports เมื่อโควตาวันนี้ยังต่ำกว่านี้

AIN_FROM = "2026-12-24 00:00"   # 23 ธ.ค. 2026 ย้ายราคาไป API-Football -> นับใหม่ (เกณฑ์เดิม) · เดิม "2026-12-21 18:00"
AIN_DAY_MAX = 40
AIN_MIN_LEAD = 20               # นาที: ต้องค้นก่อนเตะอย่างน้อยเท่านี้ (ค้นตอนใกล้เตะเสี่ยงเห็นข่าวหลังเวลา)
AIN_PER_TICK = 3
AIN_NEED, AIN_CLV, AIN_Z = 60, 0.010, 2.0
AIN_KEEP_DAYS = 3               # ป้ายใน state ที่ยังไม่ปิด เก็บไว้ไม่เกินกี่วันหลังเตะ
LABEL_TH = {"news": "📰 มีข่าวหนุน", "none": "🔇 ไม่มีข่าว", "unclear": "❔ ไม่ชัด"}

_LOCK = globals().get("_LOCK") or threading.Lock()
STATUS = globals().get("STATUS") or {"state": "ยังไม่เริ่ม", "at": None, "err": None}
_THREAD_NAME = "fq-aiauto"


def _now():
    return datetime.strptime(q.now_th("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M")


def _fmt(t):
    return t.strftime("%Y-%m-%d %H:%M")


def _pt(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None


def load(data_dir):
    try:
        with open(os.path.join(data_dir, AIA_FILE), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.setdefault("ai", {})          # rid -> {"n": ครั้งที่ลอง, "at", "err", "ok"}
    d.setdefault("news", {})        # "mid|kind|side" -> ผลค้นข่าว
    d.setdefault("day", {})         # "ai|YYYY-MM-DD" / "news|YYYY-MM-DD" -> จำนวน
    return d


def save(data_dir, d):
    p = os.path.join(data_dir, AIA_FILE)
    tmp = q.tmp_name(p)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, p)


def _bump(d, kind, now):
    k = f"{kind}|{_fmt(now)[:10]}"
    d["day"][k] = d["day"].get(k, 0) + 1


def _used(d, kind, now):
    return d["day"].get(f"{kind}|{_fmt(now)[:10]}", 0)


def take(data_dir, kind, cap, now):
    """จองโควตา Gemini ของวันนี้ 1 ครั้ง บนไฟล์ใต้ล็อก -> True ถ้ายังไม่เกิน cap
    (24 ธ.ค. 2026: เดิมนับในตัวแปรของแต่ละเธรดแล้วเขียนทับไฟล์ + ตัวนับหายตอนรีบูต -> ⑩ ค้นเกินเพดาน 40/วัน)"""
    with _LOCK:
        dd = load(data_dir)
        if _used(dd, kind, now) >= cap:
            return False
        _bump(dd, kind, now)
        save(data_dir, dd)
        return True


def day_restore(state, data_dir):
    """state["aia_day"] -> ไฟล์ (ค่ามากกว่าชนะ) · ตัวนับรายวันไม่กลับเป็น 0 หลังรีบูต"""
    sd = state.get("aia_day") or {}
    if not sd:
        return
    with _LOCK:
        d = load(data_dir)
        ch = False
        for k, v in sd.items():
            if int(v) > d["day"].get(k, 0):
                d["day"][k] = int(v)
                ch = True
        if ch:
            save(data_dir, d)


# ----------------------------------------------------------------------------- ก) AI อัตโนมัติ
def ai_due(rec, now):
    """-> True ถ้าคู่นี้ถึงช่วงกด AI ให้อัตโนมัติ"""
    import askai as A
    d, why = A.eligible(rec)
    if why or not d:
        return False
    ko = A._ko(rec)
    if not ko:
        return False
    left = (ko - now).total_seconds() / 60
    return AIA_WIN[0] <= left <= AIA_WIN[1]


def step_ai(data_dir, key, opts, now=None):
    import askai as A
    import livescore as LS
    now = now or _now()
    if not (opts or {}).get("api_key"):
        return 0
    store = q.Store(data_dir)
    with _LOCK:
        d = load(data_dir)
    todo = []
    for r in store.history:
        if r.get("status") != "pending" or not r.get("id"):
            continue
        t = d["ai"].get(r["id"]) or {}
        if t.get("ok") or t.get("n", 0) >= AIA_TRIES:
            continue
        try:
            if ai_due(r, now):
                todo.append(r)
        except Exception:  # noqa
            continue
    done = 0
    for r in sorted(todo, key=lambda x: str(A._ko(x)))[:AIA_PER_TICK]:
        if not take(data_dir, "ai", AIA_DAY_MAX, now):
            break
        t = d["ai"].setdefault(r["id"], {"n": 0})
        t["n"] += 1
        t["at"] = _fmt(_now())
        try:
            isp = key if key and LS.calls_today() < LS.cap(AIA_ISP_STOP) else None
            st_ = q.Store(data_dir)                      # โหลดใหม่ก่อนเขียน (ข้อมูลล่าสุด)
            with q.gem_tag("🤖 AI อัตโนมัติ"):
                out = A.run(st_, r["id"], opts.get("model_ai") or A.MODEL_AI, opts["api_key"], isp_key=isp, data_dir=data_dir)
            out["auto"] = True
            st_.save()
            t.update(ok=True, err=None)
            done += 1
        except (SystemExit, Exception) as e:  # noqa
            t["err"] = f"{type(e).__name__}: {str(e)[:160]}"
        with _LOCK:
            dd = load(data_dir)
            dd["ai"][r["id"]] = t
            save(data_dir, dd)
    return done


# ----------------------------------------------------------------------------- ข) ⑩ ข่าวอธิบายราคาขยับ
SIDE_TH = {("hdp", "a"): "เจ้าบ้าน (แฮนดิแคป)", ("hdp", "b"): "ทีมเยือน (แฮนดิแคป)", ("ou", "a"): "สูง (ประตูรวม)", ("ou", "b"): "ต่ำ (ประตูรวม)"}

NEWS_PROMPT = """คุณคือผู้ตรวจข่าวฟุตบอลที่เคร่งครัดเรื่องข้อเท็จจริงและวันที่ ใช้ Google Search ค้นข่าวจริงเท่านั้น
คู่: @HOME@ (เจ้าบ้าน) v @AWAY@ (ทีมเยือน) · ลีก @LEAGUE@ · เตะ @KO@ (เวลาไทย UTC+7)
ราคาตลาดขยับแรงไปทาง "@SIDE@" ระหว่าง @FROM@ ถึง @AT@ (เวลาไทย)
@MOVE@

งาน: หาว่ามีข่าวที่ "เผยแพร่ไม่หลัง @AT@ (เวลาไทย)" ที่ทำให้ตลาดขยับไปทาง "@SIDE@" หรือไม่
ประเภทข่าวที่นับ: ตัวเจ็บ/แบน/กลับมา, ตัวจริงหลุดหรือประกาศ, หมุนทีม/พักตัว, เปลี่ยนโค้ช/ปัญหาภายใน, แรงจูงใจ/โปรแกรมแน่น, สนาม/อากาศ/การเดินทาง
ห้ามใช้ข่าวหรือผลที่เผยแพร่หลัง @AT@ · ห้ามเดา · ข้อเท็จจริงทุกข้อต้องมีแหล่ง (ชื่อเว็บหรือ URL) และวันที่เผยแพร่

ตอบเป็น JSON อย่างเดียว:
{"label": "news" | "none" | "unclear",
 "facts": [{"fact": "...", "team": "home|away", "supports": "moved|other|neutral", "source": "...", "date": "YYYY-MM-DD HH:MM หรือ YYYY-MM-DD"}],
 "summary": "สรุปสั้น ๆ ภาษาไทย 1 ประโยค"}
label: "news" = มีข่าวที่หนุนฝั่ง "@SIDE@" อย่างน้อย 1 ข้อ · "none" = ค้นแล้วไม่พบข่าวที่หนุน · "unclear" = ข่าวขัดกันหรือไม่แน่ใจ"""


def _side_text(kind, side):
    return SIDE_TH.get((kind, side), f"{kind}/{side}")


def _move_text(f):
    try:
        if "bid" in f:
            bk = {"31": "Sbobet", "47": "Pinnacle"}.get(str(f["bid"]), str(f["bid"]))
            return f"(เจ้า {bk} ขยับก่อนตลาด: {f.get('from')} → {f.get('to')} · ค่ากลางเจ้าอื่นเรต {f.get('line')})"
        return f"(ค่ากลางตลาด เรต/โอกาส {f.get('from')} → {f.get('to')} จาก {f.get('n')} เจ้า)"
    except Exception:  # noqa
        return ""


def _fact_ok(x, at):
    """ข้อเท็จจริงใช้ได้: มีแหล่ง มีวันที่ และวันที่ไม่หลังเวลาที่เห็นราคาขยับ"""
    if not isinstance(x, dict) or not str(x.get("fact") or "").strip() or not str(x.get("source") or "").strip():
        return False
    ds = str(x.get("date") or "").strip()
    if len(ds) >= 16 and _pt(ds):
        return _pt(ds) <= at
    try:
        return datetime.strptime(ds[:10], "%Y-%m-%d").date() <= at.date()
    except ValueError:
        return False


def judge(raw, res, at):
    """คำตอบ Gemini -> ป้ายตามกฎที่เขียนไว้ (ไม่เชื่อป้ายของ AI ตรง ๆ)"""
    if not isinstance(raw, dict):
        return "unclear", [], "ตอบผิดรูปแบบ"
    facts = [x for x in (raw.get("facts") or []) if _fact_ok(x, at)]
    sup = [x for x in facts if str(x.get("supports") or "") == "moved"]
    oth = [x for x in facts if str(x.get("supports") or "") == "other"]
    lab = str(raw.get("label") or "").strip().lower()
    if not res.get("searched"):
        out = "unclear"
    elif sup and not oth:
        out = "news"
    elif not sup and lab == "none":
        out = "none"
    else:
        out = "unclear"
    keep = [{k: str(x.get(k) or "")[:200] for k in ("fact", "team", "supports", "source", "date")} for x in facts[:5]]
    return out, keep, str(raw.get("summary") or "")[:200]


def candidates(db, now):
    """ไม้ ⑤/⑧ ที่นับเข้าการทดสอบ ยังไม่เตะ (เหลือ ≥ AIN_MIN_LEAD นาที) -> {"mid|kind|side": flag ตัวแรกที่เห็น}"""
    import apimove as MV
    import apisharp as SH
    out = {}
    for src, mod, fl in (("move", MV, (db.get("move") or {}).get("flags") or {}),
                         ("sharp", SH, (db.get("sharp") or {}).get("flags") or {})):
        for f in fl.values():
            try:
                if not mod.counted(f) or f.get("at", "") < AIN_FROM:
                    continue
                ko = _pt(f.get("ko"))
                if not ko or (ko - now).total_seconds() / 60 < AIN_MIN_LEAD:
                    continue
            except Exception:  # noqa
                continue
            k = f'{f["mid"]}|{f["kind"]}|{f["side"]}'
            if k not in out or f.get("at", "") < out[k].get("at", ""):
                out[k] = dict(f, _src=src)
    return out


def check_news(f, opts):
    """ค้นข่าว 1 ครั้งสำหรับไม้ f -> dict ที่เก็บ"""
    nm = str(f.get("name") or " v ").split(" v ", 1)
    at = _pt(f.get("at"))
    rep = {"@HOME@": nm[0], "@AWAY@": nm[1] if len(nm) > 1 else "", "@LEAGUE@": f.get("league") or "ไม่ระบุ", "@KO@": f.get("ko"),
           "@SIDE@": _side_text(f["kind"], f["side"]), "@FROM@": f.get("prev_at") or "รอบดึงราคาก่อนหน้า", "@AT@": f.get("at"),
           "@MOVE@": _move_text(f)}
    p = NEWS_PROMPT
    for k, v in rep.items():
        p = p.replace(k, str(v))
    import askai as A
    res = q.gemini_search(p, opts.get("model_ai") or A.MODEL_AI, opts["api_key"], max_tokens=4096, temperature=0.1)
    raw = q.parse_json_reply(res.get("text") or "")
    lab, facts, summ = judge(raw, res, at)
    return {"label": lab, "facts": facts, "summary": summ, "searched": bool(res.get("searched")),
            "at": _fmt(_now()), "seen": f.get("at"), "ko": f.get("ko"), "name": f.get("name"), "league": f.get("league"),
            "mid": f["mid"], "kind": f["kind"], "side": f["side"], "src": f.get("_src"),
            "n_src": len(res.get("sources") or [])}


def step_news(data_dir, opts, now=None):
    import apiodds as AO
    now = now or _now()
    if not (opts or {}).get("api_key"):
        return 0
    try:
        db = AO.load(data_dir)
    except Exception:  # noqa
        return 0
    with _LOCK:
        d = load(data_dir)
    todo = [(k, f) for k, f in sorted(candidates(db, now).items(), key=lambda x: x[1].get("at", "")) if k not in d["news"]]
    done = 0
    for k, f in todo[:AIN_PER_TICK]:
        if not take(data_dir, "news", AIN_DAY_MAX, now):
            break
        try:
            with q.gem_tag("⑩ ข่าวราคาขยับ"):
                out = check_news(f, opts)
        except (SystemExit, Exception) as e:  # noqa
            out = {"label": "unclear", "err": f"{type(e).__name__}: {str(e)[:160]}", "at": _fmt(_now()), "seen": f.get("at"),
                   "ko": f.get("ko"), "name": f.get("name"), "mid": f["mid"], "kind": f["kind"], "side": f["side"]}
        with _LOCK:
            dd = load(data_dir)
            dd["news"][k] = out
            save(data_dir, dd)
        done += 1
    with _LOCK:                                          # ล้างของเก่าในไฟล์
        dd = load(data_dir)
        lim = _fmt(now - timedelta(days=AIN_KEEP_DAYS))
        old = [k for k, v in dd["news"].items() if (v.get("ko") or "") < lim]
        oldd = [k for k in dd["day"] if k.split("|")[-1] < lim[:10]]
        if old or oldd:
            for k in old:
                dd["news"].pop(k)
            for k in oldd:
                dd["day"].pop(k)
            save(data_dir, dd)
    return done


# ----------------------------------------------------------------------------- ค) 🏷️ เหตุผลที่ราคาปิดขยับ (21 ธ.ค. 2026)
WHY_FROM = "2026-12-19 00:00"   # ระเบียนที่สร้างตั้งแต่ (ยุคราคา API)
WHY_DAY_MAX = 40
WHY_PER_TICK = 3
WHY_CATS = {"injury": "🩹 ตัวเจ็บ/แบน", "lineup": "📋 ตัวจริง/หมุนทีม", "motivation": "🎯 แรงจูงใจ/โปรแกรม",
            "coach": "👔 โค้ช/ภายในทีม", "conditions": "🌧️ สนาม/อากาศ/เดินทาง", "other": "📰 ข่าวอื่น",
            "none": "💰 ไม่พบข่าว (เงิน/ตลาด)", "unclear": "❔ ไม่ชัด"}

WHY_PROMPT = """คุณคือผู้ตรวจข่าวฟุตบอลที่เคร่งครัดเรื่องข้อเท็จจริงและวันที่ ใช้ Google Search ค้นข่าวจริงเท่านั้น
คู่: @HOME@ (เจ้าบ้าน) v @AWAY@ (ทีมเยือน) · ลีก @LEAGUE@ · เตะ @KO@ (เวลาไทย UTC+7)
ราคาตอนวิเคราะห์ (@ANA@) → ราคาปิด (ก่อนเตะ): ตลาดไหลไปทาง "@SIDE@" (@MOVE@)

งาน: หาเหตุผลที่ราคาไหลไปทาง "@SIDE@" จากข่าวที่เผยแพร่ระหว่าง @ANA@ ถึงเวลาเตะ (เวลาไทย) เท่านั้น
ห้ามใช้ผลการแข่งขันหรือเหตุการณ์ในเกม · ห้ามเดา · ข้อเท็จจริงทุกข้อต้องมีแหล่ง (ชื่อเว็บหรือ URL) และวันที่เผยแพร่

ตอบเป็น JSON อย่างเดียว:
{"cat": "injury" | "lineup" | "motivation" | "coach" | "conditions" | "other" | "none",
 "facts": [{"fact": "...", "team": "home|away", "source": "...", "date": "YYYY-MM-DD HH:MM หรือ YYYY-MM-DD"}],
 "summary": "สรุปสั้น ๆ ภาษาไทย 1 ประโยค"}
cat = เหตุผลหลัก: injury ตัวเจ็บ/แบน/กลับมา · lineup ตัวจริงประกาศ/หลุด/หมุนทีม · motivation แรงจูงใจ/โปรแกรมแน่น/บอลถ้วย
· coach เปลี่ยนโค้ช/ปัญหาภายใน · conditions สนาม/อากาศ/การเดินทาง · other ข่าวอื่น · none ค้นแล้วไม่พบข่าวที่อธิบาย (น่าจะเป็นเงิน/ตลาด)"""


def why_due(r):
    """ระเบียนที่ควรติดป้าย: จบแล้ว · สร้างตั้งแต่ WHY_FROM · ราคาปิดขยับชัด · ยังไม่มีป้าย -> clv_lean หรือ None"""
    if r.get("status") != "settled" or r.get("why_close") or str(r.get("created") or "") < WHY_FROM:
        return None
    try:
        ln = q.clv_lean(r)
    except Exception:  # noqa
        return None
    if not ln or ln.get("suspect") or not ln.get("market"):
        return None
    return ln


def why_judge(raw, res, ko):
    """คำตอบ -> ป้าย (ต้องมีข้อเท็จจริงที่มีแหล่งและวันที่ไม่หลังเวลาเตะ จึงเชื่อหมวดข่าว)"""
    if not isinstance(raw, dict):
        return "unclear", [], "ตอบผิดรูปแบบ"
    facts = [x for x in (raw.get("facts") or []) if ko is None or _fact_ok(x, ko)]
    cat = str(raw.get("cat") or "").strip().lower()
    if not res.get("searched"):
        cat = "unclear"
    elif cat not in WHY_CATS or cat == "unclear":
        cat = "unclear"
    elif cat != "none" and not facts:
        cat = "unclear"
    keep = [{k: str(x.get(k) or "")[:200] for k in ("fact", "team", "source", "date")} for x in facts[:4]]
    return cat, keep, str(raw.get("summary") or "")[:200]


def why_one(r, ln, opts):
    import askai as A
    f = r.get("features") or {}
    ko = A._ko(r)
    v = ln.get("clv") or 0
    rep = {"@HOME@": f.get("home"), "@AWAY@": f.get("away"), "@LEAGUE@": f.get("league") or (r.get("match") or {}).get("league") or "ไม่ระบุ",
           "@KO@": ko.strftime("%Y-%m-%d %H:%M") if ko else "ไม่ทราบ", "@ANA@": str(r.get("created") or "")[:16],
           "@SIDE@": ln.get("name"), "@MOVE@": f"{ln.get('strength')} · ขยับ {v * 100:+.1f}%"}
    p = WHY_PROMPT
    for k, x in rep.items():
        p = p.replace(k, str(x))
    res = q.gemini_search(p, opts.get("model_ai") or A.MODEL_AI, opts["api_key"], max_tokens=4096, temperature=0.1)
    cat, facts, summ = why_judge(q.parse_json_reply(res.get("text") or ""), res, ko)
    return {"cat": cat, "facts": facts, "summary": summ, "searched": bool(res.get("searched")), "at": _fmt(_now()),
            "side": ln.get("market"), "n_src": len(res.get("sources") or [])}


def step_why(data_dir, opts, now=None):
    now = now or _now()
    if not (opts or {}).get("api_key"):
        return 0
    with _LOCK:
        d = load(data_dir)
    if _used(d, "why", now) >= WHY_DAY_MAX:
        return 0
    store = q.Store(data_dir)
    todo = []
    for r in store.history:
        ln = why_due(r)
        if ln and d.setdefault("why_try", {}).get(r.get("id"), 0) < AIA_TRIES:
            todo.append((r, ln))
    todo.sort(key=lambda x: str(x[0].get("created") or ""), reverse=True)    # ใหม่สุดก่อน
    done = 0
    for r, ln in todo[:WHY_PER_TICK]:
        if not take(data_dir, "why", WHY_DAY_MAX, now):
            break
        d["why_try"][r["id"]] = d["why_try"].get(r["id"], 0) + 1
        try:
            with q.gem_tag("🏷️ เหตุผลราคาปิด"):
                out = why_one(r, ln, opts)
        except (SystemExit, Exception):  # noqa
            out = None
        if out:
            st_ = q.Store(data_dir)
            rr = next((x for x in st_.history if x.get("id") == r["id"]), None)
            if rr is not None and not rr.get("why_close"):
                rr["why_close"] = out
                st_.save()
                done += 1
        with _LOCK:
            dd = load(data_dir)
            dd.setdefault("why_try", {})[r["id"]] = d["why_try"][r["id"]]
            save(data_dir, dd)
    return done


_TG_LOCK = threading.Lock()


def step_tg_close(data_dir, now=None):
    """📋 ข้อความสรุปคู่วิเคราะห์อัตโนมัติเข้า Telegram (23 ธ.ค. 2026 เจ้าของสั่ง: ส่งตอนได้ราคาปิด CLV)
    -> ระบบหลัก + บทสรุป + 🧭 CLV อัตโนมัติ + กฎอ่านจากราคาปิด + 🏷️ เหตุผล · ครั้งเดียวต่อคู่ (ระเบียนในไฟล์นี้ "tg_close") · ดูอย่างเดียว"""
    import telebot as TB
    if not TB.ready():
        return 0
    if not _TG_LOCK.acquire(blocking=False):
        return 0
    try:
        return _tg_close(TB, data_dir, now)
    finally:
        _TG_LOCK.release()


def _tg_close(TB, data_dir, now):
    with _LOCK:
        d = load(data_dir)
    sent, tries = d.get("tg_close") or {}, d.get("why_try") or {}
    hist = q.hist_ro(data_dir)                          # อ่านอย่างเดียว ใช้ของที่อ่านไว้ถ้าไฟล์ไม่เปลี่ยน (เดิมโหลด 30 MB ทุกนาที)
    todo = [r for r in hist if r.get("id") not in sent and TB.close_due(r, tries.get(r.get("id"), 0), now)]
    if not todo:
        return 0
    n = 0
    marks = {}
    for r in [r for r in todo if TB.close_late(r, now)]:
        marks[r["id"]] = "late"                           # ค้างนานเกินหลังเตะ (เธรดไม่ได้ทำงานช่วงนั้น) -> ไม่ส่งย้อนหลัง
    todo = [r for r in todo if r["id"] not in marks]
    for r in todo[:5]:
        ok = TB.send_close(data_dir, r, hist)
        if ok is None and "a" in TB._state_off(data_dir):
            break                                         # ปิดระบบ "a" -> ไม่ส่งและไม่ทำเครื่องหมาย (เปิดใหม่แล้วส่งต่อ)
        marks[r["id"]] = (now or _now()).strftime("%Y-%m-%d %H:%M") if ok is not False else "x"
        n += bool(ok)
    with _LOCK:
        dd = load(data_dir)
        dd.setdefault("tg_close", {}).update(marks)
        save(data_dir, dd)
    return n


def why_stats(history):
    """หมวดเหตุผลที่ราคาปิดขยับ x CLV Auto ของระบบหลักอ่านถูก/ผิด (ทิศเดียวกับราคาปิดไหม) -> {หมวด: {...}}"""
    import greenflow as GF
    out = {}
    for r in history:
        w = r.get("why_close") or {}
        if not w.get("cat"):
            continue
        o = out.setdefault(w["cat"], {"n": 0, "ok": 0, "bad": 0, "flat": 0, "na": 0})
        o["n"] += 1
        try:
            s = GF.signal(r)
            x = next((x for x in (s or {}).get("rels") or () if x[0] == "ระบบหลัก"), None)
            ln = q.clv_lean(r)
        except Exception:  # noqa
            x, ln = None, None
        if not x or not ln or not ln.get("market") or x[1] not in (ln.get("sys"), q._PAIR4.get(ln.get("sys"))):
            o["na"] += 1
        elif x[2] == "flat":
            o["flat"] += 1
        elif (x[2] == "green") == (ln["market"] == x[1]):
            o["ok"] += 1
        else:
            o["bad"] += 1
    return out


# ----------------------------------------------------------------------------- state (ซิงก์ขึ้นชีต) + ผล
def mirror(state, data_dir, now=None):
    """หน้าเว็บเรียก: ป้ายข่าวแบบย่อ -> state["ai_news"] · ไม้ที่ปิดแล้ว -> state["ai_news_done"] -> True ถ้ามีการเปลี่ยน"""
    now = now or _now()
    with _LOCK:
        d = load(data_dir)
    ch = False
    lim_d = _fmt(now - timedelta(days=2))[:10]           # ตัวนับรายวัน (โควตา Gemini) -> state · หลังรีบูตไม่เริ่มนับ 0 ใหม่
    old_d = state.get("aia_day") or {}
    new_d = {k: max(int(v), int(old_d.get(k, 0))) for k, v in d["day"].items() if k.split("|")[-1] >= lim_d}
    new_d.update({k: v for k, v in old_d.items() if k not in new_d and k.split("|")[-1] >= lim_d})
    if new_d != old_d:
        state["aia_day"] = new_d
        ch = True
    try:
        ch = bool(q.gem_mirror(state)) | ch
    except Exception:  # noqa
        pass
    sn = state.setdefault("ai_news", {})
    for k, v in d["news"].items():
        if k not in sn and v.get("label"):
            sn[k] = [v["label"], v.get("seen"), v.get("ko"), str(v.get("summary") or "")[:60]]
            ch = True
    done = state.setdefault("ai_news_done", [])
    have = {x[0] for x in done}
    units = _units(state)
    lim = _fmt(now - timedelta(days=AIN_KEEP_DAYS))
    for k in list(sn):
        if k in units and k not in have:
            done.append([k, sn[k][0], units[k], sn[k][1]])
            have.add(k)
            ch = True
        if k in have or (sn[k][2] or "") < lim:
            sn.pop(k)
            ch = True
    return ch


def restore(state, data_dir):
    """หลังรีบูต: ป้ายที่ยังไม่ปิดใน state -> ไฟล์ (ไม่ค้นซ้ำ ไม่เขียนทับ)"""
    try:
        day_restore(state, data_dir)
        q.gem_mirror(dict(state))                        # เติมตัวนับ Gemini ในหน่วยความจำจาก state
    except Exception:  # noqa
        pass
    sn = state.get("ai_news") or {}
    if not sn:
        return
    with _LOCK:
        d = load(data_dir)
        add = {k: {"label": v[0], "seen": v[1], "ko": v[2], "summary": v[3], "restored": True,
                   "mid": k.split("|")[0], "kind": k.split("|")[1], "side": k.split("|")[2]}
               for k, v in sn.items() if k not in d["news"]}
        if add:
            d["news"].update(add)
            save(data_dir, d)


def _units(state):
    """"คู่|ตลาด|ฝั่ง" -> CLV จากไม้ที่ปิดแล้ว: ⑤ ก่อน (ราคาปิดเรตเดิม) ไม่งั้น ⑧ ที่เห็นก่อน"""
    out = {}
    for src in ("api_move", "api_sharp"):
        for f in sorted(state.get(src) or [], key=lambda x: x.get("at", "")):
            cl = f.get("close") or {}
            if cl.get("clv") is None or f.get("at", "") < AIN_FROM:
                continue
            k = f'{f.get("mid")}|{f.get("kind")}|{f.get("side")}'
            if k not in out:
                out[k] = cl["clv"]
    return out


def _grp(xs):
    n = len(xs)
    mean = sum(xs) / n if n else None
    sd = _st.pstdev(xs) if n > 1 else None
    z = mean / (sd / math.sqrt(n)) if n > 1 and sd else None
    if n < AIN_NEED:
        status, verdict = "wait", f"รอข้อมูล: {n}/{AIN_NEED} ไม้"
    elif mean is not None and mean >= AIN_CLV and z is not None and z >= AIN_Z:
        status, verdict = "pass", "ผ่าน"
    else:
        status, verdict = "fail", "ไม่ผ่าน"
    return {"n": n, "mean": mean, "z": z, "status": status, "verdict": verdict}


def stats(state):
    done = state.get("ai_news_done") or []
    return {lab: _grp([float(x[2]) for x in done if x[1] == lab and x[2] is not None]) for lab in ("news", "none")} | {
        "unclear": sum(1 for x in done if x[1] == "unclear"), "open": len(state.get("ai_news") or {})}


# ----------------------------------------------------------------------------- เธรด
BGM_GAP = 300                   # วินาที: สำรองผล AI/⑩/⑪/ตารางทีม/สรุปรายวัน/คิว API ขึ้น state ทุกเท่านี้ (เดิมทำเฉพาะตอนเปิดหน้า)


def q_hist(data_dir):
    import football_quant_v58 as q
    return q.hist_ro(data_dir)


def bg_mirror(data_dir):
    """ไฟล์ในเครื่อง -> state (+ ชีต) โดยเธรดเบื้องหลัง · ไฟล์หายตอนรีบูต ของที่ยังไม่ขึ้น state จึงหาย -> True ถ้าบันทึก"""
    import football_quant_v58 as q
    if time.time() - STATUS.get("_bgm_t", 0) < BGM_GAP:
        return False
    STATUS["_bgm_t"] = time.time()
    st_ = q.Store(data_dir)
    ch = mirror(st_.state, data_dir)
    for name in ("teammap", "daily", "aidir", "apiauto", "weekly", "afb"):
        try:
            ch = bool(__import__(name).mirror(st_.state, data_dir)) | ch
        except Exception:  # noqa
            pass
    if ch:
        st_.save()
    STATUS["bgm_at"] = _fmt(_now())
    return ch


def _loop(data_dir, ver):
    try:                                                 # ตัวนับรายวันจาก state ก่อนเริ่มเรียก Gemini (หลังรีบูต)
        _st = q.Store(data_dir).state
        day_restore(_st, data_dir)
        q.gem_mirror(dict(_st))
    except Exception:  # noqa
        pass
    while True:
        mod = sys.modules.get("aiauto")
        if mod is None or getattr(mod, "AIA_VER", None) != ver:
            return
        opts, key, on = mod.STATUS.get("_opts"), mod.STATUS.get("_key"), mod.STATUS.get("_on", True)
        if getattr(q, "GEM_PAUSED", False):              # ⏸️ พัก AI ทั้งหมด: ไม่เรียก Gemini แต่ยังสำรองผลขึ้น state
            mod.STATUS.update(state="พัก AI")
            try:
                mod.bg_mirror(data_dir)
            except Exception as e:  # noqa
                mod.STATUS["mirror_err"] = f"{type(e).__name__}: {str(e)[:120]}"
        elif opts and opts.get("api_key") and on:
            try:
                a = mod.step_ai(data_dir, key, opts) if q.gem_job_ok("ai") else 0
                b = mod.step_news(data_dir, opts) if q.gem_job_ok("news") else 0
                c = 0                                       # 🏷️ เหตุผลราคาปิด: ยกเลิก 24 ธ.ค. 2026 (เจ้าของ: เปลืองเครดิต ดูเทียบอย่างเดียว) · step_why ยังอยู่แต่ไม่เรียก
                try:                                   # ⑪ AI ทายทิศราคาปิด (aidir.py)
                    import aidir as AID
                    n11 = AID.step(data_dir, opts) if q.gem_job_ok("dir") else 0
                    if n11:
                        mod.STATUS["dir_last"] = f"{_fmt(mod._now())} ถาม {n11} คู่"
                except Exception as e:  # noqa
                    mod.STATUS["dir_err"] = f"{type(e).__name__}: {str(e)[:120]}"
                try:                                   # 📰 สรุปรายวัน (daily.py) ครั้งเดียวต่อวันหลัง 08:00
                    import daily as DS
                    ds = DS.step(data_dir, opts) if q.gem_job_ok("daily") else None
                    if ds:
                        mod.STATUS["ds"] = ds
                except Exception as e:  # noqa
                    mod.STATUS["ds_err"] = f"{type(e).__name__}: {str(e)[:120]}"
                try:                                   # 🗓️ AI ทบทวนรายสัปดาห์ (weekly.py) วันจันทร์หลัง 09:00
                    import weekly as WK
                    wk = WK.step(data_dir, opts) if q.gem_job_ok("weekly") else None
                    if wk:
                        mod.STATUS["wk"] = wk
                except Exception as e:  # noqa
                    mod.STATUS["wk_err"] = f"{type(e).__name__}: {str(e)[:120]}"
                try:                                   # สำรองผลขึ้น state + ชีตเอง ไม่ต้องรอเปิดแอป (22 ธ.ค. 2026)
                    mod.bg_mirror(data_dir)
                except Exception as e:  # noqa
                    mod.STATUS["mirror_err"] = f"{type(e).__name__}: {str(e)[:120]}"
                mod.STATUS.update(state="ทำงานอยู่", err=None,
                                  **({"at": _fmt(mod._now()), "last": f"AI {a} · ข่าว {b} · เหตุผลราคาปิด {c}"} if a or b or c else {}))
            except (SystemExit, Exception) as e:  # noqa  # sys.exit จาก q._post_json ต้องไม่ทำให้เธรดหยุด
                mod.STATUS.update(state="ผิดพลาด", at=_fmt(mod._now()), err=f"{type(e).__name__}: {str(e)[:160]}")
        elif not on:
            mod.STATUS.update(state="ปิดอยู่")
        time.sleep(AIA_TICK)


def ensure(data_dir, key, opts=None, on=True, af_key=None):
    """เริ่มเธรด (ครั้งเดียวต่อเซิร์ฟเวอร์) · อัปเดตค่าตั้ง Gemini/คีย์/สวิตช์ทุกครั้งที่หน้าเว็บโหลด (แอดมิน)"""
    STATUS["_key"] = key
    STATUS["_on"] = bool(on)
    try:
        import apifootball as _AF
        _off = _AF.AF_OFF
    except Exception:  # noqa
        _off = False
    if _off:
        STATUS["_af"] = None                              # งดใช้ API-Football -> ตารางจับคู่ทีม/ทดสอบราคา/สำรองหยุดหมด
    elif af_key:
        STATUS["_af"] = af_key
    if opts and opts.get("api_key"):
        STATUS["_opts"] = {k: opts.get(k) for k in ("api_key", "model_ai", "model_sum")}
    name = f"{_THREAD_NAME}-{AIA_VER}"
    if any(t.name == name and t.is_alive() for t in threading.enumerate()):
        return
    threading.Thread(target=_loop, args=(data_dir, AIA_VER), name=name, daemon=True).start()


_LOADED_AT = time.time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

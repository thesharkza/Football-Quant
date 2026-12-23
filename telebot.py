"""📨 แจ้งเตือนผ่าน Telegram จากเธรดเบื้องหลัง (22 ธ.ค. 2026 เจ้าของขอ: ให้ระบบทำงานเหมือนบอทตลอดเวลา)

ส่งเมื่อพบคู่ใหม่ที่ผ่านเงื่อนไข (ยังไม่เตะ):
- 🔎 ราคาหลุด ④ (กฎรุ่นปัจจุบัน)
- 🌊 ทฤษฎีราคาไหล ⑦ (ไม้ที่นับ)
- 🌊 ⑬ ราคาไหลต่อเนื่อง
- ⑫ สูงครึ่งแรกอัตโนมัติ: ส่งหลังมีราคาปิดแล้วเท่านั้น = รอบดึงล่าสุด ≤ FHA_CLOSE_MAX นาทีก่อนเตะ และยังเข้าเงื่อนไข (ก่อนเตะ)
แสดงผลอย่างเดียว ไม่เปลี่ยนกฎหรือการนับของระบบใด

ตั้งค่าใน Streamlit Secrets: TELEGRAM_BOT_TOKEN (จาก @BotFather) · TELEGRAM_CHAT_ID (หลายห้องคั่นด้วย ,)
ไม่ได้ตั้ง = ไม่ส่งและไม่ทำเครื่องหมายว่าส่งแล้ว (ตั้งทีหลัง คู่ที่ยังไม่เตะจะถูกส่ง)
คู่ที่ส่งแล้วเก็บใน api_odds.json "tg" และสำรองใน state["tg_sent"] (apiodds.apply) กันส่งซ้ำหลังรีบูต
"""
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

TG_VER = 1
TG_MAX_STEP = 15                  # ข้อความต่อรอบสูงสุด (ที่เหลือส่งรอบถัดไป)
TG_GAP = 1.1                      # วินาทีระหว่างข้อความ (Telegram จำกัดราว 1 ข้อความ/วินาทีต่อห้อง)
TG_KEEP_H = 36                    # เก็บคีย์ที่ส่งแล้วกี่ชั่วโมงหลังเตะ
_CONF = {"token": None, "chats": []}
STATUS = {}


def set_conf(token, chats):
    """app เรียกทุกครั้งที่เปิดหน้า (ค่าอยู่ในหน่วยความจำเท่านั้น)"""
    _CONF["token"] = (token or "").strip() or None
    if isinstance(chats, str):
        chats = [c.strip() for c in chats.split(",")]
    _CONF["chats"] = [str(c).strip() for c in (chats or []) if str(c).strip()]


def _secret(name):
    v = os.environ.get(name)
    if not v:
        try:
            import streamlit as st
            v = st.secrets.get(name)
        except Exception:  # noqa
            v = None
    return str(v).strip().strip('"').strip("'") if v else None


def conf():
    tok, chats = _CONF["token"], _CONF["chats"]
    if not tok:
        tok = _secret("TELEGRAM_BOT_TOKEN")
    if not chats:
        c = _secret("TELEGRAM_CHAT_ID")
        chats = [x.strip() for x in c.split(",") if x.strip()] if c else []
    return tok, chats


def ready():
    tok, chats = conf()
    return bool(tok and chats)


def _call(method, params, tok=None, timeout=12):
    tok = tok or conf()[0]
    if not tok:
        raise RuntimeError("ยังไม่ได้ตั้ง TELEGRAM_BOT_TOKEN")
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/{method}", data=data)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            out = json.loads(e.read().decode("utf-8"))
        except Exception:  # noqa
            raise RuntimeError(f"HTTP {e.code}") from None
    if not out.get("ok"):
        raise RuntimeError(str(out.get("description") or out)[:200])
    return out.get("result")


def send(text, chats=None):
    """ส่งข้อความไปทุกห้อง -> จำนวนห้องที่ส่งสำเร็จ (ข้อผิดพลาดล่าสุดอยู่ใน STATUS["err"])"""
    tok, cs = conf()
    cs = chats or cs
    n = 0
    for c in cs:
        try:
            _call("sendMessage", {"chat_id": c, "text": text[:4000], "disable_web_page_preview": "true"}, tok)
            n += 1
        except Exception as e:  # noqa
            STATUS["err"] = f"{type(e).__name__}: {str(e)[:160]}"
    return n


def find_chats():
    """ห้องที่เพิ่งคุยกับบอท (getUpdates) -> [(chat_id, ชื่อ)] · ใช้หา TELEGRAM_CHAT_ID"""
    res = _call("getUpdates", {"limit": 50}) or []
    out = {}
    for u in res:
        m = u.get("message") or u.get("channel_post") or u.get("my_chat_member") or {}
        c = m.get("chat") or {}
        if c.get("id") is not None:
            out[str(c["id"])] = c.get("title") or " ".join(x for x in (c.get("first_name"), c.get("last_name")) if x) or c.get("username") or ""
    return list(out.items())


# ---------------------------------------------------------------- ข้อความ
def _hdp(x):
    return "0" if abs(x) < 1e-9 else f"{x:+g}"


def _teams(name):
    p = str(name or "").split(" v ", 1)
    return (p[0], p[1]) if len(p) == 2 else ("เจ้าบ้าน", "ทีมเยือน")


def _pick(f, side_th):
    """ฝั่งที่แทง + เรต (แฮนดิแคปมุมฝั่งนั้น ใช้ชื่อทีม)"""
    if f["kind"] == "hdp":
        h, a = _teams(f.get("name"))
        return f'{h if f["side"] == "a" else a} {_hdp(f["line"] if f["side"] == "a" else -f["line"])} (แฮนดิแคป)'
    return f'{side_th.get(("ou", f["side"]), f["side"])} {f["line"]:g}'


def _head(icon, title, f):
    return f'{icon} {title}\n⚽ {f.get("name")}\n🏆 {f.get("league") or "-"}\n⏰ เตะ {str(f.get("ko"))[5:16]}'


def _book(code):
    try:
        import apiodds as AO
        return AO.book_label(code)
    except Exception:  # noqa
        return str(code)


TAIL = "\n🧻 ไม้กระดาษ (ยังไม่มีระบบผ่านเกณฑ์) · ข้อมูลช้า ~2 นาที ตรวจน้ำจริงก่อน"


def items(db, now):
    """คู่ที่ควรแจ้งตอนนี้ -> {คีย์: (เวลาเตะ, ข้อความ)}"""
    import apiflow as FL
    import apiscan as SC
    import apitrend as TR
    import fhauto as FA
    t = now.strftime("%Y-%m-%d %H:%M")
    out = {}
    for f in ((db.get("scan") or {}).get("flags") or {}).values():
        if f.get("ko", "") <= t or f.get("rv") != SC.AS_RV:
            continue
        out[f's|{f.get("mid")}|{f["kind"]}|{f["side"]}|{f.get("cid")}'] = (f["ko"], _head("🔎", "ราคาหลุด ④", f)
            + f'\n🎯 แทง {_pick(f, SC.SIDE_TH)} @{f["w"]:.2f} ({_book(f.get("cid"))})\n📊 ได้เปรียบ {f["ev"]:+.1%} เทียบราคากลาง' + TAIL)
    fl = db.get("flow") or {}
    if FL.fresh(fl):
        for f in (fl.get("flags") or {}).values():
            if f.get("ko", "") <= t or not FL.counted(f):
                continue
            op = (f.get("open") or [None])[0]
            ex = "" if op is None else ("\n📈 เรต " + (f'{_hdp(op)} → {_hdp(f["line"])} (มุมเจ้าบ้าน)' if f["kind"] == "hdp" else f'{op:g} → {f["line"]:g}'))
            out[f'f|{f.get("mid")}|{f["kind"]}'] = (f["ko"], _head("🌊", "ทฤษฎีราคาไหล ⑦", f)
                + f'\n🎯 แทง {_pick(f, FL.SIDE_TH)} @{f["w"]:.2f} ({_book(f.get("book"))})' + ex
                + f'\n📋 {FL.RULE_TH.get(f.get("rule"), f.get("rule"))}' + TAIL)
    for f in ((db.get("trend") or {}).get("flags") or {}).values():
        if f.get("ko", "") <= t:
            continue
        op = (f.get("open") or [None])[0]
        mv = "" if op is None else (f'{_hdp(op)} → {_hdp(f["line"])} (มุมเจ้าบ้าน)' if f["kind"] == "hdp" else f'{op:g} → {f["line"]:g}')
        out[f't|{f.get("mid")}|{f["kind"]}'] = (f["ko"], _head("🌊", "⑬ ราคาไหลต่อเนื่อง", f)
            + f'\n🎯 แทง {_pick(f, TR.SIDE_TH)} @{f["w"]:.2f} ({_book(f.get("book"))})'
            + f'\n📈 เรต {mv} · ไหล {f.get("steps")} ช่วง\n💧 น้ำฝั่งนี้ เปิด {(f.get("w_open") or 0):.2f} → ตอนนี้ {(f.get("w_now") or 0):.2f}'
            + f'\n📋 {TR.RULE_TH.get(f.get("rule"), f.get("rule"))}' + TAIL)
    for c in ((db.get("fhauto") or {}).get("cand") or {}).values():
        if c.get("ko", "") <= t or not ((c.get("ok") and c["ko"] >= FA.FHA_FROM) or (c.get("okb") and c["ko"] >= FA.FHB_FROM)):
            continue
        try:
            lead = (datetime.strptime(c["ko"], "%Y-%m-%d %H:%M") - datetime.strptime(c["at"], "%Y-%m-%d %H:%M")).total_seconds() / 60
        except (KeyError, ValueError):
            continue
        if lead > FA.FHA_CLOSE_MAX:
            continue                                   # ยังไม่มีราคาปิด
        op, cl, best = c.get("open") or [None] * 4, c.get("close") or [None] * 4, c.get("best")
        tip = (f'\n🎯 แทง สูงครึ่งแรก {cl[0]:g} @{cl[1]:.2f} (ค่ากลาง)' + (f' · ดีสุด @{best[0]:.2f} ({_book(best[1])})' if best else ""))
        if c.get("ok") and c["ko"] >= FA.FHA_FROM:
            out[f'h|{c.get("mid")}'] = (c["ko"], _head("🤖", "⑫ สูงครึ่งแรกอัตโนมัติ (ราคาปิดแล้ว)", c) + tip
                + f'\n📈 เรตครึ่งแรก เปิด {op[0]:g} → ปิด {cl[0]:g}\n💧 น้ำสูง {op[1]:.2f} → {cl[1]:.2f} · น้ำต่ำ {op[2]:.2f} → {cl[2]:.2f}'
                + f'\n🕒 ราคาปิดรอบ {c["at"][11:16]}' + TAIL)
        if c.get("okb") and c["ko"] >= FA.FHB_FROM:        # ⑫b ต่อ ≥ 1.5 + สูง ≥ 3.5 (23 ธ.ค. 2026)
            hf, fo = (c.get("hf") or {}).get("c") or [0] * 4, (c.get("fo") or {}).get("c") or [0] * 4
            out[f'b|{c.get("mid")}'] = (c["ko"], _head("🤖", "⑫b สูงครึ่งแรก · ต่อ ≥ 1.5 + สูง ≥ 3.5 (ราคาปิดแล้ว)", c) + tip
                + f'\n📊 เต็มเวลา ต่อ {abs(hf[0]):g} ({"เจ้าบ้าน" if hf[0] < 0 else "ทีมเยือน"}ต่อ) · สูง/ต่ำ {fo[0]:g}'
                + f'\n🕒 ราคาปิดรอบ {c["at"][11:16]}' + TAIL)
    return out


# ---------------------------------------------------------------- รอบทำงาน (apiodds loop)
SYSTEMS = {"s": "🔎 ราคาหลุด ④", "f": "🌊 ทฤษฎีราคาไหล ⑦", "t": "🌊 ⑬ ราคาไหลต่อเนื่อง", "h": "🤖 ⑫ สูงครึ่งแรก (หลังมีราคาปิด)",
           "b": "🤖 ⑫b สูงครึ่งแรก ต่อ ≥ 1.5 + สูง ≥ 3.5 (หลังมีราคาปิด)",
           "a": "📋 ผลวิเคราะห์อัตโนมัติรายคู่"}
TG_OFF_DEFAULT = ["t"]            # ⑬ ระงับไว้ก่อน (เจ้าของสั่ง 22 ธ.ค. 2026: เก็บข้อมูลหลังบ้านให้ชัวร์ก่อน) · ระบบยังเก็บไม้ตามปกติ


def off_of(state):
    """ระบบที่ระงับการส่ง (state["tg_off"] ตั้งในหน้าตั้งค่า · ไม่มีค่า = TG_OFF_DEFAULT)"""
    v = (state or {}).get("tg_off")
    return list(TG_OFF_DEFAULT) if v is None else [x for x in v if x in SYSTEMS]


def _state_off(data_dir):
    try:
        with open(os.path.join(data_dir, "state.json"), "r", encoding="utf-8") as fh:
            return off_of(json.load(fh))
    except (OSError, ValueError, AttributeError):
        return list(TG_OFF_DEFAULT)


def _state_sent(data_dir):
    try:
        with open(os.path.join(data_dir, "state.json"), "r", encoding="utf-8") as fh:
            return dict(json.load(fh).get("tg_sent") or {})
    except (OSError, ValueError, AttributeError):
        return {}


def step(data_dir, now=None):
    """ส่งคู่ใหม่ที่ยังไม่เคยส่ง -> จำนวนข้อความที่ส่งรอบนี้"""
    import apiodds as AO
    if not ready():
        STATUS["state"] = "ยังไม่ได้ตั้งค่า Telegram"
        return 0
    now = now or AO._now()
    with AO._LOCK:
        db = AO.load(data_dir)
        tg = db.setdefault("tg", {})
        sent = tg.setdefault("sent", {})
        if not tg.get("init"):                         # ไฟล์ใหม่ (รีบูต) -> เติมคีย์ที่ส่งแล้วจาก state
            for k, v in _state_sent(data_dir).items():
                sent.setdefault(k, v)
            tg["init"] = True
        off = set(_state_off(data_dir))
        new = [(k, v) for k, v in items(db, now).items() if k not in sent and k.split("|", 1)[0] not in off]
    new.sort(key=lambda x: x[1][0])
    done = {}
    for k, (ko, txt) in new[:TG_MAX_STEP]:
        if send(txt):
            done[k] = ko
            time.sleep(TG_GAP)
    lim = (now - timedelta(hours=TG_KEEP_H)).strftime("%Y-%m-%d %H:%M")
    with AO._LOCK:
        cur = AO.load(data_dir)
        tg = cur.setdefault("tg", {})
        s2 = tg.setdefault("sent", {})
        s2.update(sent)
        s2.update(done)
        for k in [k for k, v in s2.items() if str(v) < lim]:
            s2.pop(k, None)
        tg["init"] = True
        AO.save(data_dir, cur)
    STATUS.update(state="ทำงานอยู่", at=now.strftime("%Y-%m-%d %H:%M"), **({"last": f'{now.strftime("%H:%M")} ส่ง {len(done)}'} if done else {}))
    if done:
        STATUS["n"] = STATUS.get("n", 0) + len(done)
    return len(done)


# ---------------------------------------------------------------- 📋 ผลวิเคราะห์อัตโนมัติรายคู่ (23 ธ.ค. 2026 เจ้าของสั่ง)
# ข้อความเดียวต่อคู่ ตอนได้ราคาปิด CLV (เจ้าของสั่ง 23 ธ.ค. 2026) · มีสกอร์/🏷️ ก็ใส่ด้วย (ปกติยังไม่มี) · aiauto.step_tg_close ส่ง · ดูอย่างเดียว
TG_REC_FROM = "2026-12-23 14:00"  # ส่งเฉพาะคู่ที่สร้างตั้งแต่เวลานี้ (ไม่ย้อนส่งคู่เก่า)
TG_NOCLOSE_H = 3                  # ไม่มีราคาปิดภายในกี่ ชม. หลังเตะ -> ส่งโดยขึ้นว่าไม่มีราคาปิด
TG_LATE_MIN = 30                  # ส่งช้ากว่ากำหนดเกินกี่นาที (ได้ราคาปิด = ตอนเตะ / ไม่มีราคาปิด = TG_NOCLOSE_H) -> ไม่ส่งย้อนหลัง


def _mix_of(rec, history):
    try:
        import blend as B
        return (B.for_record(history, rec) or {}).get("m") if history is not None else False
    except Exception:  # noqa
        return False


def _rec_head(rec):
    import verdict as V
    fe, m_, pk = rec.get("features") or {}, rec.get("match") or {}, rec.get("pick") or {}
    ko = str((rec.get("api_auto") or {}).get("ko") or fe.get("kickoff_th") or "")
    sc = rec.get("score")
    sc = f" · จบ {sc[0]}-{sc[1]}" if isinstance(sc, (list, tuple)) and len(sc) == 2 else ""
    d = V.decide(rec)
    if d["act"] == "bet":
        vd = f"✅ แทง {d['label']}" + (f" @{d['price']:.2f}" if d.get("price") else "") + (f" ({_book(d['book'])})" if d.get("book") else "")
    elif d["act"] == "check":
        vd = f"⚠️ ตรวจราคาก่อนแทง: {d['label']}"
    else:
        vd = "⏭️ ข้าม"
    return [f"📋 วิเคราะห์อัตโนมัติ · {ko[5:16]}", f"🏆 {m_.get('league') or ''}".rstrip(),
            f"⚽ {fe.get('home', '')} v {fe.get('away', '')}{sc}",
            f"  ระบบหลัก: {pk.get('label', '-')}" + (" (ไม้ข้าม)" if pk.get("skip") else ""),
            f"📌 บทสรุป: {vd}"]


def _flow_lines(rec, mix_m=False):
    """กรอบ 🧭 CLV อัตโนมัติ แบบเดียวกับ app.flow_lean_view (ข้อความล้วน) + กฎกรอบที่เข้า"""
    import football_quant_v58 as q
    import greenflow as GF
    f, pk = rec.get("features") or {}, rec.get("pick") or {}
    ms = q.sys_markets(rec, mix_m)
    ic = {"ตรง": "✅ ตรงกัน", "สวน": "⚠️ สวนทาง", "ไม่ขยับ": "➖ ราคาแทบไม่ขยับ"}
    out = ["🧭CLV อัตโนมัติ"]
    for nm, k in (("ระบบสวนต่อ", "fade"), ("ระบบมิกซ์", "mix"), ("ระบบหลัก", "main"), ("ตัดสินใจสุดท้าย", "final")):
        m = ms.get(k)
        if k == "main" and not m:
            m = pk.get("market")
        if not m:
            out.append(f"* {nm}: ข้ามคู่นี้")
            continue
        try:
            v = q.flow_move(rec, m) if m in q._PAIR4 else None
        except Exception:  # noqa
            v = None
        r = None if v is None else "ไม่ขยับ" if abs(v) < q.CLV_LEAN_FLAT else "ตรง" if v > 0 else "สวน"
        sk = " · ข้าม" if k == "main" and pk.get("skip") else ""
        out.append(f"* {nm} ({q._mk_name(f, m)}{sk}): {ic.get(r, 'ไม่มีข้อมูลราคาเปิด')}")
    try:
        sg = GF.signal(rec)
        out += [f"{GF.RULES[ru]['name']} {q._mk_name(f, m)}" for ru, m in (GF.rule_of(sg), GF.main_rule(sg)) if ru]
    except Exception:  # noqa
        pass
    return out


def _close_lines(rec, mix_m=False):
    """กฎกรอบ CLV อ่านจากราคาปิด (แบบการ์ดราคาปิด)"""
    import football_quant_v58 as q
    import greenflow as GF
    f = rec.get("features") or {}
    out = ["🧭กฎกรอบ CLV อ่านจากราคาปิด (ระบบที่ราคาปิดเข้าข้าง = ✅ · สวน = ⚠️)"]
    try:
        ln = q.clv_lean(rec) if rec.get("clv") else None
    except Exception:  # noqa
        ln = None
    if not ln:
        return out + ["ไม่มีราคาปิด"]
    try:
        cb = GF.close_bets(rec, q.sys_markets(rec, mix_m), ln)
    except Exception:  # noqa
        cb = []
    if not cb:
        out.append("ไม่เข้ากฎข้อไหน")
    for ru, m in cb:
        v = GF.clv_of(rec, m)
        out.append(f"{GF.RULES[ru]['name']} → {q._mk_name(f, m)}" + (f" · CLV {v:+.2%}" if v is not None else ""))
    return out


def rec_text(rec, mix_m=False):
    """ข้อความเดียวหลังจบ (รูปแบบที่เจ้าของกำหนด 23 ธ.ค. 2026)"""
    out = _rec_head(rec) + [""] + _flow_lines(rec, mix_m) + [""] + _close_lines(rec, mix_m)
    wc = rec.get("why_close") or {}
    if wc.get("cat"):
        import aiauto as AIA
        out += ["", f"🏷️ เหตุผลที่ราคาปิดขยับ (Gemini ค้นข่าวหลังจบเกม): {AIA.WHY_CATS.get(wc['cat'], wc['cat'])}"
                + (f" · {wc['summary']}" if wc.get("summary") else "")]
    return "\n".join(out)


def close_due(rec, why_try=0, now=None):
    """คู่วิเคราะห์อัตโนมัติที่มีราคาปิดแล้ว (เจ้าของสั่ง 23 ธ.ค. 2026: ส่งตอนได้ราคาปิด CLV ไม่รอบันทึกผล)
    ไม่มีราคาปิดภายใน TG_NOCLOSE_H ชม. หลังเตะ -> ส่งโดยขึ้นว่าไม่มีราคาปิด · why_try ไม่ใช้แล้ว (คงไว้ให้ผู้เรียกเดิม)"""
    if not rec.get("api_auto") or rec.get("status") not in ("pending", "settled") or str(rec.get("created") or "") < TG_REC_FROM:
        return False
    if rec.get("clv"):
        return True
    try:
        import apiodds as AO
        import rank
        ko = rank.kickoff(rec)
        return ko is not None and (now or AO._now()).replace(tzinfo=None) - ko.replace(tzinfo=None) >= timedelta(hours=TG_NOCLOSE_H)
    except Exception:  # noqa
        return False


def close_late(rec, now=None):
    """ถึงเวลาส่งไปนานแล้ว (เจ้าของ 23 ธ.ค. 2026: ไม่อยากได้คู่ที่เตะไปนานแล้ว) -> True = ทำเครื่องหมาย ไม่ส่ง
    มีราคาปิด: เกิน TG_LATE_MIN นาทีหลังเตะ · ไม่มีราคาปิด: เกิน TG_NOCLOSE_H ชม. + TG_LATE_MIN นาที"""
    try:
        import apiodds as AO
        import rank
        ko = rank.kickoff(rec)
        if ko is None:
            return False
        late = (now or AO._now()).replace(tzinfo=None) - ko.replace(tzinfo=None)
    except Exception:  # noqa
        return False
    due = timedelta(0) if rec.get("clv") else timedelta(hours=TG_NOCLOSE_H)
    return late > due + timedelta(minutes=TG_LATE_MIN)


def send_close(data_dir, rec, history=None):
    """ส่งข้อความของคู่นี้ -> True (ส่งแล้ว) / False (ส่งไม่สำเร็จ) / None (ไม่ได้ตั้งค่า หรือปิดระบบ "a")"""
    if not ready() or "a" in _state_off(data_dir):
        return None
    try:
        ok = bool(send(rec_text(rec, _mix_of(rec, history))))
    except Exception as e:  # noqa
        STATUS["err"] = f"{type(e).__name__}: {str(e)[:160]}"
        ok = False
    if ok:
        STATUS["n"] = STATUS.get("n", 0) + 1
    return ok


def keep(state, db):
    """คีย์ที่ส่งแล้ว -> state["tg_sent"] (ซิงก์ชีต) -> True ถ้าเปลี่ยน"""
    s = dict(((db.get("tg") or {}).get("sent")) or {})
    if not s or s == (state.get("tg_sent") or {}):
        return False
    state["tg_sent"] = s
    return True


_LOADED_AT = time.time()

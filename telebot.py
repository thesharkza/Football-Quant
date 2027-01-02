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
import re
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
    """ฝั่งที่แทง + เรต (แฮนดิแคปมุมฝั่งนั้น ใช้ชื่อทีม) · hdph/ouh = ครึ่งแรก (④h · 31 ธ.ค. 2026)"""
    if f["kind"] in ("hdp", "hdph"):
        h, a = _teams(f.get("name"))
        return (f'{h if f["side"] == "a" else a} {_hdp(f["line"] if f["side"] == "a" else -f["line"])} '
                + ("(แฮนดิแคปครึ่งแรก)" if f["kind"] == "hdph" else "(แฮนดิแคป)"))
    if f["kind"] == "x12":                               # ④x 1X2 (1 ม.ค. 2027)
        h, a = _teams(f.get("name"))
        return {"h": f"{h} ชนะ", "d": "เสมอ", "a": f"{a} ชนะ"}.get(f["side"], f["side"]) + " (1X2)"
    if f["kind"] == "ouh":
        return f'{"สูง" if f["side"] == "a" else "ต่ำ"}ครึ่งแรก {f["line"]:g}'
    if f["kind"] == "o05":                               # ④o ครึ่งแรก 0.5 (2 ม.ค. 2027)
        return "สูงครึ่งแรก 0.5 (มีประตู)" if f["side"] == "a" else "ต่ำครึ่งแรก 0.5 (ไม่มีประตู)"
    return f'{side_th.get(("ou", f["side"]), f["side"])} {f["line"]:g}'


LINE = "━━━━━━━━━━━━"


def _left(ko, now):
    """เวลาเตะ -> "24/12 19:30 · อีก 1 ชม. 20 น." """
    try:
        k = datetime.strptime(str(ko)[:16], "%Y-%m-%d %H:%M")
    except ValueError:
        return str(ko)[5:16]
    txt = k.strftime("%d/%m %H:%M")
    if now is None:
        return txt
    m = int((k - now.replace(tzinfo=None)).total_seconds() // 60)
    if m <= 0:
        return txt + " · เตะแล้ว"
    return txt + " · อีก " + (f"{m // 60} ชม. {m % 60} น." if m >= 60 else f"{m} นาที")


def _card(title, f, bet, why, now=None):
    """รูปแบบเดียวกันทุกระบบ (24 ธ.ค. 2026 เจ้าของ: แยกแต่ละส่วนให้ชัด เน้นข้อมูลที่ใช้ได้)
    บรรทัดแรก = ระบบ · ถัดมา = แทงอะไร · แล้วค่อยคู่/เวลา · เหตุผลสั้น · คำเตือนบรรทัดเดียว"""
    return "\n".join([title, LINE, f"🎯 {bet}", f"⚽ {f.get('name')}", f"🏆 {f.get('league') or '-'}",
                      f"⏰ {_left(f.get('ko'), now)}", LINE] + [f"• {w}" for w in why if w] + [TAIL])


AF_BOOKS = {"1": "10Bet", "2": "Marathonbet", "3": "Betfair", "6": "Bwin", "7": "William Hill", "9": "Dafabet", "10": "Ladbrokes",
            "11": "1xBet", "12": "BetFred", "13": "188Bet", "15": "Interwetten", "16": "Unibet", "21": "888Sport", "22": "Tipico",
            "24": "Betway", "26": "Betsson", "32": "Betano", "36": "BetVictor"}   # API-Football /odds/bookmakers (24 ธ.ค. 2026)


def _book(code):
    """ชื่อเจ้ามือที่อ่านง่าย: 47/31/8 = Pinnacle/Sbobet/Bet365 · af<id> = ชื่อจาก API-Football · อื่นๆ ตาม apiodds"""
    c = str(code or "").replace("API-", "")
    if c in ("47", "31", "8"):
        return {"47": "Pinnacle", "31": "Sbobet", "8": "Bet365"}[c]
    if c.startswith("af"):
        return AF_BOOKS.get(c[2:], f"เจ้า #{c[2:]}")
    try:
        import apiodds as AO
        return AO.book_label(c)
    except Exception:  # noqa
        return c


TAIL = "⚠️ ตรวจน้ำจริงก่อนแทง"   # 24 ธ.ค. 2026 เจ้าของ: เอาข้อความ 🧻 ไม้กระดาษ ออกจาก Telegram ทั้งหมด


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
        import realbet as RB                           # 💵 ไม้จริง เมื่อ ④ ผ่านเกณฑ์ (30 ธ.ค. 2026)
        if not RB.book_ok(f.get("cid"), RB.LIVE.get("books")):
            continue                                   # 🏦 เจ้าที่แทงไม่ได้ (2 ม.ค. 2027) · ไม่ทำเครื่องหมายส่ง เพิ่มเจ้าทีหลังก็ยังส่งได้
        _live = RB.LIVE.get("ok")
        out[f's|{f.get("mid")}|{f["kind"]}|{f["side"]}|{f.get("cid")}'] = (f["ko"], _card(
            "💵 ④ ไม้จริง · ระบบผ่านเกณฑ์" if _live else "🔎 ④ ราคาหลุด", f,
            f'แทง {_pick(f, SC.SIDE_TH)} @{f["w"]:.2f} ({_book(f.get("cid"))})',
            [f'น้ำเจ้านี้ดีกว่าราคายุติธรรมของ Pinnacle {f["ev"]:+.1%}' if (f.get("rv") or 0) >= 4 else f'น้ำเจ้านี้ดีกว่าราคากลาง {f["ev"]:+.1%}',
             (f'Pinnacle {f["pw"][0]:.2f} / {f["pw"][1]:.2f}' if f.get("pw") else ""),
             (f'เรตเพิ่งขยับเข้าฝั่งนี้ (รอบก่อน {_hdp(f["prev_line"]) if f["kind"] == "hdp" else f["prev_line"]})' if f.get("prev_line") is not None else ""),
             (RB.text(f, RB.LIVE.get("bank")) if _live else ""),
             ("แทงเร็ว: ราคาหลุดมักอยู่ไม่นาน · น้ำต่ำกว่านี้ = ได้เปรียบลดลง" if _live else "")], now))
    try:                                               # 🧩 สเตปประจำวัน (31 ธ.ค. 2026)
        import stepbet as SB
        out.update(SB.tg_items(db, now))
    except Exception:  # noqa
        pass
    fl = db.get("flow") or {}
    if FL.fresh(fl):
        for f in (fl.get("flags") or {}).values():
            if f.get("ko", "") <= t or not FL.counted(f):
                continue
            op = (f.get("open") or [None])[0]
            ex = "" if op is None else ("เรตเปิด → ตอนนี้ " + (f'{_hdp(op)} → {_hdp(f["line"])} (มุมเจ้าบ้าน)' if f["kind"] == "hdp" else f'{op:g} → {f["line"]:g}'))
            out[f'f|{f.get("mid")}|{f["kind"]}'] = (f["ko"], _card("🌊 ⑦ ทฤษฎีราคาไหล", f,
                f'แทง {_pick(f, FL.SIDE_TH)} @{f["w"]:.2f} ({_book(f.get("book"))})',
                [ex, f'กฎ: {FL.RULE_TH.get(f.get("rule"), f.get("rule"))}'], now))
    for f in ((db.get("trend") or {}).get("flags") or {}).values():
        if f.get("ko", "") <= t:
            continue
        op = (f.get("open") or [None])[0]
        mv = "" if op is None else (f'{_hdp(op)} → {_hdp(f["line"])} (มุมเจ้าบ้าน)' if f["kind"] == "hdp" else f'{op:g} → {f["line"]:g}')
        out[f't|{f.get("mid")}|{f["kind"]}'] = (f["ko"], _card("〰️ ⑬ ราคาไหลต่อเนื่อง", f,
            f'แทง {_pick(f, TR.SIDE_TH)} @{f["w"]:.2f} ({_book(f.get("book"))})',
            [f'เรตเปิด → ตอนนี้ {mv} · ไหลทางเดียว {f.get("steps")} ช่วง',
             f'น้ำฝั่งนี้ {(f.get("w_open") or 0):.2f} → {(f.get("w_now") or 0):.2f} (ลดลง = เงินเข้า)',
             f'กฎ: {TR.RULE_TH.get(f.get("rule"), f.get("rule"))}'], now))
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
        tip = (f'แทง สูงครึ่งแรก {cl[0]:g} @{cl[1]:.2f} (ค่ากลาง)' + (f' · ดีสุด @{best[0]:.2f} ({_book(best[1])})' if best else ""))
        if c.get("ok") and c["ko"] >= FA.FHA_FROM:
            out[f'h|{c.get("mid")}'] = (c["ko"], _card("⏱️ ⑫ สูงครึ่งแรก (ได้ราคาปิดแล้ว)", c, tip,
                [f'เรตครึ่งแรก เปิด {op[0]:g} → ปิด {cl[0]:g}',
                 f'น้ำสูง {op[1]:.2f} → {cl[1]:.2f} (ลด) · น้ำต่ำ {op[2]:.2f} → {cl[2]:.2f} (ขึ้น)',
                 f'ราคาปิดดึงเมื่อ {c["at"][11:16]}'], now))
        if c.get("okb") and c["ko"] >= FA.FHB_FROM:        # ⑫b ต่อ ≥ 1.5 + สูง ≥ 3.5 (23 ธ.ค. 2026)
            hf, fo = (c.get("hf") or {}).get("c") or [0] * 4, (c.get("fo") or {}).get("c") or [0] * 4
            out[f'b|{c.get("mid")}'] = (c["ko"], _card("⏱️ ⑫b สูงครึ่งแรก · ต่อ ≥ 1.5 + สูง ≥ 3.5 (ได้ราคาปิดแล้ว)", c, tip,
                [f'เต็มเวลา: {"เจ้าบ้าน" if hf[0] < 0 else "ทีมเยือน"}ต่อ {abs(hf[0]):g} · สูง/ต่ำ {fo[0]:g}',
                 f'ราคาปิดดึงเมื่อ {c["at"][11:16]}'], now))
    import fh05 as F5                                  # ⑭ สูงครึ่งแรก 0.5 (25 ธ.ค. 2026) · ส่งเมื่อมีราคาปิดแล้วเท่านั้น
    for su, c in [(su, c) for su, sd in F5.SIDES.items() for c in ((db.get(sd["db"]) or {}).get("cand") or {}).values()]:
        if c.get("ko", "") <= t or not c.get("ok") or c["ko"] < F5.start_of(su):
            continue
        try:
            lead = (datetime.strptime(c["ko"], "%Y-%m-%d %H:%M") - datetime.strptime(c["at"], "%Y-%m-%d %H:%M")).total_seconds() / 60
        except (KeyError, ValueError):
            continue
        if lead > F5.F5_CLOSE_MAX:
            continue
        out[f'{su}|{c.get("mid")}'] = (c["ko"], _card(f'⏱️ {F5.SIDES[su]["name"]} (ได้ราคาปิดแล้ว)', c,
            f'แทง {"สูง" if F5.is_over(su) else "ต่ำ"}ครึ่งแรก 0.5 @{c["w"]:.2f} ({_book(c.get("book"))})',
            [(f'Pinnacle ตัดค่าต๋ง -> โอกาส{"มี" if F5.is_over(su) else "ไม่มี"}ประตูครึ่งแรก {c["p"]:.1%} (ยุติธรรม @{1 / c["p"] - 1:.2f})'
              if F5.SIDES[su].get("pin") else
              f'เรตสูง/ต่ำเต็มเวลาปิด {c["ftl"]:g} -> โอกาส{"มี" if F5.is_over(su) else "ไม่มี"}ประตูครึ่งแรก {c["p"]:.1%} (ยุติธรรม @{1 / c["p"] - 1:.2f})'),
             f'ราคานี้ดีกว่ายุติธรรม {c["ev"]:+.1%}', f'ราคาปิดดึงเมื่อ {c["at"][11:16]}'], now))
    try:                                               # 📋 สรุปรายคู่จากระบบราคา (26 ธ.ค. 2026)
        out.update(match_items(db, now))
    except Exception as e:  # noqa
        STATUS["m_err"] = f"{type(e).__name__}: {str(e)[:120]}"
    return out


# ---------------------------------------------------------------- 📋 สรุปรายคู่จากระบบราคา (26 ธ.ค. 2026 เจ้าของสั่ง แทน 📋 ของการ์ดที่ปิดไป)
# หนึ่งข้อความต่อคู่ที่มีอย่างน้อย 1 ระบบราคาให้ไม้ · ส่งเมื่อมีรอบดึงราคา ≤ M_CLOSE_MAX นาทีก่อนเตะ (= ราคาปิด) และยังไม่เตะ
# รวมทุกระบบ (④ ⑤ ⑦ ⑧ ⑬ ⑫ ⑫b ⑭ ⑭u ⑭p ⑭up · ⑤ ⑧ ⑬ ที่ไม่ส่งแจ้งเตือนแยกก็รวมด้วย) · ฝั่งที่ระบบสวนกันเอง · ไม้ชนะ/แพ้ราคาปิด
# ไม่เรียก API/Gemini เพิ่ม · ดูอย่างเดียว ไม่เปลี่ยนกฎหรือการนับ
M_CLOSE_MAX = 15


def _lead(ko, at):
    try:
        return (datetime.strptime(str(ko)[:16], "%Y-%m-%d %H:%M") - datetime.strptime(str(at)[:16], "%Y-%m-%d %H:%M")).total_seconds() / 60
    except (TypeError, ValueError):
        return None


def _close_txt(f, line_fn):
    """ราคาปิดของไม้เต็มเวลา -> ข้อความสั้น"""
    cl = f.get("close") or {}
    if not cl:
        return "ยังไม่มีราคาปิด"
    if cl.get("nopin"):
        return "ไม่มี Pinnacle ตอนปิด"
    if cl.get("clv") is not None:
        v = cl["clv"]
        return f'ปิดเรตเดิม · CLV {v:+.1%} ' + ("✅ ชนะราคาปิด" if v > 0 else "❌ แพ้ราคาปิด")
    ln = cl.get("line")
    lt = (_hdp(ln) if f.get("kind") == "hdp" else f"{ln:g}") if ln is not None else "?"
    out = f'เรตปิดเปลี่ยนเป็น {lt}' + (" (มุมเจ้าบ้าน)" if f.get("kind") == "hdp" else "")
    try:
        import closeval as CV
        v = CV.value(f, line_fn)
        if v and v[1] == "step":
            out += f' · {"เข้าทาง" if v[2] > 0 else "สวนทาง"} {abs(v[2])} ช่วง · 📐 ≈{v[0]:+.1%}'
            return out + (" ✅" if v[0] > 0 else " ❌")
    except Exception:  # noqa
        pass
    d = cl.get("dir")
    return out + (" · ตลาดเข้าทาง ✅" if d == "for" else " · ตลาดสวนทาง ❌" if d == "against" else "")


def _match_rows(db):
    """-> {mid: {"ko", "name", "league", "rows": [(ระบบ, ตลาด, ฝั่ง, ข้อความไม้, ข้อความปิด)], "at": [เวลาดึงราคาก่อนเตะ]}}"""
    import apiflow as FL
    import apimove as MV
    import apiresult as AR
    import apiscan as SC
    import apisharp as SH
    import apitrend as TR
    import fh05 as F5
    import fhauto as FA
    by = {}

    def add(f, sysn, mk, side, bet, cl, at):
        m = by.setdefault(str(f.get("mid")), {"ko": f.get("ko"), "name": f.get("name"), "league": f.get("league"), "rows": [], "at": []})
        m["rows"].append((sysn, mk, side, bet, cl))
        if at:
            m["at"].append(at)
    fl = db.get("flow") or {}
    full = [("scan", "④ ราคาหลุด", SC.counted, AR.line_scan, lambda f: f.get("cid")),
            ("move", "⑤ ตามราคาขยับแรง", MV.counted, AR.line_move, lambda f: f.get("book")),
            ("flow", "⑦ ทฤษฎีราคาไหล", (lambda f: FL.fresh(fl) and FL.counted(f)), FL.line_flow, lambda f: f.get("book")),
            ("sharp", "⑧ เจ้าคมนำตลาด", SH.counted, SH.line_sharp, lambda f: f.get("book")),
            ("trend", "⑬ ราคาไหลต่อเนื่อง", TR.counted, TR.line_of, lambda f: f.get("book"))]
    for part, sysn, cnt, lfn, bk in full:
        for f in ((db.get(part) or {}).get("flags") or {}).values():
            try:
                if not cnt(f) or f.get("w") is None:
                    continue
                ln = lfn(f)[1]
                if ln is None:
                    continue
                g = dict(f, line=ln)
                nm = sysn + (f' · {_book(f.get("book"))}' if part == "sharp" else "")
                add(f, nm, f["kind"], f["side"], f'{_pick(g, SC.SIDE_TH)} @{f["w"]:.2f} ({_book(bk(f))})',
                    _close_txt(g, lfn), (f.get("close") or {}).get("at"))
            except (KeyError, TypeError, ValueError):
                continue
    for c in ((db.get("fhauto") or {}).get("cand") or {}).values():
        cl = c.get("close") or []
        if not cl or cl[0] is None:
            continue
        for ok, frm, nm in (("ok", FA.FHA_FROM, "⑫ สูงครึ่งแรก"), ("okb", FA.FHB_FROM, "⑫b สูงครึ่งแรก ต่อ ≥ 1.5 + สูง ≥ 3.5")):
            if c.get(ok) and c.get("ko", "") >= frm:
                best = c.get("best")
                add(c, nm, "ouh", "a", f'สูงครึ่งแรก {cl[0]:g} @{cl[1]:.2f} (ค่ากลาง)' + (f' · ดีสุด @{best[0]:.2f} ({_book(best[1])})' if best else ""),
                    "ตัดสินจากราคาปิด", c.get("at"))
    for su, sd in F5.SIDES.items():
        for c in ((db.get(sd["db"]) or {}).get("cand") or {}).values():
            if not c.get("ok") or c.get("ko", "") < F5.start_of(su) or c.get("w") is None:
                continue
            nm = sd["name"].split(" ")[0]
            add(c, nm + (" (Pinnacle)" if sd.get("pin") else " (ตาราง)"), "ouh05", "a" if F5.is_over(su) else "b",
                f'{"สูง" if F5.is_over(su) else "ต่ำ"}ครึ่งแรก 0.5 @{c["w"]:.2f} ({_book(c.get("book"))}) · ดีกว่ายุติธรรม {c["ev"]:+.1%}',
                "ตัดสินจากราคาปิด", c.get("at"))
    return by


MK_TH = {"hdp": "แฮนดิแคป", "ou": "สูง/ต่ำ", "ouh": "สูง/ต่ำครึ่งแรก", "ouh05": "ครึ่งแรก 0.5"}


def _sys_key(name):
    k = str(name).split(" ")[0]                       # "⑧ เจ้าคมนำตลาด · Sbobet" -> "⑧" (ทุกเจ้านับ 1 ระบบ)
    return "⑭" if k.startswith("⑭") else k           # 27 ธ.ค. 2026 เจ้าของสั่ง: ⑭ ⑭u ⑭p ⑭up นับเป็นระบบเดียว


# 27 ธ.ค. 2026 เจ้าของเลือก "ตัดอัตโนมัติตาม CLV": ระบบ/ตลาดเต็มเวลาที่แพ้ราคาปิดชัด ไม่นับในการเช็ค "หลายระบบตรงกัน"
# (ไม้ที่นับแล้วตั้งแต่ BAD_FROM ที่มี CLV ≥ BAD_MIN_N และ z ≤ BAD_Z · ⑧ ทุกเจ้ารวมกัน) · ดีขึ้นเมื่อไหร่ก็กลับมาเอง
# · แสดงผลอย่างเดียว ไม่เปลี่ยนการนับหรือเกณฑ์ของระบบใด · ระบบครึ่งแรก (ไม่มี CLV) ไม่ถูกตัด
BAD_FROM, BAD_MIN_N, BAD_Z = "2026-12-24 00:00", 20, -2.0
BAD = {}                                              # {(ระบบ, ตลาด): (n, mean, z)} ที่ถูกตัด (ตั้งใน step)
_BAD_AT = [None]


def bad_of(state):
    """state -> {(ระบบ, ตลาด): (n, CLV เฉลี่ย, z)} ของระบบ/ตลาดที่แพ้ราคาปิดชัด"""
    import math
    import statistics as st_
    import apiflow as FL
    import apimove as MV
    import apiscan as SC
    import apisharp as SH
    import apitrend as TR
    out = {}
    for key, sk, cnt in (("④", "api_scan", SC.counted), ("⑤", "api_move", MV.counted), ("⑦", "api_flow", FL.counted),
                         ("⑧", "api_sharp", SH.counted), ("⑬", "api_trend", TR.counted)):
        by = {}
        for f in (state or {}).get(sk) or []:
            try:
                if str(f.get("ko") or "") < BAD_FROM or not cnt(f):
                    continue
                c = (f.get("close") or {}).get("clv")
                if c is not None:
                    by.setdefault(f.get("kind"), []).append(float(c))
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
        for mk, xs in by.items():
            if len(xs) < BAD_MIN_N:
                continue
            sd = st_.stdev(xs)
            z = st_.mean(xs) / (sd / math.sqrt(len(xs))) if sd > 0 else 0.0
            if z <= BAD_Z:
                out[(key, mk)] = (len(xs), st_.mean(xs), z)
    return out


def _bad_load(data_dir):
    """อ่าน state.json (เฉพาะเมื่อไฟล์เปลี่ยน) -> BAD"""
    global BAD
    p = os.path.join(data_dir, "state.json")
    try:
        mt = os.path.getmtime(p)
        if _BAD_AT[0] == mt:
            return
        with open(p, "r", encoding="utf-8") as fh:
            BAD = bad_of(json.load(fh))
        _BAD_AT[0] = mt
    except (OSError, ValueError, AttributeError):
        pass


def _is_bad(r, bad=None):
    return (_sys_key(r[0]), r[1]) in (BAD if bad is None else bad)


def agree_of(m, bad=None):
    """คู่ที่น่าสนใจ: ไม่มีระบบสวนกันในตลาดใดเลย และมีตลาดที่ ≥ M_MIN_SYS ระบบให้ไม้ฝั่งเดียวกัน -> [(ตลาด, ฝั่ง, [ระบบ])] หรือ []
    · ไม่นับระบบ/ตลาดที่แพ้ราคาปิดชัด (BAD)"""
    rows = [r for r in (m.get("rows") or []) if not _is_bad(r, bad)]
    by = {}
    for r in rows:
        by.setdefault(r[1], {}).setdefault(r[2], set()).add(_sys_key(r[0]))
    if any(len(v) > 1 for v in by.values()):
        return []
    out = []
    for mk, v in by.items():
        for side, ss in v.items():
            if len(ss) >= M_MIN_SYS:
                out.append((mk, side, sorted(ss)))
    return out


def match_text(m, now=None, upd=None):
    """upd = (เวลาอัปเดตราคา HH:MM, นาทีก่อนเตะ) จาก pxage.live_age · ⏱️ บอกว่าราคาปิดเก่าแค่ไหน"""
    rows = m["rows"]
    clash = []
    good = [r for r in rows if not _is_bad(r)]
    for mk in sorted({r[1] for r in good}):
        sides = {r[2] for r in good if r[1] == mk}
        if len(sides) > 1:
            clash.append(MK_TH.get(mk, mk))
    n_sys = len({r[0] for r in rows})
    ag = agree_of(m)
    head = ["🔥 หลายระบบตรงกัน (ได้ราคาปิดแล้ว)" if ag else "📋 สรุปรายคู่จากระบบราคา (ได้ราคาปิดแล้ว)", LINE, f"⚽ {m.get('name')}", f"🏆 {m.get('league') or '-'}",
            f"⏰ {_left(m.get('ko'), now)}"]
    if upd:
        head.append(f"⏱️ ราคาปิดนี้ API อัปเดตล่าสุด {upd[0]} ({upd[1]} นาทีก่อนเตะ)"
                    + (" · ราคาเก่า ตลาดจริงอาจขยับไปแล้ว" if upd[1] > 30 else ""))
    head += [LINE, f"🧩 ระบบที่ให้ไม้: {n_sys} ระบบ"]
    for mk, side, ss in ag:
        pick = next((r[3] for r in rows if r[1] == mk and r[2] == side), "")
        head.append(f"🎯 {MK_TH.get(mk, mk)}: {len(ss)} ระบบตรงกัน ({' '.join(ss)}) → {pick.split(' @')[0]}")
    body = []
    for mk in ("hdp", "ou", "ouh", "ouh05"):
        rs = [r for r in rows if r[1] == mk]
        if not rs:
            continue
        body.append(f"▪️ {MK_TH[mk]}")
        for r in rs:
            b = BAD.get((_sys_key(r[0]), r[1]))
            body.append(f"• {r[0]}: {r[3]}" + (f" ⛔ ไม่นับ (แพ้ราคาปิด CLV {b[1]:+.1%} · {b[0]} ไม้)" if b else ""))
            if r[4]:
                body.append(f"   ↳ {r[4]}")
    tail = [LINE, ("⚠️ ระบบสวนกันเองใน: " + ", ".join(clash)) if clash else "✅ ไม่มีระบบที่ให้ไม้สวนกัน", TAIL]
    return "\n".join(head + body + tail)


def match_items(db, now):
    """คู่ที่ได้ราคาปิดแล้วและยังไม่เตะ -> {"m|mid": (เวลาเตะ, ข้อความ)}"""
    t = now.strftime("%Y-%m-%d %H:%M")
    out = {}
    for mid, m in _match_rows(db).items():
        ko = str(m.get("ko") or "")
        if not ko or ko <= t or not m["rows"]:
            continue
        if not any(L is not None and 0 <= L <= M_CLOSE_MAX for L in (_lead(ko, a) for a in m["at"])):
            continue
        m = dict(m, rows=[r for r in m["rows"] if _sys_key(r[0]) not in M_SKIP_SYS])
        if not any(not _is_bad(r) for r in m["rows"]):  # 27 ธ.ค. 2026: ทุกคู่ที่มีไม้จากระบบที่ยังไม่แพ้ราคาปิดชัด (ไม่ต้องตรงกัน)
            continue
        try:
            import pxage as PA
            upd = PA.live_age(db, mid, now)
        except Exception:  # noqa
            upd = None
        out[f"m|{mid}"] = (ko, match_text(m, now, upd))
    return out


# ---------------------------------------------------------------- รอบทำงาน (apiodds loop)
SYSTEMS = {"s": "🔎 ราคาหลุด ④ (ส่งทันทีที่เจอ)", "f": "🌊 ทฤษฎีราคาไหล ⑦", "t": "🌊 ⑬ ราคาไหลต่อเนื่อง", "h": "🤖 ⑫ สูงครึ่งแรก (หลังมีราคาปิด)",
           "b": "🤖 ⑫b สูงครึ่งแรก ต่อ ≥ 1.5 + สูง ≥ 3.5 (หลังมีราคาปิด)",
           "o": "⏱️ ⑭ สูงครึ่งแรก 0.5 ราคาดีกว่ายุติธรรม (หลังมีราคาปิด)",
           "u": "⏱️ ⑭u ต่ำครึ่งแรก 0.5 ไม่มีประตูครึ่งแรก (หลังมีราคาปิด)",
           "po": "⏱️ ⑭p สูงครึ่งแรก 0.5 ดีกว่า Pinnacle (หลังมีราคาปิด)",
           "pu": "⏱️ ⑭up ต่ำครึ่งแรก 0.5 ดีกว่า Pinnacle (หลังมีราคาปิด)",
           "a": "📋 ผลวิเคราะห์อัตโนมัติรายคู่ (การ์ด)",
           "st": "🧩 สเตปประจำวัน (ไม้ ④/④h ของระบบที่ผ่านเกณฑ์ · ส่งเมื่อมีขาใหม่)",
           "m": "📋 สรุปรายคู่ รวมทุกระบบ (ไม่รวมระบบที่แพ้ราคาปิดชัด และ ⑭ · ตอนราคาปิด)"}
# 26 ธ.ค. 2026 เจ้าของ: "ส่งเฉพาะคู่ที่น่าสนใจ คู่ที่มีผลจากหลายระบบให้รวมกัน แยกแล้วงง" -> เลือก "หลายระบบตรงกัน" + "ครั้งเดียวตอนราคาปิด"
# · ค่าเริ่มต้นใหม่: ปิดแจ้งเตือนรายระบบทั้งหมด เหลือ "m" อย่างเดียว · สวิตช์เก็บใน state["tg_off2"] (ค่าเดิม tg_off ไม่ใช้แล้ว)
# 29 ธ.ค. 2026 เจ้าของเลือก "เปิดแจ้ง ④ ทันที": ④ v4 ชนะราคาปิด (34 ไม้ CLV +4.2%) แต่ราคาหลุดมักหายก่อนสรุปรายคู่ตอน 15 นาทีก่อนเตะ
# -> "s" ไม่อยู่ในค่าเริ่มต้นที่ปิดแล้ว (ส่งทันทีที่เจอไม้ ④ กฎปัจจุบันที่ยังไม่เตะ · ยังอยู่ในสรุปรายคู่ตามเดิม)
# 30 ธ.ค. 2026 เจ้าของ: "ส่งไม้ ⑭up เข้า Telegram ด้วย" -> "pu" ไม่อยู่ในค่าเริ่มต้นที่ปิด (ส่งเมื่อได้ราคาปิดแล้ว ≤ 15 นาทีก่อนเตะ)
# 2 ม.ค. 2027 เจ้าของ: "ปิดแจ้งเตือน ⑭up ใน Telegram" (⑭up ครบ 150 ไม้แล้วไม่ผ่านเกณฑ์) -> "pu" กลับเข้าค่าเริ่มต้นที่ปิด
TG_OFF_DEFAULT = ["f", "t", "h", "b", "o", "u", "po", "pu", "a"]
M_MIN_SYS = 2                     # ระบบขั้นต่ำที่ให้ไม้ฝั่งเดียวกันในตลาดเดียวกัน (⑧ ทุกเจ้านับเป็น 1 ระบบ) -> หัวข้อ 🔥 เท่านั้น
# 27 ธ.ค. 2026 เจ้าของ: "ตอนแรกบอกให้รวมการ์ดของคู่เดียวกัน ไม่ได้บอกให้เอามาวัดเงื่อนไขกัน" -> เลือก "รวมทุกคู่ ไม่รวมระบบแพ้ + ⑭"
# · ส่งทุกคู่ที่มีไม้อย่างน้อย 1 ระบบที่ไม่ถูกตัด (BAD) · ระบบใน M_SKIP_SYS ไม่อยู่ในข้อความเลย (⑭ ทั้งตระกูล: ยังไม่มีผลพิสูจน์)
# · หลายระบบตรงกัน -> หัวข้อ 🔥 + บรรทัด 🎯 · ไม่ตรงกัน -> หัวข้อ 📋 สรุปรายคู่
M_SKIP_SYS = {"⑭", "⑤", "⑦", "⑧", "⑬"}   # 1 ม.ค. 2027 เจ้าของสั่ง: เลิกแสดงระบบไหลราคา (แพ้ราคาปิดทุกตัว) · ยังนับเบื้องหลังให้ตัวกรอง p


def off_of(state):
    """ระบบที่ระงับการส่ง (state["tg_off2"] ตั้งในหน้าตั้งค่า · ไม่มีค่า = TG_OFF_DEFAULT)"""
    v = (state or {}).get("tg_off2")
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
        _bad_load(data_dir)
        try:
            import realbet as RB
            RB.load(data_dir)
        except Exception:  # noqa
            pass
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
    return ["📋 สรุปคู่วิเคราะห์อัตโนมัติ (ได้ราคาปิดแล้ว)", LINE,
            f"⚽ {fe.get('home', '')} v {fe.get('away', '')}{sc}",
            f"🏆 {m_.get('league') or '-'}", f"⏰ {_left(ko, None)}", LINE,
            f"📌 บทสรุป: {vd}",
            f"🔹 ระบบหลัก: {pk.get('label', '-')}" + (" (ระบบให้ข้าม)" if pk.get("skip") else "")]


def _flow_lines(rec, mix_m=False):
    """กรอบ 🧭 CLV อัตโนมัติ (ราคาไหลก่อนเตะเทียบไม้แต่ละระบบ) + กฎกรอบที่เข้า · ระบบที่ข้ามรวมไว้บรรทัดเดียว"""
    import football_quant_v58 as q
    import greenflow as GF
    f, pk = rec.get("features") or {}, rec.get("pick") or {}
    ms = q.sys_markets(rec, mix_m)
    ic = {"ตรง": "✅", "สวน": "⚠️", "ไม่ขยับ": "➖"}
    out, skip = ["", "🧭 CLV อัตโนมัติ: ราคาไหลเทียบไม้แต่ละระบบ", "(✅ ไหลเข้าไม้ · ⚠️ ไหลสวน · ➖ แทบไม่ขยับ)"], []
    for nm, k in (("สวนต่อ", "fade"), ("มิกซ์", "mix"), ("ระบบหลัก", "main"), ("ตัดสินใจสุดท้าย", "final")):
        m = ms.get(k)
        if k == "main" and not m:
            m = pk.get("market")
        if not m:
            skip.append(nm)
            continue
        try:
            v = q.flow_move(rec, m) if m in q._PAIR4 else None
        except Exception:  # noqa
            v = None
        r = None if v is None else "ไม่ขยับ" if abs(v) < q.CLV_LEAN_FLAT else "ตรง" if v > 0 else "สวน"
        sk = " · ระบบให้ข้าม" if k == "main" and pk.get("skip") else ""
        out.append(f"{ic.get(r, '❔')} {nm}: {q._mk_name(f, m)}{sk}" + ("" if r else " (ไม่มีราคาเปิด)"))
    if skip:
        out.append("· ไม่มีไม้: " + ", ".join(skip))
    try:
        sg = GF.signal(rec)
        rules = [f"• {GF.RULES[ru]['name']} → {q._mk_name(f, m)}" for ru, m in (GF.rule_of(sg), GF.main_rule(sg)) if ru]
    except Exception:  # noqa
        rules = []
    out += ["กฎกรอบที่เข้า (นับไปข้างหน้า):"] + (rules or ["• ไม่เข้ากฎข้อไหน"])
    return out


def _close_lines(rec, mix_m=False):
    """ราคาปิด: CLV ของไม้ระบบหลัก/บทสรุป + กฎกรอบที่อ่านจากราคาปิด (ดูอย่างเดียว ไม่นับ)"""
    import football_quant_v58 as q
    import greenflow as GF
    import verdict as V
    f, pk = rec.get("features") or {}, rec.get("pick") or {}
    out = ["", "📈 ราคาปิด"]
    try:
        ln = q.clv_lean(rec) if rec.get("clv") else None
    except Exception:  # noqa
        ln = None
    if not ln:
        return out + ["ไม่มีราคาปิด"]
    out.append(f"ราคาปิดเข้าข้าง: {ln['name']}" if ln.get("name") else "ราคาปิดแทบไม่ขยับจากตอนวิเคราะห์ (ไม่เข้าข้างฝั่งไหน)")
    seen = set()
    try:
        d = V.decide(rec)
    except Exception:  # noqa
        d = {}
    for nm, m in (("บทสรุป", d.get("m") if d.get("act") == "bet" else None), ("ระบบหลัก", pk.get("market"))):
        if not m or m in seen or m not in q._PAIR4:
            continue
        seen.add(m)
        v = GF.clv_of(rec, m)
        if v is not None:
            out.append(f"CLV {nm} ({q._mk_name(f, m)}): {v:+.2%} " + ("✅ ชนะราคาปิด" if v > 0 else "❌ แพ้ราคาปิด"))
    try:
        cb = GF.close_bets(rec, q.sys_markets(rec, mix_m), ln)
    except Exception:  # noqa
        cb = []
    rows = []
    for ru, m in cb:
        v = GF.clv_of(rec, m)
        rows.append(f"• {GF.RULES[ru]['name']} → {q._mk_name(f, m)}" + (f" · CLV {v:+.2%}" if v is not None else ""))
    out += ["กฎกรอบอ่านจากราคาปิด (ย้อนดู ไม่นับ):"] + (rows or ["• ไม่เข้ากฎข้อไหน"])
    return out


def rec_text(rec, mix_m=False):
    """ข้อความเดียวต่อคู่ตอนได้ราคาปิด (เนื้อหาตามที่เจ้าของกำหนด 23 ธ.ค. 2026 · จัดหัวข้อใหม่ 24 ธ.ค. 2026)"""
    out = _rec_head(rec) + _flow_lines(rec, mix_m) + _close_lines(rec, mix_m)
    wc = rec.get("why_close") or {}
    if wc.get("cat"):
        import aiauto as AIA
        out += ["", f"🏷️ เหตุผลราคาปิดขยับ: {AIA.WHY_CATS.get(wc['cat'], wc['cat'])}" + (f" · {wc['summary']}" if wc.get("summary") else "")]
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


def plain_md(text):
    """ข้อความ AI (markdown) -> อ่านง่ายใน Telegram แบบข้อความล้วน: หัวข้อ ## = ▪️ ตัวหนา · ตัด ** __ ` · ตาราง | คงไว้"""
    out = []
    for ln in str(text or "").split("\n"):
        t = ln.rstrip()
        m = re.match(r"^\s{0,3}(#{1,6})\s+(.*)$", t)
        if m:
            h = m.group(2).strip().strip("*").strip()
            out += (["", LINE] if m.group(1) in ("#", "##") else [""]) + [("📍 " if m.group(1) in ("#", "##") else "▪️ ") + h]
            continue
        if re.match(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$", t):
            out.append(LINE)
            continue
        t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
        t = re.sub(r"__(.+?)__", r"\1", t)
        t = t.replace("`", "")
        t = re.sub(r"^(\s*)[*-]\s+", r"\1• ", t)
        out.append(t)
    while out and out[0].strip() in ("", LINE):
        out.pop(0)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def keep(state, db):
    """คีย์ที่ส่งแล้ว -> state["tg_sent"] (ซิงก์ชีต) -> True ถ้าเปลี่ยน"""
    s = dict(((db.get("tg") or {}).get("sent")) or {})
    if not s or s == (state.get("tg_sent") or {}):
        return False
    state["tg_sent"] = s
    return True


_LOADED_AT = time.time()

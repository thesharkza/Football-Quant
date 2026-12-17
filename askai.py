"""แชท "ถามระบบ" ในการ์ดวิเคราะห์ (เริ่ม 17 ธ.ค. 2026 · ผู้ใช้ขอ: ให้ระบบคิดและอธิบายได้เหมือนคุยกับ AI)
รวบรวมข้อมูลทั้งหมดของคู่ (ราคาทุกเจ้า บทสรุป ระบบที่เห็นด้วย/ไม่เห็นด้วย ตัวชี้วัดราคา คำเตือน แบบจำลองสกอร์
ราคาปิด ผลทบทวน และผลไปข้างหน้าของแต่ละระบบ) เป็นข้อความ ส่งให้ Gemini พร้อมคำถามของผู้ใช้
ใช้อธิบายอย่างเดียว: ไม่เปลี่ยนไม้ ไม่เปลี่ยนบทสรุป ไม่บันทึกลงประวัติ (แชทอยู่ในเซสชันเท่านั้น)
ไม่ใช่ระบบเลือกไม้ จึงไม่อยู่ใน verdict.SOURCES · ถ้าวันหลังให้ AI ตอบ แทง/ข้าม ต้องเพิ่มเป็น source แบบ compare พร้อมตัวนับ
"""
import json

import football_quant_v58 as q

ASK_VER = 1
MODEL_CHAT = q.MODEL_CONTEXT          # โมเดลเดียวกับค้นบริบท (ปรับได้ที่ตั้งค่า)
ASK_MAX_TURNS = 20                    # จำกัดคำถามต่อคู่ต่อเซสชัน (กันโควตา Gemini หมด)
ASK_HIST_KEEP = 8                     # ส่งบทสนทนาย้อนหลังไปด้วยไม่เกินกี่ข้อความ

SYSTEM_PROMPT = """คุณคือผู้ช่วยวิเคราะห์ของแอป Football-Quant ตอบเจ้าของแอปเป็นภาษาไทย กระชับ ตรงประเด็น
หลักของแอป: ราคาและราคาปิด (CLV) มาก่อน · ตัดสินจากเหตุผลและราคา ไม่ใช่อัตราชนะ · ตลาดฉลาด ราคาส่วนใหญ่ถูกแล้ว
เกณฑ์ผ่านของแต่ละระบบตั้งไว้ก่อนนับไปข้างหน้า ห้ามเลื่อนเกณฑ์

กติกา (สำคัญ):
1. ใช้เฉพาะข้อมูลใน "ข้อมูลของคู่นี้" ด้านล่าง ห้ามแต่งตัวเลข สถิติ ข่าว ตัวเจ็บ หรือผลการแข่งขันที่ไม่มีในข้อมูล
   ถ้าข้อมูลไม่พอตอบ ให้บอกตรง ๆ ว่าไม่มีข้อมูลนั้น
2. คุณไม่ได้ตัดสินใจแทนระบบ: คำตอบของบทสรุป (แทง / ข้าม / ตรวจราคาก่อนแทง) คือคำตอบของระบบ
   ถ้าถูกถามว่าควรแทงไหม ให้อธิบายว่าบทสรุปตัดสินอะไร เพราะอะไร ระบบไหนเห็นด้วย/ไม่เห็นด้วย ความเสี่ยง และผลไปข้างหน้าของบทสรุป
   ถ้าคุณเห็นจุดที่น่าสงสัยในข้อมูล (ราคาขัดกัน เรตแปลก อ่านรูปอาจผิด) ให้ชี้ออกมา
3. แยกให้ชัดระหว่าง "หลักฐานราคา" (CLV, ราคาไหล, ราคาดีกว่าราคากลาง) กับ "ผลแพ้ชนะ/ดวง"
   ผลย้อนหลังที่ CLV ไม่ยืนยัน หรือไม้ไปข้างหน้ายังน้อย ให้บอกว่ายังเชื่อไม่ได้
4. ตัวเลขผลงานเป็นหน่วยเงินต่อ 1 หน่วยเดิมพัน · z คือระยะห่างจากดวง (ต่ำกว่า 2 = ยังเป็นระดับดวง)
5. แฮนดิแคป: เรตมุมเจ้าบ้าน ติดลบ = เจ้าบ้านต่อ · ค่าน้ำแบบฮ่องกง (0.93 = ได้ 0.93 ต่อ 1)
6. ตอบสั้นพอดี ใช้หัวข้อหรือรายการเมื่อช่วยให้อ่านง่าย ไม่ต้องทวนคำถาม"""


def _lab(f, m):
    if not m:
        return "-"
    try:
        import verdict as V
        return V._lab({"features": f}, m)
    except Exception:  # noqa
        return str(m)


def _fl(v, nd=2):
    try:
        return f"{float(v):.{nd}f}"
    except (TypeError, ValueError):
        return "-"


def _pct(v):
    try:
        return f"{float(v) * 100:+.1f}%"
    except (TypeError, ValueError):
        return "-"


def _stat(s):
    """{"n","profit","z"} -> ข้อความสั้น"""
    if not s or not s.get("n"):
        return "ยังไม่มีไม้"
    return f'{s["n"]} ไม้ กำไร {s.get("profit", 0):+.2f} หน่วย z {s.get("z", 0):.2f}'


def _clvm(t):
    """(n, mean) -> ข้อความ"""
    if not t or not t[0] or t[1] is None:
        return "ยังไม่มีราคาปิด"
    return f"CLV เฉลี่ย {t[1] * 100:+.2f}% ({t[0]} ไม้)"


# ----------------------------------------------------------------------------- ข้อมูลของคู่
def _sec_match(rec):
    f, m = rec.get("features") or {}, rec.get("match") or {}
    out = [f'คู่: {f.get("home")} (เจ้าบ้าน) vs {f.get("away")} (ทีมเยือน)',
           f'รายการ: {f.get("league") or m.get("league") or "-"} · เวลาเตะ (ไทย): {f.get("kickoff_th") or "-"} · วิเคราะห์เมื่อ {rec.get("created") or "-"}']
    ctx = m.get("context") or {}
    tags = [k for k, v in ctx.items() if v is True]
    if tags:
        out.append("บริบท: " + ", ".join(tags))
    rk = m.get("rank") or {}
    if rk.get("home") or rk.get("away"):
        out.append(f'อันดับ: เจ้าบ้าน {rk.get("home") or "-"} · ทีมเยือน {rk.get("away") or "-"}'
                   + (f' (ลีก {m.get("league_size")} ทีม)' if m.get("league_size") else ""))
    fm = m.get("form") or {}
    for side in ("home", "away"):
        x = fm.get(side) or {}
        if x.get("seq"):
            out.append(f'ฟอร์ม 5 นัด {"เจ้าบ้าน" if side == "home" else "ทีมเยือน"}: {x.get("seq")} ได้ {x.get("gf")} เสีย {x.get("ga")}')
    h2h = m.get("h2h") or []
    if h2h:
        out.append("H2H: " + " · ".join(f'{x.get("home_team")} {x.get("hg")}-{x.get("ag")} {x.get("away_team")}' for x in h2h[:6]))
    ev = (m.get("research") or {}).get("evidence") or []
    if ev:
        out.append("ข้อมูลที่ค้นได้ตอนวิเคราะห์: " + " | ".join(str(x) for x in ev[:6]))
    try:
        tn = q.team_news_lines(m)
        if tn:
            out.append("ข่าวทีม: " + " | ".join(str(x) for x in tn[:6]))
    except Exception:  # noqa
        pass
    if rec.get("status") == "settled" and rec.get("score"):
        out.append(f'ผลจริง: {f.get("home")} {rec["score"][0]}-{rec["score"][1]} {f.get("away")}')
        ht = (rec.get("fh") or {}).get("ht")
        if ht:
            out.append(f"ครึ่งแรก: {ht[0]}-{ht[1]}")
    else:
        out.append("สถานะ: ยังไม่แข่ง/รอผล")
    return out


def _sec_prices(rec):
    f, m = rec.get("features") or {}, rec.get("match") or {}
    out = []
    x = m.get("x12") or {}
    if x.get("current"):
        out.append(f'1X2 (เหย้า/เสมอ/เยือน) เปิด {" / ".join(_fl(v) for v in x.get("open") or [])} → ตอนวิเคราะห์ {" / ".join(_fl(v) for v in x["current"])}')
    h = m.get("hdp") or {}
    if h.get("current"):
        o, c = h.get("open") or {}, h["current"]
        out.append(f'แฮนดิแคป (เรตมุมเจ้าบ้าน · น้ำเจ้าบ้าน/เยือน) เปิด {q.fmt_line(o.get("line", 0)) if o else "-"} {_fl(o.get("home_water"))}/{_fl(o.get("away_water"))}'
                   f' → ตอนวิเคราะห์ {q.fmt_line(c.get("line", 0))} {_fl(c.get("home_water"))}/{_fl(c.get("away_water"))} (ค่ากลางหลายเจ้า)')
    u = m.get("ou") or {}
    if u.get("current"):
        o, c = u.get("open") or {}, u["current"]
        out.append(f'สูง/ต่ำ (เส้น · น้ำสูง/ต่ำ) เปิด {o.get("line", "-")} {_fl(o.get("over"))}/{_fl(o.get("under"))}'
                   f' → ตอนวิเคราะห์ {c.get("line")} {_fl(c.get("over"))}/{_fl(c.get("under"))}')
    bc = m.get("books_c") or []
    if bc:
        out.append("รายเจ้า (หลังตัดเจ้าที่อ่านยาก): [แฮนดิแคปเปิด → ตอนวิเคราะห์ | สูงต่ำเปิด → ตอนวิเคราะห์]")
        for b in bc[:8]:
            try:
                nm, ho, hc, oo, oc = b[0], b[1], b[2], b[3], b[4]
                t = f"  {nm}: "
                t += (f"{q.fmt_line(ho[0])} {_fl(ho[1])}/{_fl(ho[2])} → {q.fmt_line(hc[0])} {_fl(hc[1])}/{_fl(hc[2])}" if ho and hc else "แฮนดิแคป -")
                t += (f" | {oo[0]} {_fl(oo[1])}/{_fl(oo[2])} → {oc[0]} {_fl(oc[1])}/{_fl(oc[2])}" if oo and oc else " | สูงต่ำ -")
                out.append(t)
            except Exception:  # noqa
                continue
    bp = m.get("best_price") or {}
    if bp:
        out.append("ราคาดีที่สุดต่อฝั่ง: " + " · ".join(f'{_lab(f, k)} {v.get("book")} @{_fl(v.get("price"))}'
                                                 for k, v in bp.items() if isinstance(v, dict) and v.get("price")))
    return out


def _sec_pick(rec):
    f, p = rec.get("features") or {}, rec.get("pick") or {}
    out = [f'ไม้ของระบบหลัก: {p.get("label") or _lab(f, p.get("market"))}'
           + (" · ระบบหลักให้ข้าม" if p.get("skip") else "")]
    if p.get("skip_reasons"):
        out.append("เหตุผลที่ระบบหลักข้าม: " + " | ".join(str(x) for x in p["skip_reasons"][:5]))
    b = p.get("best") or {}
    if b.get("book"):
        out.append(f'ราคาดีที่สุดของไม้หลัก: {b.get("book")} @{_fl(b.get("price"))}')
    return out


def _sec_verdict(rec, bias=None):
    import verdict as V
    f = rec.get("features") or {}
    try:
        d = V.decide(rec, bias)
    except Exception as e:  # noqa
        return [f"บทสรุป: คำนวณไม่ได้ ({type(e).__name__})"], None
    act = {"bet": "แทง", "skip": "ข้าม", "check": "ตรวจราคาก่อนแทง"}.get(d["act"], d["act"])
    out = [f'📌 บทสรุป (คำตอบของระบบ): {act}' + (f' · {d["label"]} ที่ {d.get("book")} @{_fl(d.get("price"))}' if d.get("m") else "")
           + (f' · EV {_pct(d["ev"])}' if d.get("ev") is not None else "") + (f' · ความมั่นใจ {d["conf"]}' if d.get("conf") else "")]
    for w in d.get("why") or []:
        out.append(f"  เหตุผล: {w}")
    for w in d.get("against") or []:
        out.append(f"  ข้อค้าน: {w}")
    for w in d.get("checks") or []:
        out.append(f"  ต้องตรวจ: {w}")
    for k, iv in (d.get("ind") or {}).items():
        if isinstance(iv, dict):
            nm = {"move": "ราคาแต่ละเจ้าขยับ", "disp": "ราคาห่างกันแค่ไหน", "score": "สกอร์จริงเทียบตลาดในกลุ่มนี้"}.get(k, k)
            out.append(f'  ตัวชี้วัดราคา ({nm}): {iv.get("txt") or iv.get("k")}')
    out.append("ทุกระบบในบทสรุป (ชื่อ · ไม้ · หมายเหตุ):")
    for s in d.get("sources") or []:
        role = "ตัวแยกสถานการณ์" if s.get("role") == "router" else ("หลักฐาน" if s.get("role") == "evidence" else "ดูเทียบ")
        rel = ""
        if s.get("m") and d.get("m"):
            rel = " · เห็นด้วย" if s["m"] == d["m"] else " · ไม่เห็นด้วย"
        out.append(f'  - {s.get("name")} [{role}]: {_lab(f, s.get("m")) if s.get("m") else "ไม่เสนอไม้"}{rel} · {s.get("note") or ""}')
    return out, d


def _sec_model(rec):
    f = rec.get("features") or {}
    sm = f.get("score_model") or {}
    if not sm:
        return []
    out = [f'แบบจำลองสกอร์จากราคาตอนวิเคราะห์: เจ้าบ้านคาด {sm.get("lh")} ประตู · ทีมเยือน {sm.get("la")} · รวม {sm.get("exp_total")}'
           + (f' · โอกาส เหย้า/เสมอ/เยือน {" / ".join(f"{v:.0%}" for v in sm.get("p") or [])}' if sm.get("p") else "")]
    if sm.get("top"):
        out.append("สกอร์ที่น่าจะเป็น: " + ", ".join(f"{h}-{a} ({p:.0%})" for h, a, p in sm["top"][:5]))
    try:
        w = q.price_fit_warn(f)
        if w:
            out.append("คำเตือนราคา: " + w)
    except Exception:  # noqa
        pass
    return out


def _sec_close(rec, d):
    f = rec.get("features") or {}
    out = []
    c = rec.get("clv") or {}
    if c.get("line") is not None:
        mk = (rec.get("pick") or {}).get("market")
        out.append(f'ราคาปิดของตลาดไม้หลัก ({_lab(f, mk)}): เรตฝั่งที่แทง {q.fmt_line(c["line"]) if str(mk).startswith("HDP") else c["line"]}'
                   f' @{_fl(c.get("w_mine"))} / อีกฝั่ง {_fl(c.get("w_other"))} · {c.get("source") or ""}')
        try:
            if q.clv_suspect(rec):
                out.append("ราคาปิดนี้ระบบตั้งข้อสงสัย: " + str(q.clv_suspect(rec)))
            ln = q.clv_lean(rec) or {}
            if ln.get("clv") is not None:
                out.append(f'CLV (ตัดค่าต๋งแล้ว) ของไม้หลัก {_pct(ln["clv"])} · {ln.get("strength")}' + (f' · ตลาดไหลเข้า {ln.get("name")}' if ln.get("name") else ""))
        except Exception:  # noqa
            pass
    ca = rec.get("clv_alt") or {}
    if ca.get("m"):
        out.append(f'ราคาปิดของไม้บทสรุป ({_lab(f, ca["m"])}): {ca.get("line")} @{_fl(ca.get("w_mine"))}/{_fl(ca.get("w_other"))}')
    try:
        import flowsrc as FS
        if d and d.get("m"):
            v = FS._clv(rec, d["m"])
            if v is not None:
                out.append(f'CLV ของไม้บทสรุป {_pct(v)}')
    except Exception:  # noqa
        pass
    try:
        import verdict as V
        need = V.closing_need(rec)
        if need:
            out.append(f'ยังไม่มีราคาปิดของไม้บทสรุป: {need.get("label")} · {need.get("when")}')
    except Exception:  # noqa
        pass
    if not out and rec.get("status") != "settled":
        out.append("ยังไม่มีราคาปิด")
    return out


def _sec_review(rec):
    if rec.get("status") != "settled" or not rec.get("score"):
        return []
    try:
        import review as RV
        x = RV.review(rec)
    except Exception:  # noqa
        return []
    if not x or "q" not in x:
        return []
    lab = (RV.QUAD.get(x["q"]) or RV.SKIPQ.get(x["q"]) or (x["q"], ""))
    out = [f'ทบทวนหลังจบเกม: {lab[0]} · {lab[1]}']
    f = rec.get("features") or {}
    for s in x.get("systems") or []:
        r_ = s.get("r")
        res = "-" if r_ is None else ("ได้" if r_ > 0 else "เสีย" if r_ < 0 else "เสมอ/คืนทุน")
        out.append(f'  {s["name"]}: {_lab(f, s["m"])} ผล {res} · CLV {_pct(s.get("clv")) if s.get("clv") is not None else "-"}')
    rs = x.get("resid") or {}
    if isinstance(rs, dict) and rs.get("dt") is not None:
        out.append(f'สกอร์จริงเทียบที่ตลาดคาด: ตลาดคาด {rs["lh"]:.2f}-{rs["la"]:.2f} · ประตูรวมจริงต่างจากที่คาด {rs["dt"]:+.2f}'
                   f' · ส่วนต่างประตู (มุมเจ้าบ้าน) ต่างจากที่คาด {rs["ds"]:+.2f}')
    return out


def _sec_systems(history):
    """ผลไปข้างหน้าของแต่ละระบบ (ทั้งประวัติ ไม่ใช่เฉพาะคู่นี้) · ใช้ memo ของแต่ละโมดูล"""
    out = []
    try:
        import verdict as V
        s = V.stats(history)
        out.append(f'บทสรุป: ไปข้างหน้า (ตั้งแต่ {V.VERD_FROM}) {_stat(s["fwd"])} · {_clvm(s["clv_fwd"])} · เกณฑ์ครบ {V.VERD_NEED} ไม้ กำไรบวก CLV บวก'
                   f' · ย้อนหลัง {_stat(s["walk"])} · {_clvm(s["clv_walk"])} (ช่องราคาสร้างจากข้อมูลชุดนี้ ย้อนหลังจึงดูดีเกินจริง)')
    except Exception:  # noqa
        pass
    try:
        import dpick as D
        d = D.stats(history)
        nm = {"all": "ไม้ต่อไม้ v1", "v2": "ไม้ต่อไม้ v2"}
        for k, x in (d.get("by") or {}).items():
            out.append(f'{nm.get(k, "ไม้ต่อไม้ · ผู้เสนอ " + str(k))}: ไปข้างหน้า {_stat(x.get("fwd"))} · {_clvm(x.get("clv_fwd"))}'
                       f' · ย้อนหลัง {_stat(x.get("walk"))} · {_clvm(x.get("clv_walk"))}')
    except Exception:  # noqa
        pass
    try:
        import clvgroup as CG
        for k, v in CG.sys_clv(history).items():
            if isinstance(v, dict) and v.get("n"):
                out.append(f'CLV ทั้งประวัติของ {k}: เฉลี่ย {v["mean"] * 100:+.2f}% ({v["n"]} ไม้ · z {v.get("z", 0):.2f})')
    except Exception:  # noqa
        pass
    try:
        import fadefav as FF
        x = FF.stats(history)
        vd = {"pass": "ผ่าน", "fail": "ไม่ผ่าน", "pending": "ยังนับไม่ครบ"}.get(x.get("verdict"), x.get("verdict"))
        out.append(f'ระบบสวนต่อ: ผลตัดสิน {vd} · ไปข้างหน้า {_stat(x.get("fwd"))}')
    except Exception:  # noqa
        pass
    return out


def context(rec, history=None, bias=None):
    """ข้อมูลทั้งหมดของคู่เป็นข้อความ (ส่งให้ AI) -> str"""
    parts = []

    def sec(title, lines):
        lines = [x for x in lines if x]
        if lines:
            parts.append(f"## {title}\n" + "\n".join(lines))
    sec("คู่และข้อมูลทีม", _sec_match(rec))
    sec("ราคา (ตอนวิเคราะห์)", _sec_prices(rec))
    sec("ระบบหลัก", _sec_pick(rec))
    vl, d = _sec_verdict(rec, bias)
    sec("บทสรุปและทุกระบบ", vl)
    w = [str(x) for x in rec.get("warns") or []]
    sec("คำเตือนจากการตรวจข้อมูล", w[:15])
    sec("แบบจำลองสกอร์", _sec_model(rec))
    sec("ราคาปิด", _sec_close(rec, d))
    sec("ทบทวนนัดนี้", _sec_review(rec))
    if history:
        sec("ผลงานของแต่ละระบบ (ทั้งประวัติ ไม่ใช่เฉพาะคู่นี้)", _sec_systems(history))
    return "\n\n".join(parts)


# ----------------------------------------------------------------------------- เรียก Gemini
def ask(ctx, turns, question, model, api_key, max_tokens=2048):
    """ctx = ข้อความจาก context() · turns = [{"role": "user"/"ai", "text"}] ก่อนหน้า · -> คำตอบ (str)
    เรียก generateContent แบบไม่ค้นเว็บ (ตอบจากข้อมูลในการ์ดเท่านั้น) · ผิดพลาด -> SystemExit (ข้อความไทย) จาก _post_json"""
    if not str(model).lower().startswith("gemini"):
        raise SystemExit(f"รองรับเฉพาะโมเดล Gemini (ได้รับ '{model}')")
    contents = []
    for t in (turns or [])[-ASK_HIST_KEEP:]:
        contents.append({"role": "model" if t.get("role") == "ai" else "user", "parts": [{"text": str(t.get("text", ""))}]})
    contents.append({"role": "user", "parts": [{"text": str(question)}]})
    payload = {"systemInstruction": {"parts": [{"text": SYSTEM_PROMPT + "\n\n# ข้อมูลของคู่นี้\n" + ctx}]},
               "contents": contents,
               "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.3}}
    data = q._post_json(q.GEMINI_URL.format(model=model), {"content-type": "application/json", "x-goog-api-key": api_key},
                        payload, tries=2)
    cands = (data or {}).get("candidates") or []
    if not cands:
        fb = (data or {}).get("promptFeedback", {})
        raise SystemExit("Gemini ไม่ส่งคำตอบกลับมา" + (f": {json.dumps(fb, ensure_ascii=False)[:200]}" if fb else ""))
    text = "".join(pt.get("text", "") for pt in (cands[0].get("content") or {}).get("parts", []) if not pt.get("thought")).strip()
    if not text:
        raise SystemExit("Gemini ตอบกลับว่างเปล่า ลองถามใหม่อีกครั้ง")
    return text


QUICK = ("สรุปคู่นี้ให้ฟังสั้น ๆ",
         "ทำไมบทสรุปถึงตัดสินแบบนี้ ระบบไหนเห็นด้วย/ไม่เห็นด้วย",
         "ไม้นี้มีความเสี่ยงหรือจุดน่าสงสัยอะไรบ้าง")

_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

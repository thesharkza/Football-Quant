"""ปุ่ม "🤖 AI วิเคราะห์" ในคู่ที่บทสรุปบอกแทง (เริ่ม 17 ธ.ค. 2026 · ผู้ใช้สั่ง)
ส่งข้อมูลทั้งการ์ด (ราคาทุกเจ้า บทสรุป ทุกระบบ คำเตือน แบบจำลองสกอร์ ผลงานของแต่ละระบบ) ให้ Gemini พร้อม Google Search
ในการเรียกครั้งเดียว: ค้นข้อมูลเพิ่ม (ตัวเจ็บ ตัวจริง โปรแกรม แรงจูงใจ ฟอร์ม ข่าวที่อธิบายราคา) แล้วตัดสินไม้เอง
  แทงฝั่งเดียวกับบทสรุป / แทงอีกฝั่งของตลาดเดียวกัน / ข้าม
ข้อเท็จจริงทุกข้อต้องมีแหล่งจากการค้นครั้งนั้น (ข้อที่ไม่มีแหล่งถูกตัดทิ้ง) · กดได้ครั้งเดียวต่อคู่ และต้องก่อนเตะ (กันเห็นผลการแข่งขัน)
ผลเก็บใน rec["ai"] และอยู่ในบทสรุปเป็น source "AI วิเคราะห์" แบบ compare (ไม่เปลี่ยนคำตอบของบทสรุป)
เกณฑ์ (ตั้งไว้ก่อนเห็นผลไปข้างหน้า): ไม้ที่ AI บอกแทง ครบ 100 ไม้ · กำไรเป็นบวกที่ราคาดีที่สุด · CLV เฉลี่ยเป็นบวก
  ดูประกอบ (ไม่ใช่เกณฑ์): ไม้บทสรุปที่ AI เห็นด้วย เทียบกับที่ AI ไม่เห็นด้วย (CLV/กำไรของไม้บทสรุป)
"""

import football_quant_v58 as q

AI_VER = 1
AI_FROM = "2026-12-17 00:00"
AI_ACTS = ("bet", "check")          # บทสรุปที่กดปุ่ม AI ได้ (check เพิ่ม 19 ธ.ค. 2026 ผู้ใช้ขอ · เกณฑ์ทดสอบ AI ไม่เปลี่ยน)
AI_NEED = 100
MODEL_AI = "gemini-3.8-flash"          # 🤖 ปุ่ม/อัตโนมัติ ⑩ ⑪ 🏷️ 📰 🔗 · 23 ธ.ค. 2026 เจ้าของให้กลับมาใช้รุ่นเดิม (gemini-4-neon ใช้เฉพาะวิเคราะห์สรุปผล weekly.MODEL_SUM)
AI_FACTS_MAX = 25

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


def _sec_systems(history, state=None):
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
    try:                                                   # ⑧ เจ้าคมนำตลาด (ทดสอบล่วงหน้า แยกต่อเจ้า)
        import apisharp as SH
        r = SH.stats((state or {}).get("api_sharp") or [])
        out.append("⑧ ตามเจ้าคม (Sbobet/Pinnacle) ขยับก่อนตลาด: " + " · ".join(
            f'{SH.SH_BOOKS[b]} {r[b]["n"]}/{SH.SH_NEED} ไม้' + (f' CLV {r[b]["mean"] * 100:+.2f}%' if r[b]["mean"] is not None else "")
            for b in SH.SH_BOOKS) + " · เกณฑ์ CLV ≥ +1% และ z ≥ 2")
    except Exception:  # noqa
        pass
    try:                                                   # ⑩ ข่าวอธิบายราคาขยับ (aiauto)
        import aiauto as AIA
        r = AIA.stats(state or {})
        out.append("⑩ ราคาขยับแรง (⑤/⑧) แยกตามมีข่าวหนุนหรือไม่: " + " · ".join(
            f'{AIA.LABEL_TH[k]} {r[k]["n"]}/{AIA.AIN_NEED} ไม้' + (f' CLV {r[k]["mean"] * 100:+.2f}%' if r[k]["mean"] is not None else "")
            for k in ("news", "none")) + " · เกณฑ์ CLV ≥ +1% และ z ≥ 2")
    except Exception:  # noqa
        pass
    try:                                                   # ⑪ AI ทายทิศราคาปิด (aidir)
        import aidir as AID
        r = AID.stats(state or {})["all"]
        out.append(f'⑪ AI ทายทิศราคาก่อนเตะ (90–180 นาทีก่อนเตะ): {r["n"]}/{AID.AID_NEED} ไม้'
                   + (f' CLV {r["mean"] * 100:+.2f}%' if r["mean"] is not None else "") + " · เกณฑ์ CLV ≥ +1% และ z ≥ 2")
    except Exception:  # noqa
        pass
    try:                                                   # กรอบ 🧭 CLV อัตโนมัติ 2 กฎ (greenflow)
        import greenflow as GF
        gs = GF.stats(history)
        for k, ru in GF.RULES.items():
            g = gs[k]
            out.append(f'{ru["name"]}: {g["n"]}/{GF.GF_NEED} ไม้' + (f' CLV {g["mean"] * 100:+.2f}%' if g["mean"] is not None else "")
                       + f' · {ru["ref"]} · เกณฑ์ CLV ≥ +1% และ z ≥ 2')
    except Exception:  # noqa
        pass
    try:                                                   # ⑨ ราคา Sbobet ดีกว่าราคายุติธรรมของ Pinnacle
        import apivalue as VL
        r = VL.stats((state or {}).get("api_value") or [])
        out.append(f'⑨ Sbobet ดีกว่าราคายุติธรรม Pinnacle ≥ {VL.VAL_EV:.0%}: {r["n"]}/{VL.VAL_NEED} ไม้'
                   + (f' CLV {r["mean"] * 100:+.2f}%' if r["mean"] is not None else "") + " · เกณฑ์ CLV ≥ +1% และ z ≥ 2")
    except Exception:  # noqa
        pass
    try:                                                   # ⑨b ตัวนับแยกของ Bet365 (22 ธ.ค. 2026)
        import apivalue as VL
        r = VL.stats((state or {}).get("api_value365") or [], "Bet365")
        out.append(f'⑨b Bet365 ดีกว่าราคายุติธรรม Pinnacle ≥ {VL.VAL_EV:.0%}: {r["n"]}/{VL.VAL_NEED} ไม้'
                   + (f' CLV {r["mean"] * 100:+.2f}%' if r["mean"] is not None else "") + " · เกณฑ์ CLV ≥ +1% และ z ≥ 2")
    except Exception:  # noqa
        pass
    try:                                                   # ⑬ ราคาไหลต่อเนื่อง (22 ธ.ค. 2026)
        import apitrend as TR
        r = TR.stats((state or {}).get("api_trend") or [])
        out.append("⑬ ราคาไหลต่อเนื่อง ≥ 1 ช่วง + น้ำฝั่งที่ไหลไปต่ำกว่าเปิด → แทงฝั่งนั้น: " + " · ".join(
            f'{nm} {r[k]["n"]}/{TR.TR_NEED} ไม้' + (f' CLV {r[k]["mean"] * 100:+.2f}%' if r[k]["mean"] is not None else "")
            for k, nm in (("hdp", "แฮนดิแคป"), ("ou", "สูง/ต่ำ"))) + " · เกณฑ์ CLV ≥ +1% และ z ≥ 2 ต่อตลาด")
    except Exception:  # noqa
        pass
    try:                                                   # ⑮ ราคาไหลรายเจ้า (29 ธ.ค. 2026)
        import perbook as PB
        out.extend(PB.lines(state))
    except Exception:  # noqa
        pass
    try:                                                   # ④e ⑭u2 ⑭up2 (1 ม.ค. 2027)
        import subsets as SS
        out.extend(SS.lines(state))
    except Exception:  # noqa
        pass
    try:                                                   # ⑤w ⑤n ⑬n ตัวนับคู่ขนาน (23 ธ.ค. 2026)
        import shadow as SV
        out.extend(SV.lines(state))
    except Exception:  # noqa
        pass
    try:                                                   # ⑫ สูงครึ่งแรกอัตโนมัติ (21 ธ.ค. 2026)
        import fhauto as FA
        r = FA.stats((state or {}).get("fh_auto") or [])
        out.append(f'⑫ สูงครึ่งแรกอัตโนมัติ v2 (เรตครึ่งแรกไม่ไหลลง น้ำสูงลง น้ำต่ำขึ้น + แฮนดิแคปครึ่งแรกน้ำฝั่งต่อลง ฝั่งรองขึ้น): {r["n"]}/{FA.FHA_NEED} ไม้'
                   + (f' กำไร {r["profit"]:+.2f} หน่วย' if r["n"] else "") + f" · เกณฑ์กำไร > 0 และ z ≥ {FA.FHA_Z:g}")
        r = FA.stats((state or {}).get("fh_auto") or [], "b")
        out.append(f'⑫b สูงครึ่งแรก (ราคาปิดเต็มเวลา ทีมต่อ ≥ 1.5 ฝั่งไหนก็ได้ และสูง/ต่ำ ≥ 3.5): {r["n"]}/{FA.FHA_NEED} ไม้'
                   + (f' กำไร {r["profit"]:+.2f} หน่วย' if r["n"] else "") + f" · เกณฑ์กำไร > 0 และ z ≥ {FA.FHA_Z:g}")
        import fh05 as F5
        r = F5.stats((state or {}).get("fh05") or [])
        out.append(f'⑭ สูงครึ่งแรก 0.5 (ราคาดีสุด ≥ ราคายุติธรรมจากเรตสูง/ต่ำเต็มเวลาตอนปิด +3%): {r["n"]}/{F5.F5_NEED} ไม้'
                   + (f' กำไร {r["profit"]:+.2f} หน่วย' if r["n"] else "") + f" · เกณฑ์กำไร > 0 และ z ≥ {F5.F5_Z:g}")
        for su_ in ("po", "pu"):
            r = F5.stats((state or {}).get(F5.SIDES[su_]["st"]) or [])
            out.append(f'{F5.SIDES[su_]["name"]} (ยุติธรรม = ราคา Pinnacle ครึ่งแรก 0.5 ตัดค่าต๋ง · ราคาดีสุด +3%): {r["n"]}/{F5.F5_NEED} ไม้'
                       + (f' กำไร {r["profit"]:+.2f} หน่วย' if r["n"] else "") + f" · เกณฑ์กำไร > 0 และ z ≥ {F5.F5_Z:g}")
        r = F5.stats((state or {}).get("fh05u") or [])
        out.append(f'⑭u ต่ำครึ่งแรก 0.5 = ไม่มีประตูครึ่งแรก (ราคาดีสุด ≥ ราคายุติธรรม (1 − โอกาสมีประตู) +3%): {r["n"]}/{F5.F5_NEED} ไม้'
                   + (f' กำไร {r["profit"]:+.2f} หน่วย' if r["n"] else "") + f" · เกณฑ์กำไร > 0 และ z ≥ {F5.F5_Z:g}")
    except Exception:  # noqa
        pass
    return out


def context(rec, history=None, bias=None, state=None):
    """ข้อมูลทั้งหมดของคู่เป็นข้อความ (ส่งให้ AI) -> str"""
    parts = []

    def sec(title, lines):
        lines = [x for x in lines if x]
        if lines:
            parts.append(f"## {title}\n" + "\n".join(lines))
    sec("คู่และข้อมูลทีม", _sec_match(rec))
    sec("ราคา (ตอนวิเคราะห์)", _sec_prices(rec))
    try:
        import apiteam as AT
        sec("ข้อมูลทีมจาก API (ตัวจริง/H2H/นัดล่าสุดพร้อมราคาปิด/โปรแกรม)", AT.context_lines(rec, _ko(rec)))
    except Exception:  # noqa
        pass
    sec("ระบบหลัก", _sec_pick(rec))
    vl, d = _sec_verdict(rec, bias)
    sec("บทสรุปและทุกระบบ", vl)
    w = [str(x) for x in rec.get("warns") or []]
    sec("คำเตือนจากการตรวจข้อมูล", w[:15])
    sec("แบบจำลองสกอร์", _sec_model(rec))
    sec("ราคาปิด", _sec_close(rec, d))
    sec("ทบทวนนัดนี้", _sec_review(rec))
    if history:
        sec("ผลงานของแต่ละระบบ (ทั้งประวัติ ไม่ใช่เฉพาะคู่นี้)", _sec_systems(history, state))
    return "\n\n".join(parts)

# ----------------------------------------------------------------------------- AI วิเคราะห์ (ค้นข้อมูล + ตัดสินไม้)
AI_PROMPT = """คุณคือนักวิเคราะห์ฟุตบอลที่เคร่งครัดเรื่องข้อเท็จจริง งานนี้มี 2 ส่วน ทำให้ครบในคำตอบเดียว

# ส่วนที่ 1: ค้นข้อมูลด้วย Google Search
คู่: @HOME@ (เจ้าบ้าน) vs @AWAY@ (ทีมเยือน) · รายการ: @LEAGUE@ · เวลาเตะ (ไทย): @KO@ · เวลาตอนนี้ (ไทย): @NOW@
นัดนี้ยังไม่เริ่มแข่ง ถ้าเจอ "ผลการแข่งขัน" ของนัดนี้ ห้ามนำมาใช้ (เป็นไปไม่ได้ อาจเป็นคนละนัด)
ค้นหลายคำค้น ทั้งภาษาอังกฤษและภาษาท้องถิ่นของลีก (ชื่อทีมอาจสะกดได้หลายแบบ) ให้ครบทุกหัวข้อ:
1. ตัวเจ็บ ติดโทษแบน ตัวที่ไม่พร้อม ของทั้งสองทีม (ชื่อ ตำแหน่ง เป็นตัวหลักไหม)
2. รายชื่อตัวจริงที่ประกาศแล้วหรือที่คาด และการหมุนเวียนผู้เล่น
3. โปรแกรมแข่ง: วันพักก่อนนัดนี้ นัดสำคัญถัดไปที่อาจทำให้พักตัวจริง การเดินทางไกล
4. แรงจูงใจ: อันดับ ลุ้นแชมป์ หนีตก ลุ้นเข้ารอบ ถ้วยรอบไหน ผลนัดแรก (ถ้าเป็นสองนัด) นัดที่ไม่มีผลต่อตาราง
5. ฟอร์มล่าสุด 5-6 นัด แยกเหย้า/เยือน และ xG ถ้ามีแหล่ง
6. เปลี่ยนโค้ช ปัญหาภายในทีม ข่าวนอกสนามที่กระทบผลงาน
7. สนาม สภาพอากาศ หรือสนามกลาง (เฉพาะที่มีผลจริง)
8. ข่าวที่อธิบายการขยับของราคาในข้อมูลจากระบบ (เช่น ตัวหลักเจ็บ ประกาศตัวจริง)
กติกาข้อเท็จจริง (สำคัญที่สุด):
- ทุกข้อใน facts ต้องมาจากผลการค้นที่เห็นจริงในครั้งนี้ ใส่แหล่ง (ชื่อเว็บหรือลิงก์) ทุกข้อ และวันที่ของข่าวถ้ามี
- ห้ามใช้ความจำเดิม ห้ามคาดเดา ห้ามแต่งชื่อผู้เล่นหรือตัวเลข · ค้นแล้วไม่เจอ ให้ใส่หัวข้อนั้นใน not_found
- ข่าวเก่ากว่า 14 วัน ให้เขียนกำกับว่าเก่า · แหล่งขัดกัน ให้ใส่ทั้งสองแหล่ง
- ระวังทีมชื่อคล้ายกัน (ทีมชุดใหญ่/ชุดสำรอง/เยาวชน/หญิง) ให้ตรงกับรายการนี้
- ส่วน "ข้อมูลทีมจาก API" ด้านล่างเป็นข้อมูลทางการ (ตัวจริงที่ประกาศ H2H นัดล่าสุดพร้อมราคาปิด โปรแกรมถัดไป) ใช้เป็น facts ได้โดยใส่ source "iSports API"
  ถ้ามีตัวจริงแล้ว ให้ค้นต่อว่าใครหายไปจากตัวหลักปกติและเพราะอะไร · ผลได้/เสียราคาในนัดก่อน ๆ ส่วนใหญ่อยู่ในราคาแล้ว อย่าใช้เป็นเหตุผลหลัก

# ส่วนที่ 2: ตัดสินไม้
บทสรุปของระบบบอก: @VACT@ @VLABEL@ ที่ @BOOK@ @PRICE@ (ราคาดีที่สุด)@VCHECK@
ให้คุณตัดสินเองโดยอิสระ เลือกได้ 3 ทาง:
- decision "bet" market "@VM@" = แทงฝั่งเดียวกับบทสรุป (@VLABEL@)
- decision "bet" market "@OM@" = แทงอีกฝั่งของตลาดเดียวกัน (@OLABEL@)
- decision "skip" market null = ไม่แทง
หลักการตัดสิน:
- ราคาตลาดส่วนใหญ่ถูกแล้ว ข้อมูลที่ทุกคนรู้ (ฟอร์ม อันดับ ชื่อชั้น) มักอยู่ในราคาแล้ว ไม่ใช่เหตุผลพอให้แทง
- แทงเมื่อเจอข้อมูลที่น่าจะยังไม่อยู่ในราคา หรือมีเหตุผลชัดว่าราคานี้ให้เปรียบ · ข้อมูลไม่พอหรือไม่แน่ใจ = skip
- ระบบของเรายังไม่มีตัวไหนพิสูจน์ได้ว่าชนะราคาปิด (ดูผลงานในข้อมูลจากระบบ) อย่าเชื่อบทสรุปเพียงเพราะมันบอกแทง
- เหตุผลทุกข้อต้องอ้างอิง facts ที่ค้นเจอ หรือข้อมูลจากระบบด้านล่างเท่านั้น

# รูปแบบคำตอบ
ตอบเป็น JSON อย่างเดียว ไม่มีข้อความอื่น ข้อความทั้งหมดเป็นภาษาไทย:
{"decision": "bet" หรือ "skip", "market": "@VM@" หรือ "@OM@" หรือ null, "confidence": "low" หรือ "medium" หรือ "high",
 "summary": "สรุป 2-3 ประโยค",
 "reasons": ["เหตุผลที่ใช้ตัดสิน"],
 "risks": ["สิ่งที่อาจทำให้ไม้นี้ผิด"],
 "facts": [{"topic": "injury|lineup|schedule|motivation|form|coach|venue|market_news|other", "team": "home|away|both",
            "fact": "ข้อเท็จจริง", "source": "ชื่อเว็บหรือลิงก์", "date": "YYYY-MM-DD หรือ null"}],
 "not_found": ["หัวข้อที่ค้นแล้วไม่เจอ"]}

# ข้อมูลจากระบบ (ราคาอ่านจากรูปจริงตอนวิเคราะห์)
"""

TOPIC_TH = {"injury": "ตัวเจ็บ/แบน", "lineup": "ตัวจริง", "schedule": "โปรแกรม/วันพัก", "motivation": "แรงจูงใจ",
            "form": "ฟอร์ม", "coach": "โค้ช/ภายในทีม", "venue": "สนาม/อากาศ", "market_news": "ข่าวที่อธิบายราคา", "other": "อื่น ๆ"}


def eligible(rec):
    """-> (verdict dict, เหตุผลที่กดไม่ได้ | None) · กดได้เมื่อบทสรุปบอกแทง หรือ "ตรวจราคาก่อนแทง" (มีไม้แต่ติดตรวจข้อมูล · 19 ธ.ค. 2026 ผู้ใช้ขอ)
    ยังไม่เคยกด และยังไม่ถึงเวลาเตะ"""
    import verdict as V
    try:
        d = V.decide(rec)
    except Exception:  # noqa
        return None, "คำนวณบทสรุปไม่ได้"
    if d["act"] not in AI_ACTS or not d.get("m"):
        return d, "บทสรุปไม่ได้บอกแทง"
    if (rec.get("ai") or {}).get("act"):
        return d, "วิเคราะห์ไปแล้ว (กดได้ครั้งเดียวต่อคู่)"
    if rec.get("status") == "settled":
        return d, "คู่นี้จบแล้ว"
    ko = _ko(rec)
    if ko and _now() >= ko:
        return d, "เลยเวลาเตะแล้ว (ค้นตอนนี้อาจเห็นผลการแข่งขัน)"
    return d, None


def _now():
    from datetime import datetime
    return datetime.strptime(q.now_th("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M")


def _ko(rec):
    try:
        import rank as R
        return R.kickoff(rec)
    except Exception:  # noqa
        return None


def build_prompt(rec, d, history=None, state=None):
    f = rec.get("features") or {}
    vm = d["m"]
    om = q._PAIR4.get(vm)
    ko = _ko(rec)
    rep = {"@HOME@": f.get("home"), "@AWAY@": f.get("away"), "@LEAGUE@": f.get("league") or (rec.get("match") or {}).get("league") or "ไม่ระบุ",
           "@KO@": ko.strftime("%Y-%m-%d %H:%M") if ko else "ไม่ทราบ", "@NOW@": q.now_th("%Y-%m-%d %H:%M"),
           "@VLABEL@": _lab(f, vm), "@OLABEL@": _lab(f, om), "@VM@": vm, "@OM@": om,
           "@BOOK@": d.get("book") or "-", "@PRICE@": f"@{_fl(d.get('price'))}",
           "@VACT@": "ตรวจราคาก่อนแทง" if d.get("act") == "check" else "แทง",
           "@VCHECK@": ("\nบทสรุปติด \"ต้องตรวจ\": " + " · ".join(str(x) for x in d.get("checks") or [])
                        + "\nให้ประเมินด้วยว่าคำเตือนนี้ทำให้ราคา/ฝั่งที่ระบบใช้ผิดจริงไหม ถ้าน่าจะผิดหรือไม่แน่ใจ = skip") if d.get("act") == "check" else ""}
    p = AI_PROMPT
    for k, v in rep.items():
        p = p.replace(k, str(v))
    return p + context(rec, history, state=state)


def _clean(raw, d, res):
    """ตรวจคำตอบ AI -> dict ที่เก็บได้ · ไม้ต้องเป็นฝั่งของตลาดบทสรุปเท่านั้น · ข้อเท็จจริงไม่มีแหล่ง = ตัดทิ้ง"""
    vm = d["m"]
    om = q._PAIR4.get(vm)
    act = str(raw.get("decision") or "").strip().lower()
    m = raw.get("market")
    notes = []
    if act == "bet" and m not in (vm, om):
        notes.append(f"AI ตอบแทงแต่ไม้ไม่ตรงตลาด ({m}) -> นับเป็นข้าม")
        act, m = "skip", None
    if act != "bet":
        act, m = "skip", None
    facts, dropped = [], 0
    for x in raw.get("facts") or []:
        if not isinstance(x, dict) or not str(x.get("fact") or "").strip():
            continue
        if not str(x.get("source") or "").strip():
            dropped += 1                                  # ไม่มีแหล่ง = ถือว่าไม่ได้มาจากการค้น
            continue
        facts.append({k: str(x.get(k) or "")[:300] for k in ("topic", "team", "fact", "source", "date")})
    if dropped:
        notes.append(f"ตัดข้อเท็จจริงที่ไม่มีแหล่งออก {dropped} ข้อ")
    if not res.get("searched"):
        notes.append("ไม่มีหลักฐานว่า AI ค้นเว็บจริงในครั้งนี้ ข้อเท็จจริงอาจมาจากความจำของโมเดล")
    lst = lambda k, n: [str(x)[:400] for x in (raw.get(k) or []) if str(x).strip()][:n]
    ko = _ko(res.get("_rec") or {})
    return {"ver": AI_VER, "at": q.now_th("%Y-%m-%d %H:%M"), "model": res.get("_model"), "act": act, "m": m,
            "v_m": vm, "v_act": d.get("act"), "v_book": d.get("book"), "v_price": d.get("price"),
            "conf": str(raw.get("confidence") or "")[:10], "summary": str(raw.get("summary") or "")[:600],
            "reasons": lst("reasons", 8), "risks": lst("risks", 8), "facts": facts[:AI_FACTS_MAX],
            "not_found": lst("not_found", 10), "notes": notes, "searched": bool(res.get("searched")),
            "sources": [{"title": str(s_.get("title") or "")[:120], "uri": str(s_.get("uri") or "")[:300]}
                        for s_ in (res.get("sources") or [])[:15]],
            "queries": [str(x)[:120] for x in (res.get("queries") or [])[:12]],
            "pre_ko": bool(ko is None or _now() < ko), "ko_known": ko is not None,
            "api": bool(((res.get("_rec") or {}).get("api_team") or {}).get("ana"))}


def run(store, rid, model, api_key, isp_key=None, data_dir=None):
    """กดปุ่ม AI วิเคราะห์: เรียก Gemini + Google Search ครั้งเดียว ตรวจคำตอบ แล้วเก็บใน rec["ai"] -> dict
    ผิดพลาด -> SystemExit/ValueError (ข้อความไทย) และไม่บันทึกอะไร"""
    rec = next((r for r in store.history if r.get("id") == rid), None)
    if rec is None:
        raise ValueError("ไม่พบรายการ (ต้องบันทึกการวิเคราะห์ก่อน)")
    d, why = eligible(rec)
    if why:
        raise ValueError(why)
    if isp_key:                                           # ข้อมูลทีมจาก API ก่อน (apiteam.py · ไม่สำเร็จก็ไปต่อ)
        try:
            import apiteam as AT
            AT.fetch(rec, isp_key, data_dir, store.history, ko=_ko(rec))
            store.save()
        except Exception:  # noqa
            pass
    res = q.gemini_search(build_prompt(rec, d, store.history, getattr(store, "state", None)), model, api_key, max_tokens=8192, temperature=0.2)
    raw = q.parse_json_reply(res.get("text") or "")
    if not isinstance(raw, dict):
        raise ValueError("AI ตอบผิดรูปแบบ ลองกดใหม่อีกครั้ง")
    res["_rec"], res["_model"] = rec, model
    out = _clean(raw, d, res)
    rec["ai"] = out
    store.save()
    return out


# ----------------------------------------------------------------------------- ผลไปข้างหน้า
def stats(history):
    return q._hist_memo("askai_stats", history, lambda: _calc(history), (AI_VER, 1))


def _calc(history):
    import blend as B
    import flowsrc as FS
    own, cw = [], []
    agree, dis = {"it": [], "c": []}, {"it": [], "c": []}
    pend = 0
    for r in history:
        a = r.get("ai") or {}
        if a.get("ver") != AI_VER or not a.get("act") or str(a.get("at") or "") < AI_FROM or not a.get("pre_ko"):
            continue
        if r.get("status") != "settled" or not r.get("score"):
            pend += 1
            continue
        try:
            res = q.settle_all(r, *r["score"])
        except Exception:  # noqa
            continue
        if a["act"] == "bet" and a.get("m"):
            it = B._item_best(r, a["m"], res)
            if it:
                own.append(it)
                v = FS._clv(r, a["m"])
                if v is not None:
                    cw.append(v)
        vm = a.get("v_m")                                # ไม้ของบทสรุปตอนกด: AI เห็นด้วย / ไม่เห็นด้วย
        if vm:
            g = agree if (a["act"] == "bet" and a.get("m") == vm) else dis
            it = B._item_best(r, vm, res)
            if it:
                g["it"].append(it)
                v = FS._clv(r, vm)
                if v is not None:
                    g["c"].append(v)
    mean = lambda xs: (len(xs), sum(xs) / len(xs) if xs else None)
    S = q._vs_noskill(own)
    c = mean(cw)
    ok = S["n"] >= AI_NEED and S["profit"] > 0 and c[1] is not None and c[1] > 0
    return {"own": S, "clv": c, "pass": ok, "pending": pend,
            "agree": {"s": q._vs_noskill(agree["it"]), "clv": mean(agree["c"])},
            "dis": {"s": q._vs_noskill(dis["it"]), "clv": mean(dis["c"])}}


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

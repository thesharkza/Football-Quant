# -*- coding: utf-8 -*-
"""ตัวสร้างหน้าเรื่องเล่า (visual story) ของแต่ละหน้าในแอป — ใช้ชิ้นส่วนจาก story.py"""
import re
import football_quant_v58 as q
import story as S
from story import e, chip, chips, card, chapter, bar, num, tipattr

GROUP_TH = {"flow": "การไหลของราคา", "price": "ราคาปัจจุบัน", "stats": "สถิติ", "context": "บริบท",
            "table": "ตารางคะแนน", "override": "กฎเหนือกว่า"}
PAIR = {"HDP_HOME": "HDP_AWAY", "HDP_AWAY": "HDP_HOME", "OU_OVER": "OU_UNDER", "OU_UNDER": "OU_OVER"}
CTX_LABELS = [("derby", "ดาร์บี้"), ("high_scoring_league", "ลีกประตูเยอะ"), ("high_draw_league", "ลีกเสมอสูง"),
              ("high_volatility", "ลีกผันผวนสูง"), ("cup_group_stage", "ถ้วยรอบแบ่งกลุ่ม"), ("knockout", "น็อคเอาต์"),
              ("continental_cup", "ถ้วยทวีป"), ("late_goal_tendency", "ยิงท้ายเกมสูง"),
              ("women_or_regional", "ฟุตบอลหญิง/ลีกรอง"), ("asian_cup", "ถ้วยเอเชีย")]


def mth(mk, f):
    return {"HDP_HOME": f"แฮนดิแคป {f['home']}", "HDP_AWAY": f"แฮนดิแคป {f['away']}", "OU_OVER": "สูง (Over)",
            "OU_UNDER": "ต่ำ (Under)", "X12_HOME": f"1X2 {f['home']} ชนะ", "X12_AWAY": f"1X2 {f['away']} ชนะ"}.get(mk, mk)


def base_of(mk):
    return mk.replace("X12_", "HDP_") if str(mk).startswith("X12_") else mk


def _fl(v):
    try:
        return q.fmt_line(v)
    except Exception:  # noqa
        return f"{v:g}"


def _wbar(w):
    return max(0.04, min(1.0, (w - 0.6) / 0.7))


def _delta(drop):
    """drop = ค่าน้ำลดลงเท่าไร (+ = ลด = เงินเข้า)"""
    if drop is None or abs(drop) < 0.005:
        return chip("นิ่ง", "off")
    return chip(f"{-drop:+.2f} {'เงินเข้า' if drop > 0 else 'เงินออก'}", "ok" if drop > 0 else "bad")


def _src_tip(p):
    return f"แหล่ง {p.get('source') or '-'} · {p.get('as_of') or '-'}"


def _seq_count(seq):
    s = str(seq or "").upper()
    return s.count("W"), s.count("D"), s.count("L")


# ============================================================================ หน้าผลวิเคราะห์
def analysis_story(res, nav=True):
    m, f, contribs, pick = res["m"], res["f"], res["contribs"] or [], res["pick"]
    chs = [("ch-market", "ตลาด", _ch_market(f)), ("ch-flow", "เงินไหล", _ch_flow(f)), ("ch-score", "สกอร์", _ch_score(f)),
           ("ch-rules", "Rule", _ch_rules(f, contribs, pick)), ("ch-form", "ฟอร์ม", _ch_form(m, f)),
           ("ch-team", "ข้อมูลทีม", _ch_team(m, f)), ("ch-check", "ตรวจสอบ", _ch_check(res)),
           ("ch-sum", "สรุป", _ch_summary(f, contribs, pick))]
    chs = [(cid, sh, h.replace("@N@", str(i))) for i, (cid, sh, h) in enumerate(chs, 1)]
    return S.story(chs, hero=_hero(m, f, pick, res), nav=nav)


def analysis_document(res):
    f = res["f"]
    return S.document(f"{f['home']} vs {f['away']}", analysis_story(res),
                      "Football Quant · รายงานวิเคราะห์ · ไม่ใช่คำแนะนำทางการเงิน ผลลัพธ์ไม่รับประกัน")


# ---------------------------------------------------------------------------- ฉากเปิด
def warn_level(w):
    """จัดระดับคำเตือนจากการอ่านข้อมูล: red = ราคา/ข้อมูลผิดปกติ, yel = ต้องระวัง, "" = ข้อมูลทั่วไป"""
    w = str(w)
    if w.startswith("ตัดแถวออก"):                    # แถวที่อ่านผิดถูกตัดทิ้งไปแล้ว ไม่กระทบการคำนวณ -> ไม่ต้องเตือนบนการ์ด
        return ""
    if w.startswith("ร้ายแรง") or any(k in w for k in ("ผิดปกติ", "ค่าคอมมิชชันสูง", "ค่าต๋งสูง", "ดูแปลก", "เปลี่ยนฝั่ง", "กลับด้าน", "สลับเหย้า", "น่าจะอ่านผิด")):
        return "red"
    if any(k in w for k in ("ไม่ทำงาน", "ไม่พบ", "ตรวจรูป")):
        return "yel"
    return ""


def _risk_items(f, contribs, pick):
    """สิ่งที่ต้องระวัง (ใช้ทั้งการ์ดรวมและบทสรุป)"""
    bm = base_of(pick["market"])
    om = PAIR.get(bm)
    opp = sorted([c for c in contribs if om and c["market"] == om], key=lambda c: -c["eff"])[:2]
    risk = [f'มี Rule ที่ชี้อีกฝั่ง: {q.RULE_NAMES.get(c["rule"], c["rule"])} ({c["eff"]:+.2f}) — {c.get("note", "")}' for c in opp]
    if pick.get("move_only"):
        risk.append("ไม้นี้มาจากราคาที่ขยับอย่างเดียว ไม่มีอย่างอื่นช่วยยืนยัน (ระบบเลยลดคะแนนเหลือ 60%)")
    risk += [x for x in (pick.get("skip_reasons") or []) if "ผิดปกติร้ายแรง" not in x]
    cn = _corr_note(f, pick)
    if cn:
        risk.append(cn)
    return risk


def _corr_note(f, pick):
    """เตือนความเสี่ยงร่วม: ระบบในคู่เดียวกันชี้ รอง+ต่ำ หรือ ต่อ+สูง (ได้/เสียด้วยกัน)"""
    try:
        import fadefav as _FF
        import mix2 as _M2
        rec = {"features": f, "pick": pick}
        bl = pick.get("blend")
        mx = bl.get("m") if isinstance(bl, dict) else None
        fv = q.final_apply(pick.get("final"), f) if pick.get("final") else None
        mk = {"ระบบหลัก": None if pick.get("skip") else pick.get("market"),
              "ตัดสินใจสุดท้าย": (fv or {}).get("market"), "ระบบมิกซ์": mx,
              "ระบบสวนต่อ": (_FF.for_record(rec) or {}).get("m"), "มิกซ์ V2": _M2.decide(rec, mx).get("m")}
        return q.corr_note(f, mk)
    except Exception:  # noqa
        return None


def _warn_book(w):
    w = re.sub(r"^ร้ายแรง:\s*", "", str(w))
    return re.split(r"\s+(?:แฮนดิแคป|1X2|สูง/ต่ำ)\s|:", w, maxsplit=1)[0].strip()


def _same_book(a, b):
    n = lambda x: re.sub(r"[^a-z0-9]", "", str(x).lower()).replace("1xet", "1xbet")
    if not a or not b:
        return False
    if n(a) == n(b):
        return True
    try:
        return q._book_key(a) == q._book_key(b)
    except Exception:
        return False


def _sword_items(pick):
    return [f'ดาบ {sd["id"]}: {sd["name"]} — ที่ผ่านมา {sd["w"]}-{sd["l"]} {sd["profit"]:+.2f} หน่วย · {sd["why"]}'
            for sd in pick.get("swords") or []]


def alerts(res):
    """คืน (ผิดปกติ[แดง], ต้องระวัง[เหลือง]) สำหรับการ์ดรวม"""
    m, f, pick = res["m"], res["f"], res["pick"]
    warns = [str(w) for w in (res.get("warns") or [])]
    red, yel = [], []
    b = pick.get("best")
    rw = [w for w in warns if warn_level(w) == "red"]
    if b and any(_same_book(b["book"], _warn_book(w)) for w in rw):
        red.append(f'ราคาดีสุดจาก {b["book"]} อาจอ่านรูปผิด — เช็คราคาบนเว็บอีกทีก่อนแทง')
    if pick.get("verify_fail"):
        red.append("เหย้า/เยือนอาจสลับกัน — เช็ครูปอีกที")
    red += sorted(rw, key=lambda w: not w.startswith("ร้ายแรง"))
    for gd in pick.get("guards") or []:                # เกาะป้องกันจากการวิเคราะห์ไม้ที่แพ้
        t_ = (f'เกาะป้องกัน {gd["id"]}: {gd["name"]} — ที่ผ่านมา {gd["w"]}-{gd["l"]} {gd["profit"]:+.2f} หน่วย'
              f' · {gd["why"]}')
        (red if gd.get("level") == "red" else yel).insert(0, t_)
    yel += _risk_items(f, res.get("contribs") or [], pick)
    rs = m.get("research") or {}
    yel += _disc_alerts(f, rs.get("discipline"))
    if rs.get("confidence") == "low":
        yel.append("ข้อมูลบริบทที่หามาได้ไม่ค่อยน่าเชื่อ")
    if res.get("research_err"):
        yel.append("หาข้อมูลบริบทไม่สำเร็จ (ใช้ค่าปกติแทน)")
    yel += [w for w in warns if warn_level(w) == "yel"]
    return red, yel


def _alert_box(red, yel, top=3, grn=()):
    if not red and not yel and not grn:
        return ""
    def blk(items, cls, title):
        if not items:
            return ""
        li = "".join(f'<li class="{"b" if x.startswith(("ร้ายแรง", "เจ้าที่ให้ราคา", "เกาะป้องกัน", "ดาบ")) else ""}">{e(x)}</li>' for x in items[:top])
        more = f'<li class="more">+ อีก {len(items) - top} ข้อ (ดูต่อในบทตรวจสอบ/สรุป)</li>' if len(items) > top else ""
        return f'<div class="s-al {cls}"><div class="h">{title} ({len(items)})</div><ul>{li}{more}</ul></div>'
    return ('<div class="s-alerts">' + blk(red, "red", "ระวังมาก: ข้อมูลแปลก / เสี่ยงสูง") + blk(yel, "yel", "ควรระวัง") + blk(list(grn), "grn", "จุดแข็งของไม้นี้ (ดาบ)") + "</div>")


def _disc_html(f, d):
    """สถิติใบเหลือง/ใบแดง/ผู้ตัดสิน (จากการค้นบริบท)"""
    if not d:
        return '<div class="s-note">ใบเหลือง/ใบแดง: ค้นไม่พบข้อมูล</div>'
    rows = []
    if d.get("home_yellow_pg") is not None or d.get("away_yellow_pg") is not None:
        fm = lambda v: "-" if v is None else f"{v:.1f}"
        rows.append(("ใบเหลืองเฉลี่ย/นัด", f'{fm(d.get("home_yellow_pg"))} : {fm(d.get("away_yellow_pg"))}'))
    if d.get("home_red_total") is not None or d.get("away_red_total") is not None:
        fm = lambda v: "-" if v is None else f"{v:g}"
        rows.append(("ใบแดงทั้งซีซัน", f'{fm(d.get("home_red_total"))} : {fm(d.get("away_red_total"))}'))
    ref = d.get("referee")
    rs_ = [f'เหลือง {d["referee_yellow_pg"]:.1f}' if d.get("referee_yellow_pg") is not None else "",
           f'แดง {d["referee_red_pg"]:.2f}' if d.get("referee_red_pg") is not None else "",
           f'จุดโทษ {d["referee_pen_pg"]:.2f}' if d.get("referee_pen_pg") is not None else ""]
    rs_ = " · ".join(x for x in rs_ if x)
    if ref or rs_:
        rows.append(("ผู้ตัดสิน" + (f" {ref}" if ref else ""), (rs_ + " ต่อนัด") if rs_ else "ไม่พบสถิติ"))
    for side, k in (("home", "suspended_home"), ("away", "suspended_away")):
        if isinstance(d.get(k), list):
            rows.append((f"ติดโทษแบน ({f[side]})", ", ".join(d[k]) if d[k] else "ไม่มี"))
    if not rows:
        return '<div class="s-note">ใบเหลือง/ใบแดง: ค้นไม่พบข้อมูล</div>'
    return ('<div class="s-xs s-mut" style="margin-top:10px">วินัย (เหย้า : เยือน) · เก็บไว้ทดสอบ ยังไม่มีผลต่อการฟันธง</div>'
            + "".join(f'<div class="s-kv"><span>{e(a)}</span><b>{e(b)}</b></div>' for a, b in rows))


def _disc_alerts(f, d):
    out = []
    if not d:
        return out
    ry, rr = d.get("referee_yellow_pg"), d.get("referee_red_pg")
    if (ry is not None and ry >= 5.0) or (rr is not None and rr >= 0.25):
        out.append("กรรมการนัดนี้แจกใบบ่อย (" + " · ".join(x for x in (f"เหลือง {ry:.1f}/นัด" if ry is not None else "",
                                                             f"แดง {rr:.2f}/นัด" if rr is not None else "") if x)
                   + ") เกมอาจพลิกเพราะใบแดง/จุดโทษ")
    for side, k in (("home", "suspended_home"), ("away", "suspended_away")):
        if d.get(k):
            out.append(f"{f[side]} มีคนติดแบน {len(d[k])} คน: " + ", ".join(d[k][:3]))
    return out


def _grp_line_risk(gm, f):
    """ผลของกลุ่มนี้เฉพาะช่วงไลน์/เรตเดียวกับนัดนี้ + เตือนถ้าช่วงนี้เสี่ยงกว่าปกติ"""
    if "bands" not in gm or not hasattr(q, "grp_band_risk"):
        return ""
    b, me, risky = q.grp_band_risk(gm, f)
    if not me:
        return ""
    t = (f'<br>{e(b)} ในกลุ่มนี้: {me["w"]}-{me["l"]} {me["profit"]:+.1f} จาก {me["n"]} คู่'
         f' · คืนทุน {me["push"]} · แพ้เต็ม {me["full_l"] / me["n"] * 100:.0f}%')
    if risky:
        t += ' → <b>ช่วงนี้กลุ่มนี้แค่เท่าทุน เสี่ยงกว่าปกติ</b>'
    try:
        if gm["market"].startswith("OU") and float(f.get("ou_c")) == 3:
            t += ' · ไลน์ 3 พอดี: ยิงครบ 3 ลูก = ได้เงินคืน'
    except Exception:  # noqa
        pass
    return t


def _hero(m, f, pick, res=None):
    fm = m.get("form") or {}
    rs = m.get("research") or {}

    def team(side):
        x = fm.get(side) or {}
        rk = f.get("rank_home") if side == "home" else f.get("rank_away")
        rr = (f.get("rank_raw") or {}).get(side) if f.get("rank_off") else None
        sub = ("เจ้าบ้าน" if side == "home" else "ทีมเยือน") + (f" · อันดับ {rk:g}" if isinstance(rk, (int, float)) else
                                                               f" · อันดับ {rr:g} (ไม่ใช้)" if isinstance(rr, (int, float)) else "")
        fav = chip("ทีมต่อ", "acc") if f["fav"] == side else chip("ทีมรอง", "off")
        return (f'<div class="s-team"><div class="s-chips" style="justify-content:center">{fav}</div>'
                f'<div class="nm">{e(f[side])}</div><div class="sub">{e(sub)}</div>{S.dots(x.get("seq"))}</div>')

    comp = rs.get("competition") or f.get("league") or ""
    skip = pick.get("skip")
    tier = pick.get("tier", "ต่ำ")
    lv = {"ต่ำ": 1, "กลาง": 2, "สูง": 3}.get(tier, 1)
    cls = "skip" if skip else ("low" if tier == "ต่ำ" else "")
    lvl = "".join(f'<i class="{"on" if i < lv else ""}" style="height:{14 + 12 * i}px;--dl:{.35 + .14 * i:.2f}s"></i>' for i in range(3))
    flags = []
    if pick.get("verify_fail"):
        flags.append(("ตรวจเหย้า/เยือนไม่ผ่าน", "bad"))
    if pick.get("move_only"):
        flags.append(("มาจากการไหลของราคาล้วน", "warn"))
    for v in pick.get("veto", []):
        flags.append(("แบน " + mth(v, f), "bad"))
    g = pick.get("gate")
    if g:
        rec_ = f" · ที่ผ่านมา {g['w']}-{g['l']} {g['profit']:+.2f}" if g["n"] else ""
        flags.append(({"pass": "คะแนนช่วงนี้เคยกำไร" + rec_, "fail": "คะแนนช่วงนี้เคยขาดทุน" + rec_,
                       "data": f"คะแนนช่วงนี้ยังมีข้อมูลน้อย ({g['n']}/{g['min_n']} ไม้)"}[g["status"]],
                      {"pass": "ok", "fail": "bad", "data": "off"}[g["status"]]))
    neg_band = ""
    nbs = (g or {}).get("nb_status") or {}
    if g and g.get("n", 0) >= 20 and g.get("profit", 0.0) <= -2.0 and not skip and nbs.get("status") != "fail":
        # ป้ายอยู่ระหว่างทดสอบจนครบ NEGBAND_TEST_N ไม้ (ครบแล้วไม่ช่วย = เลิกแสดง)
        if nbs.get("status") == "pass":
            ttl, tst = "ช่วงคะแนนนี้ขาดทุนมาตลอด → แนะนำข้าม", ""
        else:
            ttl = "ช่วงคะแนนนี้ขาดทุนมาตลอด → ลองข้ามไม้นี้ดู (ป้ายนี้ยังทดลองอยู่)"
            tst = (f' · ทดลองป้ายนี้มาแล้ว {nbs.get("n", 0)}/{nbs.get("need", 120)} ไม้ ถ้าข้ามตามป้ายจะเซฟได้ {nbs.get("saved", 0):+.2f} หน่วย'
                   f' แต่ยังบอกไม่ได้ว่าช่วยจริงหรือแค่ดวง') if nbs else " · ป้ายนี้ยังทดลองอยู่"
        neg_band = (f'<div class="s-negband" role="note"><b>{ttl}</b>'
                    f'<span>{e(g["kind_th"])} คะแนน {e(g["label"])} ที่ผ่านมา {g["w"]}-{g["l"]} {g["profit"]:+.2f} จาก {g["n"]} ไม้ · '
                    f'ไม่ต้องแทงฝั่งตรงข้าม{e(tst)}</span></div>')
    sup, opp = pick.get("support"), pick.get("oppose")
    stats = (f'<div class="s-statline"><div class="v">{num(pick["strength"], 2)}</div><div class="t">คะแนนรวม</div></div>')
    if sup is not None and opp is not None:
        stats = (f'<div class="s-statline"{tipattr("คะแนนรวมของฝั่งที่เลือก เทียบกับฝั่งตรงข้ามในตลาดเดียวกัน (หลังตัดฝั่งที่ถูกแบน)")}>'
                  f'<div class="v">{sup:.2f} : {opp:.2f}</div><div class="t">คะแนนระบบ เชียร์ : แย้ง</div></div>')
    best = ""
    b = pick.get("best")
    if b and not skip:
        best = (f'<div class="best">ราคาดีที่สุด <b>{e(b["book"])} @{b["price"]:.2f}</b> · ดีกว่าราคากลาง +{b["gain"]:.2f} · '
                f'จุดคุ้มทุน {b["breakeven"]:.1%} (จาก {b["breakeven_median"]:.1%})</div>')
    extra = ""
    if skip:
        extra = '<ul class="s-list" style="color:inherit;opacity:.9">' + "".join(f"<li>{e(x)}</li>" for x in pick.get("skip_reasons", [])) + "</ul>"
    ru = [r for r in (pick.get("runner_up") or []) if r[1] > 0.05][:1]
    if ru:
        extra += f'<div class="s-sm" style="margin-top:8px;opacity:.8">ตัวเลือกที่สอง: {e(mth(ru[0][0], f))} ({ru[0][1]:.2f})</div>'
    sm = f.get("score_model")
    if sm:
        cp = q.cover_probs(f, sm)
        if cp:
            hh, aa = cp["hdp"]["home"], cp["hdp"]["away"]
            _hf = lambda d: f' (ได้ครึ่ง {d["half_win"]:.0%})' if d["half_win"] >= .005 else ""
            extra += (f'<div class="sc">โอกาสชนะแฮนดิแคป (คิดจากทุกสกอร์): <b>{e(f["home"])} {hh["get"]:.0%}</b>{_hf(hh)} · '
                      f'<b>{e(f["away"])} {aa["get"]:.0%}</b>{_hf(aa)}' + (f' · เสมอเงินคืน {hh["push"]:.0%}' if hh["push"] >= .005 else "") + "</div>")
        extra += (f'<div class="sc">คาดว่าเหย้ายิง {sm["lh"]:.2f} เยือนยิง {sm["la"]:.2f} ลูก · สกอร์ที่น่าจะเป็น '
                  + " · ".join(f"{h}-{a} ({p:.0%})" for h, a, p in sm["top"][:3]) + "</div>")
    # v6.0: "ความมั่นใจ" = ผลจริงที่ผ่านมาของไม้ฝั่งเดียวกัน (แทนระดับจากคะแนนรวม ซึ่งไม่สัมพันธ์กับผล)
    sr = pick.get("side_rec")
    live_ = (res or {}).get("side_live")              # ผลล่าสุด (คำนวณตอนเปิดการ์ด) แทนผล ณ ตอนวิเคราะห์
    if sr and live_ and live_.get("n"):
        sr = dict(sr, **{k: live_[k] for k in ("n", "w", "l", "profit", "z")})
    if sr and sr.get("n"):
        side_stat = (f'<div class="s-statline"{tipattr("ทุกไม้ที่ระบบเคยเลือกฝั่งนี้ (รวมไม้ข้าม/กระดาษ) · " + ("ผลล่าสุด ณ ตอนเปิดการ์ด ไม่นับคู่นี้" if live_ else "ผล ณ ตอนวิเคราะห์"))}>'
                     f'<div class="v {"s-up" if sr["profit"] > 0 else "s-down"}">{sr["profit"]:+.1f}</div>'
                     f'<div class="t">ไม้{e(sr["side_th"])}ที่ผ่านมา {sr["w"]}-{sr["l"]}</div></div>')
    else:
        side_stat = (f'<div style="display:flex;align-items:flex-end;gap:10px"><div class="s-lvl">{lvl}</div>'
                     f'<div class="s-statline"><div class="v">{e(tier)}</div><div class="t">ความมั่นใจ</div></div></div>')
    v6 = pick.get("v6") or {}
    v6_box = ""
    if v6.get("mode") == "flip":
        v6_box = (f'<div class="s-al v6"><div class="h">v6.0 (ทดลองคู่ขนาน · ยังไม่ใช้เงินจริง)</div>'
                  f'<div class="d">ไม้นี้เป็นฝั่ง{e(q.SIDE_TH.get(v6.get("side"), ""))} ซึ่งที่ผ่านมาขาดทุน · v6 แบบข้ามจะ<b>ข้าม</b>ไม้นี้ '
                  f'(แบบกลับฝั่งปิดแล้ว: ผลจริง 210 ไม้ −10.04)</div></div>')
    elif v6.get("mode") == "keep":
        v6_box = (f'<div class="s-al v6"><div class="h">v6.0 (ทดลองคู่ขนาน)</div>'
                  f'<div class="d">เห็นด้วยกับไม้นี้ · ฝั่ง{e(q.SIDE_TH.get(v6.get("side"), ""))} เป็นฝั่งที่ทำกำไรมา</div></div>')
    mx = pick.get("v6c") or {}
    if not mx and hasattr(q, "v6_matrix"):           # รายงานที่วิเคราะห์ก่อนมีตาราง: คำนวณให้ตอนแสดง
        try:
            mx = q.v6_matrix(f, pick)
        except Exception:  # noqa
            mx = {}
    if mx.get("act"):
        t_ = {"follow": "<b>ตาม</b> ไม้นี้", "fade": f'<b>สวน</b> ไปแทง {e(mx.get("label") or "")}', "skip": "<b>ข้าม</b>"}[mx["act"]]
        v6_box += (f'<div class="s-al v6"><div class="h">ตาราง ตาม/สวน/ข้าม (ทดลอง)</div>'
                   f'<div class="d">{t_} · {e(mx.get("why", ""))}</div></div>')
    gm = pick.get("grp")
    if gm is None and "grp" not in pick and hasattr(q, "grp_match"):
        gm = None                                    # รายงานเก่า: ไม่มีประวัติให้ขุดกลุ่มตอนแสดงผล
    if gm:
        v6_box += (f'<div class="s-al v6"><div class="h">กลุ่มส่วนผสม (ระบบแยก · ทดลอง)</div>'
                   f'<div class="d">คู่แบบนี้: {e(gm["text"])} · ที่ผ่านมา {gm["w"]}-{gm["l"]} {gm["profit"]:+.1f} จาก {gm["n"]} คู่'
                   f' · ฟันธง <b>{e(gm.get("label") or "")}</b>'
                   + (f'<br>ตัวกรอง: <b>ไม่ผ่าน</b> ({e(" · ".join(gm["cut"]))}) → คู่แบบนี้ในกลุ่มเดียวกันมักแพ้ ควรข้าม' if gm.get("cut")
                      else '<br>ตัวกรอง: <b>ผ่าน</b>' if "cut" in gm else '')
                   + _grp_line_risk(gm, f)
                   + '</div></div>')
    elif "grp" in pick:
        v6_box += ('<div class="s-al v6"><div class="h">กลุ่มส่วนผสม (ระบบแยก · ทดลอง)</div>'
                   '<div class="d">ไม่เข้ากลุ่มไหนที่ชัดพอ → ไม่ฟันธง</div></div>')
    fv = pick.get("final")
    if fv is None and "final" not in pick and hasattr(q, "final_votes"):
        try:
            fv = q.final_votes(f, pick)                  # รายงานเก่า: โหวตจากข้อมูลที่บันทึกไว้ (บางสูตรอาจไม่มี)
        except Exception:  # noqa
            fv = None
    if fv and hasattr(q, "final_apply"):
        fv = q.final_apply(fv, f)                         # โหวตรุ่นที่เข้ากันได้: ตัดสินใหม่ด้วยเกณฑ์ปัจจุบัน
    if fv and fv.get("votes"):
        def _mlab(m2):
            try:
                return q.pick_label(None, f, m2)[1]
            except Exception:  # noqa
                return m2
        rows_v = "".join(f'<br>{e(_mlab(m2))}: {len(nm)} เสียง ({e(", ".join(nm))})'
                         for m2, nm in sorted(fv["votes"].items(), key=lambda kv: -len(kv[1])))
        rule_ = fv.get("rule")
        head_ = (f'แทง <b>{e(fv.get("label") or fv["market"])}</b> · ' + (e(rule_) if rule_ else f'นำ {fv["lead"]} เสียง') if fv.get("market")
                 else '<b>ไม่มีข้อสรุปชัด → ข้าม</b> · ' + (e(rule_) if rule_ else
                                                         f'นำแค่ {max(fv.get("lead", 0), 0)} เสียง (ต้อง ≥ {getattr(q, "FINAL_MIN", 4)})'))
        ab_ = fv.get("abstain") or []
        rows_a = ('<br><span style="opacity:.75">งดออกเสียง (ไม่โหวตฝั่งไหน):' + "".join(f"<br>• {e(a)} — {e(w)}" for a, w in ab_) + "</span>") if ab_ else ""
        new_ = fv.get("ver") == getattr(q, "FINAL_VER", None)
        old_ = "" if new_ else '<br><span style="opacity:.75">(โหวตแบบเดิม: แหล่งเดียวกันนับได้หลายเสียง)</span>'
        v6_box = (f'<div class="s-al v6"><div class="h">ตัดสินใจสุดท้าย · เสียงของแต่ละแหล่ง ({"แหล่งละ 1 เสียง" if new_ else "รวมทุกสูตร"})</div>'
                  f'<div class="d">{head_}{rows_v}{rows_a}{old_}</div></div>') + v6_box
    lgd = pick.get("lguards") or []
    if lgd:
        st_th = {"active": "ใช้งาน → ข้ามจริง", "shadow": "เงา: ยังไม่ข้ามจริง"}
        v6_box += ('<div class="s-al v6"><div class="h">Rule ป้องกัน (ระบบเรียนรู้เอง)</div><div class="d">'
                   + "<br>".join(f'{e(x["id"])} · {e(x["text"])} <span class="s-mut">({e(st_th.get(x["status"], x["status"]))})</span>' for x in lgd)
                   + '</div></div>')
    pt = pick.get("price")
    if pt is None and "price" not in pick and hasattr(q, "price_tag"):
        try:
            pt = q.price_tag(f, pick)                   # รายงานเก่า: คำนวณจากราคาที่บันทึกไว้ได้เลย
        except Exception:  # noqa
            pt = None
    if pt:
        ic = {"น่าเล่น": "ราคาน่าเล่น ✓", "ควรเลี่ยง": "ราคาควรเลี่ยง ✗", "ปนกัน": "ราคามีทั้งข้อดีและข้อเสีย", "กลางๆ": "ราคากลางๆ"}[pt["verdict"]]
        d_ = "".join(f"<br>+ {e(x)}" for x in pt["good"]) + "".join(f"<br>− {e(x)}" for x in pt["bad"])
        if not d_:
            d_ = "<br>ไม่เข้าแบบราคาที่ได้เปรียบหรือเสียเปรียบ"
        v6_box += (f'<div class="s-al v6"><div class="h">ป้ายราคา (ทดลอง)</div>'
                   f'<div class="d"><b>{ic}</b>{d_}</div></div>')
    fp = pick.get("fp")
    if fp:
        nw, nl, npu = len(fp["win"]), len(fp["loss"]), len(fp["push"])
        if nw + nl + npu == 0:
            d_ = "ยังไม่เคยมีคู่ที่เหมือนกันทุกอย่าง → เก็บไว้เทียบกับคู่ใหม่"
        else:
            d_ = (f'คู่ที่เหมือนกันทุกอย่างในอดีต: ชนะราคา {nw}' + (f' ({e(", ".join(fp["win"][-6:]))})' if nw else '')
                  + f' · แพ้ราคา {nl}' + (f' ({e(", ".join(fp["loss"][-6:]))})' if nl else '')
                  + (f' · เสมอ {npu}' if npu else ''))
            if fp.get("pred"):
                d_ += f'<br>ผลเคยออกเหมือนกันหมด → ทาย <b>{e(fp["pred"])}</b>' + (
                    " (ตามไม้นี้)" if fp["pred"] == "ชนะราคา" else " (สวนไม้นี้)")
            elif nw and nl:
                d_ += "<br>ผลปนกัน → ไม่ทาย"
            else:
                d_ += f"<br>ยังมีไม่ถึง {getattr(q, 'FP_MIN', 2)} คู่ → ไม่ทาย"
        fl = pick.get("fpl")
        if fl:
            if fl["n"]:
                d_ += (f'<br>แบบหลวม (ตรง ≥3 ตัว): {fl["n"]} คู่ ชนะราคา {fl["w"]} แพ้ราคา {fl["l"]} → '
                       + (f'ทาย <b>{e(fl["pred"])}</b>' + (" (ตามไม้นี้)" if fl["pred"] == "ชนะราคา" else " (สวนไม้นี้)")
                          if fl.get("pred") else "ไม่ทาย (น้อยไปหรือผลปน)"))
            else:
                d_ += "<br>แบบหลวม (ตรง ≥3 ตัว): ยังไม่มีคู่ที่คล้ายกัน"
            nl = fl.get("nl")
            if nl:
                d_ += (f'<br>แบบหลวม ไม่ใช้ไลน์: {nl["n"]} คู่ ชนะราคา {nl["w"]} แพ้ราคา {nl["l"]} → '
                       + (f'ทาย <b>{e(nl["pred"])}</b>' + (" (ตามไม้นี้)" if nl["pred"] == "ชนะราคา" else " (สวนไม้นี้)")
                          if nl.get("pred") else "ไม่ทาย (น้อยไปหรือผลปน)"))
        v6_box += (f'<div class="s-al v6"><div class="h">ลายนิ้วมือ (ทดลอง)</div>'
                   f'<div class="d">{e(fp["text"])}<br>{d_}</div></div>')
    ur = pick.get("urule")
    if ur is None and hasattr(q, "user_rule") and "urule" not in pick:
        try:
            ur = q.user_rule(f, pick)
        except Exception:  # noqa
            ur = None
    if ur:
        t_ = f'ฟันธง <b>{e(ur.get("label") or "")}</b>' if ur.get("market") else "<b>เสมอคืนทุน → ข้าม</b>"
        cut_ = ur.get("cut")
        if cut_ is None and ur.get("market") and hasattr(q, "user_rule_cut"):
            try:
                cut_ = q.user_rule_cut(f, ur)
            except Exception:  # noqa
                cut_ = None
        if ur.get("market") and cut_ is not None:
            t_ += (f'<br>แบบคัดแล้ว: <b>ไม่ผ่าน</b> ({e(" · ".join(cut_))}) → ควรข้าม' if cut_ else '<br>แบบคัดแล้ว: <b>ผ่าน</b>')
        v6_box += (f'<div class="s-al v6"><div class="h">กฎของคุณ {e(ur["id"])} (ทดลอง)</div>'
                   f'<div class="d">{e(ur["txt"])} · {t_}</div></div>')
    mix = pick.get("mix") or []
    if not mix and hasattr(q, "pick_mix"):
        mix = [{"k": k, "v": v, "n": 0} for k, v in q.pick_mix(f, pick).items()]
    if mix:
        rows_ = ""
        for x in mix:
            if x.get("n"):
                c_ = "s-up" if x["profit"] > 0 else "s-down" if x["profit"] < 0 else "s-mut"
                st_ = f'<span class="{c_}">{x["w"]}-{x["l"]} {x["profit"]:+.1f}</span>'
            else:
                st_ = '<span class="s-mut">ยังไม่มีข้อมูล</span>'
            rows_ += f'<div class="mx"><span class="k">{e(x["k"])}</span><span class="v">{e(x["v"])}</span>{st_}</div>'
        crow = ""
        for x in pick.get("combo") or []:
            c_ = "s-up" if x["profit"] > 0 else "s-down" if x["profit"] < 0 else "s-mut"
            crow += (f'<div class="mx cb"><span class="v">{e(x["level"])}</span>'
                     f'<span class="{c_}">{x["w"]}-{x["l"]} {x["profit"]:+.1f}</span></div>')
        if crow:
            crow = f'<div class="h" style="margin-top:8px">ส่วนผสมรวมกัน (ระบบแยก)</div>{crow}'
        cd = pick.get("v6d") or {}
        if cd.get("level"):
            t_ = {"follow": "<b>ตาม</b> ไม้นี้", "fade": f'<b>สวน</b> ไปแทง {e(cd.get("label") or "")}',
                  "skip": "<b>ไม่ชัด → ข้าม</b>"}[cd["act"]]
            crow += (f'<div class="d" style="margin-top:6px">ระบบแยก (ทดลอง): {t_} · อิงชุด “{e(cd["level"])}” '
                     f'{cd["w"]}-{cd["l"]} {cd["profit"]:+.1f} จาก {cd["n"]} ไม้ (ถ้าสวนได้ {cd.get("fade", 0):+.1f})</div>')
        v6_box += (f'<div class="s-al mixbox"><div class="h">ส่วนผสมของไม้นี้ · ผลที่ผ่านมาของแต่ละส่วน</div>{rows_}'
                   f'<div class="d">ตัวเลข = ผลที่ผ่านมาของไม้ที่มีส่วนนั้น (ชนะ-แพ้ กำไรหน่วย) · ดูทีละส่วน ไม่ใช่ผลรวม</div>{crow}</div>')
    # ---------- หน้าการ์ด: ข้อสรุปเดียว + ตัวเลขสำคัญ · ที่เหลือพับไว้ใน "รายละเอียดเบื้องหลัง"
    red_, yel_ = alerts(res) if res else ([], [])
    bad_flags = [(t, k) for t, k in flags if k == "bad"]
    soft_flags = [(t, k) for t, k in flags if k != "bad"]
    fin_ok = bool(fv and fv.get("votes") is not None and "market" in fv)
    if fin_ok:
        go_ = bool(fv.get("market"))
        head_k = "ตัดสินใจสุดท้าย"
        head_lb = (fv.get("label") or fv["market"]) if go_ else "ข้ามคู่นี้"
        cls_ = "" if go_ else "skip"
        why_ = fv.get("rule") or (f'นำ {fv.get("lead", 0)} เสียง' if go_ else "ยังไม่มีข้อสรุปชัด")
        votes_ = fv.get("votes") or {}
        vch = ""
        lead_m = fv.get("market") or max(votes_, key=lambda k: len(votes_[k]), default=None)
        opp_m = getattr(q, "_PAIR4", {}).get(lead_m)
        for m2, nm in sorted(votes_.items(), key=lambda kv: (kv[0] != lead_m, kv[0] != opp_m, -len(kv[1]))):
            for n_ in nm:
                short = n_.split(" (")[0]
                if m2 == lead_m:
                    vch += chip("✓ " + short, "ok")
                elif m2 == opp_m:                        # เสียงค้านจริง = ฝั่งตรงข้ามในตลาดเดียวกัน
                    vch += chip("✗ " + short, "bad")
                else:                                    # โหวตตลาดอื่น: ไม่นับเป็นเสียงค้าน
                    sd_ = q.SIDE_TH.get(q.side_of(f, m2) or "", m2)
                    vch += f'<span class="s-chip off"{tipattr("โหวตตลาดอื่น · ไม่นับเป็นเสียงค้าน")}>↗ {e(short)}: {e(sd_)}</span>'
        for a_, w_ in fv.get("abstain") or []:
            vch += f'<span class="s-chip off"{tipattr(w_)}>– {e(a_.split(" (")[0])}</span>'
        same_ = go_ and fv.get("market") == pick.get("market")
        sys_line = ('<div class="s-sysline">' + (f'<span class="s-mut">{e(why_)}</span><br>' if why_ else "")
                    + (("ระบบหลักเลือกไม้เดียวกัน" + (" (แต่ระบบหลักให้ข้าม)" if skip else "")) if same_
                       else f'ระบบหลักเลือก <b>{e(pick["label"])}</b>' + (" · ข้าม" if skip else ""))
                    + '</div>')
        vote_html = f'<div class="s-chips s-votes">{vch}</div>' if vch else ""
    else:
        head_k = "ข้ามไม้นี้ · เก็บผลไว้ดูเฉยๆ" if skip else "ไม้ที่ระบบเลือก · ราคาตอนนี้"
        head_lb, cls_, sys_line, vote_html = pick["label"], cls, "", ""
    bl = (res or {}).get("blend") or pick.get("blend")
    if isinstance(bl, dict) and bl.get("ver"):          # ระบบมิกซ์เป็นหัวการ์ด · ระบบหลัก/ตัดสินใจสุดท้ายเป็นบรรทัดเทียบ
        try:
            import blend as _BL
            bm = bl.get("m")
            head_k = "ระบบมิกซ์ (ทดลอง)"
            try:
                head_lb = q.pick_label(None, f, bm)[1] if bm else "ข้ามคู่นี้"
            except Exception:  # noqa
                head_lb = bm or "ข้ามคู่นี้"
            cls_ = "" if bm else "skip"
            fm_ = (fv or {}).get("market") if fin_ok else None
            try:
                fl_ = (fv.get("label") or q.pick_label(None, f, fm_)[1]) if fm_ else None
            except Exception:  # noqa
                fl_ = fm_
            sys_line = ('<div class="s-sysline">'
                        f'<span class="s-mut">กลุ่ม: {e(_BL.seg_th(bl.get("seg", "X|-")))} → '
                        f'{"ใช้ <b>" + e(bl["sys"]) + "</b>" if bl.get("sys") else "ข้าม"}'
                        f' · {e(bl.get("why", ""))}</span><br>'
                        + ("ระบบหลักเลือกไม้เดียวกัน" if bm and bm == pick.get("market") else f'ระบบหลักเลือก <b>{e(pick["label"])}</b>')
                        + (" (ข้าม)" if skip else "")
                        + (f' · ตัดสินใจสุดท้าย <b>{e(fl_)}</b>' if fl_ else (" · ตัดสินใจสุดท้าย ข้าม" if fin_ok else ""))
                        + '</div>')
            vote_html = ""
            r1, r2 = bl.get("rec"), bl.get("main_rec")
            if r1 and r1.get("n"):
                side_stat = (f'<div class="s-statline"{tipattr("ผลของระบบที่เลือก ในกลุ่มเดียวกันนี้ (ก่อนคู่นี้)")}>'
                             f'<div class="v {"s-up" if r1["profit"] > 0 else "s-down"}">{r1["profit"]:+.1f}</div>'
                             f'<div class="t">{e(bl["sys"])} ในกลุ่มนี้ {r1["w"]}-{r1["l"]}</div></div>')
            if r2 and r2.get("n"):
                stats = (f'<div class="s-statline"{tipattr("ผลของระบบหลักในกลุ่มเดียวกัน ใช้เทียบ")}>'
                         f'<div class="v {"s-up" if r2["profit"] > 0 else "s-down"}">{r2["profit"]:+.1f}</div>'
                         f'<div class="t">ระบบหลักในกลุ่มนี้ {r2["w"]}-{r2["l"]}</div></div>')
            bp_ = _BL.best_of(f, bm) if bm else None
            if bp_:
                best = (f'<div class="best">แทงที่ <b>{e(bp_["book"])} @{bp_["price"]:.2f}</b> (ราคาดีที่สุด · ราคากลาง @{bp_["median"]:.2f}) · '
                        f'ผลตอบแทนคาดหมาย <b>{bp_["ev_best"]:+.1%}</b> (ที่ราคากลาง {bp_["ev_med"]:+.1%})</div>')
            else:
                best = ""
        except Exception:  # noqa
            pass
    try:                                                # ระบบสวนต่อเป็นหัวการ์ด (7 ธ.ค. 2026) · มิกซ์/ระบบหลัก/ตัดสินใจสุดท้ายเป็นบรรทัดเทียบ
        import fadefav as _FF
        import blend as _BL
        fx = _FF.for_record({"features": f, "pick": pick})
        fd_m = fx.get("m")
        head_k = "ระบบสวนต่อ (ทดสอบ)"
        try:
            head_lb = q.pick_label(None, f, fd_m)[1] if fd_m else "ข้ามคู่นี้"
        except Exception:  # noqa
            head_lb = fd_m or "ข้ามคู่นี้"
        cls_ = "" if fd_m else "skip"
        bl2 = (res or {}).get("blend") or pick.get("blend")
        mx_m = bl2.get("m") if isinstance(bl2, dict) else None
        fm2 = (fv or {}).get("market") if fin_ok else None

        def _lb(m2):
            try:
                return q.pick_label(None, f, m2)[1]
            except Exception:  # noqa
                return m2
        sys_line = ('<div class="s-sysline">'
                    f'<span class="s-mut">{e(fx.get("why", ""))}</span><br>'
                    f'ระบบหลักเลือก <b>{e(pick["label"])}</b>' + (" (ข้าม)" if skip else "")
                    + f' · ระบบมิกซ์ {"<b>" + e(_lb(mx_m)) + "</b>" if mx_m else "ข้าม"}'
                    + (f' · ตัดสินใจสุดท้าย <b>{e(_lb(fm2))}</b>' if fm2 else (" · ตัดสินใจสุดท้าย ข้าม" if fin_ok else ""))
                    + _mix2_txt(f, pick, mx_m, _lb)
                    + _outlier_txt({"id": None, "match": (res or {}).get("m") or {}, "features": f, "pick": pick}, _lb)
                    + _flowsrc_txt({"id": None, "match": (res or {}).get("m") or {}, "features": f, "pick": pick}, _lb,
                                   (res or {}).get("flow_st"))
                    + _dpick_txt({"id": None, "match": (res or {}).get("m") or {}, "features": f, "pick": pick}, _lb)
                    + '</div>')
        vote_html = ""
        fst = (res or {}).get("fade_st")
        if fst:
            fw_, wk_ = fst["fwd"], fst["walk"]
            if fw_["n"]:
                side_stat = (f'<div class="s-statline"{tipattr("ผลจริงของระบบสวนต่อ (ไม้ที่บันทึกตอนวิเคราะห์ · ราคาดีที่สุด)")}>'
                             f'<div class="v {"s-up" if fw_["profit"] > 0 else "s-down"}">{fw_["profit"]:+.1f}</div>'
                             f'<div class="t">ผลจริง {fw_["n"]}/{_FF.FADE_NEED} ไม้ {fw_["w"]}-{fw_["l"]}</div></div>')
            else:
                side_stat = ('<div class="s-statline"><div class="v s-mut">0</div>'
                             f'<div class="t">ผลจริง 0/{_FF.FADE_NEED} ไม้</div></div>')
            stats = (f'<div class="s-statline"{tipattr("ทดสอบย้อนหลังทุกคู่ที่ระบบหลักเลือกทีมต่อ (ราคาดีที่สุด)")}>'
                     f'<div class="v {"s-up" if wk_["profit"] > 0 else "s-down"}">{wk_["profit"]:+.1f}</div>'
                     f'<div class="t">ย้อนหลัง {wk_["n"]} ไม้ {wk_["w"]}-{wk_["l"]}</div></div>')
        bp2 = _BL.best_of(f, fd_m) if fd_m else None
        if bp2:
            best = (f'<div class="best">แทงที่ <b>{e(bp2["book"])} @{bp2["price"]:.2f}</b> (ราคาดีที่สุด · ราคากลาง @{bp2["median"]:.2f}) · '
                    f'ผลตอบแทนคาดหมาย <b>{bp2["ev_best"]:+.1%}</b> (ที่ราคากลาง {bp2["ev_med"]:+.1%})</div>')
        else:
            best = ""
        if (fst or {}).get("verdict") == "fail":            # ระบบสวนต่อครบ 150 ไม้แล้วไม่ผ่าน -> หัวการ์ดเป็นไม้ต่อไม้ V2 (ผู้ใช้สั่งล่วงหน้า 15 ธ.ค.)
            import dpick as _DP
            dv = _DP.evaluate({"id": None, "match": (res or {}).get("m") or {}, "features": f, "pick": pick})
            p2 = dv.get("pick2")
            head_k = "🧭 ไม้ต่อไม้ V2 · ไม่ใช้ระบบหลัก (ทดสอบ)"
            head_lb = _lb(p2["m"]) if p2 else "ข้ามคู่นี้"
            cls_ = "" if p2 else "skip"
            f150 = fst.get("f150") or fst["fwd"]
            sys_line = sys_line.replace(
                '<div class="s-sysline">',
                '<div class="s-sysline"><span class="s-mut">' + (f'จาก {e(p2["sys"])} · ' if p2 else "ไม่มีระบบไหนเงื่อนไขครบ · ")
                + f'ระบบสวนต่อครบ {_FF.FADE_NEED} ไม้แล้วไม่ผ่าน ({f150["profit"]:+.1f} · z {f150["z"]:+.2f}) จึงย้ายลงเป็นบรรทัดเทียบ</span><br>'
                + f'ระบบสวนต่อ (ไม่ผ่าน) {"<b>" + e(_lb(fd_m)) + "</b>" if fd_m else "ข้าม"} · ', 1)
            dst = (res or {}).get("dp_st")
            if dst:
                v2 = dst["by"]["v2"]
                fw2, wk2 = v2["fwd"], v2["walk"]
                side_stat = (f'<div class="s-statline"{tipattr("ผลจริงของไม้ต่อไม้ V2 (ราคาดีที่สุด)")}>'
                             f'<div class="v {"s-up" if fw2["profit"] > 0 else "s-down" if fw2["profit"] < 0 else "s-mut"}">{fw2["profit"]:+.1f}</div>'
                             f'<div class="t">ผลจริง {fw2["n"]}/{_DP.DP_NEED} ไม้ {fw2["w"]}-{fw2["l"]}</div></div>')
                stats = (f'<div class="s-statline"{tipattr("ย้อนหลัง (คิดหลังเห็นผล ดูดีเกินจริง)")}>'
                         f'<div class="v {"s-up" if wk2["profit"] > 0 else "s-down"}">{wk2["profit"]:+.1f}</div>'
                         f'<div class="t">ย้อนหลัง {wk2["n"]} ไม้</div></div>')
            best = (f'<div class="best">แทงที่ <b>{e(p2["book"])} @{p2["price"]:.2f}</b> (ราคาดีที่สุด) · '
                    f'ผลตอบแทนคาดหมาย <b>{p2["ev"]:+.1%}</b></div>') if p2 else ""
    except Exception:  # noqa
        pass
    pr_ = pick.get("probe")
    if pr_ is None and hasattr(q, "probe_picks"):
        try:
            pr_ = q.probe_picks(f, pick)                 # รายงานเก่า: คำนวณให้ดูเทียบ (ไม่นับในสถิติ)
        except Exception:  # noqa
            pr_ = None
    probe_html = ""
    if pr_ is not None and hasattr(q, "PROBES"):
        pch = ""
        for pid, (nm_, _, _) in q.PROBES.items():
            b_ = (pr_.get("bets") or {}).get(pid)
            if b_:
                sd_ = q.SIDE_TH.get(q.side_of(f, b_["m"]) or "", b_["m"])
                pch += f'<span class="s-chip acc"{tipattr(nm_)}>{e(pid)} {e(sd_)}</span>'
        probe_html = (f'<div class="s-probe"><span class="t">ชุดทดลองเงียบ</span>'
                      + (pch or '<span class="s-mut">ไม่มีตัวไหนเข้าเงื่อนไข</span>')
                      + '<span class="s-mut s-xs">· ดูเทียบเท่านั้น</span></div>')
    split_html = ""
    try:
        import lab as _LAB
        fw_ = (res or {}).get("lab_fwd") or {}
        rows_s = []
        for rid_, m2 in _LAB.split_picks(f, pick, (res or {}).get("contribs")):
            fn_, fp_, fz_ = fw_.get(rid_, (0, 0.0, 0.0))
            ref_ = _LAB.REF.get(rid_)
            # ความดี: ผลจริง (เมื่อครบ 30 ไม้) ไม่งั้นใช้ผลย้อนหลัง
            real_ = fn_ >= 30
            rows_s.append({"id": rid_, "m": m2, "fn": fn_, "fp": fp_, "fz": fz_, "ref": ref_, "real": real_,
                           "score": fz_ if real_ else (ref_[2] if ref_ else 0.0)})
        if rows_s:
            rows_s.sort(key=lambda x: (-x["real"], -x["score"]))
            best_ = rows_s[0] if rows_s[0]["score"] > 0 else None
            html_r = ""
            for x in rows_s:
                nm_ = _LAB.SPLIT_IDS[x["id"]].split(" → ")[0]
                sd_ = q.SIDE_TH.get(q.side_of(f, x["m"]) or "", x["m"])
                ref_ = x["ref"]
                cls2 = "s-up" if (ref_ and ref_[1] > 0) else "s-down" if ref_ else ""
                isb = x is best_
                html_r += (f'<div class="sp-r{" best" if isb else ""}">'
                           + ('<span class="bd">★ ดีสุด' + (" (ผลจริง)" if x["real"] else " (ย้อนหลัง)") + '</span>' if isb else "")
                           + f'<span class="nm">{e(nm_)}</span> → <b>{e(sd_)}</b>'
                           f'<span class="nums">จริง {x["fn"]} ไม้ {x["fp"]:+.1f}'
                           + (f' (z {x["fz"]:+.1f})' if x["fn"] else "")
                           + (f' · <span class="{cls2}">ย้อนหลัง {ref_[0]} ไม้ {ref_[1]:+.1f} (z {ref_[2]:+.1f})</span>' if ref_ else "")
                           + '</span></div>')
            cnt_ = {}
            for x in rows_s:
                k_ = q.SIDE_TH.get(q.side_of(f, x["m"]) or "", x["m"])
                cnt_[k_] = cnt_.get(k_, 0) + 1
            sumtxt = " · ".join(f"{k} {v}" for k, v in sorted(cnt_.items(), key=lambda kv: -kv[1]))
            best_txt = ""
            if best_:
                best_txt = ('<span class="bsum">ดีสุด: <b>' + e(_LAB.SPLIT_IDS[best_["id"]].split(" → ")[0]) + " → "
                            + e(q.SIDE_TH.get(q.side_of(f, best_["m"]) or "", best_["m"])) + "</b></span>")
            split_html = ('<details class="s-split"><summary><span class="t">ห้องทดลอง · กฎแบ่งย่อย</span> '
                          f'{len(rows_s)} กฎเข้าคู่นี้: <b>{e(sumtxt)}</b>{best_txt}</summary>'
                          + html_r
                          + '<div class="s-mut s-xs" style="margin-top:4px">★ ดีสุด = ผลจริงดีสุด (เมื่อมีกฎครบ 30 ไม้) ไม่งั้นใช้ผลย้อนหลัง · '
                            'วัดผลจริงกับคู่ใหม่ (ผ่านเมื่อครบ 150 ไม้ z ≥ 3) · ย้อนหลังดูดีเกินจริง · ไม่มีผลต่อการตัดสินใจ</div></details>')
    except Exception:  # noqa
        split_html = ""
    more_items = v6_box
    more = (more_items
            + (_alert_box([], yel_, top=8, grn=_sword_items(pick)) if (yel_ or _sword_items(pick)) else "")
            + (("<div class=s-chips style=margin-top:12px>" + "".join(chip(t, k) for t, k in soft_flags) + "</div>") if soft_flags else "")
            + extra)
    n_more = more.count('class="s-al') + more.count("<li") + more.count('class="sc"')
    grade_html = ""
    try:                                               # เกรดจัดอันดับ A/B/C ของคู่นี้ (เหมือนการ์ดจัดอันดับในแท็บบันทึกผล)
        import rank as _R
        g_ = _R.score({"id": None, "match": (res or {}).get("m") or {}, "features": f, "pick": pick, "warns": (res or {}).get("warns") or []})
        t_ = g_["tier"]
        gc_ = {"A": "#3ddc97", "B": "#60a5fa", "C": "#f5b942"}.get(t_, "#a9b4c4")
        what_ = (f' · ไม้ของเกรดนี้ <b>{e(g_["label"])}</b> แทงที่ <b>{e(g_["book"] or "")} @{g_["price"]:.2f}</b>'
                 if t_ != "D" and g_["price"] else "")
        grade_html = (f'<div style="margin:10px 0 2px;font-size:.88rem;line-height:1.6">'
                      f'<span style="display:inline-block;margin-right:6px;padding:0 9px;border-radius:7px;font-weight:900;'
                      f'color:#0b0f14;background:{gc_}">{"เกรด " + t_ if t_ != "D" else "ข้าม"}</span>'
                      f'{e(_R.TIERS[t_]) if t_ != "D" else "ไม่มีระบบไหนเงื่อนไขครบ"}{what_}'
                      + (f' · <span class="s-warn">⚠️ {e(g_["flag"])}</span>' if g_["flag"] else "") + '</div>')
    except Exception:  # noqa
        grade_html = ""
    reg_html = ""
    try:                                               # ตัวแยกสถานการณ์ราคา: คู่นี้อยู่ช่องไหน ใช้ระบบไหน
        import regime as _G
        rr_ = {"id": None, "match": (res or {}).get("m") or {}, "features": f, "pick": pick, "warns": (res or {}).get("warns") or []}
        c_ = _G.classify(rr_)
        nm_, sy_, why_ = _G.REGIMES[c_["k"]]
        bet_ = (f' → <b>{e(_G.label(rr_, c_))}</b> แทงที่ <b>{e(c_["book"] or "")} @{c_["price"]:.2f}</b>'
                if c_["m"] and c_["price"] else ' → <b>ข้าม</b>')
        reg_html = (f'<div style="margin:6px 0 2px;font-size:.88rem;line-height:1.6">'
                    f'<span style="display:inline-block;margin-right:6px;padding:0 9px;border-radius:7px;font-weight:900;'
                    f'border:1px solid #60a5fa;color:#93c5fd">ช่อง {_G.NUM[c_["k"]]}</span>'
                    f'{e(nm_)} · ระบบ: {e(sy_)}{bet_}<div class="s-xs s-mut">{e(why_)} · ทดสอบ</div></div>')
    except Exception:  # noqa
        reg_html = ""
    verd_html = _verdict_html({"id": None, "match": (res or {}).get("m") or {}, "features": f, "pick": pick,
                               "warns": (res or {}).get("warns") or []}, (res or {}).get("verd_st"), (res or {}).get("score_bias"))
    pk = (f'<div class="s-pick {cls_} s-rv" style="--dl:.25s">{verd_html}<div class="k">{e(head_k)}</div>'
          f'<div class="lb">{e(head_lb)}</div>{grade_html}{reg_html}{vote_html}{sys_line}'
          f'<div class="row">{side_stat}{stats}</div>'
          f'{neg_band}{_alert_box(red_, [], top=3) if red_ else ""}'
          f'{("<div class=s-chips style=margin-top:12px>" + "".join(chip(t, k) for t, k in bad_flags) + "</div>") if bad_flags else ""}'
          f'{best}{probe_html}{split_html}'
          + (f'<details class="s-fold"><summary>รายละเอียดเบื้องหลัง · โหวตแต่ละแหล่ง ส่วนผสม คำเตือน ({n_more})</summary>{more}</details>' if more else "")
          + '</div>')
    ko = f.get("kickoff_th")
    if ko:
        h_ = f.get("hrs_to_ko")
        comp = f"{comp} · เตะ {ko[8:10]}/{ko[5:7]} {ko[11:16]}" + (f" (อีก {h_:g} ชม.)" if isinstance(h_, (int, float)) and h_ >= 0 else "")
    return (f'<div class="s-hero s-rv"><div class="comp">{e(comp)}</div><div class="s-vs">{team("home")}<div class="s-vsx">VS</div>{team("away")}</div>'
            f'{pk}<div class="s-xs s-mut" style="text-align:center;margin-top:10px">เลื่อนลงดูว่าระบบคิดยังไงทีละขั้น</div></div>')


# ---------------------------------------------------------------------------- บท: สกอร์ที่คาด
def _ch_score(f):
    sm = f.get("score_model")
    kick, title = "บทที่ @N@ · สกอร์ที่คาด", "สกอร์ที่น่าจะเป็นจากราคาตลาด"
    if not sm:
        return chapter("ch-score", "@N@", kick, title, "ข้อมูลราคาไม่พอคำนวณสกอร์", "")
    br = q.best_by_result(sm)
    t1 = sm["top"][0]
    lead = (f'ราคาตลาดตอนนี้เทียบเท่ากับ <b>{e(f["home"])}</b> ยิงเฉลี่ย <b>{sm["lh"]:.2f}</b> ประตู และ <b>{e(f["away"])}</b> <b>{sm["la"]:.2f}</b> ประตู '
            f'(รวม {sm["exp_total"]:.2f}) · สกอร์อันดับ 1 คือ <b>{t1[0]}-{t1[1]}</b> แต่มีโอกาสเพียง <b>{t1[2]:.0%}</b> '
            f'จึงควรดูเป็น "รูปเกม" มากกว่าทายสกอร์ตรง ๆ')
    # สกอร์แยกตามผล
    pr = sm["p"]
    sc3 = (f'<div class="s-sc3">'
           f'<div class="s-rv"><div class="t">ถ้า {e(f["home"])} ชนะ ({pr[0]:.0%})</div><div class="v">{br["home"][0]}-{br["home"][1]}</div><div class="t">{br["home"][2]:.1%}</div></div>'
           f'<div class="s-rv" style="--dl:.1s"><div class="t">ถ้าเสมอ ({pr[1]:.0%})</div><div class="v">{br["draw"][0]}-{br["draw"][1]}</div><div class="t">{br["draw"][2]:.1%}</div></div>'
           f'<div class="s-rv" style="--dl:.2s"><div class="t">ถ้า {e(f["away"])} ชนะ ({pr[2]:.0%})</div><div class="v">{br["away"][0]}-{br["away"][1]}</div><div class="t">{br["away"][2]:.1%}</div></div></div>')
    # heatmap
    g = sm["grid"]
    mx = max(max(r) for r in g) or 1
    tops = {(t[0], t[1]) for t in sm["top"][:3]}
    cells = '<div class="ax"></div>' + "".join(f'<div class="ax">{a}</div>' for a in range(6))
    for h in range(6):
        cells += f'<div class="ax">{h}</div>'
        for a in range(6):
            v = g[h][a]
            al = 0.05 + 0.85 * (v / mx)
            fg = "#042f2b" if al > 0.55 else "#e9eef5"
            tip = f"{f['home']} {h}-{a} {f['away']}\nโอกาส {v:.1%}"
            cells += (f'<div class="c s-pop{" top" if (h, a) in tops else ""}" style="--a:{al:.2f};--fg:{fg};--dl:{.02 * (h + a):.2f}s"{tipattr(tip)}>'
                      f'{h}-{a}<small>{v:.0%}</small></div>')
    heat = (f'<div class="s-xs s-mut" style="margin-bottom:6px">แถวตั้ง = ประตู {e(f["home"])} · แถวนอน = ประตู {e(f["away"])} · กรอบเหลือง = 3 อันดับแรก</div>'
            f'<div class="s-heat">{cells}</div>'
            f'<div class="s-note">สกอร์นอกตาราง (ทีมใดทีมหนึ่งยิง 6+) รวม {sm["outside_5"]:.1%}</div>')
    rows = "".join(f'<div class="s-brow s-rv" style="--dl:{.06 * i:.2f}s"><span class="l"><b>{h}-{a}</b></span>{bar(p_ / sm["top"][0][2], "t" if i == 0 else "i", dl=.06 * i)}'
                   f'<span class="n">{p_:.1%}</span></div>' for i, (h, a, p_) in enumerate(sm["top"]))
    mk = sm["market_p"]
    fit = (f'<div class="s-note">ตรวจความเข้ากันกับตลาด: แบบจำลอง {pr[0]:.0%}/{pr[1]:.0%}/{pr[2]:.0%} เทียบราคา 1X2 {mk[0]:.0%}/{mk[1]:.0%}/{mk[2]:.0%} '
           f'(คลาด {sm["rmse"]:.1%}) · ใช้ข้อมูล {sm["inputs"]} ตลาด · แบบจำลอง Dixon-Coles</div>')
    cp = q.cover_probs(f, sm)
    cov = ""
    if cp:
        def _row(name, d, cls):
            seg = "".join(f'<div style="width:{d[k] * 100:.1f}%;background:{c_}" title="{lab} {d[k]:.1%}"></div>'
                          for k, c_, lab in (("win", "var(--pos)", "ได้เต็ม"), ("half_win", "rgba(61,220,151,.45)", "ได้ครึ่ง"),
                                             ("push", "var(--neutral)", "คืนทุน"), ("half_lose", "rgba(255,107,107,.45)", "เสียครึ่ง"),
                                             ("lose", "var(--neg)", "เสียเต็ม")) if d[k] >= .001)
            parts_ = " · ".join(f"{lab} {d[k]:.0%}" for k, lab in (("win", "ได้เต็ม"), ("half_win", "ได้ครึ่ง"), ("push", "คืนทุน"),
                                                                  ("half_lose", "เสียครึ่ง"), ("lose", "เสียเต็ม")) if d[k] >= .005)
            return (f'<div style="margin:10px 0 4px;display:flex;justify-content:space-between;gap:8px"><b>{e(name)}</b>'
                    f'<span class="s-num">ได้ {d["get"]:.0%}</span></div>'
                    f'<div style="display:flex;height:10px;border-radius:4px;overflow:hidden;background:var(--surface-3)">{seg}</div>'
                    f'<div class="s-note" style="margin-top:4px">{parts_}</div>')
        Lh = cp["hdp"]["line"]
        _ln = (lambda x: "0" if abs(x) < 1e-9 else f"{x:+.2f}")
        cov = (_row(f'{f["home"]} {_ln(Lh)}', cp["hdp"]["home"], "h") + _row(f'{f["away"]} {_ln(-Lh)}', cp["hdp"]["away"], "a"))
        if cp.get("ou"):
            T = cp["ou"]["line"]
            cov += _row(f"สูง {T:g}", cp["ou"]["over"], "o") + _row(f"ต่ำ {T:g}", cp["ou"]["under"], "u")
        cov += ('<div class="s-note" style="margin-top:8px">รวมความน่าจะเป็นของทุกสกอร์ในตาราง แล้วแยกว่าแต่ละฝั่งได้/เสียเต็มหรือครึ่ง · '
                'มาจากราคาตลาด จึงมักใกล้ 50/50 หลังหักค่าน้ำ · ใช้ดูว่าไม้ที่ระบบเลือก ตลาดให้โอกาสเท่าไร ไม่ใช่สัญญาณแยก</div>')
    body = (card("สกอร์ที่น่าจะเป็นที่สุดแยกตามผล", sc3)
            + (card("โอกาสที่แต่ละฝั่งได้แฮนดิแคป · สูง/ต่ำ (รวมทุกสกอร์)", cov, dl=.03) if cov else "")
            + '<div class="s-grid" style="margin-top:12px">'
            + card("แผนที่ความน่าจะเป็นของสกอร์", heat, dl=.05) + card("6 อันดับแรก", rows + fit, dl=.1) + "</div>"
            + '<div class="s-note s-rv">สกอร์คำนวณจากราคาตลาดเท่านั้น (ไม่ได้ใช้ Rule) และไม่มีผลต่อการฟันธง · จากข้อมูลจริงของระบบ '
              'สกอร์อันดับ 1 ถูกประมาณ 1 ใน 8 นัด และอยู่ใน 3 อันดับแรกประมาณ 1 ใน 3 นัด</div>')
    return chapter("ch-score", "@N@", kick, title, lead, body)


def gate_chapter(history, params, n):
    P = {**q.DEFAULT_PARAMS, **(params or {})}
    edges = P.get("gate_edges") or q.DEFAULT_PARAMS["gate_edges"]
    tab = q.gate_table(history, P)
    kick, title = f"บทที่ {n} · ตัวกรองช่วงคะแนน", "ช่วงไหนลงทุนได้ ช่วงไหนงด"
    cnt = {"pass": 0, "fail": 0, "data": 0}
    head = '<div class="ax"></div>' + "".join(f'<div class="ax" style="font-size:.66rem">{e(q.gate_label(i, edges))}</div>' for i in range(len(edges) + 1))
    cells = ""
    for k in ("fav", "dog", "over", "under"):
        cells += f'<div class="ax" style="font-size:.66rem;text-align:left;place-items:center start">{e(q.GATE_KIND_TH[k])}</div>'
        for i in range(len(edges) + 1):
            tt = tab.get((k, i))
            stt = q.gate_status(tt, P)
            cnt[stt] += 1 if tt else 0
            if not tt:
                cells += '<div class="c" style="--a:.03;opacity:.45">–</div>'
                continue
            col = {"pass": "rgba(61,220,151,.30)", "fail": "rgba(255,107,107,.32)", "data": "rgba(148,163,184,.12)"}[stt]
            wr = f'{tt["wr"]:.0%}' if tt["wr"] is not None else "–"
            tip = (f'{q.GATE_KIND_TH[k]} · คะแนน {q.gate_label(i, edges)}\n{tt["n"]} ไม้ · ชนะ {tt["w"]} แพ้ {tt["l"]} ({wr})\nกำไร {tt["profit"]:+.2f}\n'
                   + {"pass": "ผ่าน → ลงทุนได้", "fail": "ไม่ผ่าน → งดลงทุน", "data": f"ข้อมูลยังไม่ถึง {P['gate_min_n']} ไม้ → ลงทุนตามปกติ"}[stt])
            cells += (f'<div class="c s-pop" style="background:{col};color:#e9eef5;aspect-ratio:auto;padding:6px 2px"{tipattr(tip)}>'
                      f'{wr}<small>{tt["profit"]:+.1f} · {tt["n"]}</small></div>')
    grid = (f'<div class="s-heat" style="grid-template-columns:96px repeat({len(edges) + 1}, minmax(0,1fr))">{head}{cells}</div>'
            '<div class="s-note">แต่ละช่อง: อัตราชนะ · กำไร · จำนวนไม้ · เขียว = ผ่าน (ลงทุนได้) · แดง = ไม่ผ่าน (งดลงทุน) · เทา = ข้อมูลยังไม่พอ (ลงทุนตามปกติ) · แตะเพื่อดูรายละเอียด</div>')
    sus = [r for r in history if r.get("status") == "settled" and (r.get("pick") or {}).get("gate_suspended")]
    if sus:
        w = sum(r["pick_r"] > 0 for r in sus); l = sum(r["pick_r"] < 0 for r in sus); pf = sum(r["pick_profit"] for r in sus)
        track = (f'<div class="s-kv"><span>ไม้ที่ตัวกรองงดไปแล้ว (ผลจริง)</span><b>{len(sus)} ไม้ · {w}-{l}</b></div>'
                 f'<div class="s-kv"><span>ถ้าเล่นไม้เหล่านั้นจะได้</span><b class="{"s-up" if pf >= 0 else "s-down"}">{pf:+.2f}</b></div>'
                 f'<div class="s-note">{"ติดลบ = ตัวกรองช่วยกันเงินไว้ได้" if pf < 0 else "เป็นบวก = ตัวกรองทำให้พลาดกำไร"} · ต้องสะสมหลายสิบไม้จึงจะสรุปได้</div>')
    else:
        track = '<div class="s-mut s-sm">ยังไม่มีไม้ที่ถูกตัวกรองงดและบันทึกผลแล้ว</div>'
    onoff = "เปิดอยู่" if P.get("gate_enabled", True) else "ปิดอยู่ (แสดงผลอย่างเดียว ไม่งด)"
    lead = (f'ตัวกรอง<b>{onoff}</b> · ช่วงที่ผ่าน <b>{cnt["pass"]}</b> · ไม่ผ่าน <b>{cnt["fail"]}</b> · ข้อมูลยังไม่พอ <b>{cnt["data"]}</b> — '
            f'งดลงทุนเมื่อช่วงนั้นมีอย่างน้อย {P["gate_min_n"]} ไม้ แล้วชนะต่ำกว่า {P["breakeven_wr"]:.1%} หรือขาดทุน')
    body = card("ประเภทไม้ × ช่วงคะแนน", grid) + card("ติดตามผลของตัวกรอง", track, dl=.1).replace('class="s-card s-rv', 'style="margin-top:12px" class="s-card s-rv', 1)
    return chapter("st-gate", n, kick, title, lead, body)


def score_accuracy_chapter(history, n):
    a = q.score_accuracy(history)
    kick, title = f"บทที่ {n} · ทายสกอร์แม่นแค่ไหน", "สกอร์ที่คาดเทียบผลจริง"
    if not a.get("n"):
        return chapter("st-score", n, kick, title, "ยังไม่มีผลที่บันทึก", "")
    N = a["n"]
    lead = (f'จาก <b>{N}</b> นัดที่บันทึกผล สกอร์อันดับ 1 ถูก <b>{a["top1"]}</b> นัด ({a["top1"] / N:.1%}) '
            f'ใกล้กับที่แบบจำลองคาดไว้ ({a["exp_top1"]:.1%}) · อยู่ใน 3 อันดับแรก <b>{a["top3"]}</b> นัด ({a["top3"] / N:.1%})')
    cs = a["common_score"]
    k = (f'<div class="s-kpis">'
         f'<div class="s-kpi s-rv"><div class="t">อันดับ 1 ถูก</div><div class="v">{num(a["top1"] / N * 100, 1, suf="%")}</div><div class="d">{a["top1"]}/{N} · แบบจำลองคาด {a["exp_top1"]:.1%}</div></div>'
         f'<div class="s-kpi s-rv" style="--dl:.08s"><div class="t">อยู่ใน 3 อันดับแรก</div><div class="v">{num(a["top3"] / N * 100, 1, suf="%")}</div><div class="d">{a["top3"]}/{N}</div></div>'
         f'<div class="s-kpi s-rv" style="--dl:.16s"><div class="t">ประตูรวมคลาดเฉลี่ย</div><div class="v">{num(a["mae_total"], 2)}</div><div class="d">ลูกต่อนัด</div></div></div>')
    pf = ", ".join(f"{s_[0]}-{s_[1]} ({c} นัด)" for s_, c in a["pred_freq"][:3])
    notes = [f"สกอร์ที่ออกบ่อยที่สุดในข้อมูลคือ {cs[0]}-{cs[1]} ({a['common_n']} นัด) — ถ้าทาย {cs[0]}-{cs[1]} ทุกนัดจะถูก {a['common_n'] / N:.1%}",
             f"แบบจำลองเลือกสกอร์อันดับ 1 เป็น: {pf} — สกอร์เสมอ 1-1 มักเป็นอันดับ 1 แม้มีทีมเหนือกว่า เพราะโอกาสชนะกระจายไปหลายสกอร์",
             "ค่าที่มีประโยชน์จริงคือการกระจายความน่าจะเป็นทั้งตาราง (ประตูคาดหมาย, สกอร์แยกตามผล) มากกว่าสกอร์อันดับ 1 เพียงตัวเดียว"]
    if a.get("logloss") is not None:
        notes.append(f"คะแนนความแม่นของการกระจาย (log-loss) {a['logloss']:.2f} — ยิ่งต่ำยิ่งดี")
    body = k + card("อ่านผลอย่างไร", '<ul class="s-list">' + "".join(f"<li>{e(x)}</li>" for x in notes) + "</ul>", dl=.1).replace(
        'class="s-card s-rv', 'style="margin-top:12px" class="s-card s-rv', 1)
    return chapter("st-score", n, kick, title, lead, body)


# ---------------------------------------------------------------------------- บท 1: ตลาดคาดอะไร
def _ch_market(f):
    xo, xc = q.implied(f["x12_open"]), q.implied(f["x12_cur"])
    o, c = f["x12_open"], f["x12_cur"]
    fi, di = (0, 2) if f["fav"] == "home" else (2, 0)
    d = (xc[fi] - xo[fi]) * 100
    lead = (f'ตลาดมอง <b>{e(f["fav_name"])}</b> เป็นต่อ ให้โอกาสชนะราว <b>{xc[fi]:.0%}</b> '
            + (f'({"เพิ่มขึ้น" if d > 0 else "ลดลง"} {abs(d):.1f} จุดจากราคาเปิด)' if abs(d) >= 0.5 else "(ใกล้เคียงราคาเปิด)")
            + f' · เสมอ {xc[1]:.0%} · {e(f["dog_name"])} {xc[di]:.0%}')
    rows = ""
    for i, (lab, col) in enumerate(((f["home"], "t"), ("เสมอ", "n"), (f["away"], "i"))):
        dp = (xc[i] - xo[i]) * 100
        cls = "s-up" if dp > 0.3 else "s-down" if dp < -0.3 else "s-mut"
        tip = f"{lab}\nราคาเปิด {o[i]:.2f} → ปัจจุบัน {c[i]:.2f}\nโอกาสชนะ {xo[i]:.1%} → {xc[i]:.1%}"
        rows += (f'<div class="s-prob"{tipattr(tip)}><span class="s-sm" style="overflow-wrap:anywhere">{e(lab)}</span>'
                 f'<div class="stk">{bar(xo[i], "o", "thin", dl=.1 * i)}{bar(xc[i], col, "fat", dl=.1 * i + .1)}</div>'
                 f'<span class="v">{xc[i]:.0%}<div class="s-xs {cls}">{dp:+.1f}pp</div></span></div>')
    odds = "".join(f'<div class="s-kv"><span>{e(lab)}</span><b>{c[i]:.2f} <span class="s-mut s-xs">(เปิด {o[i]:.2f})</span></b></div>'
                   for i, lab in enumerate((f["home"], "เสมอ", f["away"])))
    body = ('<div class="s-grid">' + card("โอกาสชนะที่ราคา 1X2 บอก", rows + '<div class="s-note">แถบบาง = ราคาเปิด · แถบหนา = ราคาปัจจุบัน · แตะแถบเพื่อดูราคา</div>')
            + card("ราคา 1X2 ปัจจุบัน", odds + f'<div class="s-note">ค่าความขัดแย้งระหว่างตลาด {f.get("conflict", 0):.0%} · '
                   f'พูล 1X2 ทีมต่อ {f.get("x12_pp", 0):+.1f}pp</div>', dl=.1) + "</div>")
    return chapter("ch-market", "@N@", "บทที่ @N@ · ตลาดคาดอะไร", "ราคาบอกว่าใครเหนือกว่า", lead, body)


# ---------------------------------------------------------------------------- บท 2: เงินไหลไปทางไหน
def _ch_flow(f):
    sh = f.get("hdp_shift_fav", 0.0)
    parts = []
    if abs(sh) >= 0.01:
        parts.append(f'เรตแฮนดิแคปขยับจาก <b>{e(_fl(f["line_o"]))}</b> เป็น <b>{e(_fl(f["line_c"]))}</b> — ทีมต่อ<b>{"แรงขึ้น" if sh > 0 else "อ่อนลง"}</b> {abs(sh):g} ลูก')
    else:
        parts.append(f'เรตแฮนดิแคปนิ่งที่ <b>{e(_fl(f["line_c"]))}</b> ตั้งแต่เปิดราคา')
    fd, dd = f.get("fav_drop", 0.0), f.get("dog_drop", 0.0)
    raw_fd, raw_dd = fd, dd
    eq = None
    if abs(sh) >= 0.01:                                  # เรตเปลี่ยน: ค่าน้ำดิบเทียบข้ามเรตไม่ได้ -> ใช้ค่าที่เทียบเรตเดิมแล้ว
        eq = (f.get("fav_drop_eq"), f.get("dog_drop_eq")) if f.get("fav_drop_eq") is not None else q.flow_equiv(f)
        if eq and eq[0] is not None:
            fd, dd = eq
    side = max(((f["fav_name"], fd), (f["dog_name"], dd)), key=lambda x: x[1])
    if abs(sh) >= 0.01 and not (eq and eq[0] is not None):
        parts.append("เรตเปลี่ยนจึงเทียบค่าน้ำตรง ๆ ไม่ได้ · ดูทิศเงินจากพูล 1X2 ในบทที่ 1 แทน")
    elif side[1] >= 0.03:
        how = "เมื่อเทียบที่เรตเดิมแล้ว ราคาฝั่ง" if abs(sh) >= 0.01 else "ค่าน้ำฝั่ง"
        parts.append(f'{how} <b>{e(side[0])}</b> ถูกลง {side[1]:.2f} ซึ่งมักแปลว่ามีเงินเข้าฝั่งนี้')
    else:
        parts.append("ค่าน้ำแทบไม่ขยับ ยังไม่เห็นเงินไหลชัดเจน")
    if f.get("has_ou"):
        ov, un = f.get("over_drop", 0.0), f.get("under_drop", 0.0)
        ou = f'สูง/ต่ำ {f["ou_o"]:g} → <b>{f["ou_c"]:g}</b>'
        if max(ov, un) >= 0.03:
            ou += f' และน้ำฝั่ง<b>{"สูง" if ov > un else "ต่ำ"}</b>ลด {max(ov, un):.2f}'
        parts.append(ou)
    lead = " · ".join(parts)

    def linebox(o, c, delta, fmt):
        col = "#3ddc97" if delta > 0 else "#ff6b6b" if delta < 0 else "#8a96a8"
        return (f'<div class="s-line"><div class="b"><div class="t">เปิด</div><div class="v">{e(fmt(o))}</div></div>'
                f'<div class="s-flow" style="--fc:{col}"></div><div class="b cur"><div class="t">ปัจจุบัน</div><div class="v">{e(fmt(c))}</div></div>'
                f'<span class="s-sm" style="color:{col}">{"▲" if delta > 0 else "▼" if delta < 0 else "■"} {delta:+g}</span></div>')

    def wrow(lab, w, drop, col, dl):
        return (f'<div class="s-brow"{tipattr(f"{lab}: ค่าน้ำปัจจุบัน {w:.2f}" + (f" · เปลี่ยน {-drop:+.2f}" if drop else ""))}>'
                f'<span class="l">{e(lab)}</span>{bar(_wbar(w), col, dl=dl)}<span class="n">{w:.2f} {_delta(drop)}</span></div>')

    hb = linebox(f["line_o"], f["line_c"], sh, _fl)
    hb += wrow(f'{f["fav_name"]} (ต่อ)', f["fav_water_c"], fd, "t", .1) + wrow(f'{f["dog_name"]} (รอง)', f["dog_water_c"], dd, "i", .2)
    if abs(sh) >= 0.01:
        if eq and eq[0] is not None:
            hb += (f'<div class="s-note">เรตเปลี่ยน ค่าน้ำดิบจึงขยับตามเรต (ทีมต่อ {-raw_fd:+.2f} · ทีมรอง {-raw_dd:+.2f}) ซึ่งไม่ใช่สัญญาณ · '
                   'ป้ายเงินเข้า/ออกด้านบนคิดแบบเทียบที่เรตเปิดเดิมแล้ว (ใช้การกระจายสกอร์จากราคาปัจจุบัน)</div>')
        else:
            hb += '<div class="s-note">เรตเปลี่ยนและเทียบเรตเดิมไม่ได้ · ป้ายด้านบนเป็นค่าน้ำดิบ อย่าอ่านเป็นทิศเงิน</div>'
    hb += '<div class="s-note">เรตแสดงในมุมเจ้าบ้าน (ติดลบ = เจ้าบ้านต่อ)</div>'
    cards = card("แฮนดิแคป", hb, chip(f"ทีมต่อ {f['fav_name']}", "acc"))
    if f.get("has_ou"):
        ob = linebox(f["ou_o"], f["ou_c"], f.get("ou_shift", 0.0), lambda v: f"{v:g}")
        ob += wrow("สูง (Over)", f["over_water_c"], f.get("over_drop", 0.0), "t", .1) + wrow("ต่ำ (Under)", f["under_water_c"], f.get("under_drop", 0.0), "i", .2)
        for lab, v in (("ประตูรวมคาดจากสถิติ", f.get("exp_total")), ("ประตูรวมคาดจาก xG (ข้อมูลทีม)", f.get("tn_xg_total"))):
            if v is not None:
                span = max(f["ou_c"] * 2, v + 0.5, 4.0)
                tp = f"{lab} {v:.2f} เทียบเรต {f['ou_c']:g} (เส้นขาว)"
                ob += (f'<div class="s-brow"{tipattr(tp)}>'
                       f'<span class="l s-sm">{e(lab)}</span>{bar(v / span, "y", mark=f["ou_c"] / span, dl=.3)}'
                       f'<span class="n">{v:.2f}</span></div>')
        cards += card("สูง / ต่ำ", ob, dl=.12)
    else:
        cards += card("สูง / ต่ำ", '<div class="s-mut">ไม่มีข้อมูลราคาสูง/ต่ำ</div>', dl=.12)
    return chapter("ch-flow", "@N@", "บทที่ @N@ · เงินไหลไปทางไหน", "ราคาเปิด → ราคาปัจจุบัน", lead, f'<div class="s-grid">{cards}</div>')


# ---------------------------------------------------------------------------- บท 3: Rule ลงคะแนน
def _rule_row(c, f, kind, dl):
    rid = c["rule"]
    w = c["eff"] / c["raw"] if c.get("raw") else 1.0
    grp = GROUP_TH.get(q.rule_group(rid) if rid else c.get("group", ""), "")
    tip = f"{q.RULE_NAMES.get(rid, 'Rule ที่ระบบเรียนรู้เอง')} ({rid})\nทางเลือก: {mth(c['market'], f)}\nคะแนนดิบ {c.get('raw', 0):.2f} × น้ำหนัก {w:.2f} = {c['eff']:.2f}"
    if c.get("counted") is False:
        tip += "\n(ไม่ถูกนับซ้ำในโหมดนับกลุ่มละครั้ง)"
    return (f'<div class="s-rule {kind} s-rv" style="--dl:{dl:.2f}s"{tipattr(tip)}><span class="edge"></span>'
            f'<div><div class="nm">{e(q.RULE_NAMES.get(rid, "Rule ที่ระบบเรียนรู้เอง"))}<small>{e(rid)}</small></div>'
            f'<div class="nt">{e(c.get("note", ""))}</div><div class="s-chips" style="margin-top:5px">{chip(mth(c["market"], f), "")}'
            f'{chip(grp, "warn" if rid in q.MOVEMENT_RULES else "off") if grp else ""}</div></div>'
            f'<div class="sc"><b>{c["eff"]:+.2f}</b>{bar(min(c["eff"] / 3.0, 1.0), "t" if kind == "sup" else "r" if kind == "opp" else "n", "thin", dl=dl)}'
            f'<div class="s-xs s-mut">×{w:.2f}</div></div></div>')


def _rule_list(rows, f, kind, key, top=6):
    if not rows:
        return '<div class="s-empty">ไม่มี</div>'
    rows = sorted(rows, key=lambda c: -c["eff"])
    head = "".join(_rule_row(c, f, kind, .05 * i) for i, c in enumerate(rows[:top]))
    if len(rows) <= top:
        return head
    rest = "".join(_rule_row(c, f, kind, 0) for c in rows[top:])
    return (head + f'<div class="s-more" data-pane="{key}">{rest}</div>'
            f'<button class="s-btn" data-tg="{key}" data-alt="ย่อ">ดูอีก {len(rows) - top} ข้อ</button>')


def _ch_rules(f, contribs, pick):
    tot = {}
    for c in contribs:
        if c.get("counted", True):
            tot[c["market"]] = tot.get(c["market"], 0.0) + c["eff"]
    veto = set(pick.get("veto", []))
    bm = base_of(pick["market"])
    om = PAIR.get(bm)
    sup = pick.get("support", tot.get(bm, 0.0))
    opp = pick.get("oppose", tot.get(om, 0.0) if om else 0.0)
    if opp <= 1e-9:
        tone = "ไม่มีสัญญาณค้านในตลาดเดียวกันเลย"
    elif sup > 0 and opp / sup >= 0.6:
        tone = "สองฝั่งสูสี สัญญาณขัดกันค่อนข้างมาก"
    else:
        tone = "ฝั่งที่เลือกนำชัดเจน"
    lead = (f'มี Rule ทำงาน <b>{len(contribs)}</b> ข้อ · ฝั่งที่เลือก (<b>{e(mth(bm, f))}</b>) ได้ <b>{sup:.2f}</b> คะแนน '
            f'เทียบฝั่งตรงข้าม <b>{opp:.2f}</b> — {tone}')
    mx = max([1.0] + [v for k, v in tot.items() if k not in veto])

    def tug(ll, lr, kl, kr, dl):
        vl, vr = (0.0 if kl in veto else tot.get(kl, 0.0)), (0.0 if kr in veto else tot.get(kr, 0.0))
        wl, wr = pick["market"] in (kl, kl.replace("HDP_", "X12_")), pick["market"] in (kr, kr.replace("HDP_", "X12_"))
        tl = '<span class="tg">แบน</span>' if kl in veto else ""
        tr = '<span class="tg">แบน</span>' if kr in veto else ""
        return (f'<div class="s-tug s-rv" style="--dl:{dl:.2f}s"><div class="sd{" win" if wl else ""}"><span class="nm">{e(ll)}</span><b>{vl:.2f}{" ★" if wl else ""}</b>{tl}</div>'
                f'<div class="half l{" win" if wl else ""}{" ban" if kl in veto else ""}"><i class="s-fill" style="--w:{vl / mx * 100:.0f}%;--dl:{dl:.2f}s"></i></div>'
                f'<div class="half r{" win" if wr else ""}{" ban" if kr in veto else ""}"><i class="s-fill" style="--w:{vr / mx * 100:.0f}%;--dl:{dl:.2f}s"></i></div>'
                f'<div class="sd r{" win" if wr else ""}"><span class="nm">{e(lr)}</span><b>{"★ " if wr else ""}{vr:.2f}</b>{tr}</div></div>')

    tb = '<div class="s-xs s-mut" style="letter-spacing:.06em">แฮนดิแคป</div>' + tug(f["home"], f["away"], "HDP_HOME", "HDP_AWAY", .05)
    if f.get("has_ou"):
        tb += '<div class="s-xs s-mut" style="letter-spacing:.06em;margin-top:6px">สูง / ต่ำ</div>' + tug("สูง (Over)", "ต่ำ (Under)", "OU_OVER", "OU_UNDER", .15)
    if veto:
        tb += '<div class="s-chips" style="margin-top:8px">' + "".join(chip("แบน: " + mth(v, f), "bad") for v in sorted(veto)) + "</div>"
    tb += '<div class="s-note">ดึงเชือก: ยิ่งแถบยาวยิ่งได้คะแนนมาก · ★ = ทางเลือกที่ฟันธง · ฝั่งที่ถูกแบนห้ามนำคะแนนไปหักล้างอีกฝั่ง</div>'
    sup_r = [c for c in contribs if c["market"] == bm]
    opp_r = [c for c in contribs if om and c["market"] == om]
    oth_r = [c for c in contribs if c["market"] not in (bm, om)]
    tabs = (f'<div class="s-tabs"><div class="s-tabbar"><button class="on" data-tab="sup">หนุนไม้นี้ ({len(sup_r)})</button>'
            f'<button data-tab="opp">ค้าน ({len(opp_r)})</button><button data-tab="oth">ตลาดอื่น ({len(oth_r)})</button></div>'
            f'<div data-tabpane="sup" class="on">{_rule_list(sup_r, f, "sup", "m-sup")}</div>'
            f'<div data-tabpane="opp">{_rule_list(opp_r, f, "opp", "m-opp")}</div>'
            f'<div data-tabpane="oth">{_rule_list(oth_r, f, "", "m-oth")}</div></div>')
    sh = pick.get("shadow") or []
    if sh:
        items = "".join(f'<li><b>{e(x["id"])}</b> → {e(mth(x["market"], f))}<div class="s-xs s-mut">{e(x.get("note", ""))}</div></li>' for x in sh)
        tabs += (f'<div class="s-note">มี Rule เงา {len(sh)} ข้อที่เงื่อนไขตรงกับแมตช์นี้ (ติดตามผลเบื้องหลัง ไม่มีผลต่อการฟันธง)</div>'
                 f'<button class="s-btn" data-tg="shadow" data-alt="ซ่อน Rule เงา">ดู Rule เงา</button>'
                 f'<div class="s-more" data-pane="shadow"><ul class="s-list">{items}</ul></div>')
    body = card("คะแนนต่อทางเลือก", tb) + card("Rule ที่ทำงาน · แตะแต่ละข้อเพื่อดูการคำนวณ", tabs, dl=.1)
    return chapter("ch-rules", "@N@", "บทที่ @N@ · Rule ลงคะแนน", "สัญญาณแต่ละข้อหนุนฝั่งไหน", lead, body)


# ---------------------------------------------------------------------------- บท 4: ฟอร์มและการพบกัน
def _ch_form(m, f):
    fm, tv, st = m.get("form") or {}, m.get("team_value") or {}, m.get("stats") or {}
    parts = []
    cols = ""
    for i, side in enumerate(("home", "away")):
        x = fm.get(side) or {}
        w, d_, l_ = _seq_count(x.get("seq"))
        if x.get("seq"):
            parts.append(f'<b>{e(f[side])}</b> {w}ชนะ {d_}เสมอ {l_}แพ้')
        rows = ""
        if x.get("win_rate") is not None:
            rows += f'<div class="s-brow"><span class="l s-sm">อัตราชนะ</span>{bar(x["win_rate"] / 100, "g", dl=.1)}<span class="n">{x["win_rate"]:g}%</span></div>'
        if x.get("gf") is not None and x.get("ga") is not None:
            rows += f'<div class="s-kv"><span>ประตูได้ / เสีย</span><b>{x["gf"]:g} / {x["ga"]:g}</b></div>'
        if tv.get(side):
            rows += f'<div class="s-kv"><span>มูลค่าทีม</span><b>{tv[side]:g}</b></div>'
        rk = f.get("rank_home") if side == "home" else f.get("rank_away")
        if isinstance(rk, (int, float)):
            rows += f'<div class="s-kv"><span>อันดับ</span><b>{rk:g}{(" / " + str(f["league_size"])) if f.get("league_size") else ""}</b></div>'
        elif f.get("rank_off") and isinstance((f.get("rank_raw") or {}).get(side), (int, float)):
            rows += (f'<div class="s-kv"><span>อันดับ (ไม่นำมาวิเคราะห์ · {e(f["rank_off"])})</span>'
                     f'<b class="s-mut">{f["rank_raw"][side]:g}</b></div>')
        if st.get("venue"):
            gf, ga = (st.get("home_gf"), st.get("home_ga")) if side == "home" else (st.get("away_gf"), st.get("away_ga"))
            if gf is not None and ga is not None:
                rows += f'<div class="s-kv"><span>{"ในบ้าน" if side == "home" else "นอกบ้าน"} ได้/เสียต่อนัด</span><b>{gf:.2f} / {ga:.2f}</b></div>'
        cols += card(f"{f[side]} · {'เจ้าบ้าน' if side == 'home' else 'ทีมเยือน'}",
                     (S.dots(x.get("seq")) or '<div class="s-mut s-sm">ไม่มีข้อมูลฟอร์ม</div>') + rows, dl=.1 * i)
    h2h = m.get("h2h") or []
    hb = ""
    if h2h:
        items = ""
        for i, hh in enumerate(h2h[:5]):
            same = hh.get("home_is_current_home", True)
            ch_, ca = (hh["hg"], hh["ag"]) if same else (hh["ag"], hh["hg"])
            k = "w" if ch_ > ca else "l" if ch_ < ca else "d"
            tp = f"{f['home']} {ch_}–{ca} {f['away']}" + (f" · {hh.get('date')}" if hh.get("date") else "")
            items += f'<span class="s-score {k} s-pop" style="--dl:{.08 * i:.2f}s"{tipattr(tp)}>{ch_}–{ca}</span>'
        avg = f.get("h2h_avg_total")
        hb = (f'<div class="s-chips" style="gap:8px">{items}</div>'
              f'<div class="s-note">สกอร์มองจากเจ้าบ้านปัจจุบัน (เขียว = {e(f["home"])} ชนะ) · '
              f'{e(f["fav_name"])} ชนะ {f.get("h2h_fav_w", 0)} · เสมอ {f.get("h2h_draw", 0)} · {e(f["dog_name"])} ชนะ {f.get("h2h_dog_w", 0)}'
              + (f' · ประตูรวมเฉลี่ย {avg:.1f}' if avg is not None else "") + "</div>")
        parts.append(f'พบกัน {len(h2h[:5])} นัดหลัง {e(f["fav_name"])} ชนะ {f.get("h2h_fav_w", 0)} เสมอ {f.get("h2h_draw", 0)}')
    lead = " · ".join(parts) if parts else "ไม่มีข้อมูลฟอร์มจากรูป"
    body = f'<div class="s-grid">{cols}</div>' + (card("เจอกัน 5 นัดล่าสุด (H2H)", hb, dl=.15) if hb else "")
    return chapter("ch-form", "@N@", "บทที่ @N@ · ฟอร์มและการพบกัน", "ผลงานช่วงหลังของสองทีม", lead, body)


# ---------------------------------------------------------------------------- บท 5: ข้อมูลทีม
def _ch_team(m, f):
    tn = m.get("team_news")
    kick, title = "บทที่ @N@ · ข้อมูลทีม", "xG ตัวเจ็บ วันพัก และบอลถ้วย"
    if not tn:
        return chapter("ch-team", "@N@", kick, title, "ไม่ได้ค้นข้อมูลทีมในการวิเคราะห์นี้ (ปิดการค้นหา หรือเป็นรายการที่บันทึกก่อนมีฟีเจอร์นี้)", "")
    if tn.get("error"):
        return chapter("ch-team", "@N@", kick, title, f"ค้นข้อมูลทีมไม่สำเร็จ: {e(tn['error'])}", "")
    xg = tn.get("xg") or {}
    ok_n = sum(1 for s in ("home", "away") if (xg.get(s) or {}).get("status") == "ok")
    ok_n += sum(1 for s in ("home", "away") for p in (tn.get("injuries") or {}).get(s, []) if p.get("st") == "ok")
    ok_n += sum(1 for s in ("home", "away") if ((tn.get("rest") or {}).get(s) or {}).get("status") == "ok")
    miss = (tn.get("problems") or []) + (tn.get("missing") or [])
    rep_n = sum(1 for s in ("home", "away") if (xg.get(s) or {}).get("status") == "reported")
    rep_n += sum(1 for s in ("home", "away") for p in (tn.get("injuries") or {}).get(s, []) if p.get("st") == "reported")
    rep_n += sum(1 for s in ("home", "away") if ((tn.get("rest") or {}).get(s) or {}).get("status") == "reported")
    lead = (f'ยืนยันแหล่งได้ <b>{ok_n}</b> รายการ'
            + (f' · AI รายงานหลังค้นเว็บแต่รอยืนยัน <b>{rep_n}</b> รายการ (ตรวจเองก่อนใช้)' if rep_n else "")
            + (f' · ไม่มีข้อมูลหรือไม่นำไปใช้ <b>{len(miss)}</b> รายการ' if miss else "")
            + ' · ระบบไม่เดาค่าที่หาไม่เจอ และค่าเหล่านี้ยังไม่มีผลต่อการฟันธง')
    na = '<span class="s-mut" style="font-style:italic">ไม่มีข้อมูล</span>'

    # xG สองฝั่งแบบกระจก
    h, a = xg.get("home") or {}, xg.get("away") or {}
    xrows = ""
    for lab, k, good_high in (("xG สร้างได้ต่อนัด", "xg", True), ("xGA เสียต่อนัด", "xga", False), ("ประตูได้จริง", "gf", True), ("ประตูเสียจริง", "ga", False)):
        hv, av = h.get(k), a.get(k)
        if hv is None and av is None:
            continue
        mx = max([0.5] + [v for v in (hv, av) if v is not None]) * 1.15
        xrows += (f'<div class="s-tug s-rv" style="grid-template-columns:52px 1fr 1fr 52px"><div class="sd"><b>{f"{hv:.2f}" if hv is not None else "–"}</b></div>'
                  f'<div class="half l"><i class="s-fill" style="--w:{(hv or 0) / mx * 100:.0f}%;background:#2dd4bf"></i></div>'
                  f'<div class="half r"><i class="s-fill" style="--w:{(av or 0) / mx * 100:.0f}%;background:#818cf8"></i></div>'
                  f'<div class="sd r"><b>{f"{av:.2f}" if av is not None else "–"}</b></div></div>'
                  f'<div class="s-xs s-mut" style="text-align:center;margin-top:-8px">{e(lab)}</div>')
    srcs = []
    for s in ("home", "away"):
        x = xg.get(s) or {}
        if x.get("status") == "ok":
            srcs.append(f'{f[s]}: {x.get("source")} {x.get("as_of") or ""} ({x.get("games") or "?"} นัด)')
        elif x.get("status") == "reported":
            srcs.append(f'{f[s]}: AI รายงานจาก {x.get("source")} {x.get("as_of") or ""} — รอยืนยัน ไม่นำไปคำนวณ')
        elif x.get("status") in ("unverified", "invalid"):
            srcs.append(f'{f[s]}: ไม่มีข้อมูลที่ยืนยันได้')
        elif x.get("status") == "stale":
            srcs.append(f'{f[s]}: ข้อมูลเก่า ไม่นำไปใช้')
        else:
            srcs.append(f'{f[s]}: ไม่มีข้อมูล')
    xhead = (f'<div class="s-tug" style="grid-template-columns:1fr 1fr;margin:0 0 6px"><b class="s-sm" style="color:#2dd4bf">{e(f["home"])}</b>'
             f'<b class="s-sm" style="color:#8b93f8;text-align:right">{e(f["away"])}</b></div>')
    xbody = (xhead + xrows) if xrows else na
    xbody += '<div class="s-note">' + " · ".join(e(x) for x in srcs) + "</div>"
    cards = card("xG / xGA 5 นัดล่าสุด", xbody)

    # ตัวเจ็บ + วันพัก
    INJ = {"out": ("ไม่ได้ลง", "bad"), "doubtful": ("ไม่แน่", "warn"), "suspended": ("โดนแบน", "bad")}
    ROLE = {"starter": "ตัวจริง", "rotation": "สำรอง", "unknown": "ไม่ทราบบทบาท"}
    for i, s in enumerate(("home", "away")):
        lst = (tn.get("injuries") or {}).get(s) or []
        if lst:
            body = "".join(
                f'<div class="s-kv"{tipattr(_src_tip(p))}>'
                f'<span>{"★ " if p.get("role") == "starter" else ""}{e(p["player"])} <span class="s-xs s-mut">{e(p.get("position"))} · {ROLE.get(p.get("role"), "")}</span></span>'
                f'{chip(*INJ.get(p.get("status"), ("?", "off")))}{" " + chip("ข้อมูลเก่า", "warn") if p.get("st") == "stale" else ""}'
                f'{" " + chip("AI รายงาน", "warn") if p.get("st") == "reported" else ""}</div>' for p in lst)
        else:
            body = ('<div class="s-up s-sm">ไม่พบรายงานตัวเจ็บ/แบน</div>' if (tn.get("injuries_checked") or {}).get(s) else na)
        r = (tn.get("rest") or {}).get(s) or {}
        if r.get("days") is not None and r.get("status") in ("ok", "reported"):
            body += (f'<div class="s-kv" style="margin-top:6px"><span>พักมาแล้ว{" (AI รายงาน)" if r["status"] == "reported" else ""}</span><b class="{"s-warn" if r["days"] <= 3 else ""}">{num(r["days"], 0)} วัน</b></div>'
                     f'<div class="s-xs s-mut">นัดก่อน {e(r.get("last_date"))} {e(r.get("competition") or "")}</div>')
        else:
            body += f'<div class="s-kv" style="margin-top:6px"><span>พักมาแล้ว</span>{na}</div>'
        if ((tn.get("cup") or {}).get("rotation") or {}).get(s):
            body += '<div style="margin-top:6px">' + chip("มีข่าวหมุนเวียน/พักตัวหลัก", "warn") + "</div>"
        cards += card(f"{f[s]} · ตัวเจ็บและวันพัก", body, dl=.08 * (i + 1))
    ex = []
    c = tn.get("cup") or {}
    if c.get("is_cup"):
        ex.append(("บอลถ้วย" + (f" เลก {c['leg']}" if c.get("leg") else "") + (f" · เลกแรก {c['first_leg_score']}" if c.get("first_leg_score") else ""), "acc"))
    lu = tn.get("lineups") or {}
    ex.append(("ประกาศตัวจริงแล้ว", "ok") if lu.get("confirmed") else ("ตัวจริง: ยังไม่ประกาศ / ไม่มีข้อมูล", "off"))
    if tn.get("match_date"):
        ex.append((f"วันแข่ง {tn['match_date']}", "off"))
    ob = chips(ex)
    news = tn.get("other_news") or []
    if news:
        ob += '<ul class="s-list">' + "".join(f'<li>{e(n["text"])} <span class="s-xs s-mut">[{e(n.get("source") or "-")} {e(n.get("as_of") or "")}]</span></li>' for n in news) + "</ul>"
    if miss:
        ob += ('<div class="s-sm s-warn s-b" style="margin-top:10px">ไม่มีข้อมูล / ไม่นำไปใช้</div><ul class="s-list">'
               + "".join(f"<li>{e(x)}</li>" for x in miss) + "</ul>")
    used = []
    if f.get("tn_xg_total") is not None:
        used.append(f"xG รวมคาดการณ์ {f['tn_xg_total']:.2f}")
    if f.get("tn_fav_overperf") is not None:
        used.append(f"ทีมต่อ ผลจริง−xG {f['tn_fav_overperf']:+.2f}/นัด")
    if f.get("tn_fav_starters_out") is not None and f.get("tn_dog_starters_out") is not None:
        used.append(f"ตัวจริงหาย ต่อ {f['tn_fav_starters_out']} / รอง {f['tn_dog_starters_out']}")
    if used:
        ob += '<div class="s-note">ค่าที่ยืนยันแล้วและส่งให้ Rule เงา R42–R46: ' + e(" · ".join(used)) + "</div>"
    srcl = [x for x in (tn.get("sources") or []) if x.get("uri")][:8]
    if srcl:
        ob += ('<div class="s-note">แหล่งที่ค้นเจอ: ' + " · ".join(
            f'<a href="{e(x["uri"])}" target="_blank" rel="noopener">{e(x.get("title") or "ลิงก์")}</a>' for x in srcl) + "</div>")
    ev = (chip(f"แหล่งยืนยัน {len(tn.get('grounded') or [])} เว็บ", "ok") if tn.get("grounded")
          else chip("ค้นเว็บจริง · ไม่มีรายชื่อแหล่ง", "warn") if tn.get("searched") else chip("ไม่มีหลักฐานการค้น", "bad"))
    cards += card("บริบทเพิ่มเติม", ob, ev, dl=.2)
    return chapter("ch-team", "@N@", kick, title, lead, f'<div class="s-grid">{cards}</div>')


# ---------------------------------------------------------------------------- บท 6: บริบทและการตรวจสอบ
def _ch_check(res):
    m, f = res["m"], res["f"]
    ctx = m.get("context") or {}
    cc = [({"league": "ลีก", "cup": "ถ้วย", "playoff": "เพลย์ออฟ"}.get(ctx.get("type", "league"), "ลีก"), "acc")]
    cc += [(lb, "") for k, lb in CTX_LABELS if ctx.get(k)]
    if ctx.get("desperation") in ("home", "away"):
        cc.append(("หนีตาย/ลุ้นหนัก: " + f[ctx["desperation"]], "warn"))
    rs = m.get("research") or {}
    cb = chips(cc if len(cc) > 1 else cc + [("ไม่พบบริบทพิเศษ", "off")])
    cb += _disc_html(f, rs.get("discipline"))
    if rs.get("evidence"):
        cb += '<ul class="s-list">' + "".join(f"<li>{e(x)}</li>" for x in rs["evidence"]) + "</ul>"
    conf = {"high": "สูง", "medium": "ปานกลาง", "low": "ต่ำ"}.get(rs.get("confidence"))
    if res.get("research_err"):
        cb += f'<div class="s-note s-warn">ค้นหาบริบทอัตโนมัติไม่สำเร็จ (ใช้ค่าตั้งต้นแทน): {e(res["research_err"])}</div>'
    srcl = [x for x in (rs.get("sources") or []) if x.get("uri")][:8]
    if srcl:
        cb += ('<div class="s-note">แหล่งที่ใช้: ' + " · ".join(
            f'<a href="{e(x["uri"])}" target="_blank" rel="noopener">{e(x.get("title") or "ลิงก์")}</a>' for x in srcl) + "</div>")
    ver = f.get("verify") or []
    vb = "".join(f'<div class="s-kv s-rv" style="--dl:{.07 * i:.2f}s"><span>{e(t)}</span><b class="s-pop" style="--dl:{.07 * i + .2:.2f}s">{"✓" if ok else "✕"}</b></div>'
                 for i, (ok, t) in enumerate(ver)) or '<div class="s-mut">ไม่มีข้อมูลการตรวจ</div>'
    warns = res.get("warns") or []
    ok_n = sum(1 for ok, _ in ver if ok)
    lead = (f'ตรวจเหย้า/เยือนผ่าน <b>{ok_n}/{len(ver)}</b> ข้อ' + (" — มีข้อไม่ผ่าน ระบบลดระดับสัญญาณแล้ว" if f.get("verify_fail") else "")
            + (f' · มีคำเตือนจากการอ่านข้อมูล <b>{len(warns)}</b> ข้อ' if warns else " · ไม่มีคำเตือนจากการอ่านข้อมูล"))
    body = card("บริบทแมตช์", cb, chip("ค้นหาอัตโนมัติ" + (f" · ความน่าเชื่อถือ{conf}" if conf else ""), "off") if rs else "")
    body += card("Home/Away Verification", vb, dl=.1)
    if warns:
        body += card(f"คำเตือนจากการอ่านข้อมูล ({len(warns)})", '<ul class="s-list">' + "".join(
            f'<li class="s-al-{warn_level(w) or "info"}{" b" if str(w).startswith("ร้ายแรง") else ""}">{e(w)}</li>' for w in warns) + "</ul>", dl=.15)
    return chapter("ch-check", "@N@", "บทที่ @N@ · ตรวจสอบ", "บริบทและความถูกต้องของข้อมูล", lead, f'<div class="s-grid">{body}</div>')


# ---------------------------------------------------------------------------- บท 7: สรุป
def _ch_summary(f, contribs, pick):
    bm = base_of(pick["market"])
    sup = sorted([c for c in contribs if c["market"] == bm], key=lambda c: -c["eff"])[:3]
    why = "".join(f'<li><b>{e(q.RULE_NAMES.get(c["rule"], c["rule"]))}</b> ({c["eff"]:+.2f}) — {e(c.get("note", ""))}</li>' for c in sup) \
        or "<li>ไม่มี Rule หนุนโดยตรง (ระบบบังคับฟันธงตามกติกาข้อ 13)</li>"
    risk = _risk_items(f, contribs, pick)
    if pick.get("verify_fail"):
        risk.append("ตรวจเหย้า/เยือนไม่ผ่าน ควรตรวจรูปอีกครั้ง")
    rk = "".join(f'<li class="s-al-{"red" if "เหย้า/เยือนไม่ผ่าน" in x else "yel"}">{e(x)}</li>' for x in risk) or "<li>ไม่มีสัญญาณค้านที่สำคัญ</li>"
    lead = (f'{"ระบบแนะนำให้<b>ข้ามไม้นี้</b> และติดตาม " if pick.get("skip") else "ไม้ของแมตช์นี้คือ "}<b>{e(pick["label"])}</b> '
            f'ระดับสัญญาณ<b>{e(pick.get("tier", ""))}</b> (คะแนน {pick["strength"]:.2f})')
    b = pick.get("best")
    price = (f'<div class="s-big s-up">{e(b["book"])} @{b["price"]:.2f}</div><div class="s-sm s-mut">ดีกว่าราคากลาง +{b["gain"]:.2f} · '
             f'จุดคุ้มทุนลดจาก {b["breakeven_median"]:.1%} เหลือ {b["breakeven"]:.1%}</div>') if b else \
        f'<div class="s-mid">@{pick.get("price_win", 0):.2f}</div><div class="s-sm s-mut">ไม่มีเจ้าที่ให้ราคาดีกว่าราคากลาง</div>'
    body = ('<div class="s-grid">' + card("เหตุผลหลัก", f'<ul class="s-list">{why}</ul>') + card("สิ่งที่ต้องระวัง", f'<ul class="s-list">{rk}</ul>', dl=.1)
            + card("ราคาที่ควรหา", price, dl=.2) + "</div>"
            + '<div class="s-note s-rv">ผลวิเคราะห์เป็นแบบจำลองเชิงสถิติจากราคาและข้อมูลที่อ่านได้ ไม่รับประกันผล และไม่ใช่คำแนะนำทางการเงิน</div>')
    return chapter("ch-sum", "@N@", "บทที่ @N@ · สรุป", "ไม้นี้ เหตุผล และความเสี่ยง", lead, body)


# ============================================================================ หน้าสถิติ
KIND_ORDER = ("แฮนดิแคปทีมต่อ", "แฮนดิแคปทีมรอง", "สูง (Over)", "ต่ำ (Under)", "1X2")


def pick_kind(r):
    f, mk = r["features"], r["pick"]["market"]
    if mk.startswith("HDP"):
        return "แฮนดิแคปทีมต่อ" if mk == f.get("fav_hdp") else "แฮนดิแคปทีมรอง"
    if mk.startswith("OU"):
        return "สูง (Over)" if mk == "OU_OVER" else "ต่ำ (Under)"
    return "1X2"


def _wl(recs):
    w = sum(1 for r in recs if r["pick_r"] > 0)
    l = sum(1 for r in recs if r["pick_r"] < 0)
    return w, len(recs) - w - l, l


def _cum(vals):
    out, run, peak, dd = [], 0.0, 0.0, 0.0
    for v in vals:
        run += v
        out.append(run)
        peak = max(peak, run)
        dd = max(dd, peak - run)
    return out, dd


def _res_word(r):
    return q.result_word(r)


def _side_clv_card(history):
    """CLV แยกตามฝั่ง: ตรวจว่าความเอนไปทางรอง/ต่ำของชั้นทดลอง (สรุปจากผลในอดีต) ได้เปรียบจริงในไม้ใหม่หรือไม่"""
    if not hasattr(q, "clv_by_side"):
        return ""
    cs = q.clv_by_side(history)
    if not any(cs[k][s_]["n"] for k in cs for s_ in q.SIDES4):
        return ""
    th = {"FAV": "ต่อ", "DOG": "รอง", "OVER": "สูง", "UNDER": "ต่ำ"}

    def cell(x):
        if not x["n"]:
            return '<span class="s-mut">–</span>'
        return (f'<b class="{"s-up" if x["mean"] >= 0 else "s-down"}">{x["mean"] * 100:+.2f}%</b>'
                f' <span class="s-mut s-xs">({x["n"]} · z {x["z"]:+.2f})</span>')

    def cmp(d, a, b):
        if min(d["n_a"], d["n_b"]) < 30:
            return f'{a} − {b}: ยังน้อยเกินสรุป ({d["n_a"]}/{d["n_b"]} ไม้ · ต้องฝั่งละ ≥ 30)'
        v = (f"{a}ดีกว่าจริง" if d["z"] >= 2 else f"{b}ดีกว่าจริง" if d["z"] <= -2 else "ยังไม่ต่างกันชัดเจน")
        return f'{a} − {b}: {d["diff"] * 100:+.2f}% (z {d["z"]:+.2f}) → {v}'

    rows = ""
    for k, lab in (("main", "ระบบหลัก (ไม้ที่ลงจริง)"), ("final", "ตัดสินใจสุดท้าย")):
        d = cs[k]
        rows += (f'<div class="s-kv"><span><b>{e(lab)}</b><div class="s-xs s-mut">'
                 f'{e(cmp(d["dog_fav"], "รอง", "ต่อ"))}<br>{e(cmp(d["under_over"], "ต่ำ", "สูง"))}</div></span></div>'
                 '<div class="s-kpis">' + "".join(f'<div class="s-kpi"><div class="t">{th[s_]}</div><div class="v" style="font-size:1rem">{cell(d[s_])}</div></div>'
                                                  for s_ in q.SIDES4) + '</div>')
    return (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>CLV แยกตามฝั่ง · ความเอนไปทางรอง/ต่ำได้เปรียบจริงไหม</span></div>'
            f'{rows}<div class="s-note">ชั้นทดลอง (ตาราง v6 · ป้ายราคา · กฎของคุณ · กลุ่ม) สรุปจากผลในอดีตว่ารอง/ต่ำดีกว่า · '
            'ตารางนี้วัดจากราคาปิดของไม้ที่มีราคาปิด ถ้ารอง/ต่ำไม่ได้ CLV ดีกว่าชัดเจน แปลว่าความเอนนั้นน่าจะมาจากดวงของข้อมูลในอดีต · '
            'CLV ที่ราคากลาง · ตัดสินใจสุดท้ายนับทุกรุ่นที่บันทึกไว้ และไม่นับไม้ที่เลือกตลาดอื่นจากระบบหลัก (ไม่มีราคาปิด)</div></div>')


def _league_card(history):
    """ผลแยกกลุ่มลีก (ไม้ที่ระบบหลักเล่นจริง)"""
    if not hasattr(q, "league_group_stats"):
        return ""
    lg = q.league_group_stats(history)
    if not any(v["all"]["n"] for v in lg.values()):
        return ""
    th = {"FAV": "ต่อ", "DOG": "รอง", "OVER": "สูง", "UNDER": "ต่ำ"}
    rows = ""
    for g, v in lg.items():
        a, c = v["all"], v["clv"]
        if not a["n"]:
            continue
        sides = " · ".join(f'{th[s_]} {x["profit"]:+.1f}/{x["n"]}' for s_, x in v["sides"].items() if x["n"])
        rows += (f'<div class="s-kv"><span><b>{e(q.LEAGUE_GROUPS[g])}</b> <span class="s-mut s-xs">{v["leagues"]} ลีก</span>'
                 f'<div class="s-xs s-mut">{e(sides)}</div></span><span class="s-sm" style="text-align:right">'
                 f'<b class="{"s-up" if a["profit"] >= 0 else "s-down"}">{a["profit"]:+.1f}</b> / {a["n"]} ไม้ (z {a["z"]:+.2f})<br>'
                 f'<span class="s-mut s-xs">เทียบราคาปิด ' + (f'{c["mean"] * 100:+.2f}% ({c["n"]} ไม้)' if c["n"] else "–") + '</span></span></div>')
    return (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>ผลแยกกลุ่มลีก</span></div>{rows}'
            '<div class="s-note">ข้อมูลรายลีกยังน้อยเกินแยก (ส่วนใหญ่ลีกละไม่กี่นัด) จึงรวมเป็น 4 กลุ่ม · ตลาดเล็กราคามักหยาบกว่าลีกใหญ่ · '
            'z ต้อง ≥ 2 หรือ ≤ −2 ถึงถือว่าต่างจริง · ใช้ดูประกอบ ยังไม่มีผลต่อการฟันธง</div></div>')


def _guard_card(state, history):
    """Rule ป้องกันที่ระบบเรียนรู้เอง: ผลในอดีต (ที่ใช้ค้นหา) และผลกับไม้ใหม่ (ใช้ตัดสิน)"""
    gs = state.get("guard_rules") or []
    if not gs:
        return ""
    life = state.get("lifecycle") or {}
    th = {"active": ("ใช้งาน · ข้ามจริง", "ok"), "shadow": ("เงา · ติดตามผล", "off"), "retired": ("ถอดแล้ว", "bad")}
    rows = ""
    for g in sorted(gs, key=lambda g: ({"active": 0, "shadow": 1, "retired": 2}.get((life.get(g["id"]) or {}).get("status", "shadow"), 3), g["id"])):
        e_ = life.get(g["id"]) or {}
        stt = e_.get("status", "shadow")
        lab, kind = th.get(stt, (stt, "off"))
        if stt == "shadow" and e_.get("ready"):
            lab, kind = "พร้อมใช้ · รออนุมัติ", "warn"
        o = e_.get("oos") or {}
        cv = e_.get("clv") or {}
        oos = (f'ไม้ใหม่ {o.get("n", 0)}/{q.GUARD_JUDGE_N} · {o.get("w", 0)}-{o.get("l", 0)} {o.get("profit", 0):+.1f} (z {o.get("z", 0):+.2f})'
               + (f' · เทียบราคาปิด {cv["mean"] * 100:+.2f}% ({cv["n"]})' if cv.get("n") else ""))
        rows += (f'<div class="s-kv"><span><b>{e(g["id"])}</b> {chip(lab, kind)}<div class="s-sm">{e(q.guard_text(g))}</div>'
                 f'<div class="s-xs s-mut">ในอดีต {g["n"]} ไม้ {g["w"]}-{g["l"]} {g["profit"]:+.1f} (z {g["z"]:+.2f}) · {e(oos)}</div></span></div>')
    return (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>Rule ป้องกัน (ระบบเรียนรู้เอง)</span>'
            f'{chip(str(len(gs)) + " ข้อ", "acc")}</div>{rows}'
            f'<div class="s-note">ค้นจากไม้ที่ระบบเลือกในอดีตที่แพ้มากกว่าการแทงแบบไม่มีฝีมือชัดเจน · ทำได้แค่ “ข้าม” ไม่กลับฝั่ง · '
            f'ตัดสินจากไม้ใหม่หลังสร้างเท่านั้น: ครบ {q.GUARD_JUDGE_N} ไม้ แพ้ชัดเจน (z ≤ {q.GUARD_JUDGE_Z}) และ CLV ติดลบ = พร้อมใช้ (รออนุมัติ) · '
            f'ไม้ใหม่ไม่ได้แพ้มากกว่าปกติ หรือครบ {q.GUARD_JUDGE_MAX} ไม้ยังไม่ผ่าน = ถอด</div></div>')


def _eval_card(state, history, params):
    """การ์ดช่วงประเมิน logic: ไม่แก้ logic จนกว่าไม้ที่มีราคาปิดจะครบ แล้วตัดสินด้วย CLV"""
    if not hasattr(q, "eval_status"):
        return ""
    import types
    es = q.eval_status(types.SimpleNamespace(params=params, state=state, history=history))
    tgt = es["target"]
    if es["status"] == "empty":
        body = ('<div class="s-note">ยังไม่มีไม้ที่วิเคราะห์ด้วยค่าตั้งชุดปัจจุบัน · ช่วงประเมินจะเริ่มนับเมื่อวิเคราะห์คู่ถัดไป '
                f'และควรไม่แก้ logic จนกว่าจะมีไม้ลงจริงที่มีราคาปิดครบ {tgt} ไม้</div>')
        chip_ = chip("ยังไม่เริ่ม", "acc")
    else:
        c = es["clv"]
        verdict = {"collecting": f"กำลังเก็บผล · พักการแก้ logic ไว้ก่อนจนครบ {tgt} ไม้ที่มีราคาปิด (ตอนนี้ {es['n_clv']})",
                   "better": "ครบแล้ว · CLV ดีกว่าราคาปิดชัดเจน → logic ชุดนี้มีหลักฐานว่าได้เปรียบ คงไว้",
                   "worse": "ครบแล้ว · CLV แย่กว่าราคาปิดชัดเจน → ควรทบทวน logic ชุดนี้",
                   "flat": "ครบแล้ว · CLV ยังไม่ต่างจากศูนย์อย่างชัดเจน → ยังไม่มีหลักฐานว่าได้เปรียบหรือเสียเปรียบ"}[es["status"]]
        mv = (f'<span class="{"s-up" if c["mean_best"] >= 0 else "s-down"}">{num(c["mean_best"] * 100, 2, sign=True, suf="%")}</span>'
              if c.get("n") else "-")
        body = (f'<div class="s-kpis">'
                f'<div class="s-kpi"><div class="t">มีราคาปิดแล้ว</div><div class="v">{es["n_clv"]}/{tgt}</div>'
                f'<div class="d">ไม้ที่ลงจริง {es["played"]} · ข้าม {es["n"] - es["played"]}</div></div>'
                f'<div class="s-kpi"><div class="t">CLV เฉลี่ย (ราคาที่แทง)</div><div class="v">{mv}</div>'
                f'<div class="d">z = {c.get("z", 0.0):+.2f}</div></div>'
                f'<div class="s-kpi"><div class="t">กำไร (ดูประกอบ)</div><div class="v">{num(es["profit"], 2, sign=True)}</div>'
                f'<div class="d">{es["settled"]} ไม้ที่จบแล้ว</div></div></div>'
                f'<div class="s-note">{e(verdict)} · เริ่ม {e(es["since"][:16])} · รหัส logic {e(es["fp"])}</div>')
        chip_ = chip(f'{es["n_clv"]}/{tgt}', "acc")
    prev = [w for w in es.get("prev") or [] if w["clv"].get("n")][-3:]
    if prev:
        body += ('<div class="s-note">ช่วงก่อนหน้า: ' + " · ".join(
            f'{e(w["since"][:10])}–{e(w["until"][:10])} CLV {w["clv"]["mean_best"] * 100:+.2f}% ({w["clv"]["n"]} ไม้, z {w["clv"]["z"]:+.2f})'
            for w in reversed(prev)) + '</div>')
    return (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>ช่วงประเมิน logic ปัจจุบัน</span>{chip_}</div>'
            f'{body}</div>')


PROBE_NEED = 150      # ไม้ขั้นต่ำต่อแบบก่อนตัดสินว่าได้ผลจริง


def _probe_chapter(history, n):
    """บทเทียบไปข้างหน้า: ตัดสินใจสุดท้าย · ระบบหลัก · ชุดทดลองเงียบ (นับเฉพาะคู่ใหม่หลังเริ่มเก็บ)"""
    if not hasattr(q, "probe_compare"):
        return None
    rows = q.probe_compare(history)
    items = ""
    for i, x in enumerate(rows):
        main_ = x["key"] in ("final", "sys")
        if x["n"]:
            c_ = "s-up" if x["profit"] > 0 else "s-down" if x["profit"] < 0 else "s-mut"
            nums = (f'<span>{x["n"]} ไม้</span><span>{x["w"]}-{x["l"]}</span>'
                    f'<span class="{c_}">{x["profit"]:+.2f}</span><span>z {x["z"]:+.2f}</span>'
                    + (f'<span>เทียบปิด {x["clv"] * 100:+.1f}%</span>' if x.get("clv") is not None else '<span class="s-mut">เทียบปิด –</span>'))
        else:
            nums = '<span class="s-mut">ยังไม่มีไม้ที่จบ</span>'
        prog = min(x["n"] / PROBE_NEED, 1.0)
        tag = (chip("ระบบจริง", "acc") if x["key"] == "final" else chip("ตัวเทียบ", "off") if main_
               else chip(f'{x["n"]}/{PROBE_NEED}', "ok" if prog >= 1 else "off"))
        sub = (f'ย้อนหลัง 800 คู่: {e(x["why"])}' if not main_ else f'เริ่มนับ {e(str(x["since"])[:16])}')
        items += (f'<div class="s-cmprow{" main" if main_ else ""} s-rv" style="--dl:{.04 * i:.2f}s">'
                  f'<div class="nm"><span>{"" if main_ else e(x["key"]) + " · "}{e(x["name"].replace("->", "→").replace(">=", "≥"))}</span>{tag}</div>'
                  f'<div class="sub">{sub}</div><div class="nums">{nums}</div>'
                  + ("" if main_ else f'<div class="pg"><i style="width:{prog * 100:.0f}%"></i></div>') + '</div>')
    since = str(getattr(q, "PROBE_FROM", ""))[:10]
    lead = (f'ชุดทดลองเงียบเก็บไม้ของกลยุทธ์ที่ "ดูดีในอดีต" ไว้ทุกครั้งที่วิเคราะห์ (ไม่แสดงบนการ์ด ไม่มีผลต่อการตัดสินใจ) '
            f'แล้วนับผลเฉพาะคู่ใหม่ตั้งแต่ {e(since)} · แต่ละแบบควรมีอย่างน้อย {PROBE_NEED} ไม้และ z ≥ 2 จึงพอเชื่อได้ว่าไม่ใช่ดวง')
    body = card("เทียบกันไปข้างหน้า (คู่ใหม่เท่านั้น)", f'<div class="s-cmp">{items}</div>'
                '<div class="s-note">z = กำไรเทียบกับการแทงแบบไม่มีฝีมือ (เสียค่าน้ำราว 3%) · CLV = ราคาที่ได้เทียบราคาปิด '
                '(มีเฉพาะฝั่งที่กรอกราคาปิดไว้) · ผลย้อนหลังเป็นเหตุผลที่เลือกมาจับตา ไม่ใช่หลักฐาน</div>')
    return chapter("st-probe", n, f"บทที่ {n} · เทียบระบบ", "ตัดสินใจสุดท้าย vs ชุดทดลองเงียบ", lead, body)


def _blend_chapter(history, n):
    """บทระบบมิกซ์: ผลจริงไปข้างหน้า (ไม้ที่บันทึกตอนวิเคราะห์) + กราฟกำไรสะสม + การเดินตามเวลาทั้งหมด (ไม่รู้อนาคต)"""
    import blend as _BL
    st = _BL.stats(history)
    fw, fm, ff = st["fwd"], st["fwd_main"], st["fwd_fin"]

    def kp(t, x, d=""):
        if not x["n"]:
            return f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v s-mut">–</div><div class="d">ยังไม่มีไม้ที่จบ</div></div>'
        c_ = "s-up" if x["profit"] >= 0 else "s-down"
        return (f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v {c_}">{num(x["profit"], 2, sign=True)}</div>'
                f'<div class="d">{x["n"]} ไม้ · {x["w"]}-{x["l"]} · ROI {x["profit"] / x["n"]:+.1%} · z {x["z"]:+.2f}{d}</div></div>')
    clv_d = f' · เทียบราคาปิด {st["clv"] * 100:+.1f}% ({st["clv_n"]})' if st["clv"] is not None else ""
    k = (f'<div class="s-kpis">{kp("ระบบมิกซ์", fw, clv_d)}{kp("ระบบหลัก (ช่วงเดียวกัน)", fm)}{kp("ตัดสินใจสุดท้าย (ช่วงเดียวกัน)", ff)}</div>')
    bs = st.get("best") or {}
    if bs:
        def dl(a, b):
            return f' · ที่ราคากลาง {b["profit"]:+.2f}' if b and b.get("n") else ""
        wb, wbm = bs["walk"], bs["walk_main"]
        k += (f'<div class="s-card s-rv" style="margin:12px 0"><div class="s-h"><span>ถ้าแทงที่ราคาดีที่สุด (คำนวณอัตโนมัติจากรูปตอนวิเคราะห์)</span>'
              f'{chip("ไม่ต้องกรอก", "acc")}</div><div class="s-kpis">'
              f'{kp("ระบบมิกซ์ @ราคาดีสุด", bs["fwd"], dl(None, fw))}{kp("ระบบหลัก @ราคาดีสุด", bs["fwd_main"], dl(None, fm))}'
              f'{kp("ตัดสินใจสุดท้าย @ราคาดีสุด", bs["fwd_fin"], dl(None, ff))}</div>'
              f'<div class="s-note">ใช้ราคาดีที่สุดในรูปที่ส่งตอนวิเคราะห์ (เฉพาะเจ้าที่อยู่เรตเดียวกับเรตรวม · ตัดราคาที่น่าจะอ่านผิด · '
              f'คู่ที่ไม่มีข้อมูลใช้ราคากลาง) · ทดสอบย้อนหลังทั้งหมด: มิกซ์ {wb["n"]} ไม้ {wb["profit"]:+.1f} (z {wb["z"]:+.2f}) · '
              f'ระบบหลัก {wbm["n"]} ไม้ {wbm["profit"]:+.1f} · '
              'ต้องมีบัญชีกับเจ้านั้นจริง และเจ้าที่ราคาดีบ่อยอาจจำกัดวงเงิน</div></div>')
    ser = st["series"]
    if len(ser) >= 2:
        c1, _ = _cum([x[1] for x in ser])
        c2, _ = _cum([x[2] for x in ser])
        c3, _ = _cum([x[3] for x in ser])
        labs = [f"{x[0]} · มิกซ์ {a:+.2f} · หลัก {b:+.2f} · สุดท้าย {c:+.2f}" for x, a, b, c in zip(ser, c1, c2, c3)]
        g1 = card("กำไรสะสม · คู่ใหม่ (เขียว = มิกซ์ · เทา = ระบบหลัก · ฟ้า = ตัดสินใจสุดท้าย)",
                  S.line_chart([("ระบบมิกซ์", "#3ddc97", c1), ("ระบบหลัก", "#8b96a8", c2), ("ตัดสินใจสุดท้าย", "#60a5fa", c3)],
                               labs, ends=(ser[0][0][:10], ser[-1][0][:10])))
    else:
        g1 = card("กำไรสะสม · คู่ใหม่", '<div class="s-empty">รอคู่ใหม่ที่จบอย่างน้อย 2 คู่ จึงจะวาดกราฟ</div>')
    wk = st["walk"]
    g2 = ""
    if len(wk) >= 2:
        w1, dd1 = _cum([x[1] for x in wk])
        w2, dd2 = _cum([x[2] for x in wk])
        labs = [f"#{i + 1} {x[0]} · มิกซ์ {a:+.2f} · หลัก {b:+.2f}" for i, (x, a, b) in enumerate(zip(wk, w1, w2))]
        ws, wm = st["walk_stat"], st["walk_main"]
        use = " · ".join(f"{k_} {v}" for k_, v in sorted(st["walk_sys"].items(), key=lambda kv: -kv[1]))
        g2 = card("ทดสอบย้อนหลังทั้งหมด · เลือกจากผลก่อนหน้าเท่านั้น (เขียว = มิกซ์ · เทา = ระบบหลัก)",
                  S.line_chart([("ระบบมิกซ์", "#3ddc97", w1), ("ระบบหลัก", "#8b96a8", w2)], labs, ends=(wk[0][0][:10], wk[-1][0][:10]))
                  + f'<div class="s-note">มิกซ์ {ws["n"]} ไม้ {ws["profit"]:+.1f} (z {ws["z"]:+.2f}) · Drawdown สูงสุด {dd1:.1f} · '
                    f'ระบบหลัก {wm["n"]} ไม้ {wm["profit"]:+.1f} (z {wm["z"]:+.2f}) · Drawdown {dd2:.1f}<br>'
                    f'ระบบที่ถูกเลือกใช้: {e(use)}<br>ช่วงต้นกลุ่มยังมีไม้ไม่ครบ {_BL.BLEND_MIN} จึงใช้ระบบหลัก · '
                    'ค่าตั้งเลือกจาก 6 แบบที่ลองกับข้อมูลชุดนี้ จึงดูดีเกินจริง</div>', dl=.1)
    lead = (f'ระบบมิกซ์ใช้แทนระบบหลักบนการ์ด (ทดลอง ไม่ได้ลงเงินจริง): แบ่งคู่ตาม "ฝั่งที่ระบบหลักเลือก × กลุ่มลีก" '
            f'แล้วใช้ระบบที่ผลดีที่สุดในกลุ่มนั้นจากผลที่จบแล้ว (ต้องมี ≥ {_BL.BLEND_MIN} ไม้) · ระบบหลักยังทำงานเบื้องหลัง · '
            f'ผลจริงนับตั้งแต่ {e(_BL.BLEND_FROM[:10])} · ควรมีอย่างน้อย 150 ไม้และ z ≥ 2 จึงพอเชื่อได้')
    return chapter("st-blend", n, f"บทที่ {n} · ระบบมิกซ์", "ผลชี้วัดและทิศทางกราฟ", lead, k + g1 + g2)


def _fade_chapter(history, n):
    """บทระบบสวนต่อ: ผลจริงไปข้างหน้า (เป้า 150 ไม้) เทียบระบบอื่นในคู่ชุดเดียวกัน + ย้อนหลังทุกคู่"""
    import fadefav as _FF
    st = _FF.stats(history)
    fw = st["fwd"]

    def kp(t, x, d=""):
        if not x["n"]:
            return f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v s-mut">–</div><div class="d">ยังไม่มีไม้ที่จบ</div></div>'
        c_ = "s-up" if x["profit"] >= 0 else "s-down"
        return (f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v {c_}">{num(x["profit"], 2, sign=True)}</div>'
                f'<div class="d">{x["n"]} ไม้ · {x["w"]}-{x["d"]}-{x["l"]} · ROI {x["profit"] / x["n"]:+.1%} · z {x["z"]:+.2f}{d}</div></div>')
    clv_d = f' · ราคาไหล {st["clv"] * 100:+.1f}% ({st["clv_n"]})' if st["clv"] is not None else ""
    med_d = f' · ที่ราคากลาง {st["fwd_med"]["profit"]:+.2f}' if st["fwd_med"]["n"] else ""
    prog = min(fw["n"] / _FF.FADE_NEED, 1.0)
    passed = fw["n"] >= _FF.FADE_NEED
    vd_ = st.get("verdict")
    verdict = ("ครบแล้ว · " + ("ผ่านเกณฑ์" if vd_ == "pass" else "ไม่ผ่าน → หัวการ์ดเปลี่ยนเป็นไม้ต่อไม้ V2 · เก็บผลต่อแบบดูอย่างเดียว")
               ) if passed else f'{fw["n"]}/{_FF.FADE_NEED} ไม้'
    k = (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>ความคืบหน้า (เกณฑ์: กำไรบวก · z ≥ 2 · ราคาไหลไม่ติดลบ)</span>'
         f'{chip(verdict, "ok" if vd_ == "pass" else "off" if vd_ == "fail" else "acc")}</div>'
         f'<div class="s-cmprow"><div class="pg"><i style="width:{prog * 100:.0f}%"></i></div></div></div>'
         f'<div class="s-kpis">{kp("ระบบสวนต่อ @ราคาดีสุด", fw, med_d + clv_d)}{kp("ระบบมิกซ์ (คู่ชุดเดียวกัน)", st["mix"])}'
         f'{kp("ตัดสินใจสุดท้าย (คู่ชุดเดียวกัน)", st["fin"])}{kp("ระบบหลัก ไม่ข้าม (คู่ชุดเดียวกัน)", st["main"])}</div>')
    ser = st["series"]
    if len(ser) >= 2:
        cs = [_cum([x[i] for x in ser])[0] for i in (1, 2, 3, 4)]
        labs = [f"{x[0]} · สวนต่อ {a:+.2f} · มิกซ์ {b:+.2f} · สุดท้าย {c:+.2f} · หลัก {d:+.2f}" for x, a, b, c, d in zip(ser, *cs)]
        g1 = card("กำไรสะสม · คู่ใหม่ (ส้ม = สวนต่อ · เขียว = มิกซ์ · ฟ้า = ตัดสินใจสุดท้าย · เทา = ระบบหลัก)",
                  S.line_chart([("ระบบสวนต่อ", "#f59e0b", cs[0]), ("ระบบมิกซ์", "#3ddc97", cs[1]),
                                ("ตัดสินใจสุดท้าย", "#60a5fa", cs[2]), ("ระบบหลัก", "#8b96a8", cs[3])],
                               labs, ends=(ser[0][0][:10], ser[-1][0][:10])))
    else:
        g1 = card("กำไรสะสม · คู่ใหม่", '<div class="s-empty">รอคู่ใหม่ที่จบอย่างน้อย 2 คู่ จึงจะวาดกราฟ</div>')
    wk, wm = st["walk"], st["walk_med"]
    g2 = card("ทดสอบย้อนหลังทุกคู่ที่ระบบหลักเลือกทีมต่อ",
              f'<div class="s-kpis">{kp("ราคาดีที่สุด", wk)}{kp("ราคากลาง", wm)}</div>'
              f'<div class="s-note">แบ่งเวลาเป็น 5 ช่วงเท่า ๆ กัน (ราคาดีสุด): '
              + " / ".join(f"{x:+.1f}" for x in st["walk_per"])
              + ' · กติกานี้เลือกหลังเห็นข้อมูลชุดนี้ จึงต้องพิสูจน์ด้วยผลจริง 150 ไม้</div>', dl=.1)
    lead = (f'กติกาเดียว: ระบบหลักเลือกทีมต่อ (แฮนดิแคป) → แทงทีมรองฝั่งตรงข้าม ที่ราคาดีที่สุด · ไม่ใช่ → ข้าม · '
            f'เหตุผล: ตลาดเทเงินใส่ทีมต่อเกินจริง ระบบหลักเลือกต่อตามกระแส · ผลจริงนับตั้งแต่ {e(_FF.FADE_FROM[:10])} · '
            'ระบบมิกซ์ ตัดสินใจสุดท้าย และระบบหลัก ยังเก็บผลเทียบในคู่ชุดเดียวกัน')
    return chapter("st-fade", n, f"บทที่ {n} · ระบบสวนต่อ", "ระบบทดสอบหลัก (หัวการ์ด)", lead, k + g1 + g2)


def _mix2_txt(f, pick, mx_m, lb):
    """บรรทัดเทียบบนการ์ดวิเคราะห์: ไม้ของระบบมิกซ์ V2"""
    try:
        import mix2 as _M2
        d = _M2.decide({"features": f, "pick": pick}, mx_m)
        if d["m"]:
            return f'<br>ระบบมิกซ์ V2 <b>{e(lb(d["m"]))}</b> ({e(" · ".join(d["votes"]))}) · แทงที่ราคาดีสุด'
        return f'<br>ระบบมิกซ์ V2 ข้าม ({e(d["why"])})'
    except Exception:  # noqa
        return ""


def _flowsrc_txt(rec, lb, fst=None):
    """บรรทัดเทียบบนการ์ดวิเคราะห์: ที่มาของการไหล (🟢 1X2 ยืนยัน / 🟡 ไม่ยืนยัน) + ไม้ของตัวนับ 1X2 ไม่ยืนยัน"""
    try:
        import flowsrc as _FS
        d = _FS.classify(rec)
        t = f'<br>ที่มาการไหล: {e(d["text"])}'
        if d.get("m"):
            t += f' → ตัวนับ "1X2 ไม่ยืนยัน" แทง <b>{e(lb(d["m"]))}</b> (ทดสอบ)'
        U = (fst or {}).get("sub") or {}
        parts = []
        for key in _FS.sub_keys(rec):
            c = U.get(key)
            if not c or not c["follow"]["walk"]["n"]:
                continue
            fo, fa = c["follow"]["walk"], c["fade"]["walk"]
            if key[0] == "ไม่ขยับ":
                nm, l1, l2 = "แฮนดิแคปไม่ขยับ", "ทีมต่อ", "ทีมรอง"
            else:
                nm = f'{key[0]} · เข้า{key[1]}' + (f' · {key[2]}' if key[2] else " (ทุกความแรง)")
                l1, l2 = (("ตาม (ทีมต่อ)", "สวน (ทีมรอง)") if key[1] == "ต่อ" else ("ตาม (ทีมรอง)", "สวน (ทีมต่อ)"))

            def pc(x):
                c_ = "s-up" if x["profit"] > 0 else "s-down" if x["profit"] < 0 else ""
                return f'<span class="{c_}">{x["profit"] / x["n"]:+.1%}</span>'
            parts.append(f'{e(nm)} {fo["n"]} คู่: {e(l1)} {pc(fo)} · {e(l2)} {pc(fa)}')
        if parts:
            t += ('<br><span class="s-mut s-xs">ย้อนหลังหมวดนี้ (ROI): ' + " | ".join(parts)
                  + (" · ช่องเล็ก ผลแกว่งเพราะโชคได้มาก" if any(
                      (U.get(k) or {}).get("follow", {}).get("walk", {}).get("n", 99) < 30 for k in _FS.sub_keys(rec)[:1]) else "")
                  + '</span>')
        return t
    except Exception:  # noqa
        return ""


def _verdict_html(rec, vst=None, bias=None):
    """บทสรุปไม้เดียว (verdict.py): รวมทุกระบบและคำเตือนของคู่นี้ เหลือคำตอบเดียวพร้อมเหตุผล"""
    try:
        import verdict as _V
        d = _V.decide(rec, bias)
    except Exception:  # noqa
        return ""
    col = {"bet": "#3ddc97", "check": "#f5b942", "skip": "#a9b4c4"}[d["act"]]
    act = {"bet": "แทง", "check": "ตรวจราคาก่อนแทง", "skip": "ข้ามคู่นี้"}[d["act"]]
    if d["m"]:
        what = (f'<b>{e(d["label"])}</b>' + (f' @{d["price"]:.2f} ที่ <b>{e(d["book"])}</b>' if d["price"] else "")
                + (f' <span class="s-mut">· หลักฐาน{e(d["conf"])}</span>' if d["conf"] else ""))
    else:
        what = ""
    li = lambda xs, mk: "".join(f'<div>{mk} {e(x)}</div>' for x in xs)
    body = li(d["why"], "•") + li(d["against"], "✗") + li(d["checks"], "⚠️")
    if d.get("ind"):                                   # ตัวชี้วัดราคารายเจ้า (แสดงเทียบ ไม่เปลี่ยนคำตอบ)
        icon = {"for": "🟢", "against": "🔴", "mixed": "🟡", "flat": "⚪", "tight": "🟢", "mid": "🟡", "wide": "🔴", "none": "⚪"}
        rows_i = ""
        for ik, nm_ in (("move", "ราคารายเจ้าขยับ"), ("disp", "ราคาแต่ละเจ้า"), ("score", "สกอร์จริงเทียบที่ตลาดคาด")):
            iv = d["ind"].get(ik)
            if not iv:
                continue
            sx = ((vst or {}).get("sub") or {}).get((ik, iv["k"]))
            fx_ = ""
            if sx and iv["k"] != "none":
                F2 = sx["fwd"]
                fx_ = (f' <span class="s-mut">· กลุ่มนี้ผลจริง {F2["n"]}/{_V.IND_NEED} ไม้'
                       + (f' {F2["profit"]:+.1f}' if F2["n"] else "") + '</span>')
            rows_i += f'<div class="s-xs">{icon.get(iv["k"], "⚪")} {e(nm_)}: {e(iv["txt"])}{fx_}</div>'
        if rows_i:
            body += f'<div style="margin-top:6px" class="s-xs">ตัวชี้วัดราคา (ดูเทียบ · ยังไม่ใช้ตัดสิน):</div>{rows_i}'

    def grp(xs):                                     # รวมตามไม้: ไม้ ← ระบบ, ระบบ
        g = {}
        for x in xs:
            g.setdefault(x["m"], [])
            if x["name"] not in g[x["m"]]:
                g[x["m"]].append(x["name"])
        return "".join(f'<div class="s-xs" style="margin-top:2px"><b>{e(_V._lab(rec, m_))}</b> ← {e(", ".join(v))}</div>'
                       for m_, v in g.items())
    cmp_ = ""
    if d["agree"]:
        cmp_ += f'<div style="margin-top:6px" class="s-xs">เห็นด้วย ({len({x["name"] for x in d["agree"]})}): {e(", ".join(dict.fromkeys(x["name"] for x in d["agree"])))}</div>'
    if d["disagree"]:
        cmp_ += (f'<div style="margin-top:6px" class="s-xs">{"ระบบที่ยังเสนอไม้ (ไม่ใช้ตัดสิน)" if d["act"] == "skip" else "ไม่เห็นด้วย"}:</div>'
                 + grp(d["disagree"]))
    fw = ""
    if vst:
        F, cf = vst["fwd"], vst["clv_fwd"]
        st_ = {"pass": "ผ่านเกณฑ์", "fail": "ไม่ผ่านเกณฑ์"}.get(vst["verdict"], f'{F["n"]}/{_V.VERD_NEED} ไม้')
        fw = (f'<div class="s-xs s-mut" style="margin-top:6px">ผลจริงของบทสรุปตั้งแต่ {e(_V.VERD_FROM[:10])}: {e(st_)}'
              + (f' · {F["profit"]:+.1f} หน่วย' if F["n"] else "")
              + (f' · CLV {cf[1] * 100:+.2f}% ({cf[0]})' if cf[0] else "")
              + f' · ย้อนหลัง {vst["walk"]["n"]} ไม้ {vst["walk"]["profit"]:+.1f} (ดูดีเกินจริง)</div>')
    pp = ""
    try:                                             # โหมดไม้กระดาษ (gate.py · 19 ธ.ค. 2026): ยังไม่มีระบบผ่านเกณฑ์ราคาปิด
        import gate as _G
        pn = _G.paper_note()
        if pn and d["act"] != "skip":
            pc = "#f5b942" if pn[1] == "paper" else "#3ddc97"
            pp = (f'<div style="margin:2px 0 8px;padding:6px 10px;border-radius:8px;border:1px dashed {pc};color:{pc}" '
                  f'class="s-xs">{e(pn[0])}</div>')
    except Exception:  # noqa
        pp = ""
    return (f'<div style="margin:4px 0 12px;padding:12px 14px;border-radius:12px;border:1.5px solid {col};'
            f'text-align:left;font-size:.9rem;line-height:1.65">'
            f'<div style="font-size:.78rem;letter-spacing:.04em;opacity:.8">📌 บทสรุป (รวมทุกระบบและคำเตือนของคู่นี้)</div>'
            f'<div style="font-size:1.15rem;font-weight:800;margin:2px 0 6px"><span style="color:{col}">{act}</span>'
            f'{" · " + what if what else ""}</div>{pp}{body}{cmp_}{fw}</div>')


def review_card(rec):
    """ทบทวนนัดที่จบแล้ว (review.py): ตัดสินใจดีไหม (ราคาปิด) แยกจากผลออกมาดีไหม (โชค) + สกอร์จริงเทียบที่ตลาดคาด"""
    try:
        import review as _RV
        x = _RV.review(rec)
    except Exception:  # noqa
        return ""
    if not x:
        return ""
    qk = x.get("q")
    nm, why = (_RV.QUAD.get(qk) or _RV.SKIPQ.get(qk) or ("", ""))
    col = {"good_win": "#3ddc97", "good_loss": "#3ddc97", "bad_win": "#f5b942", "bad_loss": "#ff6b6b",
           "skip_right": "#3ddc97", "skip_miss": "#f5b942"}.get(qk, "#a9b4c4")
    rw = lambda r: q.result_word(r) if r is not None else "-"
    cl = lambda v: f"{v * 100:+.1f}%" if v is not None else "ไม่มี"
    if x.get("m"):
        head = (f'ไม้บทสรุป <b>{e(x["label"])}</b> · ผล <b>{e(rw(x["r"]))}</b> · ราคาปิด {e(cl(x["clv"]))}')
    elif x.get("main_m"):
        head = f'บทสรุปให้ข้าม · ไม้ระบบหลัก {e(q.pick_label(None, rec["features"], x["main_m"])[1])} ผล {e(rw(x["r"]))} · ราคาปิด {e(cl(x["clv"]))}'
    else:
        head = "บทสรุปให้ข้าม · ระบบหลักก็ข้าม"
    body = (f'<div style="font-size:1.05rem;font-weight:800;color:{col}">{e(nm)}</div>'
            f'<div class="s-sm">{head}</div><div class="s-xs s-mut">{e(why)}</div>')
    if x.get("systems"):
        li = "".join(f'<div class="s-xs">{"✅" if (sy["r"] or 0) > 0 else "❌" if (sy["r"] or 0) < 0 else "➖"} {e(sy["name"])} → '
                     f'{e(q.pick_label(None, rec["features"], sy["m"])[1])} · ผล {e(rw(sy["r"]))} · ราคาปิด {e(cl(sy["clv"]))}</div>'
                     for sy in x["systems"])
        body += f'<div class="s-xs" style="margin-top:8px">ระบบที่เสนอไม้ในคู่นี้:</div>{li}'
    rs_ = x.get("resid")
    if rs_:
        body += (f'<div class="s-xs" style="margin-top:8px">สกอร์จริง {rs_["hg"]}-{rs_["ag"]} · ตลาดคาด {rs_["lh"]:.2f}-{rs_["la"]:.2f} '
                 f'→ ประตูรวม{"มากกว่า" if rs_["dt"] > 0 else "น้อยกว่า"}ที่คาด {abs(rs_["dt"]):.1f} ลูก · '
                 f'{e(rec["features"]["home"])} {"ทำได้ดีกว่า" if rs_["ds"] > 0 else "ทำได้แย่กว่า"}ที่คาด {abs(rs_["ds"]):.1f} ลูก</div>')
    if x.get("checks"):
        body += "".join(f'<div class="s-xs s-warn">⚠️ {e(c)}</div>' for c in x["checks"])
    return card("ทบทวนนัดนี้ · ตัดสินใจดีไหม (ราคาปิด) แยกจากผล (โชค)", body)


def _review_chapter(history, n):
    """บทเรียนนัดต่อนัด: จำนวนแต่ละแบบ + นัดล่าสุด + สกอร์จริงเทียบที่ตลาดคาด แยกกลุ่ม"""
    import review as _RV
    st = _RV.stats(history)
    cnt = st["count"]
    rows = ""
    for k, (nm, why) in list(_RV.QUAD.items()) + list(_RV.SKIPQ.items()):
        c = cnt.get(k) or {"walk": 0, "fwd": 0}
        rows += (f'<div class="s-kv"><span>{e(nm)} <span class="s-mut s-xs">{e(why)}</span></span>'
                 f'<b>{c["fwd"]} <span class="s-mut s-xs">(ย้อนหลัง {c["walk"]})</span></b></div>')
    k1 = card(f"การตัดสินใจของบทสรุป แยกตามราคาปิด · นับใหม่ตั้งแต่ {_RV.REV_FROM[:10]}", rows)
    li = ""
    for _, h, a, x in st["last"]:
        nm, _w = (_RV.QUAD.get(x.get("q")) or _RV.SKIPQ.get(x.get("q")) or ("", ""))
        sc = x.get("score") or ("", "")
        li += (f'<div class="s-kv"><span>{e(h)} {sc[0]}-{sc[1]} {e(a)}'
               + (f' <span class="s-mut s-xs">· {e(x.get("label") or "")}</span>' if x.get("label") else "")
               + f'</span><b class="s-xs">{e(nm)}</b></div>')
    k2 = card("นัดล่าสุด (นัดต่อนัด)", li or '<span class="s-mut">ยังไม่มี</span>', dl=.05)
    sg = ""
    for s_ in st["segs"][:14]:
        hi = max(abs(s_["zt"]), abs(s_["zs"])) >= _RV.BIAS_Z
        sg += (f'<div class="s-kv"><span>{e(s_["name"])} <span class="s-mut s-xs">{s_["n"]} นัด</span></span>'
               f'<b class="s-xs{" s-warn" if hi else ""}">ประตูรวม {s_["dt"]:+.2f} (z {s_["zt"]:+.1f}) · เจ้าบ้าน {s_["ds"]:+.2f} (z {s_["zs"]:+.1f})</b></div>')
    k3 = card("สกอร์จริงต่างจากที่ตลาดคาดเฉลี่ยกี่ลูก (แยกกลุ่ม · ลีกที่มี ≥ 20 นัด)",
              (sg or '<span class="s-mut">ยังไม่มี</span>')
              + f'<div class="s-xs s-mut" style="margin-top:6px">z น้อยกว่า ±{_RV.BIAS_Z:g} = ต่างจากโชคไม่ได้ (ตลาดคาดแม่น) · ใช้เป็นตัวชี้วัดในบทสรุปเท่านั้น</div>', dl=.1)
    lead = ("เรียนรู้ทีละนัดโดยแยก \"ตัดสินใจดีไหม\" (ราคาปิดเข้าข้างไม้ไหม · โชคปนน้อย) ออกจาก \"ผลออกมาดีไหม\" (โชคปนมาก) "
            "และดูว่าสกอร์จริงต่างจากที่ราคาตลาดคาดไว้ไปทางไหน · ดูอย่างเดียว ไม่เปลี่ยนไม้ของระบบใด")
    return chapter("st-review", n, f"บทที่ {n} · บทเรียนนัดต่อนัด", "ตัดสินใจดีไหม แยกจากโชค", lead, k1 + k2 + k3)


def _dpick_txt(rec, lb):
    """การ์ดวิเคราะห์: ตัดสินไม้ต่อไม้ (ระบบไหนเงื่อนไขครบ + EV ที่ราคาดีที่สุด)"""
    try:
        import dpick as _DP
        d = _DP.evaluate(rec)
        pk = d["pick"]
        if pk:
            head = (f'<br>🧭 ตัดสินไม้ต่อไม้: <b>{e(lb(pk["m"]))}</b> ที่ <b>{e(pk["book"])} @{pk["price"]:.2f}</b> '
                    f'(EV {pk["ev"]:+.1%}) · จาก {e(pk["sys"])}'
                    + (' · <span class="s-warn">⚠️ ไม่มีหลักฐาน value</span>' if pk["sys"] == _DP.NO_VALUE else ""))
        else:
            head = '<br>🧭 ตัดสินไม้ต่อไม้: <b>ข้าม</b> · ไม่มีระบบไหนเงื่อนไขครบ'
        p2 = d.get("pick2")
        head += ('<br>🧭 V2 (ไม่ใช้ระบบหลัก): ' + (f'<b>{e(lb(p2["m"]))}</b> ที่ <b>{e(p2["book"])} @{p2["price"]:.2f}</b> '
                                                   f'(EV {p2["ev"]:+.1%}) · จาก {e(p2["sys"])}' if p2 else '<b>ข้าม</b>'))
        items = []
        for r in d["rows"]:
            mk = "✅" if r["ok"] else "▫️"
            what = f' {lb(r["m"])}' if r["m"] else ""
            ev = f' EV {r["ev"]:+.1%}' if r["ok"] and r["ev"] is not None else ""
            items.append(f'{mk} {e(r["sys"])}{e(what)}{ev}: {e(r["why"])}')
        return head + '<br><span class="s-mut s-xs">' + "<br>".join(items) + '<br>ทดสอบ · ไม่เปลี่ยนไม้ของระบบใด</span>'
    except Exception:  # noqa
        return ""


def _regime_chapter(history, n):
    """บทตัวแยกสถานการณ์ราคา: 1 คู่ = 1 ช่อง = 1 ระบบ · ผลไปข้างหน้าแยกช่อง"""
    import regime as _G
    st = _G.stats(history)
    by, cnt = st["by"], st["count"]

    def line_(x, cl):
        if not x["n"]:
            return '<span class="s-mut">ยังไม่มีไม้ที่จบ</span>'
        return (f'<span class="{"s-up" if x["profit"] > 0 else "s-down" if x["profit"] < 0 else "s-mut"}">{x["n"]} ไม้ '
                f'{x["profit"]:+.2f} ({x["profit"] / x["n"]:+.1%})</span><span>z {x["z"]:+.2f}</span>'
                + (f'<span>CLV {cl[1] * 100:+.2f}% ({cl[0]})</span>' if cl[0] else ""))

    def vd(k):
        v, x = st["verdict"].get(k), by[k]["fwd"]
        return {"pass": ("ผ่านเกณฑ์", "ok"), "fail": ("ไม่ผ่าน", "off")}.get(v, (f'{x["n"]}/{_G.REG_NEED[k]} ไม้', "acc"))
    A = by["all"]
    va = vd("all")
    k = (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>รวมทุกช่องที่แทง · ผลจริงตั้งแต่ {e(_G.REG_FROM)} '
         f'(เกณฑ์: ครบ {_G.REG_NEED["all"]} ไม้ · กำไรบวก · CLV เฉลี่ยบวก)</span>{chip(va[0], va[1])}</div>'
         f'<div class="s-cmprow"><div class="pg"><i style="width:{min(A["fwd"]["n"] / _G.REG_NEED["all"], 1) * 100:.0f}%"></i></div>'
         f'<div class="nums">ใหม่: {line_(A["fwd"], A["clv_fwd"])}</div>'
         f'<div class="nums"><span class="s-mut">ย้อนหลัง:</span> {line_(A["walk"], A["clv_walk"])}</div></div></div>')
    rows = ""
    for i, (rk, (nm, sy, why)) in enumerate(_G.REGIMES.items()):
        c_ = cnt[rk]
        if rk in _G.BET:
            b = by[rk]
            v_ = vd(rk)
            body = (f'<div class="pg"><i style="width:{min(b["fwd"]["n"] / _G.REG_NEED[rk], 1) * 100:.0f}%"></i></div>'
                    f'<div class="nums">ใหม่: {line_(b["fwd"], b["clv_fwd"])}</div>'
                    f'<div class="nums"><span class="s-mut">ย้อนหลัง:</span> {line_(b["walk"], b["clv_walk"])}</div>')
            tag_ = chip(v_[0], v_[1])
        else:
            sh = [("ถ้าตามการไหล", "3_follow"), ("ถ้าใช้ระบบหลัก", "3_main")] if rk == "3" else [("ถ้าใช้ระบบหลัก", "5_main")]
            body = "".join(f'<div class="nums"><span class="s-mut">{e(t)} (ดูอย่างเดียว) ใหม่:</span> {line_(by[x]["fwd"], by[x]["clv_fwd"])}</div>'
                           f'<div class="nums"><span class="s-mut">{e(t)} ย้อนหลัง:</span> {line_(by[x]["walk"], by[x]["clv_walk"])}</div>'
                           for t, x in sh)
            tag_ = chip("ข้าม", "off")
        rows += (f'<div class="s-cmprow s-rv" style="--dl:{.04 * i:.2f}s;margin-top:10px"><div class="nm">'
                 f'<span><b>ช่อง {_G.NUM[rk]}</b> {e(nm)} → <b>{e(sy)}</b></span>{tag_}</div>'
                 f'<div class="s-xs s-mut" style="margin:2px 0 4px">{e(why)} · คู่ที่เข้าช่องนี้: ใหม่ {c_["fwd"]} · ย้อนหลัง {c_["walk"]}</div>'
                 f'{body}</div>')
    g1 = card("แต่ละช่อง (ช่องแรกที่เข้าเงื่อนไข ①→⑤ · ระบบกำหนดจากเหตุผล ไม่ใช่ผลงาน)", rows)
    ser = st["series"]
    if len(ser) >= 2:
        cs = _cum([x[2] for x in ser])[0]
        g1 += card("กำไรสะสมย้อนหลัง · ทุกช่องที่แทง (1 หน่วย ที่ราคาดีที่สุด)",
                   S.line_chart([("ตัวแยกช่อง", "#60a5fa", cs)], [f"{x[0]} · ช่อง {_G.NUM[x[1]]} · {c:+.2f}" for x, c in zip(ser, cs)],
                                ends=(ser[0][0][:10], ser[-1][0][:10])))
    g1 += card("หมายเหตุ", '<div class="s-note">74% ของคู่อยู่ช่อง ③ ที่ตลาดตั้งราคาถูกแล้ว จึงข้าม · ระบบหลัก/มิกซ์ไม่มีหลักฐาน value '
               'จึงไม่ได้เป็นระบบของช่องไหน · การจับคู่ช่อง ② ตั้งหลังเห็นข้อมูลย้อนหลัง ตัวเลขย้อนหลังจึงดูดีเกินจริง ตัดสินจากผลไปข้างหน้าเท่านั้น '
               f'· เกณฑ์ช่อง: ① {_G.REG_NEED["1"]} · ② {_G.REG_NEED["2"]} · ④ {_G.REG_NEED["4"]} ไม้ (กำไรบวก · CLV เฉลี่ยบวก)</div>')
    lead = "แต่ละคู่เข้าได้ช่องเดียวตามสถานการณ์ราคา และแต่ละช่องมีระบบเดียวที่เหตุผลตรงกับราคาแบบนั้น"
    return chapter("st-regime", n, f"บทที่ {n} · ตัวแยกสถานการณ์ราคา", "1 คู่ = 1 ช่อง = 1 ระบบ (ทดสอบ)", lead, k + g1)


def _rank_chapter(history, n):
    """บทจัดอันดับไม้: ผลไปข้างหน้าแยกชั้น A/B/C (เกณฑ์ตั้งก่อนเห็นผล)"""
    import rank as _R
    st = _R.stats(history)
    tone = {"A": "#3ddc97", "B": "#60a5fa", "C": "#f5b942"}

    def vd(t):
        v, x = st["verdict"][t], st["by"][t]["fwd"]
        return {"pass": ("ผ่านเกณฑ์", "ok"), "fail": ("ไม่ผ่าน", "off")}.get(v, (f'{x["n"]}/{_R.RANK_NEED[t]} ไม้', "acc"))
    rows = ""
    for i, t in enumerate("ABC"):
        b = st["by"][t]
        f_, w_, cf, cw = b["fwd"], b["walk"], b["clv_fwd"], b["clv_walk"]
        v_ = vd(t)
        fw_txt = (f'<span class="{"s-up" if f_["profit"] > 0 else "s-down" if f_["profit"] < 0 else "s-mut"}">ใหม่ {f_["n"]} ไม้ '
                  f'{f_["profit"]:+.2f} ({f_["profit"] / f_["n"]:+.1%})</span><span>z {f_["z"]:+.2f}</span>'
                  + (f'<span>CLV {cf[1] * 100:+.2f}% ({cf[0]})</span>' if cf[0] else '<span class="s-mut">ยังไม่มีราคาปิด</span>')
                  if f_["n"] else '<span class="s-mut">ยังไม่มีไม้ใหม่ที่จบ</span>')
        wk_txt = (f'<span class="s-mut">ย้อนหลัง {w_["n"]} ไม้ {w_["profit"]:+.1f} ({w_["profit"] / w_["n"]:+.1%})'
                  + (f' · CLV {cw[1] * 100:+.2f}% ({cw[0]})' if cw[0] else "") + '</span>') if w_["n"] else ""
        rows += (f'<div class="s-cmprow s-rv" style="--dl:{.05 * i:.2f}s;margin-top:10px">'
                 f'<div class="nm"><span><b style="color:{tone[t]}">ชั้น {t}</b> · {e(_R.TIERS[t])}</span>{chip(v_[0], v_[1])}</div>'
                 f'<div class="pg"><i style="width:{min(f_["n"] / _R.RANK_NEED[t], 1) * 100:.0f}%;background:{tone[t]}"></i></div>'
                 f'<div class="nums">{fw_txt}</div><div class="nums">{wk_txt}</div></div>')
    od = st["order"]
    od_txt = ("ยังวัดไม่ได้ (ต้องมีไม้ใหม่ครบทุกชั้น)" if od is None else
              "ลำดับถูก: ROI ไปข้างหน้า A ≥ B ≥ C" if od else "ลำดับยังไม่ตรง: ROI ไปข้างหน้าไม่ได้เรียง A ≥ B ≥ C")
    k = (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>ผลไปข้างหน้าแยกชั้น ตั้งแต่ {e(_R.RANK_FROM)} '
         f'(เกณฑ์: A ครบ {_R.RANK_NEED["A"]} ไม้ · B/C ครบ {_R.RANK_NEED["B"]} ไม้ · กำไรบวก · CLV เฉลี่ยบวก)</span></div>'
         f'{rows}<div class="s-note" style="margin-top:10px">{e(od_txt)} · ข้ามใหม่ {st["skip"]["fwd"]} คู่ (ย้อนหลัง {st["skip"]["walk"]})</div></div>')
    ch = ""
    ev_ = sorted((x[0], t, x[1]) for t in "ABC" for x in st["series"][t])     # เส้นเวลาเดียวกันทุกชั้น
    if len(ev_) >= 2:
        run, cols = {t: 0.0 for t in "ABC"}, {t: [] for t in "ABC"}
        for _, t, v in ev_:
            run[t] += v
            for u in "ABC":
                cols[u].append(round(run[u], 2))
        lines = [(f"ชั้น {t}", tone[t], cols[t]) for t in "ABC" if st["series"][t]]
        ch = card("กำไรสะสมแยกชั้นตามเวลา (1 หน่วย ที่ราคาดีที่สุด)",
                  S.line_chart(lines, [x[0] for x in ev_], ends=(ev_[0][0][:10], ev_[-1][0][:10])))
    def sub_rows(t):
        sb = ""
        for d_, dn, ks in _R.SUB_DIMS[t]:
            sb += f'<div class="s-xs s-mut" style="margin-top:12px;font-weight:700">{e(dn)}</div>'
            for k_, kn in ks:
                x = (st.get("sub") or {}).get((t, d_, k_))
                if not x:
                    continue
                f_, w_, cf, cw = x["fwd"], x["walk"], x["clv_fwd"], x["clv_walk"]
                fw_txt = (f'<span class="{"s-up" if f_["profit"] > 0 else "s-down" if f_["profit"] < 0 else "s-mut"}">ใหม่ {f_["n"]} ไม้ '
                          f'{f_["profit"]:+.2f} ({f_["profit"] / f_["n"]:+.1%})</span>'
                          + (f'<span>CLV {cf[1] * 100:+.2f}% ({cf[0]})</span>' if cf[0] else "")
                          if f_["n"] else '<span class="s-mut">ใหม่ 0 ไม้</span>')
                wk_txt = (f'<span class="s-mut">ย้อนหลัง {w_["n"]} ไม้ {w_["profit"]:+.1f} ({w_["profit"] / w_["n"]:+.1%})'
                          + (f' · CLV {cw[1] * 100:+.2f}% ({cw[0]})' if cw[0] else "") + '</span>') if w_["n"] else '<span class="s-mut">ย้อนหลัง 0 ไม้</span>'
                sb += (f'<div class="s-cmprow" style="margin-top:6px"><div class="nm"><span>{e(kn)}</span>'
                       f'{chip(str(f_["n"]) + "/" + str(_R.SUB_NEED), "acc" if f_["n"] < _R.SUB_NEED else "ok")}</div>'
                       f'<div class="pg"><i style="width:{min(f_["n"] / _R.SUB_NEED, 1) * 100:.0f}%;background:{tone[t]}"></i></div>'
                       f'<div class="nums">{fw_txt}</div><div class="nums">{wk_txt}</div></div>')
        return sb
    sub_card = ""
    for t in "ABC":
        sub_card += card(f"ตัวนับย่อยในชั้น {t} (ดูอย่างเดียว · ไม่เปลี่ยนกติกาชั้น)", sub_rows(t)
                         + (f'<div class="s-note" style="margin-top:10px">ย้อนหลังพบสัญญาณหลังเห็นข้อมูล: ราคาหลุด CLV ติดลบมาก · '
                            f'ระบบหลักเห็นด้วยแล้วผลแย่ลง · ทีมต่อผลอ่อน · ตัดสินกลุ่มย่อยเมื่อมีไม้ใหม่ครบ {_R.SUB_NEED} ไม้ '
                            f'(ดูทั้งกำไรและ CLV)</div>' if t == "A" else
                            f'<div class="s-note" style="margin-top:10px">ตัดสินกลุ่มย่อยเมื่อมีไม้ใหม่ครบ {_R.SUB_NEED} ไม้ (ดูทั้งกำไรและ CLV)</div>'))
    note = card("ชั้นคืออะไร", '<div class="s-note"><b>A</b> = มีเจ้าราคาหลุด หรือเหตุผล ≥ 2 ข้อชี้ฝั่งเดียวกัน · <b>B</b> = เหตุผล 1 ข้อ '
                '(1X2 ไม่ยืนยัน / ระบบสวนต่อ) · <b>C</b> = มีแค่ระบบหลัก (กลุ่มเทียบ) · ไม่ใช้อัตราชนะ · '
                'กติกาชั้นตั้งหลังเห็นข้อมูลย้อนหลัง ตัวเลขย้อนหลังจึงดูดีเกินจริง ตัดสินจากผลไปข้างหน้าเท่านั้น</div>')
    lead = "แต่ละชั้นของการจัดอันดับทำได้จริงแค่ไหน เมื่อนับเฉพาะไม้ใหม่หลังตั้งเกณฑ์"
    return chapter("st-rank", n, f"บทที่ {n} · จัดอันดับไม้", "ผลไปข้างหน้าแยกชั้น", lead, k + ch + sub_card + note)


def _dpick_chapter(history, n):
    """บทตัดสินไม้ต่อไม้: เงื่อนไขตามตรรกะ + EV · วัดด้วย CLV และกำไรที่ราคาดีที่สุด"""
    import dpick as _DP
    st = _DP.stats(history)
    A = st["by"]["all"]
    fw = A["fwd"]

    def kp(t, x, cl=None):
        if not x["n"]:
            return f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v s-mut">–</div><div class="d">ยังไม่มีไม้ที่จบ</div></div>'
        c_ = "s-up" if x["profit"] >= 0 else "s-down"
        d = (f' · CLV {cl[1] * 100:+.2f}% ({cl[0]})' if cl and cl[0] else "")
        return (f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v {c_}">{num(x["profit"], 2, sign=True)}</div>'
                f'<div class="d">{x["n"]} ไม้ · {x["w"]}-{x["l"]} · ROI {x["profit"] / x["n"]:+.1%} · z {x["z"]:+.2f}{d}</div></div>')
    prog = min(fw["n"] / _DP.DP_NEED, 1.0)
    done = fw["n"] >= _DP.DP_NEED
    verdict = (("ผ่านเกณฑ์", "ok") if st["pass"] else ("ไม่ผ่าน", "off")) if done else (f'{fw["n"]}/{_DP.DP_NEED} ไม้', "acc")
    cf = A["clv_fwd"]
    cv = f"{cf[1] * 100:+.2f}%" if cf[0] else "–"
    ccls = "s-up" if (cf[1] or 0) > 0 else "s-down" if cf[1] else "s-mut"
    k = (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>ผลจริง "ตัดสินไม้ต่อไม้" ตั้งแต่ {e(_DP.DP_FROM[:10])} '
         f'(เกณฑ์: ครบ {_DP.DP_NEED} ไม้ · CLV เฉลี่ยบวก · กำไรบวก)</span>{chip(verdict[0], verdict[1])}</div>'
         f'<div class="s-cmprow"><div class="pg"><i style="width:{prog * 100:.0f}%"></i></div></div></div>'
         f'<div class="s-kpis">{kp("ผลจริง (ไปข้างหน้า)", fw, cf)}{kp("ย้อนหลังทั้งหมด", A["walk"], A["clv_walk"])}'
         f'<div class="s-kpi"><div class="t">CLV ไปข้างหน้า (ตัวตรวจหลัก)</div><div class="v {ccls}">{cv}</div>'
         f'<div class="d">{cf[0]} ไม้ที่มีราคาปิด' + (f' · t {cf[2]:+.2f}' if cf[2] is not None else "") + '</div></div>'
         f'<div class="s-kpi"><div class="t">ข้าม (ไม่มีระบบไหนเงื่อนไขครบ)</div><div class="v">{st["skip_fwd"]}</div>'
         f'<div class="d">ย้อนหลัง {st["skip_walk"]} คู่</div></div></div>')
    rows = ""
    for i, sy in enumerate(_DP.SOURCES):
        b = st["by"][sy]
        w_, f_, cw = b["walk"], b["fwd"], b["clv_walk"]
        nums = []
        if w_["n"]:
            c_ = "s-up" if w_["profit"] > 0 else "s-down" if w_["profit"] < 0 else "s-mut"
            nums.append(f'<span>ย้อนหลัง {w_["n"]} ไม้</span><span class="{c_}">{w_["profit"]:+.1f} ({w_["profit"] / w_["n"]:+.1%})</span>'
                        f'<span>z {w_["z"]:+.2f}</span>' + (f'<span>CLV {cw[1] * 100:+.2f}% ({cw[0]})</span>' if cw[0] else ""))
        if f_["n"]:
            nums.append(f'<span>ใหม่ {f_["n"]} ไม้ {f_["profit"]:+.1f}</span>')
        body_ = "".join(nums) or '<span class="s-mut">ยังไม่มี</span>'
        rows += (f'<div class="s-cmprow s-rv" style="--dl:{.04 * i:.2f}s;margin-top:8px"><div class="nm"><span>{e(sy)}</span>'
                 f'{chip(str(w_["n"]) + " ไม้", "off")}</div><div class="nums">{body_}</div></div>')
    g1 = card("ไม้มาจากระบบไหน (เงื่อนไขครบ + EV สูงสุด)", rows
              + '<div class="s-note" style="margin-top:8px">แยกไว้ดูว่าตรรกะของระบบไหนใช้ได้จริง · ตัดสินด้วย CLV ระยะยาว ไม่ใช่อัตราชนะ</div>')
    ser = st["series"]
    if len(ser) >= 2:
        cs = _cum([x[1] for x in ser])[0]
        g1 += card("กำไรสะสมย้อนหลัง · ตัดสินไม้ต่อไม้ (1 หน่วย ที่ราคาดีที่สุด)",
                   S.line_chart([("ไม้ต่อไม้", "#60a5fa", cs)], [f"{x[0]} · {c:+.2f}" for x, c in zip(ser, cs)],
                                ends=(ser[0][0][:10], ser[-1][0][:10])))
    V = st["by"]["v2"]
    f2, c2 = V["fwd"], V["clv_fwd"]
    d2 = f2["n"] >= _DP.DP_NEED
    vd2 = (("ผ่านเกณฑ์", "ok") if st["pass2"] else ("ไม่ผ่าน", "off")) if d2 else (f'{f2["n"]}/{_DP.DP_NEED} ไม้', "acc")
    cv2 = f"{c2[1] * 100:+.2f}%" if c2[0] else "–"
    cc2 = "s-up" if (c2[1] or 0) > 0 else "s-down" if c2[1] else "s-mut"
    g1 += (f'<div class="s-card s-rv" style="margin:12px 0"><div class="s-h"><span>V2 · ไม่ใช้ระบบหลัก · ผลจริงตั้งแต่ {e(_DP.DP2_FROM[:16])} '
           f'(เกณฑ์เดียวกัน)</span>{chip(vd2[0], vd2[1])}</div>'
           f'<div class="s-cmprow"><div class="pg"><i style="width:{min(f2["n"] / _DP.DP_NEED, 1) * 100:.0f}%"></i></div></div>'
           f'<div class="s-note" style="margin-top:8px">ระบบหลักไม่ได้เสนอไม้ เพราะไม้จากระบบหลักไม่มีหลักฐาน value แม้เงินไหลเข้า · '
           f'คิดหลังเห็นผลย้อนหลัง ตัวเลขย้อนหลังจึงดูดีเกินจริง ตัดสินจากผลไปข้างหน้าเท่านั้น</div></div>'
           f'<div class="s-kpis">{kp("V2 ผลจริง (ไปข้างหน้า)", f2, c2)}{kp("V2 ย้อนหลังทั้งหมด", V["walk"], V["clv_walk"])}'
           f'<div class="s-kpi"><div class="t">V2 CLV ไปข้างหน้า</div><div class="v {cc2}">{cv2}</div>'
           f'<div class="d">{c2[0]} ไม้ที่มีราคาปิด' + (f' · t {c2[2]:+.2f}' if c2[2] is not None else "") + '</div></div></div>')
    s2 = st.get("series2") or []
    if len(s2) >= 2:
        cs2 = _cum([x[1] for x in s2])[0]
        g1 += card("กำไรสะสมย้อนหลัง · V2 ไม่ใช้ระบบหลัก (1 หน่วย ที่ราคาดีที่สุด)",
                   S.line_chart([("V2", "#3ddc97", cs2)], [f"{x[0]} · {c:+.2f}" for x, c in zip(s2, cs2)],
                                ends=(s2[0][0][:10], s2[-1][0][:10])))
    g2 = card("เงื่อนไขของแต่ละระบบ (ตรรกะ ไม่ใช่ผลงาน)",
              '<div class="s-note"><b>ตัวจับราคาหลุด</b> = เจ้าให้ราคาดีกว่าราคากลาง (ไม่ใช่ราคาค้าง) · '
              '<b>1X2 ไม่ยืนยัน</b> = แฮนดิแคปขยับโดยไม่มี 1X2 รองรับ → ทีมรอง · '
              '<b>ระบบสวนต่อ</b> = ระบบหลักเลือกทีมต่อที่ไม่มีข่าวรองรับ → ทีมรอง (ใช้ไม่ได้เมื่อการไหลเข้าทีมต่อมีข่าว) · '
              '<b>ระบบหลัก</b> = ใช้ได้เมื่อไม่สวนการไหลที่มีข่าว และไม่ได้เลือกทีมต่อแบบไม่มีข่าวรองรับ · '
              'ระบบที่เลือกจากผลงานในอดีต (มิกซ์ · มิกซ์ V2 · ตัดสินใจสุดท้าย) ไม่ได้เสนอไม้ · '
              'จากไม้ที่เงื่อนไขครบ เลือก EV สูงสุดที่ราคาดีที่สุด · ไม่มีระบบไหนครบ = ข้าม · ไม่เปลี่ยนไม้ของระบบใด</div>', dl=.1)
    lead = ("ตัดสินแต่ละคู่ด้วยเหตุผลของแต่ละระบบ ไม่ใช้อัตราชนะในอดีต · "
            "ระบบที่เงื่อนไขตามตรรกะครบในคู่นั้นจึงเสนอไม้ได้ แล้วเลือกไม้ที่ EV ดีที่สุดที่ราคาดีที่สุด · วัดคุณภาพด้วย CLV")
    return chapter("st-dpick", n, f"บทที่ {n} · ตัดสินไม้ต่อไม้", "เหตุผล + ราคา (ทดสอบ)", lead, k + g1 + g2)


def _flowsrc_chapter(history, n):
    """บทที่มาของการไหล: ตัวนับ 1X2 ไม่ยืนยัน -> รอง (ผลจริงไปข้างหน้า + ย้อนหลัง + CLV)"""
    import flowsrc as _FS
    st = _FS.stats(history)
    fw = st["fwd"]

    def kp(t, x, cl=None):
        d = (f' · CLV {cl[1] * 100:+.2f}% ({cl[0]})' if cl and cl[0] else "")
        if not x["n"]:
            return f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v s-mut">–</div><div class="d">ยังไม่มีไม้ที่จบ</div></div>'
        c_ = "s-up" if x["profit"] >= 0 else "s-down"
        return (f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v {c_}">{num(x["profit"], 2, sign=True)}</div>'
                f'<div class="d">{x["n"]} ไม้ · {x["w"]}-{x["l"]} · ROI {x["profit"] / x["n"]:+.1%} · z {x["z"]:+.2f}{d}</div></div>')
    prog = min(fw["n"] / _FS.FS_NEED, 1.0)
    done = fw["n"] >= _FS.FS_NEED
    verdict = (("ผ่านเกณฑ์", "ok") if st["pass"] else ("ไม่ผ่าน", "off")) if done else (f'{fw["n"]}/{_FS.FS_NEED} ไม้', "acc")
    k = (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>ผลจริง "1X2 ไม่ยืนยัน → รอง" ตั้งแต่ {e(_FS.FS_FROM[:10])} '
         f'(เกณฑ์: ครบ {_FS.FS_NEED} ไม้ · กำไรบวก · z ≥ {_FS.FS_Z:g})</span>{chip(verdict[0], verdict[1])}</div>'
         f'<div class="s-cmprow"><div class="pg"><i style="width:{prog * 100:.0f}%"></i></div></div></div>'
         f'<div class="s-kpis">{kp("ผลจริง (ไปข้างหน้า)", fw, st["clv_fwd"])}{kp("ย้อนหลังทั้งหมด", st["walk"], st["clv_walk"])}'
         f'{kp("ย้อนหลัง · ครึ่งแรก", st["h1"])}{kp("ย้อนหลัง · ครึ่งหลัง", st["h2"])}</div>')
    ser = st["series"]
    g1 = ""
    if len(ser) >= 2:
        cs = _cum([x[1] for x in ser])[0]
        g1 = card("กำไรสะสมย้อนหลัง · 1X2 ไม่ยืนยัน → รอง (1 หน่วย ที่ราคากลางตอนวิเคราะห์)",
                  S.line_chart([("1X2 ไม่ยืนยัน", "#14b8a6", cs)], [f"{x[0]} · {c:+.2f}" for x, c in zip(ser, cs)],
                               ends=(ser[0][0][:10], ser[-1][0][:10])))
    g1 += _flowsrc_grid(st, _FS)
    g2 = card("วิธีแยก และข้อควรรู้",
              '<div class="s-note"><b>🟢 1X2 ขยับตาม</b> = แฮนดิแคปกับ 1X2 ขยับทางเดียวกัน น่าจะมีข้อมูลจริง (ข่าว ตัวเจ็บ เงินมืออาชีพ) · '
              'ย้อนหลังแทงตามหรือสวนก็แค่เสียค่าต๋ง เพราะราคาย่อยข่าวไปแล้ว · '
              '<b>🟡 1X2 นิ่งหรือสวน</b> = แฮนดิแคปขยับโดยไม่มี 1X2 รองรับ (เงินเฉพาะตลาดแฮนดิแคป หรือมหาชน) · ทีมรองชนะทั้งสองทิศ · '
              'บนการ์ดยังบอกจำนวนเจ้าที่ขยับทางเดียวกัน (ราคารายเจ้า เก็บตั้งแต่ 14 ธ.ค.) และราคาค้างจากตัวจับราคาหลุด · '
              'แบบนี้เลือกหลังเห็นตารางย้อนหลัง 12 ช่อง จึงต้องพิสูจน์ด้วยผลจริงไปข้างหน้า · ไม่เปลี่ยนไม้ของระบบใด</div>', dl=.1)
    lead = ("แยกว่าราคาที่ไหลมีข้อมูลจริงรองรับไหม ด้วยการดูว่า 1X2 ขยับตามแฮนดิแคปหรือไม่ · "
            "ถ้า 1X2 ไม่ยืนยัน ตัวนับแทงทีมรอง 1 หน่วยที่ราคาตอนวิเคราะห์")
    return chapter("st-flowsrc", n, f"บทที่ {n} · ที่มาของการไหล", "1X2 ไม่ยืนยัน → รอง (ทดสอบ)", lead, k + g1 + g2)


def _fs_cell(x, cl=None):
    if not x or not x["n"]:
        return '<td class="s-mut" style="text-align:right;padding:4px">–</td>'
    c_ = "s-up" if x["profit"] > 0 else "s-down" if x["profit"] < 0 else "s-mut"
    v = f'{x["profit"]:+.1f} ({x["profit"] / x["n"]:+.1%})'
    v = f"<b>{v}</b>" if x["n"] >= 30 and abs(x["z"]) >= 2 else v
    sm = lambda t: f'<br><span class="s-mut" style="font-size:.78em">{t}</span>'
    cl_ = sm(f"CLV {cl[1] * 100:+.2f}% ({cl[0]})") if cl and cl[0] else ""
    return (f'<td style="text-align:right;white-space:nowrap;padding:4px"><span class="{c_}">{v}</span>'
            + sm(f'{x["n"]} ไม้ · z {x["z"]:+.2f}') + cl_ + '</td>')


def _fs_sub_cell(c):
    x, f = c["walk"], c["fwd"]
    if not x["n"] and not f["n"]:
        return '<td class="s-mut" style="text-align:right;padding:4px">–</td>'
    sm = lambda t: f'<br><span class="s-mut" style="font-size:.78em">{t}</span>'
    c_ = "s-up" if x["profit"] > 0 else "s-down" if x["profit"] < 0 else "s-mut"
    v = f'{x["profit"]:+.1f} ({x["profit"] / x["n"]:+.1%})'
    v = f"<b>{v}</b>" if x["n"] >= 30 and abs(x["z"]) >= 2 else v
    fw = sm(f'ใหม่ {f["n"]} · {f["profit"]:+.1f} ({f["profit"] / f["n"]:+.0%})') if f["n"] else ""
    return (f'<td style="text-align:right;white-space:nowrap;padding:4px"><span class="{c_}">{v}</span>'
            + sm(f'{x["n"]} ไม้ · z {x["z"]:+.2f}') + fw + '</td>')


def _flowsrc_sub(st, fs_mod):
    """หมวดย่อย: สถานะ 1X2 -> ทิศที่ไหล -> ความแรง · แทงตามการไหล เทียบ แทงสวน (ดูอย่างเดียว)"""
    U = st.get("sub") or {}
    if not U:
        return ""
    emo = {"1X2 เห็นด้วย": "🟢", "1X2 นิ่ง": "🟡", "1X2 สวน": "🟡"}
    body = ""

    def row(key, label, lvl):
        c = U.get(key)
        if not c:
            return ""
        n_ = max(c["follow"]["walk"]["n"], c["fade"]["walk"]["n"])
        style = ("border-top:1px solid rgba(127,127,127,.35)", "border-top:1px solid rgba(127,127,127,.18)",
                 "border-top:1px solid rgba(127,127,127,.08)")[lvl]
        lab = f"<b>{e(label)}</b>" if lvl == 0 else e(label) if lvl == 1 else f'<span class="s-mut">{e(label)}</span>'
        return (f'<tr style="{style}"><td style="padding:5px 4px 5px {4 + 12 * lvl}px">{lab}'
                f'<br><span class="s-mut" style="font-size:.78em">{n_} คู่</span></td>'
                + _fs_sub_cell(c["follow"]) + _fs_sub_cell(c["fade"]) + '</tr>')
    for x in fs_mod.SUB_X12:
        body += row((x, None, None), f"{emo.get(x, '')} {x}", 0)
        for sd in fs_mod.SUB_SIDES:
            body += row((x, sd, None), f"ไหลเข้า{sd}", 1)
            for bd in fs_mod.SUB_BANDS:
                body += row((x, sd, bd), bd, 2)
    body += row(("ไม่ขยับ", None, None), "แฮนดิแคปไม่ขยับ (ซ้าย = ทีมต่อ · ขวา = ทีมรอง)", 0)
    tbl = (f'<table style="width:100%;border-collapse:collapse;font-size:.82em">'
           f'<tr><th style="text-align:left;padding:4px">หมวด</th><th style="text-align:right;padding:4px">แทงตาม<br>การไหล</th>'
           f'<th style="text-align:right;padding:4px">แทงสวน<br>การไหล</th></tr>{body}</table>'
           '<div class="s-note" style="margin-top:6px">ผลย้อนหลังทั้งหมด (1 หน่วยที่ราคากลางตอนวิเคราะห์) · วงเล็บ = ROI (กำไรต่อเงินที่แทง) · “ใหม่” = ผลจริงตั้งแต่ '
           f'{e(fs_mod.FS_FROM[:10])} · ไหลเข้าต่อ: ตาม = ทีมต่อ สวน = ทีมรอง · ไหลเข้ารอง: ตาม = ทีมรอง สวน = ทีมต่อ · '
           'ความแรงจากแผนที่สถานะราคา · ตัวหนา = ≥ 30 ไม้ และ |z| ≥ 2 · ยิ่งแยกย่อย ช่องยิ่งเล็ก ผลยิ่งแกว่งเพราะโชค '
           '(ดูอย่างเดียว ไม่มีเกณฑ์ผ่าน)</div>')
    return card("แยกย่อย: สถานะ 1X2 → ทิศที่ไหล → ความแรง", tbl, dl=.05)


def _flowsrc_grid(st, fs_mod):
    """ตารางเก็บสถิติทุกกลุ่ม × ทุกทางแทง (ดูอย่างเดียว) + กราฟเทียบกลุ่มหลัก"""
    G = st.get("grid") or {}
    if not G:
        return ""
    body = ""
    for g, gl in fs_mod.GRID_GROUPS:
        cells = [(b, bl, G.get((g, b))) for b, bl in fs_mod.GRID_BETS]
        cells = [c for c in cells if c[2] and (c[2]["walk"]["n"] or c[2]["fwd"]["n"])]
        if cells:
            body += (f'<tr style="border-top:1px solid rgba(127,127,127,.35)"><td colspan="3" style="padding:8px 4px 2px">'
                     f'<b>{e(gl)}</b></td></tr>')
        for b, bl, c in cells:
            main = " ★" if (g, b) == ("unbacked", "dog") else ""
            body += (f'<tr style="border-top:1px solid rgba(127,127,127,.12)"><td style="padding:4px 4px" class="s-mut">{e(bl)}{main}</td>'
                     + _fs_cell(c["fwd"], c["clv_fwd"]) + _fs_cell(c["walk"], c["clv_walk"]) + '</tr>')
    tbl = (f'<table style="width:100%;border-collapse:collapse;font-size:.82em">'
           f'<tr><th style="text-align:left;padding:4px">แทง</th>'
           f'<th style="text-align:right;padding:4px">ผลจริง<br><span class="s-mut" style="font-weight:400">ตั้งแต่ {e(fs_mod.FS_FROM[5:10])}</span></th>'
           f'<th style="text-align:right;padding:4px">ย้อนหลัง<br><span class="s-mut" style="font-weight:400">ทั้งหมด</span></th></tr>{body}</table>'
           '<div class="s-note" style="margin-top:6px">แทง 1 หน่วยที่ราคากลางตอนวิเคราะห์ · วงเล็บ = ROI · z เทียบคนแทงสุ่ม (หักค่าต๋งแล้ว) · '
           'ตัวหนา = ≥ 30 ไม้ และ |z| ≥ 2 · ★ = ตัวนับหลักที่มีเกณฑ์ · ช่องอื่นเก็บไว้ดูอย่างเดียว ไม่มีเกณฑ์ผ่าน '
           '(ดูหลายช่องพร้อมกัน บางช่องจะดูดีหรือแย่เพราะโชคได้)</div>')
    out = card("เก็บสถิติทุกกลุ่ม × ทุกทางแทง", tbl, dl=.05)
    out += _flowsrc_sub(st, fs_mod)
    gs = st.get("gseries") or {}
    spec = [(("unbacked", "dog"), "🟡 → รอง", "#14b8a6"), (("news", "follow"), "🟢 → ตามการไหล", "#3ddc97"),
            (("news", "fade"), "🟢 → สวนการไหล", "#f87171"), (("nomove", "dog"), "ไม่ขยับ → รอง", "#8b96a8")]
    ev = sorted((t, i, p_) for i, (k, _, _) in enumerate(spec) for t, p_ in gs.get(k, []))
    if len(ev) >= 2:
        cum, cols, labs = [0.0] * len(spec), [[] for _ in spec], []
        for t, i, p_ in ev:
            cum[i] += p_
            for j in range(len(spec)):
                cols[j].append(round(cum[j], 2))
            labs.append(t)
        out += card("กำไรสะสมย้อนหลัง · เทียบกลุ่ม (1 หน่วย ที่ราคากลางตอนวิเคราะห์)",
                    S.line_chart([(nm, col, cols[j]) for j, (_, nm, col) in enumerate(spec)], labs,
                                 ends=(labs[0][:10], labs[-1][:10])))
    return out


def _outlier_txt(rec, lb):
    """บรรทัดเทียบบนการ์ดวิเคราะห์: ตัวจับราคาหลุด (🎯 ราคาหลุด / ⏳ ราคาค้าง)"""
    try:
        import outlier as _OL
        d = _OL.detect(rec)
        if not d:
            return '<br>ตัวจับราคาหลุด: ไม่มีเจ้าไหนหลุดเกิน 2%'
        x = next((y for y in d if not y["stale"]), None) or d[0]
        more = f' · หลุดอีก {len(d) - 1} ฝั่ง' if len(d) > 1 else ""
        warn = " · ⚠️ หลุดเกิน 6% น่าจะอ่านผิด ตรวจกับรูป" if x["suspect"] else ""
        bm = x.get("book_move")
        bmt = (f' · เจ้านี้ เปิด @{bm[0]:.2f} → ตอนนี้ @{bm[1]:.2f}' if bm and bm[0] is not None and bm[1] is not None else "")
        head = ('⏳ ราคาค้าง' if x["stale"] else '🎯 ราคาหลุด')
        why = ('ราคากลางกำลังเลื่อนหนีฝั่งนี้ แต่เจ้านี้ยังไม่ขยับตาม · ไม่นับเป็นไม้' if x["stale"] else
               ('ราคากลางเลื่อนเข้าฝั่งนี้' if x["flow"] == "ตรง" else 'ราคากลางนิ่ง' if x["flow"] == "ไม่ขยับ" else 'ไม่มีราคาเปิดให้เทียบ')
               + ' · นับเป็นไม้ทดสอบ ยังไม่ใช่สัญญาณให้แทง')
        return (f'<br>{head}: <b>{e(lb(x["m"]))}</b> ที่ <b>{e(x["book"])} @{x["price"]:.2f}</b> (ราคากลาง @{x["median"]:.2f}) '
                f'คุ้มกว่าราคายุติธรรม <b>{x["ev_best"]:+.1%}</b>{bmt}{more}{warn}'
                f'<br><span class="s-mut s-xs">{e(why)}</span>')
    except Exception:  # noqa
        return ""


def _outlier_chapter(history, n):
    """บทตัวจับราคาหลุด: ผลจริงไปข้างหน้า + ย้อนหลัง แยกราคาหลุด/ราคาค้าง + CLV เทียบราคาปิดกลาง"""
    import outlier as _OL
    st = _OL.stats(history)
    fw = st["fwd"]

    def kp(t, x, cl, cn):
        d = f' · CLV {cl * 100:+.2f}% ({cn})' if cl is not None else " · CLV ยังไม่มี"
        if not x["n"]:
            return f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v s-mut">–</div><div class="d">ยังไม่มีไม้ที่จบ</div></div>'
        c_ = "s-up" if x["profit"] >= 0 else "s-down"
        return (f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v {c_}">{num(x["profit"], 2, sign=True)}</div>'
                f'<div class="d">{x["n"]} ไม้ · {x["w"]}-{x["l"]} · ROI {x["profit"] / x["n"]:+.1%} · z {x["z"]:+.2f}{d}</div></div>')
    prog = min(fw["n"] / _OL.OUT_NEED, 1.0)
    done = fw["n"] >= _OL.OUT_NEED
    verdict = (("ผ่านเกณฑ์", "ok") if st["pass"] else ("ไม่ผ่าน", "off")) if done else (f'{fw["n"]}/{_OL.OUT_NEED} ไม้', "acc")
    k = (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>ผลจริง 🎯 ราคาหลุด ตั้งแต่ {e(_OL.OUT_FROM[:10])} '
         f'(เกณฑ์: ครบ {_OL.OUT_NEED} ไม้ · กำไรบวก · z ≥ {_OL.OUT_Z:g})</span>{chip(verdict[0], verdict[1])}</div>'
         f'<div class="s-cmprow"><div class="pg"><i style="width:{prog * 100:.0f}%"></i></div></div></div>'
         f'<div class="s-kpis">{kp("ผลจริง · 🎯 ราคาหลุด", fw, st["fwd_clv"], st["fwd_clv_n"])}'
         f'{kp("ผลจริง · ⏳ ราคาค้าง (ไม่นับ)", st["stale_fwd"], st["stale_fwd_clv"], st["stale_fwd_clv_n"])}'
         f'{kp("ย้อนหลัง · 🎯 ราคาหลุด", st["walk"], st["walk_clv"], st["walk_clv_n"])}'
         f'{kp("ย้อนหลัง · ⏳ ราคาค้าง", st["stale"], st["stale_clv"], st["stale_clv_n"])}</div>')
    ser = st["series"]
    g1 = ""
    if len(ser) >= 2:
        cs = _cum([x[1] for x in ser])[0]
        g1 = card("กำไรสะสมย้อนหลัง · 🎯 ราคาหลุด (แทงฝั่งที่หลุดมากสุด 1 หน่วย ที่ราคาที่หลุด)",
                  S.line_chart([("ราคาหลุด", "#f59e0b", cs)], [f"{x[0]} · {c:+.2f}" for x, c in zip(ser, cs)],
                               ends=(ser[0][0][:10], ser[-1][0][:10])))
    g2 = card("วิธีแยก และข้อควรรู้",
              '<div class="s-note"><b>🎯 ราคาหลุด</b> = ราคากลางของทุกเจ้า (ราคาเปิด → ตอนวิเคราะห์) ไม่ได้เลื่อนหนีฝั่งนั้น แต่มีเจ้าหนึ่งให้ราคาสูงกว่า · '
              '<b>⏳ ราคาค้าง</b> = ราคากลางกำลังเลื่อนหนีฝั่งนั้น เจ้านั้นยังไม่ขยับตาม (ส่วนต่างมักหายไปเมื่อเจ้านั้นตามทัน) · '
              'ย้อนหลังกำไรเกือบทั้งหมดมาจาก 🎯 ส่วน ⏳ แทบเป็นศูนย์ แต่แยกหลังเห็นผล จึงต้องพิสูจน์ด้วยผลจริง · '
              '<b>CLV</b> = ผลตอบแทนคาดหมายที่ราคาที่หลุด เทียบราคาปิดกลางของทุกเจ้า (ตัดค่าต๋ง) · 0 = เสมอตลาด · '
              'นับเฉพาะคู่ที่ส่งรูปราคาปิดเห็นอย่างน้อย 3 เจ้าที่เรตเดียวกัน (ราคาปิดเจ้าเดียวมักเป็นเจ้าที่หลุดเองที่แก้ราคากลับ จึงไม่ใช้) · '
              'ตั้งแต่ 14 ธ.ค. ระบบเก็บราคารายเจ้าตอนวิเคราะห์ไว้ด้วย บนการ์ดจะเห็นว่าเจ้าที่หลุดขยับจากราคาเปิดหรือยัง</div>', dl=.1)
    lead = (f'ไม่ต้องทายผล: เทียบราคาทุกเจ้าในรูปกับราคากลาง (ตัดค่าต๋ง = ราคายุติธรรม) · เจ้าไหนให้ฝั่งใดคุ้มกว่า ≥ {_OL.OUT_TH:.0%} = หลุด · '
            'แยกเป็น 🎯 ราคาหลุด (นับเป็นไม้) กับ ⏳ ราคาค้าง (ไม่นับ) ด้วยทิศของราคากลาง · แทงฝั่งที่หลุดมากสุด 1 หน่วยที่ราคานั้น · '
            f'หลุด ≥ {_OL.OUT_SUSPECT:.0%} เตือนว่าอาจอ่านผิด · เกณฑ์ 2% เดียวกับกฎ L094 ในห้องทดลอง')
    return chapter("st-outlier", n, f"บทที่ {n} · ตัวจับราคาหลุด", "เจ้าที่ราคาหลุดจากตลาด (ทดสอบ)", lead, k + g1 + g2)


def _mix2_chapter(history, n):
    """บทระบบมิกซ์ V2: ผลจริงไปข้างหน้า (เกณฑ์ 150 ไม้) + ย้อนหลังทุกคู่ เทียบมิกซ์/ระบบหลัก"""
    import mix2 as _M2
    st = _M2.stats(history)
    fw = st["fwd"]

    def kp(t, x, d=""):
        if not x["n"]:
            return f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v s-mut">–</div><div class="d">ยังไม่มีไม้ที่จบ</div></div>'
        c_ = "s-up" if x["profit"] >= 0 else "s-down"
        return (f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v {c_}">{num(x["profit"], 2, sign=True)}</div>'
                f'<div class="d">{x["n"]} ไม้ · {x["w"]}-{x["l"]} · ROI {x["profit"] / x["n"]:+.1%} · z {x["z"]:+.2f}{d}</div></div>')
    prog = min(fw["n"] / _M2.MIX2_NEED, 1.0)
    done = fw["n"] >= _M2.MIX2_NEED
    verdict = (("ผ่านเกณฑ์", "ok") if st["pass"] else ("ไม่ผ่าน", "off")) if done else (f'{fw["n"]}/{_M2.MIX2_NEED} ไม้', "acc")
    k = (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>ผลจริงตั้งแต่ {e(_M2.MIX2_FROM[:10])} '
         f'(เกณฑ์: ครบ {_M2.MIX2_NEED} ไม้ · กำไรบวก · z ≥ {_M2.MIX2_Z:g} ที่ราคาดีสุด)</span>{chip(verdict[0], verdict[1])}</div>'
         f'<div class="s-cmprow"><div class="pg"><i style="width:{prog * 100:.0f}%"></i></div></div></div>'
         f'<div class="s-kpis">{kp("ผลจริง @ราคาดีสุด", fw)}{kp("ผลจริง @ราคากลาง", st["fwd_med"])}</div>')
    ser = st["series"]
    if len(ser) >= 2:
        cs = [_cum([x[i] for x in ser])[0] for i in (1, 2, 3)]
        st_ = max(1, len(ser) // 300)                   # ย่อเหลือ ~300 จุด (หน้าเบา) · เก็บจุดสุดท้ายเสมอ
        ix = list(range(0, len(ser), st_))
        if ix[-1] != len(ser) - 1:
            ix.append(len(ser) - 1)
        ser, cs = [ser[i] for i in ix], [[c[i] for i in ix] for c in cs]
        labs = [f"{x[0]} · V2 {a:+.2f} · มิกซ์ {b:+.2f} · หลัก {c:+.2f}" for x, a, b, c in zip(ser, *cs)]
        g1 = card("กำไรสะสมย้อนหลังทุกคู่ ที่ราคากลาง (ม่วง = มิกซ์ V2 · เขียว = มิกซ์ · เทา = ระบบหลัก)",
                  S.line_chart([("มิกซ์ V2", "#a78bfa", cs[0]), ("ระบบมิกซ์", "#3ddc97", cs[1]), ("ระบบหลัก", "#8b96a8", cs[2])],
                               labs, ends=(ser[0][0][:10], ser[-1][0][:10])))
    else:
        g1 = ""
    wk, wm = st["walk"], st["walk_med"]
    g2 = card("ทดสอบย้อนหลังทุกคู่",
              f'<div class="s-kpis">{kp("ราคาดีที่สุด", wk)}{kp("ราคากลาง", wm)}</div>'
              f'<div class="s-note">แบ่งเวลาเป็น 4 ช่วงเท่า ๆ กัน (ราคาดีสุด): ' + " / ".join(f"{x:+.1f}" for x in st["per"])
              + ' · <b>กติกานี้ตั้งหลังเห็นข้อมูลชุดนี้ ย้อนหลังจึงดูดีเกินจริง</b> และกำไรมาจากความเอนไปทางรอง/ต่ำเป็นหลัก · '
              'คู่ก่อน 1 ธ.ค. ไม่มีเสียงตัดสินใจสุดท้าย · ไม้มิกซ์ของคู่ก่อน 4 ธ.ค. ใช้แบบเดินตามเวลา (ไม่รู้อนาคต) · '
              f'ตัดสินจากผลจริง {_M2.MIX2_NEED} ไม้เท่านั้น</div>', dl=.1)
    lead = ('รวมข้อดีของแต่ละระบบด้วยกติกาตายตัว ไม่เรียนรู้หรือจูนตามผลล่าสุด · '
            '<b>4 เสียง</b>: ตัดสินใจสุดท้าย · ระบบมิกซ์ · ระบบสวนต่อ · เอนรอง/ต่ำ (ไม้ระบบหลัก ถ้าเป็นต่อ/สูงกลับเป็นฝั่งตรงข้าม) · '
            '<b>นับเฉพาะเสียงฝั่งรอง/ต่ำ</b> · ตลาดที่ได้มากสุดและ ≥ 2 เสียง → แทงที่ราคาดีที่สุด · เสียงเท่ากันหรือไม่ถึง 2 → ข้าม · '
            'ตัดข้อเสีย: ระบบหลักที่เลือกต่อ/สูงแล้วขาดทุนเหลือแค่ทิศ และมิกซ์ที่แกว่งตามผลล่าสุดเป็นแค่หนึ่งเสียง')
    return chapter("st-mix2", n, f"บทที่ {n} · ระบบมิกซ์ V2", "รวมข้อดีของทุกระบบ (ทดสอบ)", lead, k + g1 + g2)


def _clv_rel_chapter(history, n):
    """บทราคาไหล × ระบบ: ไม้ที่ราคาไหล (เปิด -> ปัจจุบัน) "ตรง/สวน" กับฝั่งที่แต่ละระบบเลือก ชนะกี่ %"""
    import blend as _BL
    res = _BL.clv_rel_stats(history)
    lab_ = {"ตรง": "✅ ราคาไหลเข้าฝั่งที่เลือก", "สวน": "⚠️ ราคาไหลออกจากฝั่งที่เลือก", "ไม่ขยับ": "ราคาแทบไม่ขยับ (< 0.5%)"}
    cards, i = "", 0
    for s_ in _BL.REL_SYS:
        x_ = res[s_]
        rows = ""
        for k_ in _BL.REL_KEYS:
            r_ = x_["rows"][k_]
            if r_["n"]:
                wr_ = r_["w"] / (r_["w"] + r_["l"]) if (r_["w"] + r_["l"]) else 0.0
                c_ = "s-up" if r_["profit"] > 0 else "s-down" if r_["profit"] < 0 else "s-mut"
                nums = (f'<span>{r_["n"]} ไม้</span><span>{r_["w"]}-{r_["d"]}-{r_["l"]}</span><span><b>ชนะ {wr_:.0%}</b></span>'
                        f'<span class="{c_}">{r_["profit"]:+.2f}</span><span>z {r_["z"]:+.2f}</span>')
            else:
                nums = '<span class="s-mut">ยังไม่มีไม้ที่จบ</span>'
            rows += (f'<div class="s-cmprow s-rv" style="--dl:{min(.03 * i, .4):.2f}s"><div class="nm"><span>{e(lab_[k_])}</span>'
                     f'{chip(str(min(r_["n"], 150)) + "/150", "ok" if r_["n"] >= 150 else "off")}</div>'
                     f'<div class="nums">{nums}</div><div class="pg"><i style="width:{min(r_["n"] / 150, 1) * 100:.0f}%"></i></div></div>')
            i += 1
        cv = (f'CLV อัตโนมัติเฉลี่ยของไม้ {x_["clv"] * 100:+.1f}% ({x_["clv_n"]} ไม้ · ราคาไม่ขยับ = 0)' if x_["clv"] is not None else "ยังไม่มีข้อมูล")
        cards += (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>{e(s_)}</span>'
                  f'{chip("ตั้งแต่ " + (x_["since"] or "-"), "acc")}</div>{rows}<div class="s-note">{e(cv)}</div></div>')
    lead = ('CLV อัตโนมัติจากรูปตอนวิเคราะห์: ราคาเปิด (แถวน้ำเงิน) → ราคาปัจจุบัน (แถวส้ม) ไหลเข้าหรือไหลออกจากฝั่งที่แต่ละระบบเลือก · '
            'บทนี้นับว่าแต่ละกรณีชนะจริงกี่ % (ชนะ-เสมอ-แพ้ · กำไรที่ราคาตอนวิเคราะห์ · z เทียบแทงสุ่ม) · ไม่ต้องกรอกราคาปิด จึงนับได้ทุกคู่ที่มีราคาเปิด · '
            'แต่ละระบบเทียบในตลาดของตัวเอง · ระบบหลักใช้การไหลของราคาเป็นส่วนหนึ่งของคะแนนอยู่แล้ว จึง “ตรง” บ่อยกว่าระบบอื่น · '
            'ควรมีกรณีละ 150 ไม้และ |z| ≥ 2 จึงพอเชื่อได้')
    return chapter("st-clvrel", n, f"บทที่ {n} · ราคาไหล × ระบบ", "CLV อัตโนมัติ (ราคาเปิด → ปัจจุบัน) ตรง/สวนกับแต่ละระบบ ชนะกี่ %", lead, cards)


def _sp3(sp):
    """CLV แยก 3 กลุ่ม -> "42% / 17% / 41%" (สี ขึ้น/กลาง/ลง)"""
    t = sum((sp or {}).values())
    if not t:
        return "–"
    return (f'<span class="s-up">{sp["better"] / t:.0%}</span> / <span class="s-mut">{sp["flat"] / t:.0%}</span> / '
            f'<span class="s-down">{sp["worse"] / t:.0%}</span>')


def _sys_clv_card(history):
    """CLV ตัดค่าต๋งแยกตามระบบ: 0 = เสมอตลาด · บวกต่อเนื่อง (z ≥ 2) = ได้ราคาดีกว่าตลาดจริง"""
    import clvgroup as _CG
    res = _CG.sys_clv(history)
    if not any(res[s_]["n"] for s_ in _CG.SYS_CLV):
        return ""
    rows = ""
    for i, s_ in enumerate(_CG.SYS_CLV):
        x = res[s_]
        if not x["n"]:
            nums = '<span class="s-mut">ยังไม่มีไม้ที่มีราคาปิด</span>'
            vd = ("ยังไม่มีข้อมูล", "off")
        else:
            c_ = "s-up" if x["mean"] > 0 else "s-down" if x["mean"] < 0 else "s-mut"
            rc = x["recent"]
            nums = (f'<span><b class="{c_}">{x["mean"] * 100:+.2f}%</b></span><span>{x["n"]} ไม้</span><span>z {x["z"]:+.2f}</span>'
                    f'<span>{_sp3(x["split"])}</span>'
                    + (f'<span class="s-mut">{x["recent_n"]} ไม้ล่าสุด {rc * 100:+.2f}%</span>' if x["n"] > x["recent_n"] else ""))
            vd = (("ดีกว่าตลาดจริง", "ok") if x["z"] >= 2 else ("แย่กว่าตลาดจริง", "off") if x["z"] <= -2 else
                  ("ยังน้อยเกินสรุป", "off") if x["n"] < 100 else ("เสมอตลาด", "acc"))
        rows += (f'<div class="s-cmprow s-rv" style="--dl:{min(.04 * i, .4):.2f}s"><div class="nm"><span>{e(s_)}</span>{chip(vd[0], vd[1])}</div>'
                 f'<div class="nums">{nums}</div></div>')
    return (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>CLV ตัดค่าต๋ง แยกตามระบบ</span></div>{rows}'
            '<div class="s-note">CLV ตัดค่าต๋ง = ราคาปิดไหลมาทางฝั่งที่ระบบเลือก (+) หรือไหลออก (−) หลังหักฐานค่าต๋งแล้ว · '
            '<b>0% = เสมอตลาด</b> (เลือกฝั่งได้แม่นพอ ๆ กับราคาปิด แต่ยังต้องจ่ายค่าต๋ง) · บวกต่อเนื่องจน z ≥ 2 = หลักฐานว่าได้ราคาดีกว่าตลาดจริง · '
            'ตัวเลขนี้แกว่งน้อยกว่ากำไรมาก จึงบอกฝีมือได้เร็วกว่ากราฟกำไร · สามช่อง = ดีกว่า / เท่ากัน / แย่กว่า (เกณฑ์ ±0.5%) · '
            'นับเฉพาะไม้ในตลาดเดียวกับระบบหลัก (มีราคาปิดแค่ตลาดนั้น) และไม่นับราคาปิดน่าสงสัย · '
            'ไม่รวม “ใช้ผลราคาปิด” และ “แบบจำลองสกอร์ล้วน” เพราะเลือกฝั่งหลังเห็นราคาปิดแล้ว · '
            'ตัวจับราคาหลุด: ผลตอบแทนคาดหมายที่ราคาที่หลุด เทียบราคาปิดกลางของทุกเจ้า (เฉพาะคู่ที่รูปราคาปิดเห็น ≥ 3 เจ้า)</div></div>')


def _clv_follow_chapter(history, n):
    """กำไรสะสมของการแทงตาม "ผลลัพธ์ตามเรต" ของคู่ในอดีตที่ตรงกัน 10 ช่อง (ไม่มีผลราคาปิด = ข้าม)"""
    import clvgroup as _CG
    its = _CG.follow_curve(history)

    def agg(xs):
        return {"n": len(xs), "w": sum(x["res"] > 0 for x in xs), "d": sum(x["res"] == 0 for x in xs),
                "l": sum(x["res"] < 0 for x in xs), "profit": sum(x["profit"] for x in xs)}

    def kp(t, a):
        if not a["n"]:
            return f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v s-mut">–</div><div class="d">ยังไม่มีไม้</div></div>'
        c_ = "s-up" if a["profit"] > 0 else "s-down" if a["profit"] < 0 else ""
        return (f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v {c_}">{num(a["profit"], 2, sign=True)}</div>'
                f'<div class="d">{a["n"]} ไม้ · {a["w"]}-{a["d"]}-{a["l"]} · ROI {a["profit"] / a["n"]:+.1%}</div></div>')
    k = f'<div class="s-kpis">{kp("ใช้ผลราคาปิด (ราคาตอนวิเคราะห์)", agg(its))}</div>'
    if len(its) >= 2:
        rt = 0.0
        s1, labs = [], []
        for x in its:
            rt += x["profit"]
            s1.append(rt)
            labs.append(f'{x["t"][:10]} {x["name"]} · แทง{x["side"]} ({x["pct"]:.0%} จาก {x["n"]} คู่) {x["profit"]:+.2f}')
        g = card("กำไรสะสม · ใช้ผลราคาปิด",
                 S.line_chart([("ใช้ผลราคาปิด", "#f59e0b", s1)], labs, ends=(its[0]["t"][:10], its[-1]["t"][:10])))
    else:
        g = card("กำไรสะสม", '<div class="s-empty">ข้อมูลยังไม่พอวาดกราฟ</div>')
    bk = [("1 คู่", lambda x: x["n"] == 1), ("2–4 คู่", lambda x: 2 <= x["n"] <= 4), ("5 คู่ขึ้นไป", lambda x: x["n"] >= 5)]
    g2 = card("แยกตามจำนวนคู่ในอดีตที่ใช้ตัดสิน", '<div class="s-kpis">' + "".join(kp(t, agg([x for x in its if fn(x)])) for t, fn in bk)
              + '</div><div class="s-note">กลุ่มที่มีคู่ในอดีตแค่ 1 คู่ คือแทงตามผลของคู่เดียว แกว่งตามดวงได้มาก</div>', dl=.1)
    fw = _CG.follow_fwd(its)
    fs, fxs = fw["stat"], fw["items"]
    if fs["n"] >= _CG.FWD_NEED:
        verdict = ("ผ่านเกณฑ์", "ok") if fw["pass"] else ("ไม่ผ่าน", "off")
    else:
        verdict = (f'{fs["n"]}/{_CG.FWD_NEED} ไม้', "acc")
    if fs["n"]:
        c_ = "s-up" if fs["profit"] > 0 else "s-down" if fs["profit"] < 0 else ""
        fk = (f'<div class="s-kpis"><div class="s-kpi"><div class="t">กำไร (ราคาปิดจริง)</div><div class="v {c_}">{num(fs["profit"], 2, sign=True)}</div>'
              f'<div class="d">{fs["n"]} ไม้ · {fs["w"]}-{fs["l"]} · ROI {fs["profit"] / fs["n"]:+.1%}</div></div>'
              f'<div class="s-kpi"><div class="t">z เทียบแทงสุ่ม</div><div class="v">{fs["z"]:+.2f}</div>'
              f'<div class="d">แทงสุ่มที่ราคาเดียวกันคาดว่า {fs["expected"]:+.2f}</div></div></div>')
    else:
        fk = '<div class="s-empty">ยังไม่มีไม้ใหม่ที่จบ · จะเริ่มนับเมื่อมีคู่ที่ราคาปิดขยับและพบคู่ในอดีตที่ตรงกันทั้ง 10 ช่อง</div>'
    sp_ = []                                           # แยกผลตามป้าย "แบบจำลองสกอร์ที่ราคาปิด" (แสดงเพิ่มเท่านั้น ไม่เปลี่ยนวิธีนับ/เกณฑ์)
    for t_, fn_ in (("คุ้ม", lambda x: x.get("ev") is not None and x["ev"] > 0),
                    ("ไม่คุ้ม", lambda x: x.get("ev") is not None and x["ev"] <= 0)):
        xs_ = [x for x in fxs if fn_(x)]
        if not xs_:
            sp_.append(f'<div class="s-kpi"><div class="t">{e(t_)}</div><div class="v s-mut">–</div><div class="d">ยังไม่มีไม้</div></div>')
            continue
        v_ = q._vs_noskill([x["close"] for x in xs_])
        c_ = "s-up" if v_["profit"] > 0 else "s-down" if v_["profit"] < 0 else ""
        sp_.append(f'<div class="s-kpi"><div class="t">{e(t_)}</div><div class="v {c_}">{num(v_["profit"], 2, sign=True)}</div>'
                   f'<div class="d">{v_["n"]} ไม้ · {v_["w"]}-{v_["l"]} · ROI {v_["profit"] / v_["n"]:+.1%} · z {v_["z"]:+.2f}</div></div>')
    fsplit = ('<div class="s-note" style="margin-top:12px">แยกตามป้าย “แบบจำลองสกอร์ที่ราคาปิด” (ดูประกอบ ไม่เปลี่ยนวิธีนับ) · '
              'ย้อนหลังก่อนนับใหม่: คุ้ม 42 ไม้ ROI +24% · ไม่คุ้ม 97 ไม้ +5%</div>'
              f'<div class="s-kpis">{"".join(sp_)}</div>')
    if len(fxs) >= 2:
        rs, sr, lb = 0.0, [], []
        for x in fxs:
            rs += x["profit_close"]
            sr.append(rs)
            lb.append(f'{x["t"][:10]} {x["name"]} · แทง{x["side"]} ({x["pct"]:.0%} จาก {x["n"]} คู่) {x["profit_close"]:+.2f}')
        fk += S.line_chart([("นับใหม่", "#f59e0b", sr)], lb, ends=(fxs[0]["t"][:10], fxs[-1]["t"][:10]))
    fk += fsplit
    prog = min(fs["n"] / _CG.FWD_NEED, 1.0)
    g0 = (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>นับใหม่ · ใช้ผลราคาปิด ตั้งแต่ {e(_CG.FWD_FROM[:10])}</span>'
          f'{chip(verdict[0], verdict[1])}</div>'
          f'<div class="s-note">ล็อกวิธีคิดไว้ตามเดิม นับเฉพาะไม้ที่ตัดสินใจหลังวันที่นี้ และคิดกำไรที่ราคาปิดจริง (ราคาที่แทงได้ตอนตัดสินใจ) · '
          f'เกณฑ์ตั้งไว้ก่อนเห็นผล: ครบ {_CG.FWD_NEED} ไม้ · กำไรบวก · z ≥ {_CG.FWD_Z:g}</div>'
          f'<div class="s-cmprow"><div class="pg"><i style="width:{prog * 100:.0f}%"></i></div></div>{fk}</div>')
    lead = ('แทงตาม “ผลลัพธ์ตามเรต” ของคู่ในอดีตที่เหมือนกันทุกเงื่อนไข: เลือกฝั่งที่ชนะบ่อยกว่า (นับทั้งชนะเต็มและชนะครึ่ง ไม่นับคืนทุน) · '
            'ใช้เฉพาะเมื่อราคาปิดขยับและพบคู่ที่ตรงกันทั้ง 10 ช่อง (รวมเรตราคาปิด) ไม่ว่าเงื่อนไขจะเปลี่ยนหรือไม่ · '
            'ราคาปิดแทบไม่ขยับ ไม่พบคู่ หรือสองฝั่งชนะเท่ากัน = ข้าม (ไม่ใช้ผลของ CLV อัตโนมัติแล้ว เพราะทดสอบแล้วแย่กว่าดวง) · นับเฉพาะคู่ในอดีตที่จบก่อนเวลาตัดสินใจ (ไม่รู้อนาคต) · '
            'แทงที่ราคาตอนวิเคราะห์ 1 หน่วย ตลาดเดียวกับไม้ที่ระบบเลือก · แตะ/ชี้เส้นเพื่อดูแต่ละคู่')
    return chapter("st-clvfollow", n, f"บทที่ {n} · ตามผลลัพธ์ตามเรต", "กำไรสะสมถ้าแทงตามผลของคู่ในอดีตที่เหมือนกัน", lead,
                   g0 + _model_fwd_card(history) + k + g + g2)


def _model_fwd_card(history):
    """นับใหม่ตัวที่ 2: แบบจำลองสกอร์ล้วน (แทงฝั่งที่แบบจำลองบอกคุ้มที่ราคาปิด ไม่ใช้ 10 ช่อง)"""
    import clvgroup as _CG
    its = _CG.model_curve(history)
    fw = _CG.model_fwd(its)
    fs, fxs = fw["stat"], fw["items"]
    if fs["n"] >= _CG.MODEL_FWD_NEED:
        verdict = ("ผ่านเกณฑ์", "ok") if fw["pass"] else ("ไม่ผ่าน", "off")
    else:
        verdict = (f'{fs["n"]}/{_CG.MODEL_FWD_NEED} ไม้', "acc")
    if fs["n"]:
        c_ = "s-up" if fs["profit"] > 0 else "s-down" if fs["profit"] < 0 else ""
        fk = (f'<div class="s-kpis"><div class="s-kpi"><div class="t">กำไร (ราคาปิดจริง)</div><div class="v {c_}">{num(fs["profit"], 2, sign=True)}</div>'
              f'<div class="d">{fs["n"]} ไม้ · {fs["w"]}-{fs["l"]} · ROI {fs["profit"] / fs["n"]:+.1%}</div></div>'
              f'<div class="s-kpi"><div class="t">z เทียบแทงสุ่ม</div><div class="v">{fs["z"]:+.2f}</div>'
              f'<div class="d">แทงสุ่มที่ราคาเดียวกันคาดว่า {fs["expected"]:+.2f}</div></div></div>')
    else:
        fk = '<div class="s-empty">ยังไม่มีไม้ใหม่ที่จบ · จะเริ่มนับเมื่อมีคู่ที่ใส่ราคาปิดแล้วแบบจำลองบอกว่าฝั่งใดฝั่งหนึ่งคุ้ม</div>'
    if len(fxs) >= 2:
        rs, sr, lb = 0.0, [], []
        for x in fxs:
            rs += x["profit"]
            sr.append(rs)
            lb.append(f'{x["t"][:10]} {x["name"]} · แทง{x["side"]} (คุ้ม {x["ev"]:+.1%}) {x["profit"]:+.2f}')
        fk += S.line_chart([("นับใหม่", "#a78bfa", sr)], lb, ends=(fxs[0]["t"][:10], fxs[-1]["t"][:10]))
    old = [x for x in its if x["t"] < _CG.MODEL_FWD_FROM]
    ref = ""
    if old:
        vo = q._vs_noskill([x["close"] for x in old])
        ref = f' · ย้อนหลังก่อนเริ่มนับ: {vo["n"]} ไม้ {vo["profit"]:+.1f} z {vo["z"]:+.2f} (กำไรลดลงตามเวลา และมาจากฝั่งรองเป็นหลัก)'
    prog = min(fs["n"] / _CG.MODEL_FWD_NEED, 1.0)
    return (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>นับใหม่ · แบบจำลองสกอร์ล้วน ตั้งแต่ {e(_CG.MODEL_FWD_FROM[:10])}</span>'
            f'{chip(verdict[0], verdict[1])}</div>'
            f'<div class="s-note">ทุกคู่ที่ใส่ราคาปิด: แทงฝั่งที่แบบจำลองสกอร์ (ฟิตจากราคาตอนวิเคราะห์) บอกว่าคุ้มที่เรตและค่าน้ำราคาปิด 1 หน่วย '
            f'ไม่ใช้ 10 ช่อง · ไม่มีฝั่งไหนคุ้ม = ข้าม · คิดกำไรที่ราคาปิดจริง · '
            f'เกณฑ์ตั้งไว้ก่อนเห็นผล: ครบ {_CG.MODEL_FWD_NEED} ไม้ · กำไรบวก · z ≥ {_CG.MODEL_FWD_Z:g}{e(ref)}</div>'
            f'<div class="s-cmprow"><div class="pg"><i style="width:{prog * 100:.0f}%"></i></div></div>{fk}</div>')


LAB_DEAD_N = 100     # กฎที่ผลจริงครบเท่านี้แล้ว z ยังติดลบ = ตกรอบ (พับไว้ท้ายหน้า)


def _lab_row(x, need, pass_z, i=0):
    if x["n"]:
        c_ = "s-up" if x["profit"] > 0 else "s-down" if x["profit"] < 0 else "s-mut"
        nums = (f'<span>{x["n"]} ไม้</span><span>{x["w"]}-{x["l"]}</span><span class="{c_}">{x["profit"]:+.2f}</span>'
                f'<span>z {x["z"]:+.2f}</span>'
                + (f'<span>เทียบปิด {x["clv"] * 100:+.1f}%</span>' if x.get("clv") is not None else ""))
    else:
        nums = '<span class="s-mut">ยังไม่มีไม้ที่จบ</span>'
    passed = x["n"] >= need and x["z"] >= pass_z
    tag = chip("ผ่าน", "ok") if passed else chip(f'{min(x["n"], need)}/{need}', "acc" if x["n"] >= need else "off")
    ref = x.get("ref")
    sub = (f'ย้อนหลัง: {ref[0]} ไม้ {ref[1]:+.1f} z {ref[2]:+.2f}' if ref else "ย้อนหลัง: -") + (" · แทงที่ราคาดีสุด" if x.get("best") else "")
    prog = min(x["n"] / need, 1.0)
    return (f'<div class="s-cmprow s-rv" style="--dl:{min(.03 * i, .4):.2f}s"><div class="nm"><span>{e(x["id"])} · {e(x["name"])}</span>{tag}</div>'
            f'<div class="sub">{e(sub)}</div><div class="nums">{nums}</div><div class="pg"><i style="width:{prog * 100:.0f}%"></i></div></div>')


def lab_story(res, lab_mod):
    """แท็บห้องทดลอง: กฎตายตัวทุกแบบ เก็บผลเงาไปข้างหน้าพร้อมกัน"""
    rows = res["rows"]
    need, pz = lab_mod.LAB_NEED, lab_mod.LAB_PASS_Z
    n_pass = sum(1 for x in rows if x["n"] >= need and x["z"] >= pz)
    n_full = sum(1 for x in rows if x["n"] >= need)
    kp = (f'<div class="s-kpis">'
          f'<div class="s-kpi"><div class="t">กฎที่ติดตาม</div><div class="v">{len(rows)}</div><div class="d">{len(lab_mod.FAMS)} หมวด</div></div>'
          f'<div class="s-kpi"><div class="t">คู่ใหม่ที่จบแล้ว</div><div class="v">{res["matches"]}</div>'
          f'<div class="d">มีราคาปิด {res["close_matches"]} คู่</div></div>'
          f'<div class="s-kpi"><div class="t">ครบ {need} ไม้</div><div class="v">{n_full}</div><div class="d">กฎ</div></div>'
          f'<div class="s-kpi"><div class="t">ผ่านเกณฑ์</div><div class="v {"s-up" if n_pass else ""}">{n_pass}</div>'
          f'<div class="d">ครบ {need} ไม้ และ z ≥ {pz:g}</div></div></div>'
          f'<div class="s-note">ทุกครั้งที่วิเคราะห์ ระบบจดว่ากฎแต่ละข้อจะแทงอะไร (ก่อนเตะ) แล้วนับผลเฉพาะคู่ใหม่ตั้งแต่ '
          f'{e(lab_mod.LAB_FROM[:10])} · ไม่มีผลต่อการตัดสินใจ · กลุ่ม "รอราคาปิด" ตัดสินจากราคาปิดที่กรอกไว้และแทงที่ราคาปิด<br>'
          f'เกณฑ์ผ่านสูงกว่าปกติ (z ≥ {pz:g}) เพราะทดสอบ {len(rows)} กฎพร้อมกัน ดวงล้วน ๆ ก็ทำให้กฎที่ดีที่สุดได้ z ราว 2.5–3 · '
          f'"ย้อนหลัง" คือผลตอนทดสอบบนข้อมูลชุดที่ใช้คิดกฎ (ดูดีเกินจริง) ใช้ดูประกอบเท่านั้น</div>')
    body = f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>ห้องทดลอง · กฎตายตัวทุกแบบ</span>{chip(lab_mod.LAB_FROM[:10], "acc")}</div>{kp}</div>'
    dead = [x for x in rows if x["n"] >= LAB_DEAD_N and x["z"] < 0]
    dead_ids = {x["id"] for x in dead}
    rows = [x for x in rows if x["id"] not in dead_ids]
    ranked = sorted([x for x in rows if x["n"] >= 30], key=lambda x: -x["z"])
    if ranked:
        top = "".join(_lab_row(x, need, pz, i) for i, x in enumerate(ranked[:10]))
        bot = "".join(_lab_row(x, need, pz, i) for i, x in enumerate(ranked[-5:][::-1])) if len(ranked) > 10 else ""
        body += card(f"อันดับตอนนี้ · 10 อันดับแรก (กฎที่มี ≥ 30 ไม้: {len(ranked)})", f'<div class="s-cmp">{top}</div>')
        if bot:
            body += card("ท้ายตาราง · 5 อันดับสุดท้าย", f'<div class="s-cmp">{bot}</div>', dl=.1)
    else:
        mx = max((x["n"] for x in rows), default=0)
        body += card("อันดับตอนนี้", f'<div class="s-note">ยังไม่มีกฎไหนเก็บได้ถึง 30 ไม้ (มากสุดตอนนี้ {mx} ไม้) · '
                                      f'จัดอันดับตอนนี้ยังเป็นดวงล้วน ๆ จึงยังไม่แสดง</div>')
    fams = ""
    for fam in lab_mod.FAMS:
        xs = [x for x in rows if x["fam"] == fam]
        xs.sort(key=lambda x: (-(x["n"] >= 30), -x["z"] if x["n"] >= 30 else -x["n"]))
        best_ = max((x for x in xs if x["n"] >= 30), key=lambda x: x["z"], default=None)
        hint = f' · ดีสุด {e(best_["name"])} z {best_["z"]:+.2f}' if best_ else ""
        fams += (f'<details class="s-fold"><summary>{e(fam)} ({len(xs)} กฎ){hint}</summary>'
                 f'<div class="s-cmp" style="margin-top:8px">{"".join(_lab_row(x, need, pz) for x in xs)}</div></details>')
    body += card("กฎที่ยังมีลุ้น แยกหมวด (แตะเพื่อเปิด)", fams, dl=.15)
    if dead:
        dead.sort(key=lambda x: x["z"])
        body += card(f"ตกรอบ · {len(dead)} กฎ", f'<div class="s-note">ผลจริงครบ {LAB_DEAD_N} ไม้ขึ้นไปแต่ยังแย่กว่าแทงสุ่ม (z ติดลบ) · ยังนับผลต่อเบื้องหลัง '
                     f'ถ้ากลับมา z บวกจะย้ายกลับขึ้นไปเอง</div><details class="s-fold"><summary>ดูรายชื่อ</summary>'
                     f'<div class="s-cmp" style="margin-top:8px">{"".join(_lab_row(x, need, pz) for x in dead)}</div></details>', dl=.2)
    return S.plain(body)


def _ps_cell(x, best_col=False):
    if not x or not x["n"]:
        return '<td class="s-mut">-</td>'
    c_ = "s-up" if x["profit"] > 0 else "s-down" if x["profit"] < 0 else "s-mut"
    strong = x["n"] >= 30 and abs(x["z"]) >= 2
    v = f'{x["profit"]:+.1f}'
    v = f"<b>{v}</b>" if strong else v
    fw = f'<br><span class="s-mut" style="font-size:.78em">ใหม่ {x["fn"]} · {x["fp"]:+.1f}</span>' if x.get("fn") else ""
    return (f'<td style="text-align:right;white-space:nowrap"><span class="{c_}">{v}</span>'
            f'<br><span class="s-mut" style="font-size:.78em">{x["n"]} ไม้</span><br><span class="s-mut" style="font-size:.78em">z {x["z"]:+.1f}</span>{fw}</td>')


def _ps_table(rows, k, cols, ps_mod):
    keys = sorted([key for key in rows if key[0] == k], key=lambda key: ps_mod.sort_key(key[1]))
    if not keys:
        return '<div class="s-note">ยังไม่มีข้อมูล</div>'
    th = "".join(f'<th style="text-align:right;padding:4px 6px">{e(nm)}</th>' for _, nm in cols)
    body = ""
    for key in keys:
        r_ = rows[key]
        n_ = max((v["n"] for v in r_.values()), default=0)
        body += (f'<tr style="border-top:1px solid rgba(127,127,127,.18)"><td style="padding:5px 6px;white-space:nowrap;position:sticky;left:0;background:var(--bg)">{e(key[1])}'
                 f'<br><span class="s-mut" style="font-size:.78em">{n_} คู่</span></td>'
                 + "".join(_ps_cell(r_.get(c)) for c, _ in cols) + "</tr>")
    return (f'<div style="overflow-x:auto"><table style="width:100%;min-width:600px;border-collapse:collapse;font-size:.86em">'
            f'<tr><th style="text-align:left;padding:4px 6px;position:sticky;left:0;background:var(--bg)">สถานะ</th>{th}</tr>{body}</table></div>')


def pstate_story(res, ps_mod):
    """แผนที่สถานะราคา: ทุกคู่ถูกจัดเข้าสถานะอัตโนมัติ แล้วดูผลของแต่ละฝั่ง/ระบบในแต่ละสถานะ"""
    T = res["tables"]
    sys_cols = [("ระบบหลัก", "หลัก"), ("ระบบมิกซ์", "มิกซ์"), ("ตัดสินใจสุดท้าย", "สุดท้าย"), ("ระบบสวนต่อ", "สวนต่อ")]
    head = (f'<div class="s-note">ทุกคู่ถูกจัดเข้า “สถานะราคา” อัตโนมัติจากการไหลของราคา (ชั้นแรกของสายพานราคา) แล้วนับผลจริงว่า '
            f'แทงฝั่งไหน / ระบบไหน ได้ผลอย่างไรในสถานะนั้น · ไม่มีผลต่อการตัดสินใจของระบบใด<br>'
            f'แต่ละช่อง: กำไร (หน่วย) · จำนวนไม้ · z เทียบแทงสุ่ม · <b>ตัวหนา</b> = ≥ 30 ไม้ และ |z| ≥ 2 · '
            f'“ใหม่” = ผลไปข้างหน้าตั้งแต่ {e(ps_mod.PS_FROM[:10])} (สถานะกำหนดตายตัวแล้ว ส่วนนี้คือหลักฐานจริง)<br>'
            f'ตารางนี้ดูหลายสถานะพร้อมกัน ดวงล้วน ๆ ก็ทำให้บางช่องได้ |z| ≈ 2 ได้ ใช้หาจุดที่น่าติดตาม แล้วรอผล “ใหม่” ยืนยัน · '
            f'คู่ที่จบแล้ว {res["matches"]} คู่ · มีราคาปิด {res["late"]} คู่ · ใหม่ {res["fwd"]} คู่</div>')
    body = f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>แผนที่สถานะราคา</span>{chip("ทดลอง", "acc")}</div>{head}</div>'
    for k, A, B in (("HDP", "แทงต่อ", "แทงรอง"), ("OU", "แทงสูง", "แทงต่ำ")):
        nm = ps_mod.MKT_NM[k]
        cols = [("A", A), ("B", B)] + sys_cols
        parts = (f'<div class="s-note">ช่วงแรก = ราคาเปิด → ราคาตอนวิเคราะห์ (CLV อัตโนมัติ) · แทงที่ราคาตอนวิเคราะห์ · '
                 f'ความแรง: เล็กน้อย 0.5–3% · แรง 3–10% · แรงมาก ≥ 10%</div>'
                 + _ps_table(T["early"], k, cols, ps_mod)
                 + f'<details class="s-fold"><summary>แยกตามวิธีขยับ (ค่าน้ำ / เรต / เรตกับค่าน้ำสวนกัน)</summary>'
                 f'{_ps_table(T["mtype"], k, cols, ps_mod)}</details>')
        if k == "HDP":
            parts += (f'<details class="s-fold"><summary>แยกตาม 1X2 เห็นด้วยไหม (ราคาทีมต่อชนะ 1X2 ขยับทางเดียวกันหรือไม่)</summary>'
                      f'{_ps_table(T["x12"], k, cols, ps_mod)}</details>')
        parts += (f'<details class="s-fold"><summary>ช่วงแรก → ช่วงท้าย (ต้องมีราคาปิด · แทงที่ราคาปิด)</summary>'
                  f'<div class="s-note">ช่วงท้าย = ราคาตอนวิเคราะห์ → ราคาปิดที่กรอก (เฉพาะตลาดของระบบหลัก) · '
                  f'“ไหลต่อ” = ช่วงท้ายไหลทางเดียวกับช่วงแรก · “กลับทิศ” = ไหลกลับ · ความแรงช่วงท้าย: แรง ≥ 3%</div>'
                  f'{_ps_table(T["late"], k, [("A", A), ("B", B)], ps_mod)}</details>')
        body += card(f"{nm} · สถานะราคา", parts, dl=.05)
    return S.plain(body)


def _summary_chapter(history, params, n):
    """บทแรกของหน้าสถิติ: สิ่งที่ติดตามอยู่ตอนนี้ในหน้าจอเดียว (เพิ่ม 12 ธ.ค. 2026)"""
    import blend as _BL
    import clvgroup as _CG

    def tile(title, val, cls, sub, prog=None, tag=None):
        bar_ = (f'<div class="s-cmprow" style="margin-top:6px"><div class="pg"><i style="width:{min(max(prog, 0), 1) * 100:.0f}%"></i></div></div>'
                if prog is not None else "")
        return (f'<div class="s-kpi s-rv"><div class="t">{e(title)}</div>{tag or ""}<div class="v {cls}">{val}</div>'
                f'<div class="d">{sub}</div>{bar_}</div>')
    tiles = []
    fw = _CG.follow_fwd(_CG.follow_curve(history))
    fs = fw["stat"]
    if fs["n"] >= _CG.FWD_NEED:
        tg = chip("ผ่านเกณฑ์", "ok") if fw["pass"] else chip("ไม่ผ่าน", "off")
    else:
        tg = chip(f'{fs["n"]}/{_CG.FWD_NEED} ไม้', "acc")
    tiles.append(tile("นับใหม่ · ใช้ผลราคาปิด", num(fs["profit"], 2, sign=True),
                      "s-up" if fs["profit"] > 0 else "s-down" if fs["profit"] < 0 else "",
                      (f'{fs["w"]}-{fs["l"]} · z {fs["z"]:+.2f} · เกณฑ์ {_CG.FWD_NEED} ไม้ z ≥ {_CG.FWD_Z:g}' if fs["n"] else "ยังไม่มีไม้ใหม่ที่จบ"),
                      fs["n"] / _CG.FWD_NEED, tg))
    mw = _CG.model_fwd(_CG.model_curve(history))
    ms_ = mw["stat"]
    if ms_["n"] >= _CG.MODEL_FWD_NEED:
        tg = chip("ผ่านเกณฑ์", "ok") if mw["pass"] else chip("ไม่ผ่าน", "off")
    else:
        tg = chip(f'{ms_["n"]}/{_CG.MODEL_FWD_NEED} ไม้', "acc")
    tiles.append(tile("นับใหม่ · แบบจำลองสกอร์ล้วน", num(ms_["profit"], 2, sign=True),
                      "s-up" if ms_["profit"] > 0 else "s-down" if ms_["profit"] < 0 else "",
                      (f'{ms_["w"]}-{ms_["l"]} · z {ms_["z"]:+.2f} · เกณฑ์ {_CG.MODEL_FWD_NEED} ไม้ z ≥ {_CG.MODEL_FWD_Z:g}' if ms_["n"]
                       else "ยังไม่มีไม้ใหม่ที่จบ"), ms_["n"] / _CG.MODEL_FWD_NEED, tg))
    ff = _BL.stats(history).get("fwd_fin") or {}
    if ff.get("n"):
        tiles.append(tile("ตัดสินใจสุดท้าย", num(ff["profit"], 2, sign=True), "s-up" if ff["profit"] >= 0 else "s-down",
                          f'{ff["n"]} ไม้ · {ff["w"]}-{ff["l"]} · z {ff["z"]:+.2f} · เกณฑ์ z ≥ 2', min(max(ff["z"], 0) / 2, 1),
                          chip("ถึงเกณฑ์", "ok") if ff["z"] >= 2 else chip("ยังไม่ถึง", "acc")))
    try:
        import mix2 as _M2
        m2 = _M2.stats(history)
        f2 = m2["fwd"]
        tg = ((chip("ผ่านเกณฑ์", "ok") if m2["pass"] else chip("ไม่ผ่าน", "off")) if f2["n"] >= _M2.MIX2_NEED
              else chip(f'{f2["n"]}/{_M2.MIX2_NEED} ไม้', "acc"))
        tiles.append(tile("นับใหม่ · ระบบมิกซ์ V2", num(f2["profit"], 2, sign=True),
                          "s-up" if f2["profit"] > 0 else "s-down" if f2["profit"] < 0 else "",
                          (f'{f2["w"]}-{f2["l"]} · z {f2["z"]:+.2f} · ราคาดีสุด' if f2["n"] else "ยังไม่มีไม้ใหม่ที่จบ")
                          + f' · ย้อนหลัง {m2["walk"]["n"]} ไม้ {m2["walk"]["profit"]:+.1f}', f2["n"] / _M2.MIX2_NEED, tg))
    except Exception:  # noqa
        pass
    try:
        import outlier as _OL
        o2 = _OL.stats(history)
        f2 = o2["fwd"]
        tg = ((chip("ผ่านเกณฑ์", "ok") if o2["pass"] else chip("ไม่ผ่าน", "off")) if f2["n"] >= _OL.OUT_NEED
              else chip(f'{f2["n"]}/{_OL.OUT_NEED} ไม้', "acc"))
        tiles.append(tile("นับใหม่ · ตัวจับราคาหลุด", num(f2["profit"], 2, sign=True),
                          "s-up" if f2["profit"] > 0 else "s-down" if f2["profit"] < 0 else "",
                          (f'{f2["w"]}-{f2["l"]} · z {f2["z"]:+.2f}' if f2["n"] else "ยังไม่มีไม้ใหม่ที่จบ")
                          + f' · ย้อนหลัง {o2["walk"]["n"]} ไม้ {o2["walk"]["profit"]:+.1f}', f2["n"] / _OL.OUT_NEED, tg))
    except Exception:  # noqa
        pass
    try:
        import flowsrc as _FS
        o3 = _FS.stats(history)
        f3 = o3["fwd"]
        tg = ((chip("ผ่านเกณฑ์", "ok") if o3["pass"] else chip("ไม่ผ่าน", "off")) if f3["n"] >= _FS.FS_NEED
              else chip(f'{f3["n"]}/{_FS.FS_NEED} ไม้', "acc"))
        tiles.append(tile("นับใหม่ · 1X2 ไม่ยืนยัน → รอง", num(f3["profit"], 2, sign=True),
                          "s-up" if f3["profit"] > 0 else "s-down" if f3["profit"] < 0 else "",
                          (f'{f3["w"]}-{f3["l"]} · z {f3["z"]:+.2f}' if f3["n"] else "ยังไม่มีไม้ใหม่ที่จบ")
                          + f' · ย้อนหลัง {o3["walk"]["n"]} ไม้ {o3["walk"]["profit"]:+.1f}', f3["n"] / _FS.FS_NEED, tg))
    except Exception:  # noqa
        pass
    try:
        import dpick as _DP
        o4 = _DP.stats(history)
        a4 = o4["by"]["all"]
        f4, c4 = a4["fwd"], a4["clv_fwd"]
        tg = ((chip("ผ่านเกณฑ์", "ok") if o4["pass"] else chip("ไม่ผ่าน", "off")) if f4["n"] >= _DP.DP_NEED
              else chip(f'{f4["n"]}/{_DP.DP_NEED} ไม้', "acc"))
        tiles.append(tile("นับใหม่ · ตัดสินไม้ต่อไม้", num(f4["profit"], 2, sign=True),
                          "s-up" if f4["profit"] > 0 else "s-down" if f4["profit"] < 0 else "",
                          (f'{f4["w"]}-{f4["l"]} · CLV {c4[1] * 100:+.2f}% ({c4[0]})' if f4["n"] and c4[0] else
                           f'{f4["w"]}-{f4["l"]}' if f4["n"] else "ยังไม่มีไม้ใหม่ที่จบ")
                          + f' · ย้อนหลัง {a4["walk"]["n"]} ไม้ {a4["walk"]["profit"]:+.1f}', f4["n"] / _DP.DP_NEED, tg))
        a5 = o4["by"]["v2"]
        f5, c5 = a5["fwd"], a5["clv_fwd"]
        tg5 = ((chip("ผ่านเกณฑ์", "ok") if o4["pass2"] else chip("ไม่ผ่าน", "off")) if f5["n"] >= _DP.DP_NEED
               else chip(f'{f5["n"]}/{_DP.DP_NEED} ไม้', "acc"))
        tiles.append(tile("นับใหม่ · ไม้ต่อไม้ V2 (ไม่ใช้ระบบหลัก)", num(f5["profit"], 2, sign=True),
                          "s-up" if f5["profit"] > 0 else "s-down" if f5["profit"] < 0 else "",
                          (f'{f5["w"]}-{f5["l"]} · CLV {c5[1] * 100:+.2f}% ({c5[0]})' if f5["n"] and c5[0] else
                           f'{f5["w"]}-{f5["l"]}' if f5["n"] else "ยังไม่มีไม้ใหม่ที่จบ")
                          + f' · ย้อนหลัง {a5["walk"]["n"]} ไม้ {a5["walk"]["profit"]:+.1f}', f5["n"] / _DP.DP_NEED, tg5))
    except Exception:  # noqa
        pass
    cs = q.clv_summary(history)
    if cs["n"]:
        rec = [r for r in history if r.get("clv") and not (r.get("pick") or {}).get("skip") and not q.clv_suspect(r)]
        rec.sort(key=lambda r: str(r.get("created", "")))
        last = [r["clv"]["clv"] for r in rec[-50:]]
        tiles.append(tile("เทียบราคาปิด (ราคากลาง)", num(cs["mean"] * 100, 2, sign=True, suf="%"), "s-up" if cs["mean"] >= 0 else "s-down",
                          f'{cs["n"]} ไม้ · ราคาดีสุด {cs["mean_best"] * 100:+.2f}% · 50 ไม้ล่าสุด {sum(last) / len(last) * 100:+.2f}% · '
                          + (lambda sp, t: f'ราคาปิด ดีกว่า/เท่ากัน/แย่กว่า {sp["better"] / t:.0%}/{sp["flat"] / t:.0%}/{sp["worse"] / t:.0%} · '
                             if t else '')(cs.get("split") or {}, sum((cs.get("split") or {}).values())) +
                          'ไม่ขยับเลย ≈ −3% (ค่าต๋ง)'))
    rk = q.risk_status(history, params)
    if rk.get("n"):
        tiles.append(tile("คุมความเสี่ยง · ระบบหลัก", num(rk["cum"], 2, sign=True), "s-up" if rk["cum"] >= 0 else "s-down",
                          f'จุดสูงสุด {rk["peak"]:+.2f} · ลงจากจุดสูงสุด {rk["dd"]:+.2f} · วันนี้ {rk["day"]:+.2f} ({rk["day_n"]} ไม้)',
                          tag=chip("ถึงเพดาน", "bad") if (rk.get("dd_hit") or rk.get("day_hit")) else None))
    body = (f'<div class="s-kpis">{"".join(tiles)}</div>'
            '<div class="s-note"><b>เทียบราคาปิด</b> = ราคาที่ได้ดีกว่าราคาปิด (หักค่าต๋งแล้ว) เท่าไร ใช้ตัดสินฝีมือ · '
            '<b>ราคาไหล</b> = ราคาขยับไปทางไม้แค่ไหน (ไม่ขยับ = 0) ใช้ดูทิศตลาด · สองตัวนี้คนละความหมาย ใช้ชื่อนี้ทั้งหน้า</div>')
    lead = "ตัวเลขที่ใช้ตัดสินใจตอนนี้ · รายละเอียดอยู่ในบทถัดไป"
    return chapter("st-sum", n, f"บทที่ {n} · สรุป", "สิ่งที่ติดตามอยู่ตอนนี้", lead, body)


def stats_story(state, history, params):
    be = params.get("breakeven_wr", 0.525)
    allset = [r for r in history if r.get("status") == "settled" and "pick_r" in r]
    skipped = [r for r in allset if (r.get("pick") or {}).get("skip")]
    done = [r for r in allset if not (r.get("pick") or {}).get("skip")]
    pend = [r for r in history if r.get("status") == "pending"]
    if not done and not skipped:
        return S.plain(f'<div class="s-empty">ยังไม่มีผลที่บันทึก · ใส่ผลจริงที่แท็บ “บันทึกผล” เพื่อดูสถิติและให้ระบบเรียนรู้<br>'
                       f'<span class="s-sm">รอผล {len(pend)} นัด</span></div>')
    chs = []
    w, p_, l = _wl(done)
    pr = sum(r["pick_profit"] for r in done)
    wr = w / (w + l) if (w + l) else 0.0
    roi = pr / len(done) if done else 0.0
    cum, dd = _cum([r["pick_profit"] for r in done])

    # 1 ภาพรวม
    lead = (f'เล่นไปแล้ว <b>{len(done)}</b> ไม้ ชนะ {w} · เจ๊า {p_} · แพ้ {l} — อัตราชนะ <b>{wr:.1%}</b> '
            f'{"สูงกว่า" if wr >= be else "ต่ำกว่า"}จุดคุ้มทุนราว {be:.1%} · กำไรสุทธิ <b class="{"s-up" if pr >= 0 else "s-down"}">{pr:+.2f}</b> หน่วย'
            + (f' · ข้ามไว้ {len(skipped)} ไม้' if skipped else "") + f' · รอผล {len(pend)} นัด')
    ring_html = S.ring(wr, '<div class="s-big">' + num(wr * 100, 1, suf="%") + "</div>", f"ชนะ {w} / แพ้ {l}", "#3ddc97" if wr >= be else "#ff6b6b")
    k = (f'<div class="s-kpis">'
         f'<div class="s-kpi wide s-rv">{ring_html}</div>'
         f'<div class="s-kpi s-rv" style="--dl:.08s"><div class="t">กำไรสุทธิ</div><div class="v {"s-up" if pr >= 0 else "s-down"}">{num(pr, 2, sign=True)}</div><div class="d">ROI {roi:+.1%} ต่อไม้</div></div>'
         f'<div class="s-kpi s-rv" style="--dl:.16s"><div class="t">ไม้ที่เล่น</div><div class="v">{num(len(done), 0)}</div><div class="d">เจ๊า {p_} · ข้าม {len(skipped)}</div></div>'
         f'<div class="s-kpi s-rv" style="--dl:.24s"><div class="t">Drawdown สูงสุด</div><div class="v s-warn">{num(dd, 2)}</div><div class="d">หน่วย จากจุดสูงสุด</div></div>'
         f'<div class="s-kpi s-rv" style="--dl:.32s"><div class="t">รอผล</div><div class="v">{num(len(pend), 0)}</div><div class="d">สัญญาณที่ยังไม่จบเกม</div></div></div>')
    clv_html = ""
    cs = q.clv_summary(history)
    if cs["n"]:
        verdict = ("ราคาที่ได้ดีกว่าราคาปิดแบบชัดเจน (ไม่ใช่แค่ดวง): หลักฐานว่าระบบมีฝีมือ" if cs["z"] >= 2 else
                   "ราคาที่ได้แย่กว่าราคาปิดแบบชัดเจน (ไม่ใช่แค่ดวง): ระบบแทงช้ากว่าตลาดหรือเลือกฝั่งผิด" if cs["z"] <= -2 else
                   ("ยังน้อยเกินสรุป · ควรมีอย่างน้อย 100 ไม้" if cs["n"] < 100 else "ยังบอกไม่ได้ว่าเก่งจริงหรือแค่ดวง"))
        clv_html = (f'<div class="s-card s-rv" style="margin-bottom:12px"><div class="s-h"><span>ตัวชี้วัดหลัก · เทียบราคาปิด (ราคาที่ได้ vs ราคาปิดก่อนเตะ หักค่าต๋งแล้ว)</span>'
              f'{chip(str(cs["n"]) + " ไม้", "acc")}</div><div class="s-kpis">'
              f'<div class="s-kpi"><div class="t">เทียบราคาปิด (ราคากลาง)</div><div class="v {"s-up" if cs["mean"] >= 0 else "s-down"}">{num(cs["mean"] * 100, 2, sign=True, suf="%")}</div>'
              f'<div class="d">ถ้าราคาก่อนเตะคือราคาที่ถูกต้อง แต่ละไม้เราได้เปรียบ/เสียเปรียบเท่านี้</div></div>'
              f'<div class="s-kpi"><div class="t">เทียบราคาปิด (ราคาดีสุด)</div><div class="v {"s-up" if cs["mean_best"] >= 0 else "s-down"}">{num(cs["mean_best"] * 100, 2, sign=True, suf="%")}</div>'
              f'<div class="d">ถ้าแทงที่เจ้าที่ให้ราคาดีที่สุด</div></div>'
              f'<div class="s-kpi"><div class="t">ราคาปิดเทียบราคาที่ได้ (ดีกว่า / เท่ากัน / แย่กว่า)</div>'
              f'<div class="v">{_sp3(cs.get("split"))}</div>'
              f'<div class="d">ดีกว่า = ราคาไหลมาทางไม้ (≥ 0.5%) · เท่ากัน = แทบไม่ขยับ · z = {cs["z"]:+.2f}</div></div></div>'
              f'<div class="s-note">{e(verdict)} · <b>หมายเหตุ: คิดเทียบราคาปิดที่ตัดค่าต๋งแล้ว ถ้าราคาไม่ขยับเลยจะอยู่ราว −3% (เท่าค่าต๋ง) ไม่ใช่ 0 · ระดับ −2% ถึง −3% จึงเท่ากับแทงสุ่ม ไม่ได้แย่กว่า</b> · ตัวนี้ใช้เวลาพิสูจน์ฝีมือเร็วกว่าดูผลแพ้ชนะมาก เพราะไม่ขึ้นกับดวงของสกอร์'
              f'{(" · ไม่นับ " + str(cs["suspect"]) + " ไม้ที่ราคาปิดน่าจะอ่านผิด") if cs.get("suspect") else ""}</div></div>')
        cov = q.clv_coverage(history) if hasattr(q, "clv_coverage") else {}
        if cov.get("pct") is not None:
            low_ = cov["pct"] < 0.8
            clv_html += (f'<div class="s-note" style="margin:-6px 0 12px">{"⚠ " if low_ else ""}มีราคาปิด <b>{cov["with"]}/{cov["n"]}</b> ไม้ที่เล่นแล้ว '
                         f'(<b>{cov["pct"]:.0%}</b>) ตั้งแต่ {e(cov["since"][:10])}'
                         + (" · ต่ำกว่า 80%: CLV อาจเอียงตามคู่ที่เรามักลืมเก็บ" if low_ else "") + '</div>')
        lead = (f'เทียบราคาปิด (ราคาดีสุด) <b class="{"s-up" if cs["mean_best"] >= 0 else "s-down"}">{cs["mean_best"] * 100:+.2f}%</b> ต่อไม้ '
                f'จาก {cs["n"]} ไม้ที่มีราคาปิด (z {cs["z"]:+.2f}) — ' + lead)
    sub_ = _side_clv_card(history) + _league_card(history) + _guard_card(state, history)   # รายละเอียดรอง: พับไว้
    k = clv_html + _sys_clv_card(history) + k
    sub_ = _eval_card(state, history, params) + sub_                                  # ช่วงประเมิน logic: พับไว้ (ไม่ได้ใช้ตัดสินแล้ว)
    nb = q.negband_status(history)
    if nb["n"]:
        nb_v = {"pass": "ผ่าน: ข้ามตามป้ายช่วยได้จริง · ป้ายเป็นคำแนะนำเต็มตัวแล้ว",
                "fail": f"ไม่ผ่าน: ครบ {nb['need']} ไม้แล้ว ข้ามไปก็ไม่ได้ช่วยชัดๆ · เลิกขึ้นป้ายแล้ว",
                "testing": f"ยังทดลองอยู่ {nb['n']}/{nb['need']} ไม้ · ครบแล้วถ้าช่วยชัดๆ (z ≤ −2) จะเปลี่ยนเป็นแนะนำข้ามเต็มตัว"}[nb["status"]]
        sub_ += (f'<div class="s-card s-rv" style="margin-top:12px"><div class="s-h"><span>ติดตามป้าย “ช่วงคะแนนติดลบ → แนะนำข้าม”</span>'
              f'{chip(str(nb["n"]) + " ไม้", "acc")}</div><div class="s-kpis">'
              f'<div class="s-kpi"><div class="t">ผลของไม้ที่ขึ้นป้าย</div><div class="v">{nb["w"]}-{nb["l"]}</div>'
              f'<div class="d">ถ้าแทงทุกไม้ {nb["profit"]:+.2f} หน่วย (ถ้าแทงมั่วๆ จะได้ราว {nb["expected"]:+.2f})</div></div>'
              f'<div class="s-kpi"><div class="t">ข้ามตามป้ายแล้วประหยัดได้</div><div class="v {"s-up" if nb["saved"] >= 0 else "s-down"}">{num(nb["saved"], 2, sign=True)}</div>'
              f'<div class="d">หน่วย · z = {nb["z"]:+.2f}</div></div></div>'
              f'<div class="s-note">{e(nb_v)} · นับตั้งแต่เพิ่มป้าย ({q.NEGBAND_START})</div></div>')
    if sub_:
        k += (f'<details class="s-fold"><summary>ดูเพิ่มเติม · ช่วงประเมิน logic · แยกฝั่ง · กลุ่มลีก · Rule ป้องกัน · ป้ายช่วงคะแนน</summary>'
              f'<div style="margin-top:8px">{sub_}</div></details>')
    try:
        chs.append(("st-sum", "สรุป", _summary_chapter(history, params, 1)))
    except Exception:  # noqa
        pass
    n_ = len(chs) + 1
    chs.append(("st-all", "ระบบหลัก", chapter("st-all", n_, f"บทที่ {n_} · ระบบหลัก", "ผลงานทั้งหมดของระบบหลักจนถึงวันนี้", lead, k)))
    try:
        chs.append(("st-fade", "ระบบสวนต่อ", _fade_chapter(history, len(chs) + 1)))
    except Exception:  # noqa
        pass
    try:
        chs.append(("st-blend", "ระบบมิกซ์", _blend_chapter(history, len(chs) + 1)))
    except Exception:  # noqa
        pass
    try:
        chs.append(("st-mix2", "มิกซ์ V2", _mix2_chapter(history, len(chs) + 1)))
    except Exception:  # noqa
        pass
    try:
        chs.append(("st-outlier", "ราคาหลุด", _outlier_chapter(history, len(chs) + 1)))
    except Exception:  # noqa
        pass
    try:
        chs.append(("st-flowsrc", "ที่มาการไหล", _flowsrc_chapter(history, len(chs) + 1)))
    except Exception:  # noqa
        pass
    try:
        chs.append(("st-dpick", "ไม้ต่อไม้", _dpick_chapter(history, len(chs) + 1)))
    except Exception:  # noqa
        pass
    try:
        chs.append(("st-rank", "จัดอันดับ", _rank_chapter(history, len(chs) + 1)))
    except Exception:  # noqa
        pass
    try:
        chs.append(("st-regime", "แยกช่องราคา", _regime_chapter(history, len(chs) + 1)))
    except Exception:  # noqa
        pass
    try:
        chs.append(("st-review", "นัดต่อนัด", _review_chapter(history, len(chs) + 1)))
    except Exception:  # noqa
        pass
    try:
        chs.append(("st-clvfollow", "ตามผลลัพธ์ตามเรต", _clv_follow_chapter(history, len(chs) + 1)))
    except Exception:  # noqa
        pass
    # บทราคาไหล × ระบบ / เทียบระบบ: ซ่อนแล้ว (8 ธ.ค. 2026 · ซ้ำกับแท็บสถานะราคา / ไม่ได้ใช้ตัดสินแล้ว) · ฟังก์ชันยังอยู่

    # 2 เส้นทางกำไร
    if len(done) >= 2:
        labels = [f"#{i + 1} {r['features']['home']} vs {r['features']['away']} · {r['pick']['label']} → {_res_word(r['pick_r'])} {r['pick_profit']:+.2f}"
                  for i, r in enumerate(done)]
        streak, sk = 0, None
        for r in reversed(done):
            s_ = "W" if r["pick_r"] > 0 else "L" if r["pick_r"] < 0 else "P"
            if sk is None:
                sk = s_
            if s_ != sk:
                break
            streak += 1
        sw = {"W": "ชนะติด", "L": "แพ้ติด", "P": "เจ๊าติด"}[sk]
        lead = (f'กำไรสะสมสูงสุด <b>{max(cum):+.2f}</b> ต่ำสุด <b>{min(cum):+.2f}</b> ตอนนี้ <b>{cum[-1]:+.2f}</b> · '
                f'ช่วงล่าสุด{sw} <b>{streak}</b> ไม้ · ชี้หรือแตะบนกราฟเพื่อดูแต่ละไม้')
        last = done[-40:]
        vb = S.vbars([r["pick_profit"] for r in last],
                     [f"{r['features']['home']} vs {r['features']['away']}\n{r['pick']['label']}\n{_res_word(r['pick_r'])} {r['pick_profit']:+.2f}" for r in last])
        body = card("กำไรสะสมตามลำดับไม้", S.line_chart([("กำไรสะสม", "#2dd4bf", cum)], labels, ends=("ไม้ที่ 1", f"ไม้ที่ {len(done)}"))) + \
            card("กำไร/ขาดทุนต่อไม้ · 40 ไม้ล่าสุด", vb + '<div class="s-note">แท่งเขียว = กำไร · แดง = ขาดทุน · เทา = เจ๊า</div>', dl=.1)
        chs.append(("st-path", "เส้นทางกำไร", chapter("st-path", len(chs) + 1, f"บทที่ {len(chs) + 1} · เส้นทางกำไร", "ขึ้นลงอย่างไรระหว่างทาง", lead, body)))

    # 3 เล่นอะไรได้ผล
    groups = {}
    for r in done:
        groups.setdefault(pick_kind(r), []).append(r)
    rows, best_k = "", None
    for i, kind in enumerate(KIND_ORDER):
        g = groups.get(kind) or []
        if not g:
            continue
        gw, gp, gl = _wl(g)
        gwr = gw / (gw + gl) if (gw + gl) else 0
        gpr = sum(r["pick_profit"] for r in g)
        if best_k is None or gpr > best_k[1]:
            best_k = (kind, gpr, len(g))
        rows += (f'<div class="s-brow s-rv" style="--dl:{.06 * i:.2f}s"{tipattr(f"{kind}: {len(g)} ไม้ · ชนะ {gw} เจ๊า {gp} แพ้ {gl} · กำไร {gpr:+.2f}")}>'
                 f'<span class="l">{e(kind)} <span class="s-xs s-mut">({len(g)})</span></span>{bar(gwr, "g" if gwr >= be else "r", "fat", mark=be, dl=.06 * i)}'
                 f'<span class="n">{gwr:.0%} <span class="{"s-up" if gpr >= 0 else "s-down"} s-sm">{gpr:+.2f}</span></span></div>')
    lead = (f'ประเภทไม้ที่ทำกำไรมากที่สุดคือ <b>{e(best_k[0])}</b> ({best_k[1]:+.2f} จาก {best_k[2]} ไม้) · เส้นขาวบนแถบ = จุดคุ้มทุน'
            if best_k else "ยังไม่มีข้อมูล")
    body = card("อัตราชนะและกำไรแยกประเภทไม้", rows or '<div class="s-mut">ไม่มีข้อมูล</div>')
    wb = [r for r in done if "pick_profit_best" in r]
    extra = ""
    if wb:
        pm, pb = sum(r["pick_profit"] for r in wb), sum(r["pick_profit_best"] for r in wb)
        extra += card(f"Line shopping · {len(wb)} ไม้",
                      f'<div class="s-kv"><span>กำไรที่ราคากลาง</span><b class="{"s-up" if pm >= 0 else "s-down"}">{pm:+.2f}</b></div>'
                      f'<div class="s-kv"><span>ถ้าวางที่เจ้าที่ให้ราคาดีที่สุด</span><b class="{"s-up" if pb >= 0 else "s-down"}">{pb:+.2f}</b></div>'
                      f'<div class="s-kv"><span>ส่วนต่าง</span><b class="s-up">{pb - pm:+.2f} ({(pb - pm) / len(wb):+.3f}/ไม้)</b></div>', dl=.1)
    if skipped:
        sw_, sp_, sl_ = _wl(skipped)
        spr = sum(r["pick_profit"] for r in skipped)
        verdict = ("ไม้ที่ข้ามทำผลแย่กว่าไม้ที่เล่น → การข้ามช่วย" if spr / len(skipped) < roi else
                   "ไม้ที่ข้ามทำผลดีกว่าหรือพอ ๆ กับไม้ที่เล่น → การข้ามยังไม่ช่วย")
        extra += card(f"ไม้ที่ข้าม (ไม้เงา) · {len(skipped)} ไม้",
                      f'<div class="s-kv"><span>ชนะ / แพ้</span><b>{sw_} / {sl_}</b></div>'
                      f'<div class="s-kv"><span>กำไรถ้าเล่น</span><b class="{"s-up" if spr >= 0 else "s-down"}">{spr:+.2f} (ROI {spr / len(skipped):+.1%})</b></div>'
                      f'<div class="s-kv"><span>เทียบไม้ที่เล่น</span><b>ROI {roi:+.1%}</b></div><div class="s-note">{e(verdict)} · ต้องมีหลายสิบไม้จึงจะสรุปได้</div>', dl=.15)
    if extra:
        body += f'<div class="s-grid" style="margin-top:12px">{extra}</div>'
    chs.append(("st-kind", "ประเภทไม้", chapter("st-kind", len(chs) + 1, f"บทที่ {len(chs) + 1} · เล่นอะไรได้ผล", "แยกตามประเภทไม้", lead, body)))

    # บทคะแนน / ตัวกรอง / สกอร์ / Rule / น้ำหนัก: ซ่อนแล้ว (8 ธ.ค. 2026 · ไม่ได้ใช้ตัดสินแล้ว) · ฟังก์ชันยังอยู่ เรียกใช้ได้ถ้าต้องการ
    # 7 ล่าสุด
    items = ""
    for r in list(reversed(history))[:12]:
        fe = r["features"]
        if r["status"] == "settled":
            k_ = "w" if r["pick_r"] > 0 else "l" if r["pick_r"] < 0 else "p"
            tail = chip(f'{_res_word(r["pick_r"])} {r["pick_profit"]:+.2f}', {"w": "ok", "l": "bad", "p": "warn"}[k_])
            sc = f' {r["score"][0]}-{r["score"][1]}' if r.get("score") else ""
            tail += (" " + chip("ข้าม", "off") if r["pick"].get("skip") else "") + (" " + chip("แก้ไขแล้ว", "warn") if r.get("edits") else "")
        else:
            k_, sc, tail = "", "", chip("รอผล", "off")
        items += (f'<div class="it {k_} s-rv"><div>{e(fe["home"])}{e(sc)} {e(fe["away"])}<small>{e(r["pick"]["label"])} · {e(r.get("created", ""))}</small></div>'
                  f'<div>{tail}</div></div>')
    n = len(chs) + 1
    chs.append(("st-recent", "ล่าสุด", chapter("st-recent", n, f"บทที่ {n} · ล่าสุด", "12 รายการล่าสุด", "ไล่จากใหม่ไปเก่า", card("", f'<div class="s-tl">{items}</div>'))))
    return S.story(chs)


def _ladder_rows(recs, nb):
    recs = sorted(recs, key=lambda r: r["pick"]["strength"])
    n, out = len(recs), []
    for i in range(nb):
        seg = recs[i * n // nb:(i + 1) * n // nb]
        if seg:
            w, _, l = _wl(seg)
            out.append((seg[0]["pick"]["strength"], seg[-1]["pick"]["strength"], len(seg), w, l, sum(r["pick_profit"] for r in seg) / len(seg)))
    return out


def _ladder_html(recs, nb, be):
    h = ""
    for i, (lo, hi, n, w, l, roi) in enumerate(_ladder_rows(recs, nb)):
        wr = w / (w + l) if (w + l) else 0
        h += (f'<div class="s-brow s-rv" style="--dl:{.07 * i:.2f}s"{tipattr(f"คะแนน {lo:.2f}–{hi:.2f}: {n} ไม้ · ชนะ {w} แพ้ {l} · ROI {roi:+.2f}/ไม้")}>'
              f'<span class="l s-sm">{lo:.2f} – {hi:.2f} <span class="s-mut">({n})</span></span>{bar(wr, "g" if wr >= be else "r", "fat", mark=be, dl=.07 * i)}'
              f'<span class="n">{wr:.0%} <span class="{"s-up" if roi >= 0 else "s-down"} s-sm">{roi:+.2f}</span></span></div>')
    return h


def _spearman(recs):
    pts = [(r["pick"]["strength"], 1 if r["pick_r"] > 0 else 0) for r in recs if r["pick_r"] != 0]
    n = len(pts)
    if n < 8:
        return None
    xs = [p[0] for p in pts]
    o = sorted(range(n), key=lambda i: xs[i])
    rx, i = [0.0] * n, 0
    while i < n:
        j = i
        while j + 1 < n and xs[o[j + 1]] == xs[o[i]]:
            j += 1
        for k in range(i, j + 1):
            rx[o[k]] = (i + j) / 2
        i = j + 1
    ys = [p[1] for p in pts]
    mx, my = sum(rx) / n, sum(ys) / n
    sx, sy = sum((a - mx) ** 2 for a in rx), sum((b - my) ** 2 for b in ys)
    if sx <= 0 or sy <= 0:
        return None
    rho = sum((a - mx) * (b - my) for a, b in zip(rx, ys)) / (sx * sy) ** 0.5
    return rho, rho * ((n - 1) ** 0.5)


def _ladder_chapter(done, be, n):
    nb = 5 if len(done) >= 75 else 3
    sp = _spearman(done)
    if sp:
        rho, z = sp
        trend = (f'คะแนนสูงแล้วชนะบ่อยขึ้นจริงไหม <b>{rho:+.2f}</b> (z ≈ {z:+.1f}) — '
                 + ("คะแนนสูงชนะมากกว่า" if rho > 0 else "คะแนนสูงชนะน้อยกว่า")
                 + (" แบบชัดเจน (ไม่ใช่แค่ดวง)" if abs(z) >= 1.96 else " แต่ยังไม่ชัด อาจเป็นแค่ดวง จึงยังใช้คะแนนเป็นตัวบอกโอกาสชนะไม่ได้"))
    else:
        trend = "ข้อมูลยังไม่พอวัดความสัมพันธ์"
    groups = {}
    for r in done:
        groups.setdefault(pick_kind(r), []).append(r)
    tabs = [("all", f"รวม ({len(done)})", _ladder_html(done, nb, be))]
    for i, kind in enumerate(KIND_ORDER):
        g = groups.get(kind) or []
        if g:
            tabs.append((f"k{i}", f"{kind} ({len(g)})", _ladder_html(g, 3, be) if len(g) >= 12 else '<div class="s-mut s-sm">ข้อมูลยังน้อย (ต้องมีอย่างน้อย 12 ไม้)</div>'))
    tb = ('<div class="s-tabs"><div class="s-tabbar">' + "".join(f'<button class="{"on" if i == 0 else ""}" data-tab="{k}">{e(t)}</button>' for i, (k, t, _) in enumerate(tabs))
          + "</div>" + "".join(f'<div data-tabpane="{k}" class="{"on" if i == 0 else ""}">{h}</div>' for i, (k, _, h) in enumerate(tabs)) + "</div>")
    tb += ('<div class="s-note">แบ่งไม้เป็นกลุ่มเท่า ๆ กันตามคะแนน · แถบ = อัตราชนะ (เส้นขาว = จุดคุ้มทุน) · ตัวเลขสีเล็ก = ROI ต่อไม้ · '
           'คะแนนต่างช่วงเวลาอาจคนละสเกลเพราะน้ำหนัก Rule ถูกปรับระหว่างทาง</div>')
    return chapter("st-ladder", n, f"บทที่ {n} · คะแนนเชื่อได้แค่ไหน", "ไล่ระดับคะแนนสัญญาณ", trend, card("อัตราชนะตามช่วงคะแนน", tb))


def lifecycle_chapter(state, params, n, cid="st-life"):
    life = state.get("lifecycle") or {}
    learned = {r["id"]: r for r in state.get("learned_rules", [])}
    rows = [(rid, x) for rid, x in life.items()]
    rows += [(rid, {"kind": "learned", "status": "shadow", "n": 0, "w": 0, "l": 0, "reason": "ยังไม่มีผลจริงหลังเริ่มทดลอง"})
             for rid in learned if rid not in life]
    title, kick = "Rule ไหนกำลังพิสูจน์ตัว", f"บทที่ {n} · สถานะ Rule ที่กำลังทดลอง"
    if not rows:
        return chapter(cid, n, kick, title, "ยังไม่มี Rule ที่กำลังทดลอง", "")
    cnt = {k: sum(1 for _, x in rows if x["status"] == k) for k in ("active", "shadow", "retired")}
    clv_mode = params.get("judge_by") == "clv"
    ready = sorted(rid for rid, x in rows if x.get("ready") and x["status"] == "shadow")
    lead = ((f'<b>{", ".join(ready)}</b> ผ่านเกณฑ์แล้วแต่ยังไม่เปิดใช้เพราะล็อกสถานะ Rule อยู่ (ปลดล็อกได้ที่ “ตั้งค่าระบบ”) · ' if ready else "")
            + f'ใช้งาน <b>{cnt["active"]}</b> · เงา (ติดตามผลเบื้องหลัง) <b>{cnt["shadow"]}</b> · ถอดแล้ว <b>{cnt["retired"]}</b> — '
            + (f'Rule ใหม่ทุกข้อเริ่มเป็นเงา ตัดสินด้วย CLV: มีราคาปิดครบ {params["clv_judge_min_n"]} ไม้ CLV เฉลี่ยเป็นบวกและ z ≥ {params["clv_judge_z"]:g} = ผ่าน · '
               f'z ≤ −{params["clv_judge_z"]:g} หรือครบ {params["clv_judge_max_n"]} ไม้ยังไม่ผ่าน = ถอด'
               if clv_mode else
               f'Rule ใหม่ทุกข้อเริ่มเป็นเงา ปลดล็อคเมื่อชนะ ≥ {params["unlock_wr"]:.0%} จาก ≥ {params["unlock_min_n"]} ครั้ง '
               f'หรือครบ {params["judge_n"]} ครั้งแล้วผ่านเกณฑ์'))

    def item(rid, x, i):
        dec = x["w"] + x["l"]
        wr = x["w"] / dec if dec else 0.0
        if x.get("kind") == "learned" and rid in learned:
            lr = learned[rid]
            desc = f'{" + ".join(lr["tags"])} → {q.ROLE_TH[lr["role"]]}'
        else:
            g_ = next((g for g in state.get("guard_rules") or [] if g["id"] == rid), None) if x.get("kind") == "guard" else None
            desc = q.guard_text(g_) if g_ else q.RULE_NAMES.get(rid, rid)
        cv = x.get("clv") or {}
        if clv_mode:
            prog = min(1.0, cv.get("n", 0) / max(params["clv_judge_min_n"], 1))
            val = f'{cv["mean"] * 100:+.1f}%' if cv.get("n") else "–"
            cnt_ = cv.get("n", 0)
        else:
            prog = min(1.0, x["n"] / max(params["judge_n"], 1))
            val, cnt_ = (f"{wr:.0%}" if dec else "–"), x["n"]
        tip = (f'{rid}: {desc}\nCLV เฉลี่ย ' + (f'{cv["mean"] * 100:+.2f}% จาก {cv["n"]} ไม้ (z {cv["z"]:+.2f})' if cv.get("n") else "ยังไม่มีไม้ที่มีราคาปิด")
               + f'\nผลจริงหลังเริ่มทดลอง {x["w"]}/{dec}' + (f' = {wr:.0%}' if dec else "") + f'\nใช้ไป {x["n"]} ครั้ง\n{x.get("reason", "")}')
        rdy = (" " + chip("พร้อมใช้ · ล็อกอยู่", "warn")) if x.get("ready") and x["status"] == "shadow" else ""
        return (f'<div class="s-brow s-rv" style="--dl:{min(.03 * i, .6):.2f}s"{tipattr(tip)}><span class="l s-sm"><b>{e(rid)}</b>{rdy} '
                f'<span class="s-mut">{e(desc[:60])}</span></span>{bar(prog, "t" if x["status"] == "active" else "n" if x["status"] == "shadow" else "r", mark=None)}'
                f'<span class="n s-sm">{val} <span class="s-mut">({cnt_})</span></span></div>')

    order = {"active": 0, "shadow": 1, "retired": 2}
    rows.sort(key=lambda t: (order.get(t[1]["status"], 3), not t[1].get("ready"), -t[1]["n"]))
    tabs = []
    for k, lab in (("active", "ใช้งาน"), ("shadow", "เงา"), ("retired", "ถอดแล้ว")):
        sub = [t for t in rows if t[1]["status"] == k]
        h = "".join(item(rid, x, i) for i, (rid, x) in enumerate(sub[:60])) or '<div class="s-mut s-sm">ไม่มี</div>'
        tabs.append((k, f"{lab} ({len(sub)})", h))
    first = next((i for i, t in enumerate(tabs) if not t[2].startswith('<div class="s-mut')), 1)
    tb = ('<div class="s-tabs"><div class="s-tabbar">' + "".join(f'<button class="{"on" if i == first else ""}" data-tab="{k}">{e(t)}</button>' for i, (k, t, _) in enumerate(tabs))
          + "</div>" + "".join(f'<div data-tabpane="{k}" class="{"on" if i == first else ""}">{h}</div>' for i, (k, _, h) in enumerate(tabs)) + "</div>"
          + (f'<div class="s-note">แถบ = ความคืบหน้าสู่การตัดสิน ({params["clv_judge_min_n"]} ไม้ที่มีราคาปิด) · ตัวเลข = CLV เฉลี่ย (จำนวนไม้ที่มีราคาปิด) · '
             'นับเฉพาะไม้ที่ Rule แนะนำตลาดเดียวกับที่ระบบเลือก (ฝั่งไหนก็ได้) เพราะมีราคาปิดแค่ตลาดนั้น · แตะเพื่อดูเหตุผลสถานะ</div>' if clv_mode else
             f'<div class="s-note">แถบ = ความคืบหน้าสู่การตัดสิน ({params["judge_n"]} ครั้ง) · ตัวเลข = อัตราชนะจากผลจริงหลังเริ่มทดลอง (จำนวนครั้งที่ใช้) · แตะเพื่อดูเหตุผลสถานะ</div>'))
    tag = "".join(chip(f"{t} {cnt[k]}", c) for k, t, c in (("active", "ใช้งาน", "ok"), ("shadow", "เงา", "off"), ("retired", "ถอด", "bad")))
    return chapter(cid, n, kick, title, lead, card("Rule ที่กำลังทดลอง", tb, f'<span class="s-chips">{tag}</span>'))


def _weights_chapter(state, n):
    wts = state.get("weights") or {}
    rs = state.get("rule_stats") or {}
    items = sorted(((rs.get(k, {}).get("n", 0), k, v, q.DEFAULT_WEIGHTS.get(k, 1.0)) for k, v in wts.items()), key=lambda x: (-x[0], x[1]))[:16]
    rows = ""
    for i, (cnt, k, v, d0) in enumerate(items):
        col = "g" if v > d0 + 0.005 else "r" if v < d0 - 0.005 else "n"
        tp = f"{k} {q.RULE_NAMES.get(k, '')}\nน้ำหนักปัจจุบัน {v:.2f} · ค่าเริ่มต้น {d0:.2f} · ใช้ {cnt} ครั้ง"
        rows += (f'<div class="s-brow s-rv" style="--dl:{.03 * i:.2f}s"{tipattr(tp)}>'
                 f'<span class="l s-sm"><b>{e(k)}</b> <span class="s-mut">{e(q.RULE_NAMES.get(k, "Rule ที่เรียนรู้เอง"))[:40]}</span></span>'
                 f'{bar(min(v / 3, 1), col, mark=min(d0 / 3, 1), dl=.03 * i)}<span class="n s-sm">{v:.2f} <span class="s-mut">({cnt})</span></span></div>')
    frz = (state.get("params") or {}).get("freeze_weights", q.DEFAULT_PARAMS.get("freeze_weights"))
    lead = ("ตอนนี้<b>แช่แข็งน้ำหนัก</b>อยู่ ระบบเรียนรู้เบื้องหลังโดยไม่เปลี่ยนน้ำหนักที่ใช้ฟันธง" if frz else
            "น้ำหนักที่ใช้ฟันธงถูกปรับตามผลจริงหลังบันทึกผลแต่ละนัด") + " · เขียว = สูงกว่าค่าเริ่มต้น · แดง = ต่ำกว่า · เส้นขาว = ค่าเริ่มต้น"
    return chapter("st-w", n, f"บทที่ {n} · น้ำหนัก Rule", "Rule ไหนมีเสียงดังแค่ไหน", lead, card("น้ำหนัก Rule (เรียงตามจำนวนครั้งที่ใช้)", rows))


# ============================================================================ หน้าทดสอบย้อนหลัง
ARM_SHORT = {"static": "ไม่เรียนรู้", "weights": "ปรับน้ำหนัก", "full": "มีด่านคัดกรอง", "legacy": "แบบเดิม"}


def backtest_story(res):
    import backtest as bt
    n = res["n"]
    if n < 2:
        return S.plain('<div class="s-empty">ต้องมีรายการที่บันทึกผลแล้วอย่างน้อย 2 นัดจึงจะทดสอบย้อนหลังได้</div>')
    ms, cp, vd = res["metrics"], res["compare"], res["verdict"]
    tone = {"full": ("w", "✓"), "static": ("p", "!")}.get(vd["tag"], ("p", ""))
    hero = (f'<div class="s-result {tone[0]} s-rv" style="text-align:left"><div class="s-kick">ข้อสรุปของการทดสอบ · {n} นัด'
            f'{(" · ข้าม " + str(res["skipped"]) + " นัดที่ข้อมูลไม่ครบ") if res["skipped"] else ""}</div>'
            f'<div class="vd" style="margin:6px 0">{tone[1]} {e(vd["title"])}</div><ul class="s-list">' + "".join(f"<li>{e(x)}</li>" for x in vd["lines"]) + "</ul></div>")
    chs = []
    # 1 เส้นกำไร
    labels = ["เริ่ม"] + [f"#{i + 1} {b['home']} vs {b['away']}" for i, b in enumerate(res["bets"]["static"])]
    series = [(bt.ARM_LABEL[k], bt.ARM_COLOR[k], [0.0] + ms[k]["cum"]) for k in ("full", "static", "weights", "legacy")]
    fin = sorted(((ms[k]["profit"], k) for k in bt.ARMS), reverse=True)
    lead = (f'ทุกแบบเริ่มจากน้ำหนักเริ่มต้นเท่ากันแล้วเดินไปทีละนัดแบบไม่มองอนาคต · ปลายทางสูงสุดคือ <b>{e(bt.ARM_LABEL[fin[0][1]])}</b> '
            f'({fin[0][0]:+.2f}) · ชี้หรือแตะบนกราฟเพื่อเทียบทั้ง 4 แบบในแต่ละนัด')
    chs.append(("bt-curve", "เส้นกำไร", chapter("bt-curve", 1, "บทที่ 1 · เส้นทางกำไร", "4 แบบเดินคู่กัน", lead, card("กำไรสะสม (walk-forward)", S.line_chart(series, labels, ends=("เริ่ม", f"นัดที่ {n}"))))))
    # 2 เทียบตัวชี้วัด
    rows = [("อัตราชนะ", "win_rate", "pct", 1), ("กำไรสุทธิ", "profit", "sgn", 1), ("ROI ต่อไม้", "roi", "sgn", 1),
            ("Drawdown สูงสุด (ต่ำ = ดี)", "max_dd", "num", -1), ("แพ้ติดสูงสุด (ต่ำ = ดี)", "loss_streak", "n", -1),
            ("ช่วง 10 ไม้ที่กำไร", "roll_pos", "pct", 1), ("ROI ครึ่งแรก", "roi_first", "sgn", None), ("ROI ครึ่งหลัง", "roi_second", "sgn", None)]
    blocks = ""
    for j, (lab, key, kind, dirn) in enumerate(rows):
        vals = {k: ms[k].get(key) for k in bt.ARMS}
        cand = [v for v in vals.values() if v is not None]
        if not cand:
            continue
        span = max(abs(v) for v in cand) or 1
        best = (max(cand) if dirn > 0 else min(cand)) if dirn and len({round(v, 6) for v in cand}) > 1 else None
        inner = ""
        for k in bt.ARMS:
            v = vals[k]
            if v is None:
                continue
            isb = best is not None and abs(v - best) < 1e-9
            inner += (f'<div class="s-brow" style="margin:4px 0;grid-template-columns:92px 1fr 70px"{tipattr(bt.ARM_LABEL[k])}><span class="l s-xs">{e(ARM_SHORT[k])}</span>'
                      f'<div class="s-bar"><i class="s-fill" style="--w:{abs(v) / span * 100:.0f}%;background:{bt.ARM_COLOR[k]};opacity:{1 if isb or best is None else .55}"></i></div>'
                      f'<span class="n s-sm {"s-up" if isb else ""}">{bt._fmt(v, kind)}{" ★" if isb else ""}</span></div>')
        blocks += card(lab, inner, dl=.04 * j)
    chs.append(("bt-cmp", "ตัวชี้วัด", chapter("bt-cmp", 2, "บทที่ 2 · เทียบตัวชี้วัด", "ใครดีกว่าในมุมไหน",
                                                "★ = ดีที่สุดในตัวชี้วัดนั้น (เฉพาะเมื่อค่าต่างกัน) · แถบโปร่ง = ไม่ใช่อันดับหนึ่ง", f'<div class="s-grid">{blocks}</div>')))
    # 3 ความต่างรายนัด + bootstrap
    cf = cp["full"]
    span = max(abs(cf["lo"]), abs(cf["hi"]), abs(cf["mean"]), 0.05) * 1.3
    pos = lambda v: (v + span) / (2 * span) * 100
    ci = (f'<div style="position:relative;height:46px;margin:6px 4px"><div style="position:absolute;left:0;right:0;top:22px;height:2px;background:rgba(255,255,255,.12)"></div>'
          f'<div style="position:absolute;left:50%;top:8px;height:30px;width:2px;background:rgba(255,255,255,.5)"></div>'
          f'<div class="s-rv" style="position:absolute;left:{pos(cf["lo"]):.1f}%;width:{pos(cf["hi"]) - pos(cf["lo"]):.1f}%;top:16px;height:14px;border-radius:8px;'
          f'background:{"rgba(61,220,151,.35)" if cf["lo"] > 0 else "rgba(255,107,107,.35)" if cf["hi"] < 0 else "rgba(148,163,184,.35)"}"></div>'
          f'<div style="position:absolute;left:calc({pos(cf["mean"]):.1f}% - 6px);top:17px;width:12px;height:12px;border-radius:50%;background:#fff"></div>'
          f'<span class="s-xs s-mut" style="position:absolute;left:50%;top:38px;transform:translateX(-50%)">0</span></div>'
          f'<div class="s-sm" style="text-align:center">ค่าเฉลี่ย <b>{cf["mean"]:+.3f}</b> ต่อไม้ · ช่วงที่น่าจะเป็น 95% [{cf["lo"]:+.3f}, {cf["hi"]:+.3f}] · P(ต่าง &gt; 0) ≈ {cf["p_pos"]:.0%}</div>')
    dif = [(i, x) for i, x in enumerate(cf["diffs"]) if abs(x) > 1e-9][-60:]
    bf, bs = res["bets"]["full"], res["bets"]["static"]
    tips = [f"นัดที่ {i + 1} {bf[i]['home']} vs {bf[i]['away']}\nมีด่าน: {bf[i].get('label', bf[i].get('market', ''))}\nไม่เรียนรู้: {bs[i].get('label', bs[i].get('market', ''))}\nต่างกัน {x:+.2f}" for i, x in dif]
    lead = (f'แบบเรียนรู้มีด่านคัดกรองฟันธงต่างจากแบบไม่เรียนรู้ <b>{cf["changed"]}</b>/{n} นัด · ดีกว่า {cf["better"]} นัด · แย่กว่า {cf["worse"]} นัด · '
            + ("ช่วงที่น่าจะเป็นอยู่เหนือศูนย์" if cf["lo"] > 0 else "ช่วงที่น่าจะเป็นอยู่ใต้ศูนย์" if cf["hi"] < 0 else "ช่วงที่น่าจะเป็นคร่อมศูนย์ = แยกไม่ออกจากความบังเอิญ"))
    body = card("ช่วงที่น่าจะเป็นของกำไรต่อไม้ที่ต่างกัน (bootstrap)", ci) + (card(f"เฉพาะนัดที่ฟันธงต่างกัน ({len(dif)} นัด)", S.vbars([x for _, x in dif], tips)
                                                                              + '<div class="s-note">เขียว = แบบมีด่านคัดกรองได้ดีกว่า · แดง = แย่กว่า · แตะแท่งเพื่อดูไม้ของทั้งสองแบบ</div>', dl=.1)
                                                                              if dif else card("ความต่างรายนัด", '<div class="s-mut">ทั้งสองแบบฟันธงเหมือนกันทุกนัด</div>', dl=.1))
    pm = res.get("perm")
    if pm:
        z = (pm["obs"] - pm["null_mean"]) / pm["null_sd"] if pm["null_sd"] > 1e-9 else 0.0
        body += card("การทดสอบสุ่มสลับสกอร์ (permutation)",
                     f'<div class="s-kv"><span>ถ้าไม่มีความสัมพันธ์จริง (สุ่ม {pm["B"]} รอบ)</span><b>{pm["null_mean"]:+.3f} ± {pm["null_sd"]:.3f}</b></div>'
                     f'<div class="s-kv"><span>ของจริง</span><b class="{"s-up" if pm["p"] < 0.05 else ""}">{pm["obs"]:+.3f} (z ≈ {z:+.1f})</b></div>'
                     f'<div class="s-kv"><span>p-value</span><b>{pm["p"]:.3f} {chip("ผ่าน", "ok") if pm["p"] < 0.05 else chip("ไม่ผ่าน", "off")}</b></div>', dl=.15)
    chs.append(("bt-diff", "ความต่าง", chapter("bt-diff", 3, "บทที่ 3 · การเรียนรู้ช่วยจริงไหม", "แยกฝีมือออกจากความบังเอิญ", lead, body)))
    # 4 ข้าม + นโยบาย
    sk, lg = res.get("skip"), cp.get("legacy")
    extra = ""
    if sk and sk["skipped"].get("n"):
        def ln(lab, x):
            return (f'<div class="s-kv"><span>{e(lab)}</span><b>{x.get("n", 0)} ไม้ · {bt._fmt(x.get("win_rate"), "pct")} · '
                    f'{bt._fmt(x.get("profit"), "sgn")} (ROI {bt._fmt(x.get("roi"), "sgn")})</b></div>') if x.get("n") else ""
        gap = (sk["played"].get("roi") or 0) - (sk["skipped"].get("roi") or 0)
        extra += card("ผลของเกณฑ์ “ข้าม”", ln("เล่นทุกนัด", sk["all"]) + ln("เล่นเฉพาะไม้ที่ไม่ถูกข้าม", sk["played"]) + ln("ไม้ที่ถูกข้าม (เงา)", sk["skipped"])
                      + f'<div class="s-note">{"ไม้ที่ข้ามแย่กว่าไม้ที่เล่น (การข้ามน่าจะช่วย)" if gap > 0 else "ไม้ที่ข้ามดีกว่าหรือพอ ๆ กับไม้ที่เล่น (การข้ามยังไม่ช่วย)"}</div>')
    if lg:
        extra += card("นโยบายเดิม vs ด่านคัดกรอง",
                      f'<div class="s-kv"><span>ใช้ Rule ใหม่ทันที − ไม่เรียนรู้</span><b class="{"s-up" if lg["mean"] > 0 else "s-down"}">{lg["mean"]:+.3f} [{lg["lo"]:+.3f}, {lg["hi"]:+.3f}]</b></div>'
                      f'<div class="s-kv"><span>มีด่านคัดกรอง − ไม่เรียนรู้</span><b class="{"s-up" if cf["mean"] > 0 else "s-down"}">{cf["mean"]:+.3f} [{cf["lo"]:+.3f}, {cf["hi"]:+.3f}]</b></div>', dl=.1)
    if extra:
        chs.append(("bt-pol", "ข้าม/นโยบาย", chapter("bt-pol", 4, "บทที่ 4 · เกณฑ์ข้ามและนโยบาย Rule", "ตัวกรองช่วยอะไรบ้าง", "เทียบผลเมื่อใช้และไม่ใช้ตัวกรอง", f'<div class="s-grid">{extra}</div>')))
    import football_quant_v58 as _q
    chs.append(("bt-life", "Rule", lifecycle_chapter({"lifecycle": res.get("lifecycle") or {}, "learned_rules": res["learned"]}, dict(_q.DEFAULT_PARAMS), len(chs) + 1, "bt-life")))
    notes = ["ผลทั้งหมดคำนวณจากประวัติที่บันทึกในระบบ ฟันธงซ้ำด้วย features ที่เก็บไว้ ไม่ใช่ไม้ที่คุณเดิมพันจริง",
             "ทุกแบบเริ่มจากน้ำหนักเริ่มต้นเท่ากัน ทดสอบตั้งแต่ “เริ่มเรียนรู้จากศูนย์”",
             f"ข้อมูลน้อยกว่า {bt.MIN_RELIABLE} นัด ผลต่างเกือบทั้งหมดเป็นการสุ่ม · แม้ข้อมูลมาก ผลย้อนหลังก็ไม่รับประกันผลในอนาคต",
             "การสร้าง Rule ใหม่จากข้อมูลน้อยเสี่ยงจับรูปแบบบังเอิญ ซึ่งการทดสอบแบบ walk-forward นี้ช่วยเปิดเผยได้"]
    k = len(chs) + 1
    chs.append(("bt-note", "ข้อจำกัด", chapter("bt-note", k, f"บทที่ {k} · ข้อจำกัด", "อ่านผลอย่างระวัง", "สิ่งที่การทดสอบนี้บอกไม่ได้",
                                               card("", '<ul class="s-list">' + "".join(f"<li>{e(x)}</li>" for x in notes) + "</ul>"))))
    return S.story(chs, hero=hero)


def backtest_document(res):
    return S.document("Backtest: ไม่เรียนรู้ vs เรียนรู้ต่อเนื่อง", backtest_story(res), "Football Quant · ทดสอบย้อนหลังแบบ walk-forward")


# ============================================================================ หน้าบันทึกผล
def pending_cards(pend, sel):
    """การ์ดแมตช์ที่รอผล กดเพื่อเลือก (ส่งค่า id กลับ Python)"""
    if not pend:
        return S.plain('<div class="s-empty">ยังไม่มีสัญญาณที่รอผล — วิเคราะห์ในแท็บแรกโดยเปิด “บันทึกสัญญาณลงประวัติ”</div>')
    items = ""
    try:
        import rank as _R
    except Exception:  # noqa
        _R = None
    n_need = 0
    for i, r in enumerate(pend):
        fe, pk = r["features"], r["pick"]
        tier = pk.get("tier", "")
        gb, gl = "", ""
        try:                                           # เกรดจัดอันดับ A/B/C (เหมือนกล่องจัดอันดับ)
            g_ = _R.score(r) if _R else None
            t_ = g_["tier"] if g_ else None
            if g_ and t_ != "D" and g_["m"] and (g_["m"] != pk.get("market") or pk.get("skip")):
                gl = (f'<div class="s-xs" style="margin:-4px 0 8px;color:#a9b4c4">ไม้ของเกรด: <b>{e(g_["label"])}</b>'
                      + (f' · แทงที่ {e(g_["book"] or "")} @{g_["price"]:.2f}' if g_["price"] else "") + '</div>')
            if t_:
                gc_ = {"A": "#3ddc97", "B": "#60a5fa", "C": "#f5b942"}.get(t_, "#a9b4c4")
                gb = (f'<span style="display:inline-block;margin-right:8px;padding:0 7px;border-radius:7px;font-weight:900;font-size:.85rem;'
                      f'color:#0b0f14;background:{gc_}">{t_ if t_ != "D" else "ข้าม"}</span>')
        except Exception:  # noqa
            gb = ""
        rg = ""
        try:
            import regime as _G
            c_ = _G.classify(r)
            rg = chip(f'ช่อง {_G.NUM[c_["k"]]} · ' + (_G.label(r, c_) if c_["m"] else "ข้าม"), "acc" if c_["m"] else "off")
        except Exception:  # noqa
            rg = ""
        cn = ""
        try:                                           # บทสรุปบอกแทง แต่ยังไม่มีราคาปิดของตลาดไม้นั้น
            import verdict as _V
            nd_ = _V.closing_need(r)
            if nd_:
                n_need += 1
                cn = (f'<div class="s-xs" style="margin:2px 0 8px;padding:6px 9px;border-radius:8px;border:1px solid #f5b942;color:#f5b942">'
                      f'📷 ต้องส่งรูปราคาปิด <b>{e(nd_["market_th"])}</b> (ไม้บทสรุป: {e(nd_["label"])}) · {e(nd_["when"])}'
                      + (' · ใช้แผง "📌 ราคาปิดของไม้บทสรุป" ในหน้าต่างใส่ผล' if nd_["alt"] else "") + '</div>')
        except Exception:  # noqa
            cn = ""
        items += (f'<button class="s-sel s-rv{" on" if r["id"] == sel else ""}" style="--dl:{min(.04 * i, .5):.2f}s" data-act="{e(r["id"])}">'
                  f'<div class="tm">{gb}{e(fe["home"])} <span class="s-mut">vs</span> {e(fe["away"])}</div><div class="pk">{e(pk["label"])}</div>{gl}{cn}'
                  f'<div class="s-chips">{rg}{chip("ระดับ" + tier, "acc" if tier in ("สูง", "กลาง") else "off")}'
                  f'{chip("ข้าม", "warn") if pk.get("skip") else ""}'
                  + ((chip("มีราคาปิดแล้ว", "ok") if r.get("clv") else chip("ยังไม่มีราคาปิด", "off"))
                     if str(pk.get("market", ""))[:2] in ("HD", "OU") else "")
                  + (chip("เตะ " + str(fe.get("kickoff_th"))[5:16], "off") if fe.get("kickoff_th") else chip(r.get("created", ""), "off"))
                  + '</div></button>')
    need_h = (f'<div class="s-xs s-rv" style="margin:-4px 0 10px;color:#f5b942">📷 ต้องส่งรูปราคาปิด {n_need} คู่ (ไม้ที่บทสรุปบอกแทง · '
              'ราคาปิดคือตัวพิสูจน์ว่าบทสรุปได้ราคาดีกว่าตลาดจริง)</div>') if n_need else ""
    return S.plain(f'<div class="s-h s-rv"><span>รอผล {len(pend)} นัด · แตะการ์ดเพื่อเลือกแมตช์ที่จบแล้ว</span></div>{need_h}<div class="s-pickgrid">{items}</div>')


def settle_result(fe, pick, hg, ag, outcomes, r, pf, changes, new, life_changes, review=""):
    k = "w" if r > 0 else "l" if r < 0 else "p"
    word = q.result_word(r)
    skp = ' <span class="s-chip warn">ไม้เงา · ไม่นับเป็นไม้ที่เล่น</span>' if pick.get("skip") else ""
    hero = (f'<div class="s-result {k} s-rv"><div class="s-kick">ผลออกแล้ว</div><div class="sc">{e(fe["home"])} {hg} – {ag} {e(fe["away"])}</div>'
            f'<div class="s-sm s-mut">{e(pick["label"])}{skp}</div><div class="vd s-pop" style="--dl:.4s;margin-top:8px">{e(word)} '
            f'<span class="{"s-up" if pf > 0 else "s-down" if pf < 0 else ""}">{num(pf, 2, sign=True)}</span> หน่วย</div></div>')
    th = {"HDP_HOME": f"แฮนดิแคป {fe['home']}", "HDP_AWAY": f"แฮนดิแคป {fe['away']}", "OU_OVER": "สูง (Over)", "OU_UNDER": "ต่ำ (Under)",
          "X12_HOME": f"1X2 {fe['home']}", "X12_AWAY": f"1X2 {fe['away']}"}
    cells = "".join(f'<div class="s-kv s-rv" style="--dl:{.05 * i:.2f}s"><span>{e(th.get(mk, mk))}{" ★" if mk == pick["market"] else ""}</span>'
                    f'{chip(q.result_word(v[0]), "ok" if v[0] > 0 else "bad" if v[0] < 0 else "warn")}</div>' for i, (mk, v) in enumerate(outcomes.items()))
    body = card("ผลของทุกตลาด (Post-mortem)", cells)
    if changes:
        wr = "".join(f'<div class="s-kv"><span>{e(q.RULE_NAMES.get(k_, "Rule ที่เรียนรู้เอง"))} <span class="s-mut s-xs">{e(k_)}</span></span>'
                     f'<b class="{"s-up" if n_ > o_ else "s-down" if n_ < o_ else ""}">{o_:.2f} → {n_:.2f}</b></div>' for k_, (o_, n_, _) in changes.items())
        body += card("ระบบปรับน้ำหนัก Rule", wr, dl=.1)
    if life_changes:
        lab = {"active": "ใช้งาน", "shadow": "เงา", "retired": "ถอด", "พร้อมใช้": "พร้อมใช้ (รออนุมัติ)"}
        body += card("สถานะ Rule ที่กำลังทดลองที่เปลี่ยน", "".join(
            f'<div class="s-kv"><span><b>{e(x[0])}</b> {lab.get(x[1], x[1])} → {lab.get(x[2], x[2])}<div class="s-xs s-mut">{e(x[3])}</div></span></div>' for x in life_changes), dl=.15)
    if new:
        body += card("Rule ใหม่ที่ระบบสร้าง (เริ่มเป็นเงา)", "".join(
            f'<div class="s-kv"><span><b>{e(r_["id"])}</b> {e(" + ".join(r_["tags"]))} → {e(q.ROLE_TH[r_["role"]])}</span>'
            f'<b>ชนะ {r_["wr"]:.0%} จาก {r_["n"]} นัด</b></div>' for r_ in new), dl=.2)
    return S.plain(hero + f'<div class="s-grid">{review}{body}</div>')


def record_card(er):
    fe = er["features"]
    k = "ok" if er["pick_r"] > 0 else "bad" if er["pick_r"] < 0 else "warn"
    return S.plain(card("ผลที่บันทึกไว้",
                        f'<div class="s-mid">{e(fe["home"])} {er["score"][0]}–{er["score"][1]} {e(fe["away"])}</div>'
                        f'<div class="s-sm s-mut" style="margin:4px 0 8px">{e(er["pick"]["label"])}</div>'
                        + chips([(f'{q.result_word(er["pick_r"])} · {er["pick_profit"]:+.2f} หน่วย', k)] + ([(f'แก้ไขแล้ว {er["edits"]} ครั้ง', "warn")] if er.get("edits") else []))))


def edit_message(em):
    if em["kind"] == "edit":
        o, n = em["old"], em["new"]
        k = "w" if n["r"] > 0 else "l" if n["r"] < 0 else "p"
        head = (f'<div class="s-result {k} s-rv"><div class="s-kick">แก้สกอร์แล้ว · {e(em["title"])}</div>'
                f'<div class="sc" style="font-size:1.8rem">{o["score"][0]}-{o["score"][1]} → {n["score"][0]}-{n["score"][1]}</div>'
                f'<div class="s-sm">ผลสัญญาณ {e(q.result_word(o["r"]))} ({o["profit"]:+.2f}) → <b>{e(q.result_word(n["r"]))} ({n["profit"]:+.2f})</b></div></div>')
    else:
        head = (f'<div class="s-result p s-rv"><div class="s-kick">ยกเลิกผลแล้ว</div><div class="vd">{e(em["title"])}</div>'
                '<div class="s-sm">กลับเป็น “รอผล” (บันทึกผลใหม่ได้ด้านบน)</div></div>')
    wc = sorted(em["weight_changes"], key=lambda x: -abs((x[2] or 1.0) - (x[1] or 1.0)))[:8]
    body = "".join(f'<div class="s-kv"><span>{e(k_)} · {e(q.RULE_NAMES.get(k_, "Rule ที่เรียนรู้เอง"))}</span>'
                   f'<b>{("-" if a is None else f"{a:.2f}")} → {("ถูกลบ" if b is None else f"{b:.2f}")}</b></div>' for k_, a, b in wc)
    body += (f'<div class="s-note">คำนวณการเรียนรู้ใหม่จาก {em["replayed"]} นัด · Rule ที่ระบบสร้างเอง {em["rules_before"]} → {em["rules_after"]}</div>')
    return S.plain(head + card("ผลของการคำนวณการเรียนรู้ใหม่" + ("" if wc else " (น้ำหนัก Rule ไม่เปลี่ยน)"), body))


# ============================================================================ หน้าสำรองข้อมูล / ผู้ใช้
def sync_story(be_name, ok, err, last, n_hist, n_settled, n_rules, sheets):
    if not be_name:
        st_ = ("bad", "ยังไม่ได้เปิดซิงก์", "ข้อมูลจะหายเมื่อแอปรีสตาร์ท ตั้งค่าตามขั้นตอนด้านล่างครั้งเดียว")
    elif ok is False:
        st_ = ("bad", "ซิงก์มีปัญหา", err or "")
    else:
        st_ = ("ok", f"ซิงก์อัตโนมัติเปิดอยู่ · {be_name}", f"ซิงก์ล่าสุด {last or 'ยังไม่มีการซิงก์ในรอบนี้'}")
    k = {"ok": "w", "bad": "l"}[st_[0]]
    hero = (f'<div class="s-result {k} s-rv" style="text-align:left"><div class="s-kick">เก็บข้อมูลถาวร</div><div class="vd">{"" if st_[0] == "ok" else "!"} {e(st_[1])}</div>'
            f'<div class="s-sm" style="margin-top:4px">{e(st_[2])}</div>'
            + ('<div class="s-note">ใน Google Sheets มีชีต “ประวัติ” และ “น้ำหนัก Rule” ให้เปิดดูได้</div>' if sheets else "") + "</div>")
    kp = (f'<div class="s-kpis"><div class="s-kpi s-rv"><div class="t">รายการทั้งหมด</div><div class="v">{num(n_hist, 0)}</div></div>'
          f'<div class="s-kpi s-rv" style="--dl:.08s"><div class="t">บันทึกผลแล้ว</div><div class="v">{num(n_settled, 0)}</div></div>'
          f'<div class="s-kpi s-rv" style="--dl:.16s"><div class="t">Rule ที่ระบบสร้าง</div><div class="v">{num(n_rules, 0)}</div></div></div>')
    return S.plain(hero + kp)


def users_story(acc, admins, used_today, limit_of, role_th):
    users = acc.get("users") or {}
    total_today = sum(used_today(u) for u in users)
    kp = (f'<div class="s-kpis"><div class="s-kpi s-rv"><div class="t">Admin</div><div class="v">{num(len(admins), 0)}</div><div class="d">จาก Secrets</div></div>'
          f'<div class="s-kpi s-rv" style="--dl:.08s"><div class="t">User</div><div class="v">{num(sum(1 for u in users.values() if u["role"] == "user"), 0)}</div><div class="d">{acc["limits"]["user"]} ครั้ง/วัน</div></div>'
          f'<div class="s-kpi s-rv" style="--dl:.16s"><div class="t">Local</div><div class="v">{num(sum(1 for u in users.values() if u["role"] == "local"), 0)}</div><div class="d">{acc["limits"]["local"]} ครั้ง/วัน</div></div>'
          f'<div class="s-kpi s-rv" style="--dl:.24s"><div class="t">วิเคราะห์วันนี้</div><div class="v">{num(total_today, 0)}</div><div class="d">รวมผู้ใช้ที่เชิญ</div></div></div>')
    cards = "".join(f'<div class="s-sel s-rv" style="cursor:default"><div class="tm" style="overflow-wrap:anywhere">{e(a)}</div>'
                    f'<div class="s-chips" style="margin-top:6px">{chip("Admin", "acc")}{chip("ไม่จำกัด", "off")}</div></div>' for a in sorted(admins))
    for i, (em, u) in enumerate(sorted(users.items())):
        lim = limit_of(u["role"]) or 0
        used = used_today(em)
        cards += (f'<div class="s-sel s-rv" style="cursor:default;--dl:{min(.04 * i, .5):.2f}s"><div class="tm" style="overflow-wrap:anywhere">{e(em)}</div>'
                  f'<div class="s-chips" style="margin:6px 0 8px">{chip(role_th[u["role"]], "ok" if u["role"] == "user" else "")}{chip("เชิญ " + str(u.get("added", "")), "off")}</div>'
                  f'<div class="s-brow" style="margin:0;grid-template-columns:auto 1fr auto"><span class="s-xs s-mut">ใช้วันนี้</span>'
                  f'{bar(used / lim if lim else 1, "r" if lim and used >= lim else "t")}<span class="n s-sm">{used}/{lim}</span></div></div>')
    log = acc.get("log") or []
    tl = ""
    act_th = {"invite": "เชิญ", "role": "เปลี่ยนระดับ", "remove": "ลบ", "limits": "ตั้งโควตา", "reset": "รีเซ็ตโควตา"}
    for x in list(reversed(log))[:12]:
        tl += f'<div class="it"><div>{e(act_th.get(x[2], x[2]))} {e(x[3])} {e(x[4])}<small>{e(x[0])} · โดย {e(x[1])}</small></div></div>'
    body = kp + f'<div class="s-pickgrid" style="margin-top:14px">{cards}</div>'
    if tl:
        body += card("ประวัติการจัดการผู้ใช้", f'<div class="s-tl">{tl}</div>')
        body = body.replace('class="s-card s-rv', 'style="margin-top:14px" class="s-card s-rv', 1)
    return S.plain(body)

_LOADED_AT = __import__("time").time()  # เวลาที่โหลดโมดูลนี้เสร็จ · app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)


# ---------------------------------------------------------------- แท็บครึ่งแรก (fhalf.py)
def _fh_line(v):
    return f"{v:g}" if abs(v * 2 - round(v * 2)) < 1e-9 else f"{v - .25:g}/{v + .25:g}"


def _fh_v3(s_):
    """บรรทัดสรุป v3 (18 ธ.ค. 2026 · หยุดนับ)"""
    v = s_.get("v3") or {}
    m = v.get("money") or {}
    t = "" if not v.get("qual") else (f'{m["n"]} ไม้มีราคา กำไร {m["profit"]:+.2f} z {m["z"]:+.2f}' if m.get("n") else "ยังไม่มีไม้ที่มีราคา")
    out = "" if not v.get("qual") else (f'<div class="s-note" style="margin-top:6px">v3 ที่ลองใช้ (ทีมต่อฝั่งไหนก็ได้ ≥ 0.5/1 · เต็มเวลา ≥ 2.5/3 · ระบบหลักเลือกทีมต่อ · 18 ธ.ค. 2026 · หยุดนับ): '
           f'{v["qual"]} คู่ · {t}</div>')
    v4 = s_.get("v4") or {}
    m4 = v4.get("money") or {}
    if v4.get("qual"):
        t4 = (f'{m4["n"]} ไม้มีราคา กำไร {m4["profit"]:+.2f} z {m4["z"]:+.2f}' if m4.get("n") else "ยังไม่มีไม้ที่มีราคา")
        out += (f'<div class="s-note" style="margin-top:6px">v4 กฎเดิม (เจ้าบ้านต่อ ≥ 0.5/1 · เต็มเวลา ≥ 3 · 14–23 ธ.ค. 2026 · หยุดนับ): '
                f'{v4["qual"]} คู่ · {t4}</div>')
    return out


def fhalf_top(s_, fh):
    """ส่วนบนของแท็บครึ่งแรก: เกณฑ์ ความคืบหน้า ตัวเลขหลัก งานที่ต้องทำ"""
    g = s_["groups"]["all"]
    m = g["money"]
    need = fh.FH_NEED
    done = m["n"] >= need
    verdict = (("ผ่านเกณฑ์", "ok") if s_["pass"] else ("ไม่ผ่าน", "bad")) if done else (f'{m["n"]}/{need} ไม้', "acc")
    rule = chips([("ทีมต่อ ≥ 1.5 (ฝั่งไหนก็ได้)", "off"), ("สูง/ต่ำเต็มเวลา ≥ 3.5", "off"),
                  ("แทงสูงครึ่งแรก", "off"), (f"เริ่ม {fh.FH_FROM[:10]}", "off")])
    head = (f'<div class="s-card s-rv"><div class="s-h"><span>ตัวนับสูงครึ่งแรก</span>{chip(verdict[0], verdict[1])}</div>'
            f'{rule}<div style="margin:12px 0 6px">{bar(m["n"] / need, "t", "fat")}</div>'
            f'<div class="s-note">เกณฑ์ผ่าน (ตั้งก่อนเห็นผล): ครบ {need} ไม้ · กำไรเป็นบวก · z ≥ {fh.FH_Z:g} '
            f'· นับเฉพาะคู่ที่บันทึกราคาครึ่งแรกก่อนเตะ · ไม่เปลี่ยนไม้ของระบบใด</div>{_fh_v3(s_)}</div>')

    def kpi(t, v, d, cls=""):
        return f'<div class="s-kpi"><div class="t">{e(t)}</div><div class="v {cls}">{v}</div><div class="d">{d}</div></div>'
    if m["n"]:
        k1 = kpi("กำไร (ราคาจริง)", num(m["profit"], 2, sign=True), f'{m["n"]} ไม้ · {m["w"]}-{m["l"]} · ROI {m["profit"] / m["n"]:+.1%}',
                 "s-up" if m["profit"] >= 0 else "s-down")
        k2 = kpi("z เทียบคนแทงสุ่ม", f'{m["z"]:+.2f}', f'ต้องการ ≥ {fh.FH_Z:g}', "s-up" if m["z"] >= fh.FH_Z else "")
    else:
        k1 = kpi("กำไร (ราคาจริง)", "–", "ยังไม่มีไม้ที่จบ", "s-mut")
        k2 = kpi("z เทียบคนแทงสุ่ม", "–", f'ต้องการ ≥ {fh.FH_Z:g}', "s-mut")
    n5, h5, e5, _z5 = g["h05"]
    k3 = kpi("คู่เข้าเกณฑ์", f'{s_["qual"]}', f'รอผล {s_["pending"]} · มีราคาครึ่งแรก {s_["priced"]}')
    k4 = (kpi("ครึ่งแรกมีประตู", f'{h5 / n5:.0%}', f'คาด {e5 / n5:.0%} · {n5} คู่ที่มีสกอร์ครึ่งแรก') if n5
          else kpi("ครึ่งแรกมีประตู", "–", "ยังไม่มีสกอร์ครึ่งแรก", "s-mut"))
    kp = f'<div class="s-kpis s-rv" style="--dl:.05s;margin-top:12px">{k1}{k2}{k3}{k4}</div>'
    pend_np = s_.get("pend_noprice", 0)
    todo = []
    if pend_np:
        todo.append(("warn", f"{pend_np} คู่รอผล ยังไม่มีราคาครึ่งแรก", "ใส่ในช่อง ① ด้านล่างก่อนเตะ ไม่งั้นคู่นั้นไม่นับเงิน"))
    if s_["need_ht"]:
        todo.append(("warn", f'{len(s_["need_ht"])} คู่จบแล้ว ยังไม่มีสกอร์ครึ่งแรก', "ใส่ในช่อง ② ด้านล่าง"))
    if not todo:
        todo.append(("ok", "ไม่มีงานค้าง", "คู่ใหม่ที่เข้าเกณฑ์จะขึ้นที่นี่หลังวิเคราะห์"))
    td = "".join(f'<div class="s-cmprow" style="margin-top:8px"><div class="nm"><span>{e(t)}</span>{chip("ต้องทำ" if k == "warn" else "เรียบร้อย", k)}</div>'
                 f'<div class="sub">{e(sub)}</div></div>' for k, t, sub in todo)
    return S.plain(head + kp + card("งานที่ต้องทำ", td, dl=.1))


def fhalf_bottom(s_, fh):
    """ส่วนล่างของแท็บครึ่งแรก: เทียบกลุ่ม คู่ล่าสุด ผลศึกษาย้อนหลัง"""
    body = ""
    rows = ""
    for i, (k, lab) in enumerate((("all", "ทั้งหมดที่เข้าเกณฑ์"), ("home", "เจ้าบ้านต่อ"), ("away", "ทีมเยือนต่อ"))):
        g = s_["groups"][k]
        mm, (ng, a, ex) = g["money"], g["goals"][:3]
        n5, h5, e5 = g["h05"][:3]
        nums = []
        if mm["n"]:
            c_ = "s-up" if mm["profit"] > 0 else "s-down" if mm["profit"] < 0 else "s-mut"
            nums.append(f'<span>เงิน {mm["n"]} ไม้</span><span class="{c_}">{mm["profit"]:+.2f} ({mm["profit"] / mm["n"]:+.1%})</span>'
                        f'<span>z {mm["z"]:+.2f}</span>')
        else:
            nums.append('<span class="s-mut">ยังไม่มีไม้ที่มีราคา</span>')
        if ng:
            nums.append(f'<span>ประตูครึ่งแรก {a} / คาด {ex:.1f}</span><span>มีประตู {h5 / n5:.0%} / คาด {e5 / n5:.0%}</span>')
        rows += (f'<div class="s-cmprow s-rv{" main" if k == "all" else ""}" style="--dl:{.04 * i:.2f}s;margin-top:8px">'
                 f'<div class="nm"><span>{e(lab)}</span>{chip(str(g["n"]) + " คู่", "off")}</div>'
                 f'<div class="nums">{"".join(nums)}</div></div>')
    body += card("เทียบกลุ่ม", rows + '<div class="s-note" style="margin-top:8px">“คาด” = ประตูคาดหมายจากราคาสูง/ต่ำเต็มเวลา × '
                 f'{fh.FH_SHARE:.1%} (สัดส่วนครึ่งแรกเฉลี่ย) · ใช้ดูประกอบ ตัดสินจากเงินที่ราคาจริงเท่านั้น</div>')
    done = s_["groups"]["all"]["rows"]
    if done:
        lst = ""
        for i, x in enumerate(reversed(done[-30:])):
            r, f_ = x["rec"], x["rec"]["fh"]
            fe = r["features"]
            hv = x.get("hv")
            if hv:
                p_ = q.profit(hv, f_["over"])
                res = chip(f'{p_:+.2f}', "ok" if p_ > 0 else "bad" if p_ < 0 else "off")
                price = f'สูง {_fh_line(f_["line"])} @{f_["over"]:.2f}'
            else:
                res, price = chip("ไม่มีราคา", "off"), "ไม่มีราคาครึ่งแรก"
            sub = (f'ครึ่งแรก {f_["ht"][0]}-{f_["ht"][1]} · จบ {r["score"][0]}-{r["score"][1]} · {price} · '
                   f'{e(fe["home"] if fe["line_c"] < 0 else fe["away"])} ต่อ {abs(fe["line_c"]):g} · เต็มเวลา {fe["ou_c"]:g}' + (f' · คาดครึ่งแรก {x["mdl"]["lam1"]:.2f}' if x["mdl"] else ""))
            lst += (f'<div class="s-cmprow s-rv" style="--dl:{min(.02 * i, .3):.2f}s;margin-top:8px"><div class="nm">'
                    f'<span>{e(fe["home"])} vs {e(fe["away"])}</span>{res}</div><div class="sub">{e(sub)}</div></div>')
        body += card(f"คู่ที่นับแล้ว · ล่าสุด {min(len(done), 30)} คู่", lst, dl=.05)
    mx = max(x[3] for x in fh.STUDY)
    st_rows = ""
    for gname, n_, hit, exc, z in fh.STUDY:
        main = "เกณฑ์นี้" in gname
        st_rows += (f'<div class="s-cmprow{" main" if main else ""}" style="margin-top:8px"><div class="nm"><span>{e(gname)}</span>'
                    f'{chip(f"{exc:+.1%}", "acc" if main else "off")}</div>'
                    f'<div class="sub">{n_:,} คู่ · ครึ่งแรกมีประตู {hit:.1%} · z {z:+.2f}</div>'
                    f'<div style="margin-top:6px">{bar(exc / mx, "t" if main else "n", "thin")}</div></div>')
    body += card("ผลศึกษาย้อนหลัง · ยุโรป 17 ลีก 36,420 คู่",
                 '<div class="s-note">ป้ายขวา = ครึ่งแรกมีประตูเกินที่ตลาดคาด (ก่อนหักค่าน้ำ)</div>' + st_rows
                 + '<div class="s-note" style="margin-top:10px">สรุป: เข้าบ่อยจริง แต่ตลาดรู้อยู่แล้วเกือบทั้งหมด · ส่วนเกินมาจากราคาเต็มเวลาสูงเป็นหลัก '
                   '· v3 (เพิ่มเต็มเวลา 2.5/3 และทีมเยือนต่อ) ได้คู่มากขึ้นราว 2 เท่า แต่ส่วนเกินบางลง (+3.6% จาก +5.1%) จึงกลับมาใช้เกณฑ์นี้ '
                   '· ส่วนเกิน 4-5% บางกว่าค่าน้ำครึ่งแรกปกติ 5-7% · ข้อมูลชุดนั้นไม่มีราคาครึ่งแรกจริง '
                   'จึงต้องเก็บราคาจริงก่อนเตะเพื่อพิสูจน์</div>', dl=.1)
    return S.plain(body)

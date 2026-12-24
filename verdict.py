"""บทสรุปไม้เดียวของคู่ (16 ธ.ค. 2026 · ผู้ใช้ขอ: รวมข้อความและคำเตือนในการ์ดทั้งหมดของคู่นั้น สรุปเหลือคำตอบเดียวพร้อมเหตุผล
และถ้ามีระบบใหม่ ต้องมาเพิ่มในบทสรุปนี้ด้วย -> ดู SOURCES ด้านล่าง และกติกาใน CLAUDE.md)

ลำดับการตัดสิน (ตั้งก่อนเห็นผลไปข้างหน้า ห้ามเลื่อน · ใช้เหตุผลและราคา ไม่ใช้อัตราชนะในอดีต):
  1. ตัวแยกสถานการณ์ราคา (regime) บอกว่าคู่นี้ใช้ระบบไหน: ช่อง ①②④ = ไม้ของช่อง · ช่อง ③⑤ = ไม่มีไม้จากช่อง
  2. ช่องให้ข้าม แต่เกรด A (หลักฐานราคาแข็ง) -> ใช้ไม้ของเกรด A
  3. หลักฐานขัดกัน (เกรด A/B ชี้อีกฝั่งของตลาดเดียวกัน) -> ข้าม
  4. ไม่มีราคาให้แทง -> ข้าม
  5. ตรวจข้อมูล: เหย้า/เยือนอาจสลับ · มีข้อผิดปกติร้ายแรง · ราคาดีสุดมาจากเจ้าที่อาจอ่านผิด -> "ตรวจราคาก่อนแทง"
ความหนักแน่น: ช่องกับเกรด A/B ชี้ไม้เดียวกัน = หนักแน่น · มีหลักฐานทางเดียว = ปกติ
ระบบอื่นทั้งหมด (ระบบหลัก มิกซ์ ตัดสินใจสุดท้าย สวนต่อ ไม้ต่อไม้ ...) แสดงเป็น "เห็นด้วย/ไม่เห็นด้วย" ไม่ได้ใช้ตัดสิน
วัดผล: แทง 1 หน่วยที่ราคาดีที่สุด · ผ่าน = ครบ 150 ไม้ · กำไรเป็นบวก · CLV เฉลี่ยเป็นบวก
"""
import football_quant_v58 as q

VERD_VER = 1
VERD_FROM = "2026-12-16 09:00"
VERD_NEED = 150


# ----------------------------------------------------------------------------- แหล่งที่บทสรุปอ่าน
# ทุกระบบ/ตัวกรองที่แสดงในการ์ดวิเคราะห์ต้องอยู่ในรายการนี้ (เพิ่มระบบใหม่ = เพิ่มฟังก์ชันที่นี่)
# แต่ละตัวคืน {"name", "role", "m" (ตลาดที่ชี้/None), "note"}
#   role: "router" = ตัดสินว่าใช้ระบบไหน · "evidence" = หลักฐาน value · "compare" = แสดงเทียบ (ไม่ใช้ตัดสิน)
def _src_regime(rec, ctx):
    import regime as G
    c = G.classify(rec)
    ctx["regime"] = c
    nm, sy, why = G.REGIMES[c["k"]]
    return {"name": f"ตัวแยกสถานการณ์ราคา (ช่อง {G.NUM[c['k']]})", "role": "router", "m": c["m"],
            "note": f"{nm} → {sy} · {why}"}


def _src_grade(rec, ctx):
    import rank as R
    g = R.score(rec)
    ctx["grade"] = g
    t = g["tier"]
    return {"name": f"เกรด {t}" if t != "D" else "เกรด (ข้าม)", "role": "evidence" if t in ("A", "B") else "compare",
            "m": g["m"], "note": R.TIERS[t] + (" · ระบบที่เสนอ: " + ", ".join(g["why"]) if g.get("why") else "")}


def _src_dpick(rec, ctx):
    import dpick as DP
    d = DP.evaluate(rec)
    ctx["dpick"] = d
    out = []
    for r in d["rows"]:
        if r["sys"] == DP.NO_VALUE:                  # ระบบหลักแสดงจาก _src_main แล้ว
            continue
        out.append({"name": r["sys"], "role": "compare", "m": r["m"] if r["ok"] else None, "note": r["why"]})
    p1, p2 = d.get("pick"), d.get("pick2")
    out.append({"name": "ตัดสินไม้ต่อไม้", "role": "compare", "m": p1["m"] if p1 else None,
                "note": f"EV {p1['ev']:+.1%} ที่ {p1['book']}" if p1 else "ไม่มีระบบไหนเงื่อนไขครบ"})
    out.append({"name": "ไม้ต่อไม้ V2", "role": "compare", "m": p2["m"] if p2 else None,
                "note": f"EV {p2['ev']:+.1%} ที่ {p2['book']}" if p2 else "ไม่มีระบบไหนเงื่อนไขครบ (ไม่นับระบบหลัก)"})
    return out


def _src_main(rec, ctx):
    p = rec.get("pick") or {}
    m = p.get("market") if (p.get("market") in q._PAIR4 and not p.get("skip")) else None
    return {"name": "ระบบหลัก", "role": "compare", "m": m,
            "note": "ไม่มีหลักฐาน value (ย้อนหลังติดลบราวค่าต๋ง)" if m else "ให้ข้าม"}


def _src_mix(rec, ctx):
    p = rec.get("pick") or {}
    out = []
    bl = p.get("blend")
    if isinstance(bl, dict):
        out.append({"name": "ระบบมิกซ์", "role": "compare", "m": bl.get("m"), "note": bl.get("why", "")})
    try:
        fv = q.final_apply(p.get("final"), rec.get("features") or {}) if p.get("final") else None
    except Exception:  # noqa
        fv = None
    if p.get("final"):
        out.append({"name": "ตัดสินใจสุดท้าย (โหวต)", "role": "compare", "m": (fv or {}).get("market"),
                    "note": (p.get("final") or {}).get("rule", "")})
    try:
        import mix2 as M2
        d = M2.decide(rec, bl.get("m") if isinstance(bl, dict) else None)
        out.append({"name": "ระบบมิกซ์ V2", "role": "compare", "m": d.get("m"), "note": d.get("why", "")})
    except Exception:  # noqa
        pass
    return out


def _src_flow(rec, ctx):
    import flowsrc as FS
    d = FS.classify(rec)
    tag = d.get("tag")
    txt = {"news": "การไหลมี 1X2 รองรับ (น่าจะมีข้อมูลจริง)", "unbacked": "แฮนดิแคปขยับแต่ 1X2 ไม่ตาม (ไม่มีข้อมูลรองรับ)"}.get(tag, "ราคานิ่ง / ไม่มีสัญญาณการไหล")
    return {"name": "ที่มาการไหล", "role": "compare", "m": None, "note": txt}


# ----------------------------------------------------------------------------- ตัวชี้วัดราคารายเจ้า (16 ธ.ค. 2026 · แสดงเทียบ ไม่เปลี่ยนคำตอบ)
# ใช้ราคารายเจ้าที่เก็บในระเบียน (match.books_c เริ่ม 14 ธ.ค. 2026) · ตัดเจ้าที่อ่านยาก · เจ้าที่ราคาเหมือนกันทุกช่อง (เช่น GK8 = OLE777) นับเป็นเจ้าเดียว
# เกณฑ์ที่ตั้งไว้ก่อนดูผลไปข้างหน้า (ดูอย่างเดียว ตัดสินเมื่อกลุ่มละ IND_NEED ไม้): คาดว่า "เข้าข้างไม้" ดีกว่า "สวนไม้" และ "ตรงกัน" ดีกว่า "ห่างกัน" ทั้งกำไรและ CLV
IND_NEED = 100
_W_STEP = 0.03          # ค่าน้ำขยับน้อยกว่านี้ = นิ่ง


def _books(rec):
    """-> [(ชื่อ, hdp_open, hdp_cur, ou_open, ou_cur)] ไม่ซ้ำ ไม่มีเจ้าที่อ่านยาก"""
    out, seen = [], {}
    for b in (rec.get("match") or {}).get("books_c") or []:
        if not isinstance(b, list) or len(b) < 5:
            continue
        try:
            if q.excluded_book(b[0]):
                continue
        except Exception:  # noqa
            pass
        key = repr(b[1:5])
        if key in seen:                              # ราคาเหมือนกันทุกช่อง = แหล่งเดียวกัน
            out[seen[key]] = (out[seen[key]][0] + "=" + str(b[0]),) + out[seen[key]][1:]
            continue
        seen[key] = len(out)
        out.append(tuple([str(b[0])] + list(b[1:5])))
    return out


def _side_px(m, row, cur):
    """ไม้ m ในเจ้านี้ -> (เรตจากมุมฝั่งที่แทง [ยิ่งน้อยยิ่งแพง], ค่าน้ำฝั่งที่แทง) หรือ None"""
    if m.startswith("HDP"):
        x = row[2] if cur else row[1]
        if not x:
            return None
        return (x[0], x[1]) if m == "HDP_HOME" else (-x[0], x[2])
    x = row[4] if cur else row[3]
    if not x:
        return None
    return (-x[0], x[1]) if m == "OU_OVER" else (x[0], x[2])   # สูง: เส้นขึ้น = แพงขึ้น · ต่ำ: เส้นลง = แพงขึ้น


def move_agree(rec, m):
    """ราคาแต่ละเจ้าขยับจากเปิดไปทางไหน เทียบกับไม้ m -> {"k": for/against/mixed/flat/none, "txt"}"""
    bs = _books(rec)
    if not m or not bs:
        return {"k": "none", "txt": "ไม่มีราคารายเจ้า (ระเบียนก่อน 14 ธ.ค.)"}
    fo, ag, fl = [], [], []
    for row in bs:
        o, c = _side_px(m, row, False), _side_px(m, row, True)
        if not o or not c:
            continue
        if c[0] < o[0] - 1e-9 or (abs(c[0] - o[0]) < 1e-9 and c[1] <= o[1] - _W_STEP):
            fo.append(row[0])                        # ฝั่งที่แทงแพงขึ้น = ตลาดเข้าข้างไม้นี้
        elif c[0] > o[0] + 1e-9 or (abs(c[0] - o[0]) < 1e-9 and c[1] >= o[1] + _W_STEP):
            ag.append(row[0])
        else:
            fl.append(row[0])
    n = len(fo) + len(ag) + len(fl)
    if not n:
        return {"k": "none", "txt": "ไม่มีราคารายเจ้าของตลาดนี้"}
    k = ("for" if fo and not ag and len(fo) * 2 >= n else "against" if ag and not fo and len(ag) * 2 >= n
         else "mixed" if fo and ag else "flat")
    th = {"for": "ราคาขยับเข้าข้างไม้นี้", "against": "ราคาขยับสวนไม้นี้", "mixed": "เจ้าขยับคนละทาง", "flat": "ราคานิ่ง"}[k]
    det = " · ".join(x for x in (f"เข้า {', '.join(fo)}" if fo else "", f"สวน {', '.join(ag)}" if ag else "",
                                f"นิ่ง {', '.join(fl)}" if fl else "") if x)
    return {"k": k, "txt": f"{th} ({det})"}


def dispersion(rec, m, skip_book=None):
    """ราคาปัจจุบันของแต่ละเจ้าตรงกันแค่ไหน (ไม่นับเจ้าที่แทง: ราคาหลุดของเจ้านั้นคือเหตุผลที่แทง) -> {"k": tight/mid/wide/none, "txt"}"""
    bs = _books(rec)
    if skip_book:
        sk = q._book_key(skip_book)
        bs = [b for b in bs if not any(q._book_key(x) == sk for x in b[0].split("="))]
    px = [(row[0], _side_px(m, row, True)) for row in bs] if m else []
    px = [(n, p) for n, p in px if p]
    if len(px) < 2:
        return {"k": "none", "txt": "ราคารายเจ้าไม่พอเทียบ"}
    lines = {}
    for n, p in px:
        lines.setdefault(round(p[0], 2), []).append((n, p[1]))
    main = max(lines.values(), key=len)
    off = len(px) - len(main)
    ws = [w for _, w in main]
    rng = max(ws) - min(ws)
    k = "wide" if (off * 3 >= len(px) or rng > 0.15) else "tight" if (off == 0 and rng <= 0.08) else "mid"
    th = {"tight": "ราคาตรงกัน", "mid": "ราคาต่างกันเล็กน้อย", "wide": "ราคาห่างกันมาก (ตลาดไม่แน่ใจ หรืออ่านรูปผิด)"}[k]
    return {"k": k, "txt": f"{th} · {len(main)}/{len(px)} เจ้าเรตเดียวกัน · ค่าน้ำห่าง {rng:.2f}" + (" (ไม่นับเจ้าที่แทง)" if skip_book else "")}


def fake_move(rec):
    """เรตกลางขยับ ≥ 0.5 ลูก แต่ไม่มีเจ้าไหนขยับถึง = เรตกลางพลิกเพราะนับเจ้าคนละกลุ่ม (เคส QPR U21 15 ธ.ค. 2026: 4 -> 3.25)
    -> ข้อความ/None"""
    m = rec.get("match") or {}
    bs = _books(rec)
    if len(bs) < 2:
        return None
    out = []
    for key, i_o, i_c, nm in (("hdp", 1, 2, "แฮนดิแคป"), ("ou", 3, 4, "สูง/ต่ำ")):
        try:
            sh = abs(float(m[key]["current"]["line"]) - float(m[key]["open"]["line"]))
        except (KeyError, TypeError, ValueError):
            continue
        per = [abs(r[i_c][0] - r[i_o][0]) for r in bs if r[i_o] and r[i_c]]
        if sh >= 0.5 - 1e-9 and per and max(per) < 0.5 - 1e-9:
            out.append(f"{nm}: เรตกลางขยับ {sh:g} ลูก แต่ไม่มีเจ้าไหนขยับเกิน {max(per):g} ลูก "
                       "(เรตกลางพลิกเพราะนับเจ้าคนละกลุ่ม ไม่ใช่ราคาขยับจริง · สัญญาณเรตขยับของคู่นี้เชื่อไม่ได้)")
    return " · ".join(out) or None


def indicators(rec, m, book=None, bias=None):
    out = {"move": move_agree(rec, m), "disp": dispersion(rec, m, book)}
    if bias is not None:                             # สกอร์จริงเทียบที่ตลาดคาด ในกลุ่มของคู่นี้ (review.py · 16 ธ.ค. 2026)
        import review as RV
        out["score"] = RV.score_ind(rec, m, bias)
    return out


def _src_ai(rec, ctx):
    """ปุ่ม AI วิเคราะห์ (askai.py · 17 ธ.ค. 2026 ผู้ใช้สั่ง) · ดูเทียบ จนกว่าจะผ่านเกณฑ์ไปข้างหน้า (100 ไม้ · กำไร/CLV บวก)"""
    a = rec.get("ai") or {}
    if not a.get("act"):
        return []
    bet = a["act"] == "bet" and a.get("m")
    conf = {"low": "มั่นใจต่ำ", "medium": "มั่นใจกลาง", "high": "มั่นใจสูง"}.get(a.get("conf"), "")
    note = ("" if bet else "ข้าม · ") + (conf + " · " if conf else "") + (a.get("summary") or "")[:140]
    return {"name": "AI วิเคราะห์", "role": "compare", "m": a.get("m") if bet else None,
            "note": note + " · ดูเทียบ (เริ่มนับ 17 ธ.ค. 2026)"}


def _src_green(rec, ctx):
    """กรอบ 🧭 CLV อัตโนมัติ 4 กฎ (greenflow.py · 20 ธ.ค. 2026 ผู้ใช้สั่ง) · ดูเทียบ · มีเกณฑ์/แถวของตัวเองใน gate"""
    import greenflow as GF
    s = GF.signal(rec)
    rule, m = GF.rule_of(s)
    out = []
    for k, nm in (("green", GF_NAME), ("fade", YF_NAME), ("one", OF_NAME), ("warn1", WF_NAME)):
        if not s:
            note = "กรอบ CLV อัตโนมัติไม่มีสี (ไม่มีราคาเปิด)"
        else:
            col = {"green": "เขียว", "yellow": "เหลือง", "flat": "ราคาไม่ขยับ"}[s["color"]]
            col += f" · ⚠️ {len(s['warn'])}/{len(s['rels'])} ระบบ" if s["warn"] else ""
            how = {"green": "ตาม" + s["who"], "fade": "สวน" + s["who"],
                   "one": "ตาม" + next((x[0] for x in s["rels"] if x[2] == "green"), ""),
                   "warn1": "สวน" + next((x[0] for x in s["rels"] if x[2] == "yellow"), "")}[k]
            note = how + " · " + col if rule == k else "ข้าม · " + col
        out.append({"name": nm, "role": "compare", "m": m if rule == k else None,
                    "note": note + f" · นับตั้งแต่ {GF.RULES[k]['from'][:16]}"})
    mr, mm = GF.main_rule(s)                           # ระบบหลักอย่างเดียว (21 ธ.ค. 2026 ผู้ใช้สั่ง)
    x = next((x for x in (s or {}).get("rels") or () if x[0] == "ระบบหลัก"), None)
    for k, nm in (("mfol", MF_NAME), ("mfade", MFX_NAME)):
        if mr == k:
            note = "ระบบหลัก ✅ ราคาไหลเข้า → ตาม" if k == "mfol" else "ระบบหลัก ⚠️ ราคาไหลสวน → แทงอีกฝั่ง"
        else:
            note = "ข้าม · " + ("ระบบหลักไม่มีข้อมูลราคาเปิด" if not x else {"green": "ระบบหลัก ✅", "yellow": "ระบบหลัก ⚠️", "flat": "ระบบหลัก ➖ ราคาไม่ขยับ"}[x[2]])
            if x and x[2] != "flat" and not mr:
                note += " · มีระบบเลือกคนละตลาด (แฮนดิแคป/สูงต่ำ)"
        out.append({"name": nm, "role": "compare", "m": mm if mr == k else None,
                    "note": note + f" · นับตั้งแต่ {GF.RULES[k]['from'][:16]}"})
    return out


REST_NAME = "😴 วันพัก/ตัวเจ็บ (API-Football)"
REST_DIFF = 2                     # วัน: พักมากกว่าอีกฝั่งอย่างน้อยเท่านี้ = ได้เปรียบ
INJ_DIFF = 2                      # คน: ตัวขาดแน่ (Missing Fixture) น้อยกว่าอีกฝั่งอย่างน้อยเท่านี้ = ได้เปรียบ


def _src_rest(rec, ctx):
    """😴 วันพัก + ตัวเจ็บ/แบน จาก API-Football (24 ธ.ค. 2026 เจ้าของสั่ง · ดูเทียบ · เกณฑ์ตั้งก่อนเริ่มนับ ห้ามเลื่อน)
    คะแนน = วันพัก (เหย้า − เยือน ≥ 2 → +1 · ≤ −2 → −1) + ตัวขาดแน่ (เยือน − เหย้า ≥ 2 → +1 · ≤ −2 → −1)
    บวก = แฮนดิแคปเจ้าบ้าน · ลบ = แฮนดิแคปทีมเยือน · 0 = ไม่ชี้ · นับใน 🏁 แบบแหล่งในบทสรุป (60 ไม้ CLV ≥ +1% z ≥ 2)"""
    c = rec.get("af_ctx")
    if not c:
        return []
    rs, inj = c.get("rest") or [None, None], c.get("inj") if c.get("inj_ok") else None
    sc, why = 0, []
    if None not in rs:
        d = rs[0] - rs[1]
        sc += 1 if d >= REST_DIFF else (-1 if d <= -REST_DIFF else 0)
        why.append(f"พัก {rs[0]:g}/{rs[1]:g} วัน")
    n14 = c.get("n14") or [None, None]
    if None not in n14:
        why.append(f"14 วันเล่น {n14[0]}/{n14[1]} นัด")
    if inj:
        d = inj[1] - inj[0]
        sc += 1 if d >= INJ_DIFF else (-1 if d <= -INJ_DIFF else 0)
        qq = c.get("q") or [0, 0]
        why.append(f"ขาดแน่ {inj[0]}/{inj[1]} คน (ไม่แน่ {qq[0]}/{qq[1]})")
    else:
        why.append("ไม่มีข้อมูลตัวเจ็บ")
    m = "HDP_HOME" if sc > 0 else ("HDP_AWAY" if sc < 0 else None)
    return {"name": REST_NAME, "role": "compare", "m": m,
            "note": ("ชี้ " + ("เจ้าบ้าน" if sc > 0 else "ทีมเยือน") if m else "ไม่ชี้") + " · เหย้า/เยือน: " + " · ".join(why)}


GF_NAME = "กรอบเขียวไม่มี ⚠️ ไม้เหมือนกัน"
YF_NAME = "กรอบเหลือง ⚠️ ทุกระบบ ไม้เหมือนกัน (สวน)"
OF_NAME = "กรอบเหลือง ✅ 1 เสียง (ตาม ✅)"
WF_NAME = "กรอบเขียว ⚠️ 1 เสียง (สวน ⚠️)"
MF_NAME = "กรอบ 🧭 ระบบหลัก ✅ (ตาม)"
MFX_NAME = "กรอบ 🧭 ระบบหลัก ⚠️ (สวน)"
SOURCES = (_src_regime, _src_grade, _src_dpick, _src_main, _src_mix, _src_flow, _src_ai, _src_green, _src_rest)


# ----------------------------------------------------------------------------- ตรวจข้อมูล
def _data_problems(rec, ctx):
    p, m = rec.get("pick") or {}, rec.get("match") or {}
    out = []
    if p.get("verify_fail"):
        out.append("เหย้า/เยือนอาจสลับกัน")
    for c in (m.get("critical") or [])[:2]:
        out.append(str(c))
    fm = fake_move(rec)
    if fm:
        out.append(fm)
    return out


def _book_flag(rec, book):
    import story_pages as SP
    for w in rec.get("warns") or []:
        if SP.warn_level(w) == "red" and book and SP._same_book(book, SP._warn_book(w)):
            return f"ราคา {book} อาจอ่านผิด ({str(w)[:60]})"
    return None


def _lab(rec, m):
    """ชื่อไม้ไม่มีราคา (ราคาที่แทงแสดงแยก = ราคาดีที่สุด)"""
    import re
    try:
        t = q.pick_label(None, rec.get("features") or {}, m)[1]
    except Exception:  # noqa
        t = m
    return re.sub(r"\s*@\s*[0-9.]+\s*$", "", str(t))


def decide(rec, bias=None):
    """-> {"act": "bet"/"skip"/"check", "m", "label", "book", "price", "ev", "conf", "why": [..], "against": [..],
           "checks": [..], "agree": [...], "disagree": [...], "silent": [...], "sources": [...]}"""
    ctx = {}
    srcs = []
    for fn in SOURCES:
        try:
            r = fn(rec, ctx)
        except Exception:  # noqa
            continue
        srcs += r if isinstance(r, list) else [r]
    c, g = ctx.get("regime") or {}, ctx.get("grade") or {}
    out = {"act": "skip", "m": None, "label": "ข้าม", "book": None, "price": None, "ev": None, "conf": None,
           "why": [], "against": [], "checks": [], "sources": srcs}
    import regime as G
    k = c.get("k")
    gm = g.get("m") if g.get("tier") in ("A", "B") else None
    # 1-2 ช่องตัดสิน / เกรด A
    if c.get("m"):
        m, book, price, ev = c["m"], c.get("book"), c.get("price"), c.get("ev")
        out["why"].append(f"คู่นี้อยู่ช่อง {G.NUM[k]} ({G.REGIMES[k][0]}) → ใช้{G.REGIMES[k][1]}: {G.REGIMES[k][2]}")
    elif g.get("tier") == "A" and gm:
        m, book, price, ev = gm, g.get("book"), g.get("price"), g.get("ev")
        out["why"].append(f"ช่อง {G.NUM.get(k, '?')} ให้ข้าม แต่เป็นเกรด A (หลักฐานราคาแข็ง: {', '.join(g.get('why') or [])})")
    else:
        m = None
        if k:
            out["why"].append(f"คู่นี้อยู่ช่อง {G.NUM[k]} ({G.REGIMES[k][0]}) → {G.REGIMES[k][1]}: {G.REGIMES[k][2]}")
        if g.get("tier") == "B" and gm:
            out["why"].append(f"เกรด B ({', '.join(g.get('why') or [])}) มีเหตุผลข้อเดียว ไม่พอให้แทงเมื่อช่องให้ข้าม")
        elif g.get("tier") == "C":
            out["why"].append("มีแค่ระบบหลักเลือก ไม่มีหลักฐาน value" + (f" (EV {g['ev']:+.1%} ที่ราคาดีสุด)" if g.get("ev") is not None else ""))
    # 3 หลักฐานขัดกัน
    if m and gm and gm != m and q._PAIR4.get(gm) == m:
        out["against"].append(f"เกรด {g['tier']} ชี้อีกฝั่ง ({_lab(rec, gm)}) หลักฐานขัดกัน")
        m = None
    # 4 ราคา
    if m and not price:
        out["against"].append("ไม่มีราคาให้แทง")
        m = None
    agree, disagree, silent = [], [], []          # ข้าม: ระบบที่ยังเสนอไม้ = "ไม่เห็นด้วย" (ถูกตัดสินให้ข้าม)
    for s in srcs:
        if s["role"] == "router" or not s["m"]:
            silent.append(s)
        elif m and s["m"] == m:
            agree.append(s)
        else:
            disagree.append(s)
    out.update(agree=agree, disagree=disagree, silent=silent, ind=None)
    if not m:
        out["checks"] = [x for x in _data_problems(rec, ctx) if "เรตกลางขยับ" in x]   # ข้ามอยู่แล้ว แต่บอกว่าช่องอาจผิดเพราะเรตขยับปลอม
        return out
    out["ind"] = indicators(rec, m, book, bias)
    out.update(act="bet", m=m, label=_lab(rec, m), book=book, price=price, ev=ev,
               conf="หนักแน่น" if (gm == m and c.get("m") == m) else "ปกติ")
    if gm == m and c.get("m") == m:
        out["why"].append(f"เกรด {g['tier']} ชี้ไม้เดียวกัน ({', '.join(g.get('why') or [])})")
    if ev is not None:
        out["why"].append(f"แทงที่ {book} @{price:.2f} (ราคาดีที่สุด) · EV {ev:+.1%}")
    # 5 ตรวจข้อมูล
    out["checks"] = _data_problems(rec, ctx)
    bf = _book_flag(rec, book)
    if bf:
        out["checks"].append(bf)
    if out["checks"]:
        out["act"] = "check"
    return out


# ----------------------------------------------------------------------------- ราคาปิดที่ต้องส่ง (การ์ดรอผล)
def closing_need(rec, now=None):
    """คู่ที่บทสรุปบอกแทง/ตรวจราคา แต่ยังไม่มีราคาปิดของตลาดไม้นั้น -> {"label", "market_th", "alt", "when"} หรือ None
    CLV คือตัววัดหลักของบทสรุป: ไม้ที่ไม่มีราคาปิด = พิสูจน์ไม่ได้"""
    from datetime import datetime, timedelta
    import rank as R
    d = decide(rec)
    if d["act"] == "skip" or not d["m"] or d["m"][:2] not in ("HD", "OU"):
        return None
    alt = q.needs_alt_clv(rec, d["m"])
    have = (rec.get("clv_alt") or {}).get("m", "")[:2] == d["m"][:2] if alt else bool(rec.get("clv"))
    if have:
        return None
    ko = R.kickoff(rec)
    now = now or datetime.strptime(q.now_th("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M")
    if ko and now < ko - timedelta(minutes=60):
        when = f'แคปช่วง {(ko - timedelta(minutes=15)).strftime("%H:%M")}–{(ko - timedelta(minutes=5)).strftime("%H:%M")}'
    else:
        when = "แคปได้เลย (หลังจบเกมก็ใช้ได้ ระบบอ่านแถวราคาก่อนเตะ)"
    return {"label": d["label"], "market_th": "แฮนดิแคป" if d["m"].startswith("HDP") else "สูง/ต่ำ", "alt": alt, "when": when}


# ----------------------------------------------------------------------------- ผลไปข้างหน้า
def stats(history):
    return q._hist_memo("verdict_stats", history, lambda: _calc(history), (VERD_VER, 3))


def _calc(history):
    import blend as B
    import flowsrc as FS
    rs = sorted([r for r in history if r.get("status") == "settled" and r.get("score")], key=lambda r: str(r.get("created", "")))
    walk, fwd, cw, cf = [], [], [], []
    sub = {}                                         # (ตัวชี้วัด, ค่า) -> ไม้/CLV ย้อนหลังและไปข้างหน้า (ดูอย่างเดียว)
    import review as RV
    bias = RV.bias_new()                             # สะสมทีละนัดตามเวลา (ใช้เฉพาะนัดก่อนหน้า ไม่เห็นอนาคต)
    for r in rs:
        try:
            d = decide(r, bias)
        except Exception:  # noqa
            RV.bias_add(bias, r)
            continue
        RV.bias_add(bias, r)
        if d["act"] != "bet":
            continue
        try:
            it = B._item_best(r, d["m"], q.settle_all(r, *r["score"]))
        except Exception:  # noqa
            it = None
        if not it:
            continue
        v = FS._clv(r, d["m"])
        is_f = str(r.get("created", "")) >= VERD_FROM
        walk.append(it)
        if v is not None:
            cw.append(v)
        if is_f:
            fwd.append(it)
            if v is not None:
                cf.append(v)
        for ik, iv in (d.get("ind") or {}).items():
            a = sub.setdefault((ik, iv["k"]), {"walk": [], "fwd": [], "cw": [], "cf": []})
            a["walk"].append(it)
            if v is not None:
                a["cw"].append(v)
            if is_f:
                a["fwd"].append(it)
                if v is not None:
                    a["cf"].append(v)
    mean = lambda xs: (len(xs), sum(xs) / len(xs) if xs else None)
    F = q._vs_noskill(fwd)
    cfm = mean(cf)
    verdict = ("pending" if F["n"] < VERD_NEED else
               "pass" if (F["profit"] > 0 and cfm[1] is not None and cfm[1] > 0) else "fail")
    subs = {k: {"walk": q._vs_noskill(a["walk"]), "fwd": q._vs_noskill(a["fwd"]), "clv_walk": mean(a["cw"]), "clv_fwd": mean(a["cf"])}
            for k, a in sub.items()}
    return {"walk": q._vs_noskill(walk), "fwd": F, "clv_walk": mean(cw), "clv_fwd": cfm, "verdict": verdict, "sub": subs}


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

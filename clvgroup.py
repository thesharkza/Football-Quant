"""รูปแบบ CLV อัตโนมัติเดียวกัน (เพิ่ม 8 ธ.ค. 2026)
จัดกลุ่มคู่ที่จบแล้วที่ "เหมือนกันทุกเงื่อนไข" 7 ช่อง (คอลัมน์ O–U ในชีตประวัติ):
ไม้ที่ระบบเลือก (เช่น "+1(ทีมเยือน)", "ต่ำ 3.5") · การไหลแฮนดิแคป · การไหลสูงต่ำ ·
CLV Auto ของระบบสวนต่อ / มิกซ์ / หลัก / ตัดสินใจสุดท้าย (ฝั่ง + ตรงกัน/สวนทาง/แทบไม่ขยับ/ข้าม)
แล้วนับผลลัพธ์ของกลุ่ม (คอลัมน์ Z) เทียบกับเรตของไม้ที่ระบบเลือก: เจ้าบ้านชนะ/ทีมเยือนชนะ/เสมอ(คืนทุน) หรือ สูง/ต่ำ/เท่าเส้น ไว้แสดงใต้ CLV อัตโนมัติของแต่ละคู่ · ไม่มีคู่ที่ตรงกัน = "ไม่มีข้อมูล"
21 ธ.ค. 2026 เจ้าของสั่ง: การ์ด 📚 ค้นด้วยไม้หลัก (ไม้ที่ระบบหลักเลือก) + CLV Auto 4 ระบบ (auto_sig) · 7 ช่องเดิมยังใช้ใน follow_curve
ใช้ดูประกอบเท่านั้น: กลุ่มเล็กมาก (ส่วนใหญ่ไม่กี่คู่) ผลจึงแกว่งตามดวงได้มาก"""
import collections as C
import football_quant_v58 as q

GROUP_VER = 17
SYS = (("fade", "สวนต่อ"), ("mix", "มิกซ์"), ("main", "ระบบหลัก"), ("final", "ตัดสินใจสุดท้าย"))


def signature(rec, ms):
    """-> tuple 7 ช่อง หรือ None (ไม่มีไม้ หรือไม่มีราคาเปิดทั้งสองตลาด)"""
    pt = q.pick_text(rec)
    hd, ou, auto = q.auto_texts(rec, ms)
    if not pt or (not hd and not ou):
        return None
    return (pt, hd, ou) + tuple(auto)


def auto_sig(rec, ms):
    """-> tuple 5 ช่อง (ไม้หลัก, CLV Auto สวนต่อ / มิกซ์ / หลัก / ตัดสินใจสุดท้าย) หรือ None · ใช้ค้น 📚 คู่ในอดีต
    (21 ธ.ค. 2026 เจ้าของสั่ง: เทียบ CLV Auto 4 ระบบ ไม่รวมการไหลแฮนดิแคป/สูงต่ำ · GROUP_VER 15 เพิ่มไม้หลักกลับมา
    เช่น "+1(ทีมเยือน)", "ต่ำ 3.5" รวมเรต)
    signature() 7 ช่องยังใช้ใน follow_curve (การทดสอบไปข้างหน้า ห้ามเปลี่ยน)"""
    pt = q.pick_text(rec)
    auto = tuple(q.auto_texts(rec, ms)[2])
    if not pt or not any(a.endswith(("ตรงกัน", "สวนทาง", "แทบไม่ขยับ")) for a in auto):
        return None
    return (pt,) + auto


def _outcome(rec, ms):
    f = rec.get("features") or {}
    try:
        out = q.settle_all(rec, *rec["score"])
    except Exception:  # noqa
        out = {}
    sysr = {}
    for k, _ in SYS:
        m = ms.get(k)
        if not m or m not in out:
            continue
        w, _wo = q._mk_waters(f, m)
        if not w:
            continue
        hv = out[m][1]
        r = sum(hv) / len(hv)
        sysr[k] = (1 if r > 0 else -1 if r < 0 else 0, q.profit(hv, w))
    return q.result_text(rec), sysr


def pick_value(rec):
    """ผลของไม้ที่ระบบเลือกตามเรต: 1 ชนะเต็ม · 0.5 ชนะครึ่ง · 0 เสมอ/คืนทุน · -0.5 แพ้ครึ่ง · -1 แพ้เต็ม · None = ไม่มี"""
    mk = (rec.get("pick") or {}).get("market")
    try:
        hv = q.settle_all(rec, *rec["score"])[mk][1]
    except Exception:  # noqa
        return None
    return sum(hv) / len(hv)


def stats(history):
    return q._hist_memo("clvgroup_stats", history, lambda: _calc(history), GROUP_VER)


def _calc(history):
    import blend as B
    try:
        mm = B.mix_map(history)
    except Exception:  # noqa
        mm = {}
    G = C.defaultdict(list)
    for r in history:
        if r.get("status") != "settled" or not r.get("score"):
            continue
        try:
            ms = q.sys_markets(r, mm.get(r.get("id"), False))
            sg = auto_sig(r, ms)
            if sg is None:
                continue
            res, sysr = _outcome(r, ms)
        except Exception:  # noqa
            continue
        G[sg].append((r.get("id"), res, sysr, "-".join(str(x) for x in r["score"]), pick_value(r)))
    return dict(G)


def lookup(st, rec, ms):
    """-> (signature, สรุปกลุ่ม | None) · ไม่นับคู่นี้เอง"""
    sg = auto_sig(rec, ms)
    if sg is None:
        return None, None
    its = [x for x in st.get(sg, []) if x[0] != rec.get("id") or rec.get("id") is None]
    if not its:
        return sg, None
    res = C.Counter(x[1] for x in its)
    sysv = {}
    for k, nm in SYS:
        v = [x[2][k] for x in its if k in x[2]]
        if v:
            sysv[nm] = {"n": len(v), "w": sum(1 for a, _ in v if a > 0), "d": sum(1 for a, _ in v if a == 0),
                        "l": sum(1 for a, _ in v if a < 0), "profit": round(sum(b for _, b in v), 2)}
    sc = C.Counter(x[3] for x in its)                  # สกอร์ที่เคยเกิด (เจ้าบ้าน-เยือน) มากไปน้อย
    return sg, {"n": len(its), "res": res.most_common(), "sys": sysv, "scores": sc.most_common(),
                "dist": C.Counter(x[4] for x in its if x[4] is not None)}


def view_lines(info, sg=None):
    """ข้อความสำหรับการ์ด CLV อัตโนมัติ"""
    head = "📚 คู่ในอดีตที่ไม้หลัก + CLV Auto เหมือนกัน"
    if sg:
        head += f" (ไม้หลัก {sg[0]} · ระบบสวนต่อ {sg[1]} / ระบบมิกซ์ {sg[2]} / ระบบหลัก {sg[3]} / ระบบตัดสินใจสุดท้าย {sg[4]})"
    if not info:
        return [head + ": **ไม่มีข้อมูล**"]
    L = [head + f": **{info['n']} คู่**",
         "ผลลัพธ์ตามเรต: " + " · ".join(f"**{k} {v}**" for k, v in info["res"])]
    if info.get("sys"):                                # ผลของไม้แต่ละระบบในกลุ่ม (ฝั่ง/ตลาดของระบบนั้นในแต่ละคู่)
        L.append("ไม้ของแต่ละระบบในกลุ่ม: " + " · ".join(
            f"{nm} {v['w']}-{v['d']}-{v['l']} ({v['profit']:+.1f} หน่วย)" for nm, v in info["sys"].items()))
    if info.get("scores"):
        L.append("สกอร์ที่เคยเกิด (เจ้าบ้าน-เยือน): " + " · ".join(k for k, _ in info["scores"][:12]))
    return L


# ---- ราคาปิดเปลี่ยนเงื่อนไข (เพิ่ม 9 ธ.ค. 2026 · ปรับ 9 ธ.ค.: กรอง CLV Close ด้วย)
# หลังใส่ราคาปิด: เทียบทิศราคาปิด (ตอนวิเคราะห์→ราคาปิด) ของแต่ละระบบ กับ CLV อัตโนมัติ (ราคาเปิด→ตอนวิเคราะห์)
#   ราคาปิดแทบไม่ขยับ -> ไม่ทำอะไร · ทุกระบบไปทางเดียวกัน -> ผ่าน
#   ไม่ตรงกัน -> กรองคู่ในอดีตที่ 10 ช่องตรงกัน (คอลัมน์ในชีตประวัติ):
#     ไม้ที่ระบบเลือก (O) + CLV Auto 4 ระบบ (R–U) + CLV Close 4 ระบบ (V–Y) แล้วนับผลลัพธ์

def close_line_text(r):
    """ราคาปิด (ตลาดระบบหลัก) เฉพาะเรต ไม่รวมค่าน้ำ เช่น "+0.25" / "2.5" · ใช้ในเงื่อนไขค้นคู่ของราคาปิด (เพิ่ม 11 ธ.ค. 2026)
    ค่าน้ำไม่ใส่ เพราะแทบไม่มีคู่ไหนตรงกันทุกทศนิยม (ทั้งประวัติเหลือ 2 คู่)"""
    c, mk = r.get("clv") or {}, (r.get("pick") or {}).get("market", "")
    try:
        return q.fmt_line(c["line"]) if mk.startswith("HDP") else f'{float(c["line"]):g}'
    except (KeyError, TypeError, ValueError):
        return ""


def close_key(r, auto, close):
    """เงื่อนไขค้นคู่ของราคาปิด 10 ช่อง: ไม้ที่ระบบเลือก · ราคาปิด (เรต) · CLV Auto ×4 · CLV Close ×4"""
    return (q.pick_text(r), close_line_text(r)) + tuple(auto) + tuple(close)


def card_key(pick, auto, close):
    """เงื่อนไขค้นคู่ของกรอบ 🧭 ราคาปิด 9 ช่อง: ไม้ที่ระบบเลือก + CLV Auto ×4 + CLV Close ×4
    (21 ธ.ค. 2026 เจ้าของสั่ง: เอาเรตราคาปิดออก · ต่อมาวันเดียวกันใส่ไม้ที่ระบบเลือกกลับ · GROUP_VER 17)
    close_key 10 ช่องยังใช้ใน follow_curve (การทดสอบไปข้างหน้า ห้ามเปลี่ยน)"""
    return (pick,) + tuple(auto) + tuple(close)


def close_stats(history):
    """{(ไม้ที่ระบบเลือก, CLV Auto ×4, CLV Close ×4): [(id, ผลลัพธ์, สกอร์, ผลไม้ระบบหลัก)]} · เฉพาะคู่ที่จบแล้วและมีราคาปิด"""
    def calc():
        import blend as B
        try:
            mm = B.mix_map(history)
        except Exception:  # noqa
            mm = {}
        G = C.defaultdict(list)
        for r in history:
            c, p = r.get("clv") or {}, r.get("pick") or {}
            if (r.get("status") != "settled" or not r.get("score") or c.get("clv") is None
                    or p.get("market") not in q._PAIR4 or q.clv_suspect(r)):
                continue
            try:
                ln = q.clv_lean(r)
                if not ln:
                    continue
                ms = q.sys_markets(r, mm.get(r.get("id"), False))
                _hd, _ou, auto = q.auto_texts(r, ms)
                key = card_key(q.pick_text(r), auto, q.close_texts(r, ms, ln))
                G[key].append((r.get("id"), q.result_text(r), "-".join(str(x) for x in r["score"]), pick_value(r)))
            except Exception:  # noqa
                continue
        return dict(G)
    return q._hist_memo("clvgroup_close_stats", history, calc, GROUP_VER)


def close_check(history, rec, ms, ln):
    """-> None (ไม่มีราคาปิด/ราคาปิดน่าสงสัย/ราคาปิดแทบไม่ขยับ) หรือ {"same": bool, "key", "auto", "close", "info"}
    ราคาปิดขยับ: ค้นคู่ในอดีต 9 ช่อง (card_key · เดิม 10 ช่อง · 8 ช่องช่วงสั้น ๆ 21 ธ.ค. 2026) ทุกครั้ง ไม่ว่าเงื่อนไขเปลี่ยนหรือไม่ (13 ธ.ค. 2026)
    ราคาปิดแทบไม่ขยับ: ไม่แสดงการ์ด (กลับเป็นแบบเดิม 13 ธ.ค. 2026)"""
    if not ln or ln.get("suspect") or not ln.get("market"):
        return None
    _hd, _ou, auto = q.auto_texts(rec, ms)
    close = q.close_texts(rec, ms, ln)
    same = all(c in ("", a) for a, c in zip(auto, close))          # "" = ระบบอยู่อีกตลาด ไม่มีราคาปิดให้เทียบ
    key = card_key(q.pick_text(rec), auto, close)
    info = None
    its = [x for x in close_stats(history).get(key, []) if x[0] != rec.get("id")]
    if its:
        info = {"n": len(its), "res": C.Counter(x[1] for x in its).most_common(),
                "scores": C.Counter(x[2] for x in its).most_common(),
                "dist": C.Counter(x[3] for x in its if x[3] is not None)}
    return {"same": same, "key": key, "auto": list(auto), "close": close, "info": info, "pick": q.pick_text(rec),
            "confirm": close_confirm(rec, info) if info else None}


# ---- ตัวยืนยันบนการ์ดราคาปิด (เพิ่ม 13 ธ.ค. 2026 · ดูประกอบเท่านั้น ไม่มีผลต่อการตัดสินหรือนับใหม่)
# ย้อนหลัง 139 ไม้ "ใช้ผลราคาปิด" (ที่ราคาปิดจริง): แบบจำลองสกอร์คุ้ม 42 ไม้ ROI +24% / ไม่คุ้ม 97 ไม้ +5%
#   คู่ในอดีตชี้ทางเดียวกันทั้งหมด 128 ไม้ +14% / ไม่ทั้งหมด 11 ไม้ −26% · ยังอยู่ในระดับดวง รอวัดผลกับไม้ใหม่
def model_ev_close(rec, m, c=None):
    """แบบจำลองสกอร์ (ฟิตจากราคาตอนวิเคราะห์) -> กำไรคาดหมายต่อ 1 หน่วย ถ้าแทงฝั่ง m ที่เรตและค่าน้ำราคาปิด · None = ไม่มีข้อมูล
    c = ราคาปิดที่ยังไม่บันทึก (ตอนพิมพ์) · ไม่ส่ง = ใช้ที่บันทึกไว้"""
    try:
        f, c = rec.get("features") or {}, c or rec.get("clv") or {}
        mk = (rec.get("pick") or {}).get("market")
        g = (f.get("score_model") or {}).get("grid")
        if not g or m not in (mk, q._PAIR4.get(mk)):
            return None
        wm = float(c["w_mine"]) if m == mk else float(c["w_other"])
        L = float(c["line"])
        ev = tot = 0.0
        for h, row in enumerate(g):
            for a, pr in enumerate(row):
                if mk.startswith("HDP"):
                    Lh = L if mk == "HDP_HOME" else -L
                    hv = q.halves_hdp("home" if m == "HDP_HOME" else "away", Lh, h, a)
                else:
                    hv = q.halves_ou("over" if m == "OU_OVER" else "under", L, h, a)
                ev += pr * q.profit(hv, wm)
                tot += pr
        return ev / tot if tot else None
    except (KeyError, TypeError, ValueError):
        return None


def close_confirm(rec, info):
    """ฝั่งที่ชนะบ่อยกว่าในคู่ในอดีต 9 ช่อง (card_key) + ตัวยืนยันสองตัว -> {"m", "side", "a", "b", "unan", "ev"} · m None = สองฝั่งเท่ากัน"""
    f, mk = rec.get("features") or {}, (rec.get("pick") or {}).get("market")
    d = info.get("dist") or {}
    a = sum(k for v, k in d.items() if v > 0)          # ฝั่งของไม้ระบบชนะ (เต็ม/ครึ่ง)
    b = sum(k for v, k in d.items() if v < 0)          # อีกฝั่งชนะ
    if a == b or mk not in q._PAIR4:
        return {"m": None, "a": a, "b": b}
    m = mk if a > b else q._PAIR4[mk]
    return {"m": m, "side": q._side_word(f, m), "a": max(a, b), "b": min(a, b), "unan": min(a, b) == 0,
            "ev": model_ev_close(rec, m)}


def confirm_lines(cf):
    if not cf:
        return []
    if not cf["m"]:
        return ["🔎 ตัวยืนยัน: สองฝั่งชนะเท่ากัน · ข้าม"]
    u = (f"✅ ใช่ ({cf['a']}/{cf['a']})" if cf["unan"] else f"⚠️ ไม่ทั้งหมด ({cf['a']} ต่อ {cf['b']})")
    ev = cf["ev"]
    md = ("ไม่มีข้อมูล" if ev is None else f"✅ คุ้ม (กำไรคาดหมาย {ev:+.1%})" if ev > 0 else f"⚠️ ไม่คุ้ม (กำไรคาดหมาย {ev:+.1%})")
    return [f"🔎 ตัวยืนยัน (ดูประกอบ ยังไม่ใช้ตัดสิน) · ฝั่งที่ชนะบ่อยกว่า: **{cf['side']}**",
            f"คู่ในอดีตชี้ทางเดียวกันทั้งหมด: {u}",
            f"แบบจำลองสกอร์ที่ราคาปิด: {md}"]


def close_lines(cc):
    k = cc["key"]
    nm = [n for _, n in SYS]
    L = [("✅ ราคาปิดไปทางเดียวกับ CLV อัตโนมัติ (เงื่อนไขไม่เปลี่ยน)" if cc["same"] else "🔄 ราคาปิดเปลี่ยนเงื่อนไข")
         + " → ค้นคู่ในอดีตที่ตรงกันทั้ง 9 ช่อง (ไม้ที่ระบบเลือก + CLV Auto และ CLV Close ของ 4 ระบบ)",
         f"ไม้ที่ระบบเลือก {k[0] or '-'}",
         "CLV Auto: " + " / ".join(f"{n} {v}" for n, v in zip(nm, k[1:5])),
         "CLV Close: " + " / ".join(f"{n} {v or '(อีกตลาด ไม่มีราคาปิด)'}" for n, v in zip(nm, k[5:9]))]
    info = cc["info"]
    if not info:
        return L + ["ผลลัพธ์: **ไม่มีข้อมูล**"]
    return L + [f"พบ **{info['n']} คู่** · ผลลัพธ์ตามเรต: " + " · ".join(f"**{a} {b}**" for a, b in info["res"]),
                "สกอร์ที่เคยเกิด (เจ้าบ้าน-เยือน): " + " · ".join(a for a, _ in info["scores"])] + confirm_lines(cc.get("confirm"))




# ---- แท่งสีผลลัพธ์ตามเรต (เพิ่ม 10 ธ.ค. 2026 · ปรับ 10 ธ.ค.: ใช้ชื่อฝั่งแบบเดียวกับข้อความ "ผลลัพธ์ตามเรต")
# ใต้การ์ด CLV อัตโนมัติ และใต้การ์ดราคาปิด · นับจากข้อความผลลัพธ์ตรง ๆ ไม่เทียบไม้ที่ระบบเลือก · ฝั่งที่ชนะบ่อยกว่าอยู่ซ้าย (เขียว) อีกฝั่งอยู่ขวา (ส้ม) คืนทุนอยู่กลาง (เทา)
BAR_COL = ("#3ddc97", "#23845c", "#8b96a8", "#a8701a", "#f59e0b")


_PAIR_SIDE = {"เจ้าบ้าน": "ทีมเยือน", "ทีมเยือน": "เจ้าบ้าน", "สูง": "ต่ำ", "ต่ำ": "สูง"}


def bar_html(res):
    """แท่งสีจาก "ผลลัพธ์ตามเรต" ตรง ๆ (ข้อความเดียวกับบนการ์ด) · res = [(ข้อความผล, จำนวน)] · ไม่ได้เทียบกับไม้ที่ระบบเลือก"""
    cnt, push, n = C.Counter(), 0, 0
    push_lab = None
    for t, k in res or []:
        n += k
        if "คืนทุน" in t:
            push += k
            push_lab = t
            continue
        for sd in ("เจ้าบ้าน", "ทีมเยือน", "สูง", "ต่ำ"):
            if t.startswith(sd + "ชนะ"):
                cnt[(sd, "ครึ่ง" if t.endswith("ครึ่ง") else "เต็ม")] += k
                break
    if not n:
        return ""
    wins = C.Counter()
    for (sd, _), k in cnt.items():
        wins[sd] += k
    if wins:
        lead = wins.most_common(1)[0][0]
    else:                                              # มีแต่คืนทุน
        lead = "สูง" if push_lab and push_lab.startswith("เท่าเส้น") else "เจ้าบ้าน"
    tail = _PAIR_SIDE[lead]
    push_lab = push_lab or ("เท่าเส้น (คืนทุน)" if lead in ("สูง", "ต่ำ") else "เสมอ (คืนทุน)")
    cnt[(None, "")] = push
    cats = [((lead, "เต็ม"), f"{lead}ชนะเต็ม"), ((lead, "ครึ่ง"), f"{lead}ชนะครึ่ง"), ((None, ""), push_lab),
            ((tail, "ครึ่ง"), f"{tail}ชนะครึ่ง"), ((tail, "เต็ม"), f"{tail}ชนะเต็ม")]
    cs = "display:flex;align-items:center;justify-content:center;font-style:normal;font-size:11px;font-weight:600;color:#0b0f15;min-width:4px;"
    seg = "".join(f'<i style="{cs}flex:{cnt[k]};background:{c}" title="{l} {cnt[k]} ({cnt[k] / n:.0%})">'
                  f'{f"{cnt[k] / n:.0%}" if cnt[k] / n >= .12 else ""}</i>' for (k, l), c in zip(cats, BAR_COL) if cnt[k])
    leg = "".join(f'<span style="display:inline-flex;align-items:center;gap:5px;{"color:#5d6878" if not cnt[k] else ""}">'
                  f'<em style="width:10px;height:10px;border-radius:3px;display:inline-block;background:{c};{"opacity:.35" if not cnt[k] else ""}"></em>'
                  f'{l} <b>{cnt[k]}</b> ({cnt[k] / n:.0%})</span>' for (k, l), c in zip(cats, BAR_COL))
    head = (f"ผลลัพธ์ตามเรต · {n} คู่ · ฝั่งที่ชนะบ่อยกว่า: {lead}" if wins[lead] > wins[tail]
            else f"ผลลัพธ์ตามเรต · {n} คู่ · สองฝั่งชนะเท่ากัน")
    return (f'<div style="margin:4px 0 14px;padding:10px 12px;border:1px solid rgba(255,255,255,.09);border-radius:10px">'
            f'<div style="font-size:12px;opacity:.7;margin-bottom:6px">{head}</div>'
            f'<div style="display:flex;gap:2px;height:22px;border-radius:6px;overflow:hidden">{seg}</div>'
            f'<div style="display:flex;flex-wrap:wrap;gap:4px 12px;margin-top:8px;font-size:12px">{leg}</div></div>')


# ---- ตามผลลัพธ์ตามเรต (เพิ่ม 10 ธ.ค. 2026)
# ทุกคู่ที่จบแล้ว: ดู "ผลลัพธ์ตามเรต" ของคู่ในอดีตที่ตรงกัน แล้วแทงฝั่งที่ชนะบ่อยกว่า (นับชนะเต็มและชนะครึ่ง ไม่นับคืนทุน)
#   ราคาปิดขยับ และพบคู่ที่ตรงกันทั้ง 10 ช่อง -> ใช้ผลราคาปิด (ทุกเงื่อนไข · เดิมเฉพาะตอนราคาปิดเปลี่ยนเงื่อนไข ถึง 13 ธ.ค. 2026)
#   ราคาปิดแทบไม่ขยับ / ไม่พบคู่ / ยังไม่มีราคาปิด -> ข้าม (เดิมใช้ผลของ CLV อัตโนมัติ ถึง 13 ธ.ค. 2026)
#   สองฝั่งชนะเท่ากัน -> ข้าม
# ไม่รู้อนาคต: นับเฉพาะคู่ในอดีตที่จบแล้วก่อนเวลาตัดสินใจ (ผลอัตโนมัติ = ตอนวิเคราะห์ · ผลราคาปิด = ตอนใส่ราคาปิด)
# แทงที่ราคาตอนวิเคราะห์ 1 หน่วย ตลาดเดียวกับไม้ที่ระบบเลือก

def _t(x):
    return str(x or "")[:16]


FWD_FROM = "2026-12-13 08:00"      # นับใหม่ (ทดสอบไปข้างหน้า) ของ "ใช้ผลราคาปิด" · เริ่มใหม่เมื่อเปลี่ยนเกณฑ์ (ค้น 10 ช่องทุกครั้งที่ราคาปิดขยับ · เดิมเริ่ม 11 ธ.ค.)
FWD_NEED, FWD_Z = 100, 2.0         # เกณฑ์ที่ตั้งไว้ก่อนเห็นผล: ครบ 100 ไม้ กำไรบวก และ z ≥ 2 (คิดที่ราคาปิดจริง)


def _at_close(r, m):
    """(ผลรายครึ่ง, ค่าน้ำฝั่ง m, ค่าน้ำอีกฝั่ง) ถ้าแทงฝั่ง m ที่ราคาปิดจริง · None = ไม่มีราคาปิดของตลาดนั้น"""
    try:
        c, mk = r.get("clv") or {}, (r.get("pick") or {}).get("market")
        if m not in (mk, q._PAIR4.get(mk)):
            return None
        wm, wo = (float(c["w_mine"]), float(c["w_other"])) if m == mk else (float(c["w_other"]), float(c["w_mine"]))
        hg, ag = r["score"]
        if mk.startswith("HDP"):
            Lh = float(c["line"]) if mk == "HDP_HOME" else -float(c["line"])
            hv = q.halves_hdp("home" if m == "HDP_HOME" else "away", Lh, hg, ag)
        else:
            hv = q.halves_ou("over" if m == "OU_OVER" else "under", float(c["line"]), hg, ag)
        return hv, wm, wo
    except (KeyError, TypeError, ValueError):
        return None


def follow_fwd(its):
    """นับใหม่ของ "ใช้ผลราคาปิด" ตั้งแต่ FWD_FROM คิดที่ราคาปิดจริง -> {"items", "stat" (n w l profit expected z), "pass"}"""
    xs = [x for x in its if x["src"] == "close" and x["t"] >= FWD_FROM and x.get("close")]
    stat = q._vs_noskill([x["close"] for x in xs])
    for x in xs:
        x["profit_close"] = q.profit(x["close"][0], x["close"][1])
    ok = stat["n"] >= FWD_NEED and stat["profit"] > 0 and stat["z"] >= FWD_Z
    return {"items": xs, "stat": stat, "pass": ok}


def follow_curve(history):
    """-> [{"t", "name", "src": "close", "m", "pct", "n", "profit", "res"}] เรียงตามเวลาตัดสินใจ"""
    def calc():
        import blend as B
        try:
            mm = B.mix_map(history)
        except Exception:  # noqa
            mm = {}
        rows = []                                      # ข้อมูลต่อคู่ที่จบแล้ว
        for r in history:
            p, c, f = r.get("pick") or {}, r.get("clv") or {}, r.get("features") or {}
            mk = p.get("market")
            if r.get("status") != "settled" or not r.get("score") or mk not in q._PAIR4:
                continue
            try:
                ms = q.sys_markets(r, mm.get(r.get("id"), False))
                sg = signature(r, ms)
                hv = q.settle_all(r, *r["score"])
            except Exception:  # noqa
                continue
            if sg is None or mk not in hv:
                continue
            v = sum(hv[mk][1]) / len(hv[mk][1])
            win = mk if v > 0 else q._PAIR4[mk] if v < 0 else None      # ฝั่งที่ชนะตามเรต (None = คืนทุน)
            ck = None
            ln = None
            if c.get("clv") is not None and not q.clv_suspect(r):
                try:
                    ln = q.clv_lean(r)
                except Exception:  # noqa
                    ln = None
            if ln:
                _hd, _ou, auto = q.auto_texts(r, ms)
                ck = close_key(r, auto, q.close_texts(r, ms, ln))
            same = None
            if ln and ln.get("market"):                # ราคาปิดแทบไม่ขยับ -> same = None -> ใช้ผลอัตโนมัติ
                same = all(x in ("", a) for a, x in zip(ck[2:6], ck[6:10]))
            done = _t(r.get("settled_at")) or _t(r.get("created"))
            rows.append({"r": r, "sg": sg, "ck": ck, "same": same, "win": win, "done": done,
                         "t": _t(r.get("created")), "tc": _t(c.get("at")) or _t(r.get("created")), "hv": hv})
        Cc = C.defaultdict(list)
        for x in rows:
            if x["ck"]:
                Cc[x["ck"]].append((x["done"], x["win"], x["r"].get("id")))

        def pick_side(its):
            cnt = C.Counter(w for _, w, _ in its if w)
            if not cnt:
                return None
            (m1, a1), *rest = cnt.most_common()
            if rest and rest[0][1] == a1:
                return None
            return m1, a1 / sum(cnt.values()), len(its)
        out = []
        for x in rows:
            r, rid = x["r"], x["r"].get("id")
            got, src, t = None, None, x["t"]
            if x["same"] is not None:                  # ราคาปิดขยับ (ทุกเงื่อนไข) -> ผลของ 10 ช่อง (ก่อนตอนใส่ราคาปิด) · ปรับ 13 ธ.ค. 2026
                its = [y for y in Cc.get(x["ck"], []) if y[2] != rid and y[0] < x["tc"]]
                got = pick_side(its) if its else None
                src, t = "close", x["tc"]
            if not got:                                # ไม่มีผลราคาปิด -> ข้าม (เดิมใช้ผล CLV อัตโนมัติแทน ถึง 13 ธ.ค. 2026: ทดสอบแล้วแย่กว่าดวง)
                continue
            m, pct, n = got
            f = r.get("features") or {}
            wm, _wo = q._mk_waters(f, m)
            if not wm or m not in x["hv"]:
                continue
            hv = x["hv"][m][1]
            pr = q.profit(hv, wm)
            it = {"t": t, "name": f'{f.get("home", "")} vs {f.get("away", "")}', "src": src, "m": m,
                  "side": q._side_word(f, m), "pct": pct, "n": n, "profit": pr,
                  "res": 1 if pr > 0 else -1 if pr < 0 else 0}
            if src == "close":
                it["close"] = _at_close(r, m)
                it["ev"] = model_ev_close(r, m)        # แบบจำลองสกอร์ที่ราคาปิด (ดูประกอบ · แยกผลในการ์ดนับใหม่)
            out.append(it)
        out.sort(key=lambda y: y["t"])
        return out
    return q._hist_memo("clvgroup_follow", history, calc, GROUP_VER)


# ---- นับใหม่ตัวที่ 2: แบบจำลองสกอร์ล้วน (เพิ่ม 13 ธ.ค. 2026 · ไม่ใช้ 10 ช่อง)
# ทุกคู่ที่จบแล้วและมีราคาปิด (ไม่น่าสงสัย): คิดกำไรคาดหมายของทั้งสองฝั่งในตลาดของไม้ระบบหลัก ด้วยแบบจำลองสกอร์ (ฟิตจากราคาตอนวิเคราะห์)
# ที่เรตและค่าน้ำราคาปิด -> แทงฝั่งที่คุ้ม (> 0) 1 หน่วยที่ราคาปิด · ไม่มีฝั่งไหนคุ้ม = ข้าม · คุ้มทั้งคู่ = เลือกฝั่งที่คุ้มกว่า
# ย้อนหลังก่อนเริ่มนับ (เจอหลังเห็นข้อมูลแล้ว): 512 ไม้ +35.3 z +2.09 แต่กำไรลดลงตามเวลา (ช่วงสุดท้าย −2.1) และมาจากฝั่งรองเป็นหลัก
MODEL_FWD_FROM = "2026-12-13 16:00"
MODEL_FWD_NEED, MODEL_FWD_Z = 100, 2.0     # เกณฑ์ที่ตั้งไว้ก่อนเห็นผล: ครบ 100 ไม้ · กำไรบวก · z ≥ 2 (ที่ราคาปิดจริง)


def model_curve(history):
    """-> [{"t", "name", "m", "side", "ev", "close", "profit"}] เรียงตามเวลาใส่ราคาปิด"""
    def calc():
        out = []
        for r in history:
            c, p, f = r.get("clv") or {}, r.get("pick") or {}, r.get("features") or {}
            mk = p.get("market")
            if (r.get("status") != "settled" or not r.get("score") or c.get("clv") is None
                    or mk not in q._PAIR4 or q.clv_suspect(r)):
                continue
            best = None
            for m in (mk, q._PAIR4[mk]):
                ev = model_ev_close(r, m)
                if ev is not None and ev > 0 and (best is None or ev > best[1]):
                    best = (m, ev)
            if not best:
                continue
            it = _at_close(r, best[0])
            if not it:
                continue
            out.append({"t": _t(c.get("at")) or _t(r.get("created")), "name": f'{f.get("home", "")} vs {f.get("away", "")}',
                        "m": best[0], "side": q._side_word(f, best[0]), "ev": best[1], "close": it,
                        "profit": q.profit(it[0], it[1])})
        out.sort(key=lambda y: y["t"])
        return out
    return q._hist_memo("clvgroup_model_curve", history, calc, GROUP_VER)


def model_fwd(its):
    xs = [x for x in its if x["t"] >= MODEL_FWD_FROM]
    stat = q._vs_noskill([x["close"] for x in xs])
    ok = stat["n"] >= MODEL_FWD_NEED and stat["profit"] > 0 and stat["z"] >= MODEL_FWD_Z
    return {"items": xs, "stat": stat, "pass": ok}


def model_lines(rec, c=None):
    """ป้าย "แบบจำลองสกอร์ที่ราคาปิด" ทั้งสองฝั่ง ใช้กับทุกคู่ที่มีราคาปิด (เพิ่ม 13 ธ.ค. 2026) -> (ข้อความ [], ฝั่งที่นับใหม่ตัวที่ 2 จะแทง | None)"""
    f, mk = rec.get("features") or {}, (rec.get("pick") or {}).get("market")
    if mk not in q._PAIR4:
        return [], None
    evs = [(m, model_ev_close(rec, m, c)) for m in (mk, q._PAIR4[mk])]
    if all(v is None for _, v in evs):
        return [], None
    parts = [f'{q._side_word(f, m)} ' + ("ไม่มีข้อมูล" if v is None else f'✅ คุ้ม {v:+.1%}' if v > 0 else f'⚠️ ไม่คุ้ม {v:+.1%}')
             for m, v in evs]
    ok = [(m, v) for m, v in evs if v is not None and v > 0]
    bet = max(ok, key=lambda x: x[1])[0] if ok else None
    tail = (f"นับใหม่ (แบบจำลองสกอร์ล้วน) แทง **{q._side_word(f, bet)}** ที่ราคาปิด" if bet
            else "นับใหม่ (แบบจำลองสกอร์ล้วน): ไม่มีฝั่งไหนคุ้ม · ข้ามคู่นี้")
    return ["🧮 แบบจำลองสกอร์ที่ราคาปิด (ดูประกอบ): " + " · ".join(parts), tail], bet


SYS_CLV = ("ระบบหลัก", "ระบบมิกซ์", "ตัดสินใจสุดท้าย", "ระบบสวนต่อ", "ระบบมิกซ์ V2", "ตัวจับราคาหลุด", "1X2 ไม่ยืนยัน → รอง", "ฐานเทียบ: รอง/ต่ำทุกคู่")


def sys_clv(history):
    """CLV ตัดค่าต๋ง (clv_lean) แยกตามระบบ · วัดได้เฉพาะไม้ที่อยู่ในตลาดเดียวกับระบบหลัก (มีราคาปิดแค่ตลาดนั้น)
    ฝั่งตรงข้ามของระบบหลัก = −CLV · ไม่นับราคาปิดน่าสงสัย -> {ระบบ: {"n","mean","z","split","recent","recent_n"}}"""
    def calc():
        import blend as B
        import fadefav as F
        import mix2 as M2
        import outlier as OL
        import flowsrc as FS
        acc = {s: [] for s in SYS_CLV}
        for r in sorted(history, key=lambda x: str(x.get("created", ""))):
            c = r.get("clv") or {}
            if c.get("clv") is None or q.clv_suspect(r):
                continue
            ln = q.clv_lean(r)
            p, f = r.get("pick") or {}, r.get("features") or {}
            mk = p.get("market")
            if not ln or ln.get("clv") is None or mk not in q._PAIR4:
                continue
            v = float(ln["clv"])
            b = p.get("blend")
            fv = q.final_apply(p.get("final"), f) if p.get("final") else None
            dog = mk if q.side_of(f, mk) in ("DOG", "UNDER") else q._PAIR4[mk]
            ms = {"ระบบหลัก": mk,
                  "ระบบมิกซ์": b.get("m") if isinstance(b, dict) and b.get("ver") == B.BLEND_VER
                  and str(r.get("created", "")) >= B.BLEND_FROM else None,
                  "ตัดสินใจสุดท้าย": (fv or {}).get("market"),
                  "ระบบสวนต่อ": (F.for_record(r) or {}).get("m"),
                  "ระบบมิกซ์ V2": M2.for_record(history, r).get("m"),
                  "ตัวจับราคาหลุด": None,                    # ใช้ CLV เทียบราคาปิดกลางของทุกเจ้าแทน (ด้านล่าง)
                  "1X2 ไม่ยืนยัน → รอง": FS.classify(r).get("m"),
                  "ฐานเทียบ: รอง/ต่ำทุกคู่": dog}
            ox = OL.pick(r)
            oc = OL.close_clv(r, ox) if ox else None
            if oc is not None:
                acc["ตัวจับราคาหลุด"].append(oc)
            for s, m in ms.items():
                if m == mk:
                    acc[s].append(v)
                elif m and m == q._PAIR4[mk]:
                    acc[s].append(-v)
        out = {}
        for s, xs in acc.items():
            n = len(xs)
            mean = sum(xs) / n if n else None
            sd = (sum((x - mean) ** 2 for x in xs) / (n - 1)) ** 0.5 if n > 1 else 0.0
            rc = xs[-100:]
            out[s] = {"n": n, "mean": mean, "z": mean / (sd / n ** 0.5) if n > 1 and sd else 0.0,
                      "split": {"better": sum(x >= q.CLV_LEAN_FLAT for x in xs), "flat": sum(abs(x) < q.CLV_LEAN_FLAT for x in xs),
                                "worse": sum(x <= -q.CLV_LEAN_FLAT for x in xs)},
                      "recent": sum(rc) / len(rc) if rc else None, "recent_n": len(rc)}
        return out
    return q._hist_memo("clvgroup_sys_clv", history, calc, GROUP_VER)

_LOADED_AT = __import__("time").time()  # เวลาที่โหลดโมดูลนี้เสร็จ · app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

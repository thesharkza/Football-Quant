"""รูปแบบ CLV อัตโนมัติเดียวกัน (เพิ่ม 8 ธ.ค. 2026)
จัดกลุ่มคู่ที่จบแล้วที่ "เหมือนกันทุกเงื่อนไข" 7 ช่อง (คอลัมน์ O–U ในชีตประวัติ):
ไม้ที่ระบบเลือก (เช่น "+1(ทีมเยือน)", "ต่ำ 3.5") · การไหลแฮนดิแคป · การไหลสูงต่ำ ·
CLV Auto ของระบบสวนต่อ / มิกซ์ / หลัก / ตัดสินใจสุดท้าย (ฝั่ง + ตรงกัน/สวนทาง/แทบไม่ขยับ/ข้าม)
แล้วนับผลลัพธ์ของกลุ่ม (คอลัมน์ Z) เทียบกับเรตของไม้ที่ระบบเลือก: เจ้าบ้านชนะ/ทีมเยือนชนะ/เสมอ(คืนทุน) หรือ สูง/ต่ำ/เท่าเส้น ไว้แสดงใต้ CLV อัตโนมัติของแต่ละคู่ · ไม่มีคู่ที่ตรงกัน = "ไม่มีข้อมูล"
ใช้ดูประกอบเท่านั้น: กลุ่มเล็กมาก (ส่วนใหญ่ไม่กี่คู่) ผลจึงแกว่งตามดวงได้มาก"""
import collections as C
import football_quant_v58 as q

GROUP_VER = 5
SYS = (("fade", "สวนต่อ"), ("mix", "มิกซ์"), ("main", "ระบบหลัก"), ("final", "ตัดสินใจสุดท้าย"))


def signature(rec, ms):
    """-> tuple 7 ช่อง หรือ None (ไม่มีไม้ หรือไม่มีราคาเปิดทั้งสองตลาด)"""
    pt = q.pick_text(rec)
    hd, ou, auto = q.auto_texts(rec, ms)
    if not pt or (not hd and not ou):
        return None
    return (pt, hd, ou) + tuple(auto)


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
            sg = signature(r, ms)
            if sg is None:
                continue
            res, sysr = _outcome(r, ms)
        except Exception:  # noqa
            continue
        G[sg].append((r.get("id"), res, sysr, "-".join(str(x) for x in r["score"])))
    return dict(G)


def lookup(st, rec, ms):
    """-> (signature, สรุปกลุ่ม | None) · ไม่นับคู่นี้เอง"""
    sg = signature(rec, ms)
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
    return sg, {"n": len(its), "res": res.most_common(), "sys": sysv, "scores": sc.most_common()}


def view_lines(info, sg=None):
    """ข้อความสำหรับการ์ด CLV อัตโนมัติ"""
    head = "📚 คู่ในอดีตที่เหมือนกันทุกเงื่อนไข"
    if sg:
        head += f" ({sg[0]} · แฮนดิแคป {sg[1] or '-'} · สูงต่ำ {sg[2] or '-'} · CLV Auto: สวนต่อ {sg[3]} / มิกซ์ {sg[4]} / หลัก {sg[5]} / ตัดสินใจ {sg[6]})"
    if not info:
        return [head + ": **ไม่มีข้อมูล**"]
    L = [head + f": **{info['n']} คู่**",
         "ผลลัพธ์ตามเรต: " + " · ".join(f"**{k} {v}**" for k, v in info["res"])]
    if info.get("scores"):
        L.append("สกอร์ที่เคยเกิด (เจ้าบ้าน-เยือน): " + " · ".join(k for k, _ in info["scores"]))
    return L


# ---- ราคาปิดเปลี่ยนเงื่อนไข (เพิ่ม 9 ธ.ค. 2026 · ปรับ 9 ธ.ค.: กรอง CLV Close ด้วย)
# หลังใส่ราคาปิด: เทียบทิศราคาปิด (ตอนวิเคราะห์→ราคาปิด) ของแต่ละระบบ กับ CLV อัตโนมัติ (ราคาเปิด→ตอนวิเคราะห์)
#   ราคาปิดแทบไม่ขยับ -> ไม่ทำอะไร · ทุกระบบไปทางเดียวกัน -> ผ่าน
#   ไม่ตรงกัน -> กรองคู่ในอดีตที่ 9 ช่องตรงกัน (คอลัมน์ในชีตประวัติ):
#     ไม้ที่ระบบเลือก (O) + CLV Auto 4 ระบบ (R–U) + CLV Close 4 ระบบ (V–Y) แล้วนับผลลัพธ์

def close_stats(history):
    """{(ไม้ที่ระบบเลือก, CLV Auto ×4, CLV Close ×4): [(id, ผลลัพธ์, สกอร์)]} · เฉพาะคู่ที่จบแล้วและมีราคาปิด"""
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
                key = (q.pick_text(r),) + tuple(auto) + tuple(q.close_texts(r, ms, ln))
                G[key].append((r.get("id"), q.result_text(r), "-".join(str(x) for x in r["score"])))
            except Exception:  # noqa
                continue
        return dict(G)
    return q._hist_memo("clvgroup_close_stats", history, calc, GROUP_VER)


def close_check(history, rec, ms, ln):
    """-> None (ราคาปิดแทบไม่ขยับ/ไม่มีข้อมูล) หรือ {"same": bool, "key", "auto", "close", "info"}"""
    if not ln or ln.get("suspect") or not ln.get("market"):
        return None
    _hd, _ou, auto = q.auto_texts(rec, ms)
    close = q.close_texts(rec, ms, ln)
    same = all(c in ("", a) for a, c in zip(auto, close))          # "" = ระบบอยู่อีกตลาด ไม่มีราคาปิดให้เทียบ
    key = (q.pick_text(rec),) + tuple(auto) + tuple(close)
    info = None
    if not same:
        its = [x for x in close_stats(history).get(key, []) if x[0] != rec.get("id")]
        if its:
            info = {"n": len(its), "res": C.Counter(x[1] for x in its).most_common(),
                    "scores": C.Counter(x[2] for x in its).most_common()}
    return {"same": same, "key": key, "auto": list(auto), "close": close, "info": info}


def close_lines(cc):
    if cc["same"]:
        return ["✅ ราคาปิดไปทางเดียวกับ CLV อัตโนมัติทุกระบบ · ผ่าน (เงื่อนไขไม่เปลี่ยน)"]
    k = cc["key"]
    nm = [n for _, n in SYS]
    L = ["🔄 ราคาปิดเปลี่ยนเงื่อนไข → ค้นคู่ในอดีตที่ตรงกันทั้ง 9 ช่อง",
         f"ไม้ที่ระบบเลือก {k[0]}",
         "CLV Auto: " + " / ".join(f"{n} {v}" for n, v in zip(nm, k[1:5])),
         "CLV Close: " + " / ".join(f"{n} {v or '(อีกตลาด ไม่มีราคาปิด)'}" for n, v in zip(nm, k[5:9]))]
    info = cc["info"]
    if not info:
        return L + ["ผลลัพธ์: **ไม่มีข้อมูล**"]
    return L + [f"พบ **{info['n']} คู่** · ผลลัพธ์ตามเรต: " + " · ".join(f"**{a} {b}**" for a, b in info["res"]),
                "สกอร์ที่เคยเกิด (เจ้าบ้าน-เยือน): " + " · ".join(a for a, _ in info["scores"])]


# ---- กำไรสะสมตามผล CLV (เพิ่ม 10 ธ.ค. 2026)
# แต่ละระบบ (สวนต่อ / มิกซ์ / หลัก / ตัดสินใจสุดท้าย) แยกไม้ตามคำในชีตประวัติ: ตรงกัน / สวนทาง / ราคาแทบไม่ขยับ
#   CLV Auto (คอลัมน์ R–U) = ราคาเปิด→ตอนวิเคราะห์ · ทุกคู่ที่จบแล้วและมีราคาเปิด
#   CLV Close (คอลัมน์ V–Y) = ตอนวิเคราะห์→ราคาปิด · เฉพาะคู่ที่ใส่ราคาปิดแล้ว (ไม่นับราคาปิดน่าสงสัย) และระบบอยู่ตลาดเดียวกับราคาปิด
# กำไรคิดที่ราคาตอนวิเคราะห์ (ราคากลาง) 1 หน่วยต่อไม้ · ระบบหลักนับเฉพาะไม้ที่ไม่ข้าม
REL_WORDS = ("ตรงกัน", "สวนทาง", "ราคาแทบไม่ขยับ")


def curves(history):
    """{"auto"|"close": {sys_key: [(เวลา, ชื่อคู่, คำ, กำไร)] เรียงตามเวลา}}"""
    def calc():
        import blend as B
        try:
            mm = B.mix_map(history)
        except Exception:  # noqa
            mm = {}
        out = {k: {s: [] for s, _ in SYS} for k in ("auto", "close")}
        for r in sorted(history, key=lambda r: str(r.get("created", ""))):
            if r.get("status") != "settled" or not r.get("score"):
                continue
            f, p, c = r.get("features") or {}, r.get("pick") or {}, r.get("clv") or {}
            try:
                ms = q.sys_markets(r, mm.get(r.get("id"), False))
                st_ = q.settle_all(r, *r["score"])
            except Exception:  # noqa
                continue
            ln = None
            if c.get("clv") is not None and p.get("market") in q._PAIR4 and not q.clv_suspect(r):
                try:
                    ln = q.clv_lean(r)
                except Exception:  # noqa
                    ln = None
            nm = f'{f.get("home", "")} vs {f.get("away", "")}'
            t = str(r.get("created", ""))[:16]
            for s, _ in SYS:
                m = ms.get(s)
                if not m or m not in st_ or (s == "main" and p.get("skip")):
                    continue
                wm, _wo = q._mk_waters(f, m)
                if not wm:
                    continue
                pr = q.profit(st_[m][1], wm)
                try:
                    w = q._rel_word(q.flow_move(r, m))
                except Exception:  # noqa
                    w = None
                if w:
                    out["auto"][s].append((t, nm, w, pr))
                if ln and m in (ln["sys"], q._PAIR4.get(ln["sys"])):
                    w2 = "ราคาแทบไม่ขยับ" if not ln["market"] else ("ตรงกัน" if ln["market"] == m else "สวนทาง")
                    out["close"][s].append((t, nm, w2, pr))
        return out
    return q._hist_memo("clvgroup_curves", history, calc, GROUP_VER)

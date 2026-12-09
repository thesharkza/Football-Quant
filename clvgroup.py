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
        L.append("สกอร์ที่เคยเกิด (เจ้าบ้าน-เยือน): " + " · ".join(f"{k}" + (f" ({v} ครั้ง)" if v > 1 else "") for k, v in info["scores"]))
    return L

"""รูปแบบ CLV อัตโนมัติเดียวกัน (เพิ่ม 8 ธ.ค. 2026)
จัดกลุ่มคู่ที่จบแล้วตามข้อความ CLV อัตโนมัติที่ "เหมือนกันทุกเงื่อนไข" (6 ช่อง เหมือนคอลัมน์ P–U ในชีตประวัติ):
การไหลแฮนดิแคป · การไหลสูงต่ำ · CLV Auto ของระบบสวนต่อ / มิกซ์ / หลัก / ตัดสินใจสุดท้าย (ฝั่ง + ตรงกัน/สวนทาง/แทบไม่ขยับ/ข้าม)
แล้วนับผลลัพธ์ของกลุ่ม ไว้แสดงใต้ CLV อัตโนมัติของแต่ละคู่ · ไม่มีคู่ที่ตรงกัน = "ไม่มีข้อมูล"
ใช้ดูประกอบเท่านั้น: กลุ่มเล็กมาก (ส่วนใหญ่ไม่กี่คู่) ผลจึงแกว่งตามดวงได้มาก"""
import collections as C
import football_quant_v58 as q

GROUP_VER = 1
SYS = (("fade", "สวนต่อ"), ("mix", "มิกซ์"), ("main", "ระบบหลัก"), ("final", "ตัดสินใจสุดท้าย"))


def signature(rec, ms):
    """-> tuple 6 ช่อง หรือ None (ไม่มีราคาเปิดทั้งสองตลาด)"""
    hd, ou, auto = q.auto_texts(rec, ms)
    if not hd and not ou:
        return None
    return (hd, ou) + tuple(auto)


def _outcome(rec, ms):
    f = rec.get("features") or {}
    hg, ag = rec["score"]
    mk = (rec.get("pick") or {}).get("market", "")
    if mk.startswith("OU"):
        t, L = hg + ag, float(f.get("ou_c") or 0)
        res = "สูง" if t > L else "ต่ำ" if t < L else "เท่าเส้น"
    else:
        fav = f.get("fav")
        if hg == ag:
            res = "เสมอ"
        elif fav in ("home", "away"):
            res = "ทีมต่อชนะ" if (hg > ag) == (fav == "home") else "ทีมรองชนะ"
        else:
            res = "เจ้าบ้านชนะ" if hg > ag else "ทีมเยือนชนะ"
    try:
        out = q.settle_all(rec, hg, ag)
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
    return res, sysr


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
        G[sg].append((r.get("id"), res, sysr))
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
    return sg, {"n": len(its), "res": res.most_common(), "sys": sysv}


def view_lines(info):
    """ข้อความสั้นสำหรับการ์ด CLV อัตโนมัติ"""
    if not info:
        return ["📚 รูปแบบ CLV อัตโนมัติเดียวกันในอดีต: **ไม่มีข้อมูล** (ยังไม่เคยมีคู่ที่จบแล้วตรงทุกเงื่อนไข)"]
    L = [f"📚 รูปแบบ CLV อัตโนมัติเดียวกันในอดีต: **{info['n']} คู่** · ผลลัพธ์ "
         + " · ".join(f"{k} {v}" for k, v in info["res"])]
    for nm, s in info["sys"].items():
        L.append(f"- {nm}: ชนะ {s['w']} เสมอ {s['d']} แพ้ {s['l']} · {s['profit']:+.2f} หน่วย")
    if info["n"] < 20:
        L.append(f"⚠️ มีแค่ {info['n']} คู่ ผลยังแกว่งตามดวงได้มาก ใช้ดูประกอบเท่านั้น")
    return L

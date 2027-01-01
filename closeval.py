"""📐 ตัวประเมินจากราคาปิด (25 ธ.ค. 2026 · เจ้าของสั่ง "ทำตามแผนนี้")

แปลงไม้ทุกไม้ของระบบราคา (④ ⑤ ⑦ ⑧ ⑬ ⑤w ⑤n ⑬n ⑤r ⑨ ⑨b) ที่มีราคาปิดแล้ว เป็น "กำไรคาดหวัง" ต่อไม้:
· ราคาปิดอยู่เรตเดิม = CLV ของไม้นั้น ((1 + น้ำ) × โอกาสยุติธรรมตอนปิด − 1 · ระบบคำนวณไว้แล้ว)
· ราคาปิดเปลี่ยนเรต (เดิมวัด CLV ไม่ได้ นับแค่ทิศ) = ตาราง STEP_ROI จากคลังย้อนหลัง 17,675 นัด (แฮนดิแคป) / 17,689 นัด (สูง/ต่ำ)
  ผลตอบแทนเฉลี่ยของการแทงที่ราคาเปิด แยกตามจำนวนช่วง (0.25) ที่ราคาปิดขยับเข้า (+) / สวน (−) ฝั่งที่แทง · เกิน 3 ช่วงใช้ค่า 3
ดูประกอบเท่านั้น: เกณฑ์ผ่าน/ไม่ผ่านของทุกระบบเหมือนเดิม · ตารางล็อกจากข้อมูล 25 ธ.ค. 2026 ไม่แก้ภายหลัง
ข้อจำกัด: ตารางมาจากราคาเจ้าเดียว (iSports) ส่วนราคาปิดของระบบเป็นค่ากลางหลายเจ้า (API-Football) -> ใช้ดูแนวโน้ม ไม่ใช่กำไรแม่นทุกจุด
ครึ่งแรก (⑫ ⑭) ไม่ใช้ตารางนี้ (ตารางเป็นเต็มเวลา)"""
import math

STEP = 0.25
STEP_ROI = {"hdp": {-3: -0.3923, -2: -0.2514, -1: -0.1453, 1: 0.0517, 2: 0.1535, 3: 0.2877},
            "ou": {-3: -0.4843, -2: -0.2428, -1: -0.1328, 1: 0.0346, 2: 0.1392, 3: 0.3820}}
BASE_N = {"hdp": 17675, "ou": 17689}


def steps(kind, side, l0, l1):
    """จำนวนช่วงที่ราคาปิดขยับเข้าฝั่งที่แทง (+) / สวน (−) · แฮนดิแคปมุมเจ้าบ้าน (ลบ = เจ้าบ้านต่อ): เรตลด = เข้าเจ้าบ้าน"""
    d = round((float(l1) - float(l0)) / STEP)
    if kind == "hdp":
        return -d if side == "a" else d
    return d if side == "a" else -d


def value(f, line_fn):
    """ไม้หนึ่งไม้ -> (กำไรคาดหวัง, ที่มา "clv"/"step", ช่วง) หรือ None (ยังไม่มีราคาปิด/ไม่มีข้อมูล)"""
    cl = f.get("close")
    if not isinstance(cl, dict) or cl.get("line") is None or cl.get("late") or line_fn is None:
        return None
    try:
        kind, l0 = line_fn(f)
        s = steps(kind, f.get("side"), l0, cl["line"])
    except (KeyError, TypeError, ValueError):
        return None
    if s == 0:
        return (cl["clv"], "clv", 0) if cl.get("clv") is not None else None
    tb = STEP_ROI.get(kind)
    if not tb:
        return None
    return tb[max(-3, min(3, s))], "step", s


def stats(vals):
    """[(ค่า, ที่มา, ช่วง)] -> {"n", "mean", "z", "n_clv", "n_step", "n_for", "n_against"}"""
    xs = [v[0] for v in vals]
    n = len(xs)
    out = {"n": n, "mean": None, "z": None, "n_clv": sum(1 for v in vals if v[1] == "clv"),
           "n_step": sum(1 for v in vals if v[1] == "step"), "n_for": sum(1 for v in vals if v[2] > 0),
           "n_against": sum(1 for v in vals if v[2] < 0)}
    if n:
        m = sum(xs) / n
        out["mean"] = m
        if n > 1:
            sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
            out["z"] = m / (sd / math.sqrt(n)) if sd > 0 else None
    return out


def by_system(state):
    """ทุกระบบราคาเต็มเวลา -> {key: {"name", None: stats, "hdp": stats, "ou": stats}} (คำนวณครั้งเดียวทุกตลาด)"""
    import weekly as WK
    out = {}
    for key, (nm, skey, counted, line_fn, _r) in WK._flag_sys().items():
        if line_fn is None:
            continue
        try:
            src = skey(state) if callable(skey) else (state.get(skey) or [])
        except Exception:  # noqa
            continue
        vals = {None: [], "hdp": [], "ou": []}
        for f in src:
            try:
                if not counted(f):
                    continue
            except Exception:  # noqa
                continue
            v = value(f, line_fn)
            if v is not None and v[0] is not None:
                vals[None].append(v)
                if f.get("kind") in vals:
                    vals[f["kind"]].append(v)
        out[key] = dict({k: stats(x) for k, x in vals.items()}, name=nm)
    return out


def for_gate(name, bs):
    """ชื่อแถวใน 🏁 + ผล by_system -> stats ของระบบนั้น (จับด้วยเลขระบบตัวแรก · ⑧ ดูชื่อเจ้า · แถวแยกตลาดกรองตลาด) หรือ None"""
    tok = str(name).split()[0] if name else ""
    if not tok or not any(c in tok for c in "④⑤⑦⑧⑨⑬"):
        return None
    cands = [k for k, v in bs.items() if str(v["name"]).split()[0] == tok]
    if len(cands) > 1:
        cands = [k for k in cands if bs[k]["name"].split()[-1] in name] or cands[:1]
    if not cands:
        return None
    kind = "hdp" if "แฮนดิแคป" in name else ("ou" if "สูง/ต่ำ" in name else None)
    return bs[cands[0]].get(kind)


def fmt(s):
    """stats -> ข้อความสั้นในตาราง"""
    if not s or not s.get("n"):
        return "—"
    from pmark import pm
    return f'{pm(s["mean"], 2, pct=True)} ({s["n"]} ไม้' + (f' · เปลี่ยนเรต {s["n_step"]}' if s["n_step"] else "") + ")"


_LOADED_AT = __import__("time").time()

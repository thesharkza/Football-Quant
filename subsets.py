"""ตัวนับคู่ขนานจากกลุ่มย่อยที่เริ่มเห็นภาพ (เจ้าของสั่ง 1 ม.ค. 2027 "เริ่มเลย")

ตั้งเกณฑ์ไว้ก่อนเริ่มนับ ห้ามแก้ตัวเลขหลังเริ่มนับ · ตัวนับหลัก (④ ⑭u ⑭up) นับต่อตามเดิม ไม่เปลี่ยน
- ④e  = ไม้ ④ v4 ที่นับ (SC.counted) ได้เปรียบตอนเจอ ≥ E4_MIN 3% · เกณฑ์เดียวกับ ④: 40 ไม้ราคาปิดเรตเดิม · CLV ≥ +1% · z ≥ 2
        เหตุผล: กลุ่ม 2–3% CLV +1.78% (z 2.1) เฉียดเส้น ถ้าน้ำจริงต่ำกว่า API นิดเดียวก็ไม่เหลือ
- ⑭u2 / ⑭up2 = ไม้ ⑭u / ⑭up ที่นับ (F5.counted) และเรตสูง/ต่ำเต็มเวลาตอนปิด (ftl) ≤ L14_MAX 2.25
        เกณฑ์เดียวกับ ⑭: 150 ไม้มีสกอร์ครึ่งแรก · กำไร > 0 · z ≥ 2
        เหตุผล: ย้อนหลัง ≤ 2.25 ทั้งสองตัวกำไรกว่า (+12% / +17% เทียบ +5%) · ตาราง ⑭ เคยเห็นว่าโอกาสมีประตูครึ่งแรกที่เรตต่ำถูกประเมินสูงเกิน
นับเฉพาะไม้ที่ ④e: เจอ (at) / ⑭: เตะ (ko) ตั้งแต่ SS_FROM · ไม่เรียก API เพิ่ม ไม่เก็บอะไรเพิ่ม (อ่านจากไม้ของตัวหลัก)
"""
from pmark import pm as _pm
SS_FROM = "2027-01-01 09:00"      # เวลาไทย · หลัง deploy (ห้ามแก้)
E4_MIN = 0.03
L14_MAX = 2.25
F14 = (("u", "⑭u2 ต่ำครึ่งแรก 0.5 · เฉพาะเรตเต็มเวลา ≤ 2.25"), ("pu", "⑭up2 ต่ำครึ่งแรก 0.5 ราคา Pinnacle · เฉพาะเรตเต็มเวลา ≤ 2.25"))


def e4_rows(done):
    import apiscan as SC
    return [f for f in done or [] if SC.counted(f) and f.get("at", "") >= SS_FROM and (f.get("ev") or 0) >= E4_MIN]


def e4_stats(state):
    import apiscan as SC
    return SC.stats(e4_rows(state.get("api_scan")))


def f14_rows(done):
    import fh05 as F5
    return [f for f in done or [] if F5.counted(f) and f.get("ko", "") >= SS_FROM
            and f.get("ftl") is not None and f["ftl"] <= L14_MAX]


def f14_stats(state, side):
    import fh05 as F5
    return F5.stats(f14_rows(state.get(F5.SIDES[side]["st"])))


def _st(v):
    return "pass" if v.startswith("ผ่าน") else ("fail" if v.startswith("ไม่ผ่าน") else "wait")


def gate_rows(state):
    """แถวในตาราง 🏁 (gate.table)"""
    import apiscan as SC
    import fh05 as F5
    out = []
    r = e4_stats(state)
    out.append({"name": f"④e ราคาหลุด · ได้เปรียบ ≥ {E4_MIN:.0%} (API)", "kind": "ราคาจาก API",
                "crit": f"≥{SC.AS_NEED} ไม้ · CLV ≥ +1.0% · z ≥ 2", "n": r["n"], "need": SC.AS_NEED,
                "mean": r["mean"], "z": r["z"], "status": _st(r["verdict"]), "ref": f"ตัวนับคู่ขนานของ ④ · นับตั้งแต่ {SS_FROM}",
                "_rows": r["rows"]})
    for side, nm in F14:
        r = f14_stats(state, side)
        out.append({"name": nm + " (API)", "kind": "ราคาจาก API", "crit": f"≥{F5.F5_NEED} ไม้ · กำไร > 0 · z ≥ {F5.F5_Z:g}",
                    "n": r["n"], "need": F5.F5_NEED, "mean": None, "z": r["z"], "status": _st(r["verdict"]),
                    "ref": (f'กำไร {_pm(r["profit"], 2)} หน่วย · ' if r["n"] else "") + f"นับคู่ที่เตะตั้งแต่ {SS_FROM}",
                    "_rows": r["rows"], "_bet": F5.bet, "_judged": lambda f: F5.bet(f) is not None})
    return out


def lines(state):
    """บรรทัดสำหรับ askai._sec_systems"""
    out = []
    try:
        r = e4_stats(state)
        out.append(f"- ④e ราคาหลุด ได้เปรียบ ≥ {E4_MIN:.0%} (ตัวนับคู่ขนาน): {r['verdict']}"
                   + (f" · CLV {r['mean']:+.2%}" if r["mean"] is not None else ""))
        for side, nm in F14:
            r = f14_stats(state, side)
            out.append(f"- {nm}: {r['verdict']}" + (f" · กำไร {_pm(r['profit'], 2)} หน่วย" if r["n"] else ""))
    except Exception:  # noqa
        pass
    return out


def caption_e4(state):
    r = e4_stats(state)
    return (f"④e ตัวนับคู่ขนาน (คุณสั่ง 1 ม.ค. 2027): เฉพาะไม้ที่ได้เปรียบตอนเจอ ≥ {E4_MIN:.0%} · นับตั้งแต่ {SS_FROM} · "
            f"เกณฑ์เดียวกับ ④ · {r['verdict']}" + (f" · CLV {r['mean']:+.2%}" if r["mean"] is not None else ""))


def caption_f14(state, side):
    r = f14_stats(state, side)
    nm = dict(F14)[side]
    return (f"{nm} (ตัวนับคู่ขนาน · คุณสั่ง 1 ม.ค. 2027): นับคู่ที่เตะตั้งแต่ {SS_FROM} · เกณฑ์เดียวกับ ⑭ · {r['verdict']}"
            + (f" · กำไร {_pm(r['profit'], 2)} หน่วย" if r["n"] else ""))

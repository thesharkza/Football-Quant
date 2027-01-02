"""ตัวหาราคาหลุดทั้งตลาดจาก iSportsAPI (19 ธ.ค. 2026 ผู้ใช้สั่ง · ช่วงทดลอง key)
· ทุกครั้งที่ apiodds ดึง odds/main (ได้ราคาทุกคู่ในครั้งเดียว) -> สแกนทุกคู่ที่จะเตะใน 20 นาที - 12 ชม.
· ราคายุติธรรม = ค่ากลางค่าน้ำของทุกเจ้าที่เรตที่เจ้าส่วนใหญ่อยู่ (ตัดค่าต๋งแบบสัดส่วน) · ต้องมี ≥ AS_MIN_BOOKS เจ้า
· เจ้าที่ให้ค่าน้ำฝั่งหนึ่งดีกว่าราคายุติธรรมจนได้เปรียบ ≥ AS_EV -> "ราคาหลุด" (ตัดแถวที่ค่าต๋งติดลบ = ราคาค้าง/ผิด)
· ติดตามสูงสุด AS_MAX คู่/วัน (โควตา 200 ครั้ง/วัน) ไปจนราคาปิด -> CLV = ได้เปรียบเทียบราคายุติธรรมตอนปิด
  ราคาปิดเรตเดิม: CLV = (1 + ค่าน้ำที่หลุด) × โอกาสยุติธรรมตอนปิด − 1 · เรตเปลี่ยน: นับทิศทาง (เข้าข้าง/สวน) แยก
· เกณฑ์ผ่าน (เขียนไว้ก่อนเริ่มนับ ห้ามขยับ): ไม้ที่ราคาปิดเรตเดิม ≥ AS_NEED · CLV เฉลี่ย ≥ +1.0% · z ≥ 2
· ไม่เปลี่ยนไม้ของระบบใด · แสดงในแท็บราคาให้ผู้ใช้เลือกไปวิเคราะห์เอง
· ผลที่ปิดแล้วเก็บใน store.state["api_scan"] (ซิงก์ขึ้นชีต) ผ่าน apiodds.apply ไม่หายเมื่อเซิร์ฟเวอร์รีสตาร์ต"""
import math
import statistics as _st
from datetime import timedelta

AS_FROM = "2026-12-19 00:00"     # ไม้กฎรุ่น 1 (ไม่นับแล้ว)
AS_EV = 0.04                    # ได้เปรียบขั้นต่ำเทียบราคายุติธรรม (รุ่น 1 = 0.03)
# กฎรุ่น 2 (20 ธ.ค. 2026 ผู้ใช้สั่ง): ได้เปรียบ ≥ +4% และเรตหลักของตลาดเปลี่ยนเข้าข้างฝั่งที่หลุด ≥ 0.25
# เทียบรอบดึงราคาก่อนหน้า (≤ AS_MOVE_GAP นาที · ค่ากลางจาก apimove.prev) · นับใหม่จาก AS_FROM2 · เกณฑ์ผ่านเดิม
AS_FROM2 = "2026-12-24 00:00"   # 23 ธ.ค. 2026 ย้ายราคาไป API-Football -> นับใหม่ (เกณฑ์เดิม) · เดิม "2026-12-20 00:00"
# กฎรุ่น 3 (26 ธ.ค. 2026 เจ้าของสั่ง "เพิ่มตัวกรองราคาค้างหรือผิด" · เขียนก่อนเริ่มนับ · นับใหม่ · เกณฑ์ผ่านเดิม): ทุกข้อของรุ่น 2 และ
#  · ได้เปรียบตอนเจอ ≤ AS_EV_MAX 15% (เกินนี้ = ราคาผิด/สลับฝั่ง/ค้าง แทงจริงไม่ได้ เช่น ไม้ 23 ธ.ค. น้ำ 1.42 ได้เปรียบ +17.7%)
#  · ค่าต๋งของเจ้านั้นที่เรตนี้ (1/(1+น้ำ a) + 1/(1+น้ำ b) − 1) ≥ AS_MARGIN_MIN 1.5% (ต่ำกว่านี้ = ฝั่งหนึ่งค้างขณะอีกฝั่งขยับแล้ว
#    · ราคาจริง 26 ธ.ค. 957 แถว ต่ำสุด 1.6%) · เดิมตัดเฉพาะค่าต๋งติดลบ
AS_FROM3 = "2026-12-26 10:00"   # ไม้รุ่น 3 (ไม่นับแล้ว · ถูกแทนด้วยรุ่น 4 ก่อนเริ่มนับ)
AS_EV_MAX = 0.15
AS_MARGIN_MIN = 0.015
# กฎรุ่น 4 (26 ธ.ค. 2026 เจ้าของเลือกทุกข้อ "ออกกฎ ④ รุ่นใหม่ให้เข้ากับ API-Football" · เขียนก่อนเริ่มนับ · นับใหม่ · เกณฑ์ผ่านเดิม 40 ไม้ CLV ≥ +1.0% z ≥ 2)
#  เหตุ: API-Football มีราว 8 เจ้า ส่วนใหญ่ค่าต๋งราว 10% เทียบค่ากลางเจ้าอื่นแทบไม่มีราคาหลุด และเงื่อนไขเรตขยับทำให้ไม่มีไม้เลยตั้งแต่ 24 ธ.ค.
#  · ราคายุติธรรม = Pinnacle (AS_PIN "47") ตัดค่าต๋งแบบสัดส่วน ที่เรตหลักของ Pinnacle · ไม่มี Pinnacle = ข้ามคู่/ตลาดนั้น
#  · เจ้าที่แทง = ทุกเจ้ายกเว้น Pinnacle ที่อยู่เรตเดียวกับ Pinnacle · ได้เปรียบ (1 + น้ำ) × โอกาสยุติธรรม − 1 ≥ AS_EV4 2%
#  · ตัวกรองราคาค้าง/ผิดของรุ่น 3 คงไว้: ได้เปรียบ ≤ 15% · ค่าต๋งของเจ้านั้น ≥ 1.5% (Pinnacle เองก็ต้อง ≥ 1.5%)
#  · ตัดเงื่อนไข "เรตหลักเพิ่งขยับเข้าฝั่งที่หลุด" · ยังคงคู่ละ 1 ไม้ ก่อนเตะ 20 นาที – 12 ชม. · ไม่เกิน AS_MAX4 30 ไม้/วัน (โควตาไม่จำกัดแล้ว)
#  · ราคาปิด (≤ 15 นาทีก่อนเตะ) เทียบ Pinnacle: เรต Pinnacle เดิม -> CLV = (1 + น้ำ) × โอกาสยุติธรรม Pinnacle ตอนปิด − 1
#    เรต Pinnacle เปลี่ยน -> นับทิศทาง · ไม่มี Pinnacle ตอนปิด -> ไม่มีราคาปิด · clv_c (เทียบค่ากลางทุกเจ้า) ดูประกอบ
AS_RV = 4
AS_FROM4 = "2026-12-26 10:00"
AS_PIN = "47"
AS_EV4 = 0.02
AS_MAX4 = 30
AS_MOVE_GAP = 180
AS_MIN_BOOKS = 4                # เจ้าที่เรตเดียวกันอย่างน้อยเท่านี้ (ไม่นับเจ้าที่หลุด)
AS_MAX = 8                      # ติดตามไม่เกินกี่คู่ต่อวัน (คู่ละราว 3 ครั้งตอนปิด)
AS_MIN_LEAD, AS_MAX_LEAD = 20, 12 * 60   # นาทีก่อนเตะ
AS_NEED, AS_CLV, AS_Z = 40, 0.010, 2.0
AS_CLOSE_MAX = 15               # ราคาปิดต้องดึงไม่เกินกี่นาทีก่อนเตะ (26 ธ.ค. 2026 เจ้าของสั่ง · แก้วิธีวัด เหมือน ⑤ ⑦ ⑧ ⑬ · ไม่ใช่เปลี่ยนกฎ)
SIDE_TH = {("hdp", "a"): "เจ้าบ้าน", ("hdp", "b"): "ทีมเยือน", ("ou", "a"): "สูง", ("ou", "b"): "ต่ำ",
           ("hdph", "a"): "เจ้าบ้าน (ครึ่งแรก)", ("hdph", "b"): "ทีมเยือน (ครึ่งแรก)", ("ouh", "a"): "สูงครึ่งแรก", ("ouh", "b"): "ต่ำครึ่งแรก",
           ("x12", "h"): "เจ้าบ้านชนะ (1X2)", ("x12", "d"): "เสมอ (1X2)", ("x12", "a"): "ทีมเยือนชนะ (1X2)",
           ("o05", "a"): "สูงครึ่งแรก 0.5 (มีประตู)", ("o05", "b"): "ต่ำครึ่งแรก 0.5 (ไม่มีประตู)"}
# ④h ราคาหลุดครึ่งแรก (31 ธ.ค. 2026 เจ้าของเลือก "สร้าง ④ ครึ่งแรก" สำหรับสเตปรวมทุกตลาด · เขียนก่อนเริ่มนับ ห้ามขยับ)
#  · กฎเดียวกับ ④ รุ่น 4 ทุกข้อ แต่ใช้ตลาดแฮนดิแคปครึ่งแรก (hdph) และสูงต่ำครึ่งแรก (ouh) เส้นหลัก:
#    ราคายุติธรรม = Pinnacle ตัดค่าต๋งแบบสัดส่วนที่เรตหลักครึ่งแรกของ Pinnacle · เจ้าอื่นที่เรตเดียวกัน ได้เปรียบ ≥ 2% และ ≤ 15%
#    ค่าต๋งของเจ้านั้นและของ Pinnacle ≥ 1.5% · คู่ละ 1 ไม้ (รวมสองตลาดครึ่งแรก) · ก่อนเตะ 20 นาที – 12 ชม. · ≤ AS_H_MAX 30 ไม้/วัน
#  · ราคาปิด ≤ 15 นาทีก่อนเตะ เทียบ Pinnacle ครึ่งแรก (เรตเดิม = CLV · เรตเปลี่ยน = ทิศ · ไม่มี Pinnacle = ไม่มีราคาปิด)
#  · ผลจริงใช้สกอร์ครึ่งแรก (half) · นับตั้งแต่ AS_H_FROM · ตัวนับแยก ไม่ปนกับ ④ (state["api_scan_h"])
#  · เกณฑ์ผ่านเหมือน ④: ไม้ที่ราคาปิดเรตเดิม ≥ 40 · CLV เฉลี่ย ≥ +1.0% · z ≥ 2 · ผ่านแล้วจึงเข้าสเตป (step.py)
AS_H_RV = "h1"
AS_H_FROM = "2027-01-01 00:00"
AS_H_MAX = 30
AS_H_KINDS = ("hdph", "ouh")
# ④x ราคาหลุดตลาด 1X2 (1 ม.ค. 2027 เจ้าของสั่ง "เริ่มทำเลย" · เขียนก่อนเริ่มนับ ห้ามขยับ)
#  · กฎเดียวกับ ④ รุ่น 4: ราคายุติธรรม = ราคา 1X2 ของ Pinnacle ตัดค่าต๋งแบบสัดส่วน (3 ทาง) · เจ้าอื่นราคาผลเดียวกันได้เปรียบ
#    (ราคายุโรป × โอกาสยุติธรรม − 1) ≥ 2% และ ≤ 15% · ค่าต๋งของเจ้านั้นและของ Pinnacle ≥ 1.5% · คู่ละ 1 ไม้ · ก่อนเตะ 20 นาที – 12 ชม.
#    ≤ AS_X_MAX 30 ไม้/วัน · ราคาปิด ≤ 15 นาทีก่อนเตะเทียบ Pinnacle (ไม่มีเรต จึงวัด CLV ได้ทุกไม้ที่มี Pinnacle · ไม่มี = ไม่มีราคาปิด)
#  · ผล 90 นาที · นับไม้ที่เจอตั้งแต่ AS_X_FROM · ผ่าน = 40 ไม้ที่มี CLV · CLV เฉลี่ย ≥ +1% · z ≥ 2 · state["api_scan_x"] · ผ่านแล้วจึงเข้าสเตป
#  · น้ำ (w) = ราคายุโรป − 1 เหมือนตลาดอื่น
AS_X_RV = "x1"
AS_X_FROM = "2027-01-01 12:00"
AS_X_MAX = 30
X_SIDES = ("h", "d", "a")
# ④o ราคาหลุดตลาดครึ่งแรก 0.5 (2 ม.ค. 2027 เจ้าของสั่ง "เริ่มทำ ④o เลยครับ" หลัง ⑭u/⑭up ไม่ผ่านที่ 150 ไม้ เพราะเกณฑ์ผลจริงต้องใช้ไม้มาก ·
#    เขียนก่อนเริ่มนับ ห้ามขยับ · ⑭ ทุกตัวนับต่อตามเดิม)
#  · กฎเดียวกับ ④ รุ่น 4 บนราคาสูง/ต่ำครึ่งแรกเรต 0.5 (snapshot "o05" = [เจ้า, น้ำสูง, น้ำต่ำ]) ทั้งสองฝั่ง:
#    ราคายุติธรรม = Pinnacle ตัดค่าต๋งแบบสัดส่วน · เจ้าอื่นได้เปรียบ (1 + น้ำ) × โอกาสยุติธรรม − 1 ≥ 2% และ ≤ 15%
#    ค่าต๋งของเจ้านั้นและของ Pinnacle ≥ 1.5% · คู่ละ 1 ไม้ · ก่อนเตะ 20 นาที – 12 ชม. · ≤ AS_O_MAX 30 ไม้/วัน
#  · ราคาปิด ≤ 15 นาทีก่อนเตะเทียบ Pinnacle 0.5 (เรตตายตัว จึงวัด CLV ได้ทุกไม้ที่มี Pinnacle · ไม่มี = ไม่มีราคาปิด)
#  · ผลจริงใช้สกอร์ครึ่งแรก (half) · นับไม้ที่เจอตั้งแต่ AS_O_FROM · ผ่าน = 40 ไม้ที่มี CLV · CLV เฉลี่ย ≥ +1% · z ≥ 2
#  · state["api_scan_o"] · ผ่านแล้วจึงเข้าสเตป
AS_O_RV = "o1"
AS_O_FROM = "2027-01-02 12:00"
AS_O_MAX = 30


def base_kind(k):
    """hdph -> hdp · ouh -> ou (ใช้ตัดสินผล/ทิศเรต)"""
    return {"hdph": "hdp", "ouh": "ou", "o05": "ou"}.get(k, k)


def _fair(rows, L):
    """แถวที่เรต L -> (โอกาสยุติธรรมฝั่ง a, ค่ากลางน้ำ a, ค่ากลางน้ำ b, จำนวนเจ้า)"""
    same = [r for r in rows if abs(r[4] - L) < 1e-9]
    if not same:
        return None
    ma, mb = _st.median(r[5] for r in same), _st.median(r[6] for r in same)
    ia, ib = 1 / (1 + ma), 1 / (1 + mb)
    return ia / (ia + ib), ma, mb, len(same)


def _mode_line(rows):
    by = {}
    for r in rows:
        by.setdefault(round(r[4] * 4) / 4, []).append(r)
    return max(by, key=lambda k: len(by[k])) if by else None


def move_for(kind, side, prev_line, line):
    """เรตเปลี่ยนจาก prev_line เป็น line เข้าข้างฝั่งที่แทงไหม (แฮนดิแคปเจ้าบ้าน: เรตลดลง · เยือน: เพิ่มขึ้น · สูง: เส้นขึ้น · ต่ำ: เส้นลง)"""
    if prev_line is None or abs(line - prev_line) < 0.25 - 1e-9:
        return "flat" if prev_line is not None else "none"
    up = line > prev_line
    return "for" if (kind, side, up) in (("hdp", "b", True), ("hdp", "a", False), ("ou", "a", True), ("ou", "b", False)) else "against"


def _prev_lines(prev, now):
    """apimove.prev -> {(mid, kind): เรตรอบก่อน} เฉพาะรอบก่อนที่ไม่เก่ากว่า AS_MOVE_GAP นาที"""
    from datetime import datetime
    out = {}
    for mid, v in (prev or {}).items():
        try:
            gap = (now - datetime.strptime(v.get("at", ""), "%Y-%m-%d %H:%M")).total_seconds() / 60
        except Exception:  # noqa
            continue
        if 0 < gap <= AS_MOVE_GAP:
            for kind in ("hdp", "ou"):
                if v.get(kind):
                    out[(str(mid), kind)] = (v[kind][0], v["at"])
    return out


def _devig(r):
    ia, ib = 1 / (1 + r[5]), 1 / (1 + r[6])
    return ia / (ia + ib)


def _margin(r):
    return 1 / (1 + r[5]) + 1 / (1 + r[6]) - 1


def find4(snaps, sched, now, skips=None, kinds=("hdp", "ou")):
    """kinds = ("hdp", "ou") ④ / AS_H_KINDS ④h ครึ่งแรก · กฎรุ่น 4: เจ้าที่ให้น้ำดีกว่าราคายุติธรรมของ Pinnacle ≥ AS_EV4 ที่เรตเดียวกับ Pinnacle -> [ไม้] เรียงได้เปรียบมากสุด"""
    import livescore as LS
    out = []
    for mid, s in snaps.items():
        m = sched.get(mid)
        ko = LS.kick(m) if m else None
        if ko is None:
            continue
        lead = (ko - now).total_seconds() / 60
        if not (AS_MIN_LEAD <= lead <= AS_MAX_LEAD):
            continue
        for kind in kinds:
            rows = s.get(kind) or []
            pin = next((r for r in rows if str(r[0]) == AS_PIN), None)
            if not pin or _margin(pin) < AS_MARGIN_MIN:
                continue
            L, pa = pin[4], _devig(pin)
            for r in rows:
                if str(r[0]) == AS_PIN or abs(r[4] - L) > 1e-9:
                    continue
                mg = _margin(r)
                for side, w, p in (("a", r[5], pa), ("b", r[6], 1 - pa)):
                    ev = (1 + w) * p - 1
                    if ev < AS_EV4:
                        continue
                    why = "margin" if mg < AS_MARGIN_MIN else "evmax" if ev > AS_EV_MAX else None
                    if why:
                        if skips is not None:
                            skips[why] = skips.get(why, 0) + 1
                        continue
                    out.append({**({"rv": AS_H_RV, "half": True} if kind in AS_H_KINDS else {"rv": AS_RV}), "mid": mid, "kind": kind, "side": side, "cid": r[0], "line": L, "w": w,
                                "ev": round(ev, 4), "p": round(p, 4), "mg": round(mg, 4), "pw": [pin[5], pin[6]], "n": len(rows),
                                "at": now.strftime("%Y-%m-%d %H:%M"), "ko": ko.strftime("%Y-%m-%d %H:%M"),
                                "name": f'{m.get("homeName", "")} v {m.get("awayName", "")}',
                                "league": m.get("leagueShortName") or m.get("leagueName") or ""})
    out.sort(key=lambda x: -x["ev"])
    return out


def _x_probs(r):
    """แถว x12 [เจ้า, เปิด H D A, ล่าสุด H D A] -> (โอกาสยุติธรรม 3 ทาง, ค่าต๋ง) หรือ None"""
    try:
        inv = [1 / float(x) for x in r[4:7]]
    except (TypeError, ValueError, ZeroDivisionError, IndexError):
        return None
    t = sum(inv)
    return [v / t for v in inv], t - 1


def find4x(snaps, sched, now, skips=None):
    """④x: เจ้าที่ให้ราคา 1X2 ดีกว่าราคายุติธรรม Pinnacle ≥ AS_EV4 -> [ไม้] เรียงได้เปรียบมากสุด"""
    import livescore as LS
    out = []
    for mid, s in snaps.items():
        m = sched.get(mid)
        ko = LS.kick(m) if m else None
        if ko is None:
            continue
        lead = (ko - now).total_seconds() / 60
        if not (AS_MIN_LEAD <= lead <= AS_MAX_LEAD):
            continue
        rows = s.get("x12") or []
        pin = next((r for r in rows if str(r[0]) == AS_PIN), None)
        pp = _x_probs(pin) if pin else None
        if not pp or pp[1] < AS_MARGIN_MIN:
            continue
        for r in rows:
            if str(r[0]) == AS_PIN:
                continue
            bp = _x_probs(r)
            if not bp:
                continue
            for i, side in enumerate(X_SIDES):
                o = float(r[4 + i])
                ev = o * pp[0][i] - 1
                if ev < AS_EV4:
                    continue
                why = "margin" if bp[1] < AS_MARGIN_MIN else "evmax" if ev > AS_EV_MAX else None
                if why:
                    if skips is not None:
                        skips[why] = skips.get(why, 0) + 1
                    continue
                out.append({"rv": AS_X_RV, "mid": mid, "kind": "x12", "side": side, "cid": r[0], "line": None, "w": round(o - 1, 3),
                            "ev": round(ev, 4), "p": round(pp[0][i], 4), "mg": round(bp[1], 4), "pw": [float(x) for x in pin[4:7]],
                            "n": len(rows), "at": now.strftime("%Y-%m-%d %H:%M"), "ko": ko.strftime("%Y-%m-%d %H:%M"),
                            "name": f'{m.get("homeName", "")} v {m.get("awayName", "")}',
                            "league": m.get("leagueShortName") or m.get("leagueName") or ""})
    out.sort(key=lambda x: -x["ev"])
    return out


def _o_probs(r):
    """แถว o05 [เจ้า, น้ำสูง, น้ำต่ำ] -> (โอกาสยุติธรรมฝั่งสูง, ค่าต๋ง) หรือ None"""
    try:
        io, iu = 1 / (1 + float(r[1])), 1 / (1 + float(r[2]))
    except (TypeError, ValueError, ZeroDivisionError, IndexError):
        return None
    return io / (io + iu), io + iu - 1


def find4o(snaps, sched, now, skips=None):
    """④o: เจ้าที่ให้น้ำสูง/ต่ำครึ่งแรก 0.5 ดีกว่าราคายุติธรรม Pinnacle ≥ AS_EV4 -> [ไม้] เรียงได้เปรียบมากสุด"""
    import livescore as LS
    out = []
    for mid, s in snaps.items():
        m = sched.get(mid)
        ko = LS.kick(m) if m else None
        if ko is None:
            continue
        lead = (ko - now).total_seconds() / 60
        if not (AS_MIN_LEAD <= lead <= AS_MAX_LEAD):
            continue
        rows = s.get("o05") or []
        pin = next((r for r in rows if str(r[0]) == AS_PIN), None)
        pp = _o_probs(pin) if pin else None
        if not pp or pp[1] < AS_MARGIN_MIN:
            continue
        for r in rows:
            if str(r[0]) == AS_PIN:
                continue
            bp = _o_probs(r)
            if not bp:
                continue
            for side, w, p in (("a", float(r[1]), pp[0]), ("b", float(r[2]), 1 - pp[0])):
                ev = (1 + w) * p - 1
                if ev < AS_EV4:
                    continue
                why = "margin" if bp[1] < AS_MARGIN_MIN else "evmax" if ev > AS_EV_MAX else None
                if why:
                    if skips is not None:
                        skips[why] = skips.get(why, 0) + 1
                    continue
                out.append({"rv": AS_O_RV, "half": True, "mid": mid, "kind": "o05", "side": side, "cid": r[0], "line": 0.5, "w": round(w, 3),
                            "ev": round(ev, 4), "p": round(p, 4), "mg": round(bp[1], 4), "pw": [float(pin[1]), float(pin[2])],
                            "n": len(rows), "at": now.strftime("%Y-%m-%d %H:%M"), "ko": ko.strftime("%Y-%m-%d %H:%M"),
                            "name": f'{m.get("homeName", "")} v {m.get("awayName", "")}',
                            "league": m.get("leagueShortName") or m.get("leagueName") or ""})
    out.sort(key=lambda x: -x["ev"])
    return out


def _close4o(f, rows, now):
    """ราคาปิดครึ่งแรก 0.5 เทียบ Pinnacle -> dict (ไม่มี Pinnacle = {"nopin": True})"""
    t = now.strftime("%Y-%m-%d %H:%M")
    pin = next((r for r in rows if str(r[0]) == AS_PIN), None)
    pp = _o_probs(pin) if pin else None
    if not pp:
        return {"at": t, "nopin": True}
    p = pp[0] if f["side"] == "a" else 1 - pp[0]
    return {"at": t, "line": 0.5, "n": len(rows), "p": round(p, 4), "clv": round((1 + f["w"]) * p - 1, 4)}


def _close4x(f, rows, now):
    """ราคาปิด 1X2 เทียบ Pinnacle -> dict (ไม่มี Pinnacle = {"nopin": True})"""
    t = now.strftime("%Y-%m-%d %H:%M")
    pin = next((r for r in rows if str(r[0]) == AS_PIN), None)
    pp = _x_probs(pin) if pin else None
    if not pp:
        return {"at": t, "nopin": True}
    p = pp[0][X_SIDES.index(f["side"])]
    return {"at": t, "line": None, "n": len(rows), "p": round(p, 4), "clv": round((1 + f["w"]) * p - 1, 4)}


def find(snaps, sched, now, prev=None, skips=None):
    """snaps = apiodds.parse(ทุกคู่) · sched = {matchId(str): คู่ในตารางแข่ง} · prev = apimove.prev (ค่ากลางรอบก่อน)
    -> [ราคาหลุดที่ได้เปรียบ ≥ AS_EV และเรตเปลี่ยนเข้าข้าง] เรียงจากได้เปรียบมากสุด"""
    import livescore as LS
    out = []
    pl = _prev_lines(prev, now)
    for mid, s in snaps.items():
        m = sched.get(mid)
        ko = LS.kick(m) if m else None
        if ko is None:
            continue
        lead = (ko - now).total_seconds() / 60
        if not (AS_MIN_LEAD <= lead <= AS_MAX_LEAD):
            continue
        for kind in ("hdp", "ou"):
            rows = s.get(kind) or []
            L = _mode_line(rows)
            if L is None:
                continue
            pv, pat = pl.get((mid, kind), (None, None))
            for r in rows:
                if abs(r[4] - L) > 1e-9:
                    continue                           # คนละเรต
                mg = 1 / (1 + r[5]) + 1 / (1 + r[6]) - 1
                low = mg < AS_MARGIN_MIN               # ค่าต๋งต่ำ/ติดลบ (ราคาค้างหรือผิด · รุ่น 3)
                others = [x for x in rows if x[0] != r[0]]
                fr = _fair(others, L)
                if not fr or fr[3] < AS_MIN_BOOKS:
                    continue
                pa = fr[0]
                for side, w, p in (("a", r[5], pa), ("b", r[6], 1 - pa)):
                    ev = (1 + w) * p - 1
                    if ev >= AS_EV and move_for(kind, side, pv, L) == "for":
                        why = "margin" if low else "evmax" if ev > AS_EV_MAX else None
                        if why:                        # ตัวกรองรุ่น 3: นับว่ากรองทิ้งกี่ครั้ง (ดูประกอบ)
                            if skips is not None:
                                skips[why] = skips.get(why, 0) + 1
                            continue
                        out.append({"rv": AS_RV, "prev_line": pv, "prev_at": pat, "mid": mid, "kind": kind, "side": side, "cid": r[0], "line": L, "w": w,
                                    "ev": round(ev, 4), "p": round(p, 4), "n": fr[3], "mg": round(mg, 4), "at": now.strftime("%Y-%m-%d %H:%M"),
                                    "ko": ko.strftime("%Y-%m-%d %H:%M"), "name": f'{m.get("homeName", "")} v {m.get("awayName", "")}',
                                    "league": m.get("leagueShortName") or m.get("leagueName") or ""})
    out.sort(key=lambda x: -x["ev"])
    return out


def update(scan, snaps, sched, now, prev=None, half=False, x=False, o=False):
    """เพิ่มราคาหลุดใหม่ (ไม่เกิน AS_MAX/วัน · คู่ละ 1 ไม้) และอัปเดตราคาปิดของที่ติดตามอยู่ -> scan (dict ใน api_odds.json)
    half=True -> ④h ครึ่งแรก (db["scan_h"]) · x=True -> ④x 1X2 (db["scan_x"]) · o=True -> ④o ครึ่งแรก 0.5 (db["scan_o"])"""
    flags = scan.setdefault("flags", {})
    day = now.strftime("%Y-%m-%d")
    per_day = scan.setdefault("day", {})
    seen = {f["mid"] for f in flags.values()}
    sk = {}
    if o:
        found, cap = find4o(snaps, sched, now, sk), AS_O_MAX
    elif x:
        found, cap = find4x(snaps, sched, now, sk), AS_X_MAX
    elif half:
        found, cap = find4(snaps, sched, now, sk, AS_H_KINDS), AS_H_MAX
    else:
        found = find4(snaps, sched, now, sk) if AS_RV >= 4 else find(snaps, sched, now, prev, sk)
        cap = AS_MAX4 if AS_RV >= 4 else AS_MAX
    if sk:                                             # ตัวกรองรุ่น 3 ทิ้งไปกี่ครั้งต่อวัน (ดูประกอบ · เก็บ 3 วัน)
        fd = scan.setdefault("filt", {}).setdefault(day, {})
        for k, v in sk.items():
            fd[k] = fd.get(k, 0) + v
    for d in [d for d in scan.get("filt") or {} if d < (now - timedelta(days=3)).strftime("%Y-%m-%d")]:
        scan["filt"].pop(d, None)
    for x in found:
        if per_day.get(day, 0) >= cap:
            break
        if x["mid"] in seen:
            continue
        seen.add(x["mid"])
        flags[f'{x["mid"]}:{x["kind"]}:{x["side"]}'] = x
        per_day[day] = per_day.get(day, 0) + 1
    for k, f in flags.items():                       # ราคาล่าสุดก่อนเตะ = ราคาปิด
        if f.get("ko", "") <= now.strftime("%Y-%m-%d %H:%M") or f["mid"] not in snaps:
            continue
        rows = snaps[f["mid"]].get(f["kind"]) or []
        if f["kind"] == "x12":
            f["close"] = _close4x(f, rows, now)
            continue
        if f["kind"] == "o05":
            f["close"] = _close4o(f, rows, now)
            continue
        if f.get("half") or (isinstance(f.get("rv"), int) and f["rv"] >= 4):   # รุ่น 4 / ④h: ราคาปิดเทียบ Pinnacle
            f["close"] = _close4(f, rows, now)
            continue
        Lc = _mode_line(rows)
        if Lc is None:
            continue
        cl = {"at": now.strftime("%Y-%m-%d %H:%M"), "line": Lc, "n": len([r for r in rows if abs(r[4] - Lc) < 1e-9])}
        if abs(Lc - f["line"]) < 1e-9:
            fr = _fair(rows, Lc)
            p = fr[0] if f["side"] == "a" else 1 - fr[0]
            cl.update(p=round(p, 4), clv=round((1 + f["w"]) * p - 1, 4))
        else:
            # เรตเปลี่ยน: ฝั่งที่แทงแพงขึ้น = ตลาดเข้าข้าง (แฮนดิแคปเจ้าบ้าน: เรตลดลง · เยือน: เพิ่มขึ้น · สูง: เส้นขึ้น · ต่ำ: เส้นลง)
            up = Lc > f["line"]
            cl["dir"] = "for" if (f["kind"], f["side"], up) in (("hdp", "b", True), ("hdp", "a", False), ("ou", "a", True), ("ou", "b", False)) else "against"
        f["close"] = cl
    lim = (now - timedelta(days=3)).strftime("%Y-%m-%d %H:%M")
    for k in [k for k, f in flags.items() if f.get("ko", "") < lim]:
        flags.pop(k, None)
    for d in [d for d in per_day if d < (now - timedelta(days=3)).strftime("%Y-%m-%d")]:
        per_day.pop(d, None)
    return scan


def _close4(f, rows, now):
    """ราคาล่าสุดก่อนเตะเทียบ Pinnacle -> dict ราคาปิด (ไม่มี Pinnacle = {"nopin": True})"""
    t = now.strftime("%Y-%m-%d %H:%M")
    pin = next((r for r in rows if str(r[0]) == AS_PIN), None)
    if not pin:
        return {"at": t, "nopin": True}
    cl = {"at": t, "line": pin[4], "n": len(rows)}
    if abs(pin[4] - f["line"]) < 1e-9:
        pa = _devig(pin)
        p = pa if f["side"] == "a" else 1 - pa
        cl.update(p=round(p, 4), clv=round((1 + f["w"]) * p - 1, 4))
        fr = _fair(rows, f["line"])
        if fr and fr[3] >= AS_MIN_BOOKS:
            pc = fr[0] if f["side"] == "a" else 1 - fr[0]
            cl["clv_c"] = round((1 + f["w"]) * pc - 1, 4)
    else:
        up = pin[4] > f["line"]
        cl["dir"] = "for" if (base_kind(f["kind"]), f["side"], up) in (("hdp", "b", True), ("hdp", "a", False), ("ou", "a", True), ("ou", "b", False)) else "against"
    return cl


def watch_kos(scan, now):
    """เวลาเตะของคู่ที่ติดตามอยู่ (ให้ apiodds ดึงราคาช่วงปิดด้วย)"""
    t = now.strftime("%Y-%m-%d %H:%M")
    return [f["ko"] for f in (scan.get("flags") or {}).values() if f.get("ko", "") > t]


def close_fix(f):
    """ไม้ที่เตะแล้ว: ราคาปิดที่ดึงห่างเวลาเตะเกิน AS_CLOSE_MAX นาที -> {"late": True} (ไม่มี clv/dir · ไม่เข้าเกณฑ์) -> True ถ้าแก้"""
    from datetime import datetime
    cl = f.get("close") or {}
    if not cl or cl.get("late"):
        return False
    try:
        gap = (datetime.strptime(f["ko"][:16], "%Y-%m-%d %H:%M") - datetime.strptime(cl["at"][:16], "%Y-%m-%d %H:%M")).total_seconds() / 60
    except (KeyError, TypeError, ValueError):
        return False
    if gap <= AS_CLOSE_MAX:
        return False
    f["close"] = {"at": cl.get("at"), "line": cl.get("line"), "n": cl.get("n"), "late": True}
    return True


def counted(f):
    return f.get("rv") == AS_RV and f.get("at", "") >= AS_FROM4


def counted_h(f):
    return f.get("rv") == AS_H_RV and f.get("at", "") >= AS_H_FROM


def counted_x(f):
    return f.get("rv") == AS_X_RV and f.get("at", "") >= AS_X_FROM


def counted_o(f):
    return f.get("rv") == AS_O_RV and f.get("at", "") >= AS_O_FROM


def stats(done, half=False, x=False, o=False):
    """done = ไม้ที่เตะแล้ว (store.state["api_scan"] / ["api_scan_h"] เมื่อ half) -> สรุปตามเกณฑ์ (เฉพาะกฎรุ่นปัจจุบัน)"""
    done = [f for f in done if (counted_o(f) if o else counted_x(f) if x else counted_h(f) if half else counted(f)) and f.get("close")]
    for f in done:                                     # กันไว้อีกชั้น: ราคาปิดห่างเตะเกิน AS_CLOSE_MAX นาที ไม่นับ
        close_fix(f)
    same = [f["close"]["clv"] for f in done if "clv" in f["close"]]
    moved = [f["close"]["dir"] for f in done if "dir" in f["close"]]
    n = len(same)
    mean = sum(same) / n if n else None
    sd = _st.pstdev(same) if n > 1 else None
    z = mean / (sd / math.sqrt(n)) if n > 1 and sd else None
    crit = [("ไม้ที่ราคาปิดเรตเดิม", f"≥ {AS_NEED}", str(n), n >= AS_NEED),
            ("CLV เฉลี่ย (เทียบราคายุติธรรม Pinnacle ตอนปิด)" if AS_RV >= 4 else "CLV เฉลี่ย (เทียบราคายุติธรรมตอนปิด)", f"≥ {AS_CLV:+.1%}", "—" if mean is None else f"{mean:+.2%}", None if mean is None else mean >= AS_CLV),
            ("z", f"≥ {AS_Z:g}", "—" if z is None else f"{z:.2f}", None if z is None else z >= AS_Z)]
    if n < AS_NEED:
        verdict = f"รอข้อมูล: {n}/{AS_NEED} ไม้"
    else:
        verdict = "ผ่าน: ราคาหลุดที่ระบบเจอ ได้เปรียบจริงถึงราคาปิด" if all(c[3] for c in crit) else "ไม่ผ่าน: ราคาหลุดที่เจอไม่ได้เปรียบจริง"
    return {"n": n, "mean": mean, "z": z, "moved": (moved.count("for"), moved.count("against")), "crit": crit,
            "verdict": verdict, "rows": done}


PIN_MOVE_P = 0.001                # 29 ธ.ค. 2026: โอกาสยุติธรรม Pinnacle ตอนปิดต่างจากตอนเจอ ≥ 0.1 จุด = "Pinnacle ขยับ" (ดูประกอบเท่านั้น)


def pin_split(rows):
    """ไม้ ④ v4 ที่เตะแล้ว (stats()["rows"]) -> แยกตามว่า Pinnacle ขยับก่อนปิดไหม (เจ้าของขอ 29 ธ.ค. 2026 · ดูประกอบ ไม่ใช่เกณฑ์)
    API-Football อัปเดตราคาราว 2 ชม./ครั้ง ไม้ที่ Pinnacle ไม่ขยับเลย CLV = ได้เปรียบตอนเจอพอดี จึงไม่ได้บอกว่าตลาดเห็นด้วย
    -> [(ชื่อกลุ่ม, [flags], [clv])] : ขยับ (เรตเดิม) / ค้าง (เรตเดิม) / เรตเปลี่ยน"""
    mv, stl, ln = [], [], []
    for f in rows:
        if not (f.get("half") or (isinstance(f.get("rv"), int) and f["rv"] >= 4)):
            continue
        cl = f.get("close") or {}
        if "dir" in cl:
            ln.append(f)
        elif "clv" in cl and cl.get("p") is not None and f.get("ev") is not None and f.get("w") is not None:
            p0 = (1 + f["ev"]) / (1 + f["w"])
            (mv if abs(cl["p"] - p0) >= PIN_MOVE_P else stl).append(f)
    return [("Pinnacle ขยับ (เรตเดิม)", mv, [f["close"]["clv"] for f in mv]),
            ("Pinnacle ค้าง (เรตเดิม · CLV = ได้เปรียบตอนเจอ)", stl, [f["close"]["clv"] for f in stl]),
            ("เรต Pinnacle เปลี่ยน (ดูทิศอย่างเดียว)", ln, [])]


def mzn(v):
    """[clv] -> (n, mean, z)"""
    n = len(v)
    if not n:
        return 0, None, None
    m = sum(v) / n
    sd = _st.pstdev(v) if n > 1 else None
    return n, m, (m / (sd / math.sqrt(n)) if sd else None)


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

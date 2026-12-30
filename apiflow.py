"""⑦ ทฤษฎีราคาไหล (19 ธ.ค. 2026 ผู้ใช้สั่ง · ทดสอบล่วงหน้าด้วย iSportsAPI ทุกคู่ · ไม่ใช้โควตาเพิ่ม)
ทฤษฎีของผู้ใช้ (สูง/ต่ำ): ดูราคาเปิดเป็นหลัก แล้วดูว่าราคาไหลขึ้นหรือลง
  · ไหลขึ้น + น้ำฝั่งสูงต่ำกว่าตอนเปิด -> แทงสูง · ไหลขึ้น + น้ำฝั่งสูงสูงกว่าตอนเปิด -> สวนทันที (แทงต่ำ)
  · ไหลลงเรื่อย ๆ ไม่เด้งขึ้นเลย -> แทงต่ำทันที · ไหลลงแล้วหยุดนิ่ง / ไหลลงแล้วเด้งกลับ -> ข้าม
แฮนดิแคป: "ฝั่งหลัก" = ทีมต่อตอนเปิด · ไหลขึ้น = ทีมต่อต่อมากขึ้น · ไหลลง = ต่อน้อยลง · เปิด 0 = ฝั่งที่เรตไหลไปหา (ไหลขึ้นเสมอ)
  กฎแฮนดิแคปรุ่น 2 (FL_HDP_RV · 19 ธ.ค. 2026 ผู้ใช้กำหนดเอง แทนรุ่น 1 ที่ผู้ช่วยแปลงจากสูง/ต่ำ · นับใหม่ตั้งแต่แก้):
  · ต่อมากขึ้น + น้ำทีมต่อต่ำกว่าเปิด ≥ FL_W -> ทีมต่อ · ต่อมากขึ้น + น้ำทีมต่อไม่ต่ำกว่าเปิด แต่ ≤ FL_HDP_WMAX -> ทีมต่อ
  · ต่อมากขึ้น + น้ำทีมต่อไม่ต่ำกว่าเปิด และเกิน FL_HDP_WMAX -> ข้าม
  · ต่อน้อยลงเรื่อย ๆ -> ทีมรอง · ต่อน้อยลงแล้วหยุดนิ่ง / เด้งกลับ -> ข้าม (นิยามเดียวกับสูง/ต่ำ)
  ไม้แฮนดิแคปรุ่น 1 ไม่นับ (ไม่มี "rv")
  กฎสูง/ต่ำรุ่น 2 (FL_OU_RV · 19 ธ.ค. 2026 ผู้ใช้กำหนดเอง · นับสูง/ต่ำใหม่ตั้งแต่แก้ ไม้รุ่น 1 ไม่นับ):
  · ไหลขึ้น + น้ำฝั่งหลักสูงกว่าเปิด ≥ FL_W -> สวนเมื่อน้ำตอนตัดสิน ≥ FL_OU_WMAX 0.90 · ต่ำกว่า 0.90 -> คงฝั่งหลัก
  · ไหลขึ้น + น้ำฝั่งหลักต่ำกว่าเปิด ≥ FL_W -> ฝั่งหลักเมื่อน้ำ < 0.90 · ถึง 0.90 ขึ้นไป -> สวน
  · (น้ำ 0.90 พอดี = สวน ตามที่ผู้ใช้เลือก) · น้ำต่างจากเปิดไม่ถึง FL_W -> ข้ามเหมือนเดิม · ไหลลง/เรตเท่าเปิด ไม่เปลี่ยน
  กฎรุ่น 3 ทั้งสองตลาด (FL_HDP_RV = FL_OU_RV = 3 · 20 ธ.ค. 2026 ผู้ใช้กำหนด · เขียนไว้ก่อนนับ · นับใหม่ทั้งสองตลาด ไม้รุ่น 2 ไม่นับ):
  · ราคาเคลื่อนไหวน้อย: ตลาดนั้นมีเจ้าในค่ากลางตอนตัดสินน้อยกว่า FL_MIN_BOOKS (6) -> ข้าม ("fewbooks")
  · ไม้ที่กฎรุ่น 2 ให้แทง ต้องมีอีกตลาดยืนยัน (ดูเฉพาะเรต: เรตค่ากลางตอนตัดสิน เทียบเรตเปิดของอีกตลาด):
    แฮนดิแคปไหลขึ้น (ทีมต่อต่อมากขึ้น) -> เส้นสูง/ต่ำต้องสูงกว่าเปิด · แฮนดิแคปไหลลง -> เส้นสูง/ต่ำต้องต่ำกว่าเปิด
    สูง/ต่ำไหลขึ้น -> แฮนดิแคปทีมต่อต้องต่อมากขึ้น · สูง/ต่ำไหลลง -> แฮนดิแคปต้องไหลไปทางทีมรอง (ต่อน้อยลง)
    อีกตลาดเรตเท่าเปิด ("cross_flat") หรือไหลสวนทาง ("cross_against") หรือไม่มีราคา ("cross_none") -> ข้าม
    (แฮนดิแคปเปิด 0 แล้วขยับ = ไหลขึ้นไปทางที่ขยับ ตามนิยามเดิม)
  กฎรุ่น 4 ทั้งสองตลาด (FL_HDP_RV = FL_OU_RV = 4 · 21 ธ.ค. 2026 ผู้ใช้กำหนด · เขียนไว้ก่อนนับ · นับใหม่ทั้งสองตลาด ไม้รุ่น 3 ไม่นับ):
  · รุ่น 3 ทุกข้อ + น้ำฝั่งหลัก (สูง/ต่ำ = สูง · แฮนดิแคป = ทีมต่อตอนเปิด) เปิด → ตอนตัดสิน ทุกไม้ (ทั้งไหลขึ้นและไหลลง):
    น้ำเปิด ต้องไม่ต่ำกว่า FL_WOPEN_MIN 0.80 ("wopen_low") · น้ำตอนตัดสิน (ค่ากลางที่เรตค่ากลาง) ต้องไม่เกิน FL_WNOW_MAX 0.90 ("wnow_high")
    ไม่มีน้ำเปิดหรือน้ำตอนตัดสิน -> ข้าม ("wnone") · 0.80 และ 0.90 พอดี = ผ่าน
  กฎรุ่น 5 ทั้งสองตลาด (FL_HDP_RV = FL_OU_RV = 5 · 26 ธ.ค. 2026 เจ้าของเลือก "ทำต่อ ⑦ ที่ไม่มีไม้เลย" · เขียนก่อนเริ่มนับ · นับใหม่
  ทั้งสองตลาดตั้งแต่ FL_FROM 2026-12-26 12:00 · ไม้รุ่น 4 ไม่นับ · เกณฑ์ผ่านเดิม 60 ไม้ CLV ≥ +1.0% z ≥ 2):
  · รุ่น 4 ทุกข้อ ยกเว้นเจ้าขั้นต่ำ FL_MIN_BOOKS 6 -> 4 (API-Football มีเจ้าน้อย: สแกนสด 26 ธ.ค. 87 คู่ ≥ 6 เจ้า มีแค่ HDP 7 / สูงต่ำ 15 คู่
    · 24–25 ธ.ค. ไม้ 0 ข้าม "fewbooks" 114 ครั้ง) · 4 เจ้า = เท่ากับ ⑤ ⑫ ⑬

นิยาม (เขียนไว้ก่อนเริ่มนับ FL_FROM · ห้ามขยับ):
· ราคาเปิด = ราคาเปิดของแต่ละเจ้าใน odds/main: เรตที่เจ้าส่วนใหญ่เปิด · น้ำ = ค่ากลางของเจ้าที่เปิดเรตนั้น
· ค่ากลางแต่ละรอบ = apimove.cons (เรตที่เจ้าส่วนใหญ่อยู่ + โอกาสยุติธรรม · ≥ 4 เจ้า) · เก็บเส้นทางทุกครั้งที่ดึง odds/main อยู่แล้ว
· ตัดสินที่รอบดึงแรกที่อยู่ก่อนเตะ FL_DEC นาที (30–90 = ราว 1 ชม.) · คู่ละตลาดละครั้งเดียว
· ไหลขึ้น (สูง/ต่ำ): น้ำฝั่งหลักตอนตัดสินต่ำกว่าตอนเปิด ≥ FL_W -> แทงฝั่งหลัก · สูงกว่า ≥ FL_W -> แทงอีกฝั่ง · ต่างไม่ถึง -> ข้าม
· ไหลลง: เด้งกลับ = หลังเรตต่ำกว่าเปิดแล้ว มีรอบใดที่เรตขยับกลับขึ้น หรือเรตเดิมแต่โอกาสฝั่งหลักเพิ่ม ≥ FL_P -> ข้าม
  ยังไหลต่อ = เทียบรอบอ้างอิง (ใกล้ 3 ชม. ก่อนตัดสินที่สุด ช่วง 2–4 ชม.) เรตลดลงอีก หรือเรตเดิมแต่โอกาสฝั่งหลักลด ≥ FL_P
  -> แทงอีกฝั่ง · ไม่ไหลต่อ = หยุดนิ่ง -> ข้าม · ไม่มีรอบอ้างอิง -> ข้าม (ข้อมูลไม่พอ)
· เรตเท่าตอนเปิด -> ไม่แทง
· ราคาที่แทง = น้ำดีที่สุดของฝั่งนั้นที่เรตค่ากลางตอนตัดสิน (แบบ ⑤) · ราคาปิด = รอบดึงสุดท้ายก่อนเตะ ต้องไม่เกิน 15 นาทีก่อนเตะ
· นับทุกไม้ที่ตัดสิน ไม่จำกัดต่อวัน (FL_DAY_MAX = None · เดิม 30 ไม้/ตลาด/วัน)
· เกณฑ์ผ่าน (แยกแต่ละตลาด): ไม้ที่ราคาปิดเรตเดิม ≥ FL_NEED · CLV เฉลี่ย ≥ +1.0% · z ≥ 2 · ผลแพ้ชนะดูประกอบ · แยกตามกฎย่อยดูประกอบ
· แสดงในแท็บราคาเท่านั้น ไม่เปลี่ยนไม้ของระบบใด · ไม้ที่ปิดแล้วเก็บใน store.state["api_flow"] (ซิงก์ขึ้นชีต)"""
import math
import statistics as _st
from datetime import datetime, timedelta

FL_FROM = "2026-12-26 12:00"   # 26 ธ.ค. 2026 กฎรุ่น 5 (เจ้าขั้นต่ำ 4) นับใหม่ · ก่อนนั้น "2026-12-24 00:00" (ยุค API-Football รุ่น 4) · 23 ธ.ค. 2026 ย้ายราคาไป API-Football -> นับใหม่ (เกณฑ์เดิม) · เดิม "2026-12-19 00:00"
FL_DEC = (30, 90)                 # นาทีก่อนเตะ ที่ตัดสิน
FL_REF = (120, 240)               # นาทีก่อนรอบตัดสิน ที่ใช้เป็นรอบอ้างอิง "ยังไหลต่อ" (ใกล้ 180 ที่สุด)
FL_W = 0.01                       # น้ำต่างจากตอนเปิดอย่างน้อยเท่านี้ ถึงนับว่าต่ำ/สูงกว่า
FL_P = 0.03                       # โอกาสยุติธรรมเปลี่ยนอย่างน้อยเท่านี้ ถึงนับว่าขยับ (เรตเดิม)
FL_CLOSE_MAX = 15
FL_NEED, FL_CLV, FL_Z = 60, 0.010, 2.0
FL_DAY_MAX = None                 # ไม้/ตลาด/วัน ที่นับ · None = ไม่จำกัด (19 ธ.ค. 2026 ผู้ใช้ขอ · เดิม 30)
FL_PATH_MAX = 24                  # จุดต่อคู่ที่เก็บ
FL_AHEAD = 8 * 60                 # เก็บเส้นทางคู่ที่จะเตะภายในกี่นาที (รอบอ้างอิงอยู่ราว 3–5 ชม. ก่อนเตะ)
FL_HDP_RV = 5                     # 5 = 26 ธ.ค. 2026 (เจ้าขั้นต่ำ 4) · 4 = 21 ธ.ค. 2026 (+ เกณฑ์น้ำฝั่งหลัก) · รุ่นกฎแฮนดิแคปที่นับ (ไม้ที่ไม่มี rv ตรงนี้ไม่นับ) · 3 = 20 ธ.ค. 2026 (เจ้าน้อยข้าม + อีกตลาดยืนยัน)
FL_HDP_WMAX = 0.90                # แฮนดิแคปรุ่น 2: น้ำทีมต่อสูงสุดที่ยังแทงทีมต่อได้ (เมื่อไม่ต่ำกว่าตอนเปิด)
FL_OU_RV = 5                      # 5 = 26 ธ.ค. 2026 · 4 = 21 ธ.ค. 2026 · รุ่นกฎสูง/ต่ำที่นับ (ไม้สูง/ต่ำที่ไม่มี rv ตรงนี้ไม่นับ) · 3 = 20 ธ.ค. 2026
FL_OU_WMAX = 0.90                 # สูง/ต่ำรุ่น 2: น้ำฝั่งหลักต่ำกว่านี้ -> ฝั่งหลัก · ถึงนี้ขึ้นไป -> สวน
FL_RESET = "2026-12-20 v3"         # ล้างข้อมูล ⑦ เดิมทั้งหมดครั้งเดียว (ผู้ใช้สั่ง 20 ธ.ค. 2026 · เริ่มเก็บใหม่หมดกับกฎรุ่น 3) · เปลี่ยนค่า = ล้างอีกครั้ง
FL_WOPEN_MIN = 0.80               # รุ่น 4: น้ำฝั่งหลักตอนเปิดต้องไม่ต่ำกว่านี้
FL_WNOW_MAX = 0.90                # รุ่น 4: น้ำฝั่งหลักตอนตัดสินต้องไม่เกินนี้
FL_MIN_BOOKS = 4                  # รุ่น 5 (26 ธ.ค. 2026): 6 -> 4 · รุ่น 3: เจ้าในค่ากลางตอนตัดสินน้อยกว่านี้ = ราคาเคลื่อนไหวน้อย -> ข้าม
FL_CLOSE_FETCH = 12               # นาทีก่อนเตะ: ไม้ที่นับยังไม่มีรอบดึงช่วงปิด -> ดึงเพิ่ม 1 ครั้ง (apiodds · หยุดที่ SCAN_BUDGET)
RULE_TH = {"up_low": "ไหลขึ้น + น้ำต่ำกว่าเปิด → ฝั่งหลัก", "up_high": "ไหลขึ้น + น้ำสูงกว่าเปิด → สวน",
           "up_low90": "ไหลขึ้น + น้ำต่ำกว่าเปิดแต่ ≥ 0.90 → สวน", "up_high90": "ไหลขึ้น + น้ำสูงกว่าเปิดแต่ < 0.90 → ฝั่งหลัก",
           "up_ok90": "ต่อมากขึ้น + น้ำไม่ต่ำกว่าเปิดแต่ ≤ 0.90 → ทีมต่อ", "down": "ไหลลงเรื่อย ๆ → อีกฝั่ง"}
RULES = {"hdp": ("up_low", "up_ok90", "down"), "ou": ("up_low", "up_low90", "up_high", "up_high90", "down")}
SKIP_TH = {"flat": "เรตเท่าเปิด", "up_same": "ไหลขึ้น น้ำพอ ๆ เดิม", "bounce": "ไหลลงแล้วเด้งกลับ", "stall": "ไหลลงแล้วหยุดนิ่ง",
           "up_hi90": "ต่อมากขึ้น น้ำไม่ต่ำกว่าเปิดและเกิน 0.90", "noref": "ข้อมูลเส้นทางไม่พอ", "noprice": "ไม่มีราคาให้แทง", "cap": "เกินโควตาไม้ต่อวัน (ไม่เก็บ)",
           "fewbooks": f"เจ้าน้อยกว่า {FL_MIN_BOOKS} (ราคาเคลื่อนไหวน้อย)", "cross_flat": "อีกตลาดเรตไม่ขยับ", "cross_against": "อีกตลาดไหลสวนทาง",
           "cross_none": "อีกตลาดไม่มีราคา", "wopen_low": "น้ำฝั่งหลักตอนเปิดต่ำกว่า 0.80",
           "wnow_high": "น้ำฝั่งหลักตอนนี้เกิน 0.90", "wnone": "ไม่มีน้ำฝั่งหลักเปิด/ตอนนี้"}
SIDE_TH = {("hdp", "a"): "เจ้าบ้าน", ("hdp", "b"): "ทีมเยือน", ("ou", "a"): "สูง", ("ou", "b"): "ต่ำ"}


def _t(now):
    return now.strftime("%Y-%m-%d %H:%M")


def _parse(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return datetime(2000, 1, 1)


def opening(rows):
    """แถวราคา [รหัส, เรตเปิด, a, b, เรตล่าสุด, a, b] -> [เรตเปิด, น้ำ a, น้ำ b, จำนวนเจ้า] หรือ None"""
    by = {}
    for r in rows:
        by.setdefault(round(r[1] * 4) / 4, []).append(r)
    if not by:
        return None
    L = max(by, key=lambda k: len(by[k]))
    same = by[L]
    return [L, round(_st.median(r[2] for r in same), 3), round(_st.median(r[3] for r in same), 3), len(same)]


def _fair_open(o):
    ia, ib = 1 / (1 + o[1]), 1 / (1 + o[2])
    return ia / (ia + ib)


def main_side(kind, Lo, Lc):
    """ฝั่งหลัก: สูงต่ำ = สูง ("a") · แฮนดิแคป = ทีมต่อตอนเปิด (มุมเจ้าบ้าน ลบ = เจ้าบ้านต่อ) · เปิด 0 = ฝั่งที่เรตไหลไปหา"""
    if kind == "ou":
        return "a"
    if Lo < -1e-9:
        return "a"
    if Lo > 1e-9:
        return "b"
    if Lc < -1e-9:
        return "a"
    if Lc > 1e-9:
        return "b"
    return None


def pos(kind, s, L):
    """ตำแหน่งเรตในมุมฝั่งหลัก (มากขึ้น = ไหลขึ้น)"""
    if kind == "ou":
        return L
    return -L if s == "a" else L


def p_main(s, pa):
    return pa if s == "a" else 1 - pa


def decide(kind, op, path, cur, t_dec):
    """op = ราคาเปิด · path = [[นาทีก่อนเตะ, เรต, โอกาส a], ...] (รวมรอบตัดสิน) · cur = ค่ากลางรอบตัดสิน [เรต, โอกาส a, เจ้า]
    t_dec = นาทีก่อนเตะของรอบตัดสิน
    -> (กฎ, ฝั่งที่แทง) หรือ (เหตุที่ข้าม, None)"""
    Lo, Lc = op[0], cur[0]
    s = main_side(kind, Lo, Lc)
    if s is None:
        return "flat", None
    po, pc = pos(kind, s, Lo), pos(kind, s, Lc)
    other = "b" if s == "a" else "a"
    if abs(pc - po) < 1e-9:
        return "flat", None
    if pc > po:
        return ("up", s), None                         # ต้องดูน้ำ (ทำต่อใน evaluate)
    # ไหลลง: เด้งกลับ?
    pts = [(p[0], pos(kind, s, p[1]), p_main(s, p[2])) for p in path]
    below = False
    prev = None
    for tt, ps, pr in pts:
        if prev is not None and below:
            if ps > prev[1] + 1e-9 or (abs(ps - prev[1]) < 1e-9 and pr - prev[2] >= FL_P - 1e-9):
                return "bounce", None
        if ps < po - 1e-9:
            below = True
        prev = (tt, ps, pr)
    ref = [x for x in pts[:-1] if FL_REF[0] <= x[0] - t_dec <= FL_REF[1]]
    if not ref:
        return "noref", None
    r = min(ref, key=lambda x: abs(x[0] - t_dec - 180))
    ps_now, pr_now = pos(kind, s, Lc), p_main(s, cur[1])
    if ps_now < r[1] - 1e-9 or (abs(ps_now - r[1]) < 1e-9 and r[2] - pr_now >= FL_P - 1e-9):
        return "down", other
    return "stall", None


def line_dir(kind, rows):
    """ทิศเรตของตลาดนี้ เทียบเรตเปิด -> (+1 ไหลขึ้น / -1 ไหลลง / 0 เท่าเปิด, เรตเปิด, เรตตอนนี้) หรือ None ถ้าไม่มีราคา
    สูง/ต่ำ: ขึ้น = เส้นสูงขึ้น · แฮนดิแคป: ขึ้น = ทีมต่อตอนเปิดต่อมากขึ้น (เปิด 0 แล้วขยับ = ขึ้น)"""
    import apimove as MV
    op, c = opening(rows or []), MV.cons(rows or [])
    if not op or not c:
        return None
    Lo, Lc = op[0], c[0]
    s = main_side(kind, Lo, Lc)
    if s is None:
        return 0, Lo, Lc
    d = pos(kind, s, Lc) - pos(kind, s, Lo)
    return (1 if d > 1e-9 else -1 if d < -1e-9 else 0), Lo, Lc


def cross_check(kind, rule, snap):
    """รุ่น 3: อีกตลาดต้องไหลทางเดียวกับไม้นี้ -> (None = ผ่าน | เหตุที่ข้าม, ข้อมูลอีกตลาด)"""
    other = "ou" if kind == "hdp" else "hdp"
    want = -1 if rule == "down" else 1
    x = line_dir(other, (snap or {}).get(other))
    if x is None:
        return "cross_none", {}
    info = {"x_open": x[1], "x_now": x[2], "x_dir": x[0]}
    if x[0] == 0:
        return "cross_flat", info
    return (None if x[0] == want else "cross_against"), info


def _water(rows, L, side):
    """ค่ากลางน้ำฝั่งนั้นที่เรต L (ทุกเจ้าที่อยู่เรตนั้น)"""
    w = [(r[5] if side == "a" else r[6]) for r in rows if abs(r[4] - L) < 1e-9]
    return _st.median(w) if w else None


def water_gate(kind, rows, op, cur, info):
    """รุ่น 4: น้ำฝั่งหลักเปิด ≥ 0.80 และตอนตัดสิน ≤ 0.90 -> (เหตุที่ข้าม หรือ None, info ที่มี w_open/w_now)"""
    s = main_side(kind, op[0], cur[0])
    if s is None:
        return "wnone", info
    wo = info.get("w_open") if "w_open" in info else (op[1] if s == "a" else op[2])
    wn = info.get("w_now") if "w_now" in info else _water(rows, cur[0], s)
    info = {**info, "w_open": wo, "w_now": None if wn is None else round(wn, 3)}
    if wo is None or wn is None:
        return "wnone", info
    if wo < FL_WOPEN_MIN - 1e-9:
        return "wopen_low", info
    if wn > FL_WNOW_MAX + 1e-9:
        return "wnow_high", info
    return None, info


def evaluate(kind, rows, op, path, cur, t_dec):
    """-> (กฎ, ฝั่งที่แทง, รายละเอียด) · ฝั่ง None = ข้าม (กฎ = เหตุ)"""
    res, side = decide(kind, op, path, cur, t_dec)
    info = {}
    if isinstance(res, tuple):                         # ไหลขึ้น: เทียบน้ำฝั่งหลัก ตอนตัดสิน vs ตอนเปิด
        s = res[1]
        wn = _water(rows, cur[0], s)
        wo = op[1] if s == "a" else op[2]
        info = {"w_open": wo, "w_now": None if wn is None else round(wn, 3)}
        if wn is None:
            return "noprice", None, info
        other = "b" if s == "a" else "a"
        if kind == "ou":                               # สูง/ต่ำรุ่น 2 (ผู้ใช้กำหนด): น้ำเปลี่ยนจากเปิด แล้วเทียบกับ 0.90 (0.90 พอดี = สวน)
            if wn <= wo - FL_W + 1e-9:
                return ("up_low", s, info) if wn < FL_OU_WMAX - 1e-9 else ("up_low90", other, info)
            if wn >= wo + FL_W - 1e-9:
                return ("up_high", other, info) if wn >= FL_OU_WMAX - 1e-9 else ("up_high90", s, info)
            return "up_same", None, info
        if wn <= wo - FL_W + 1e-9:
            return "up_low", s, info
        if kind == "hdp":                              # แฮนดิแคปรุ่น 2 (ผู้ใช้กำหนด): น้ำไม่เกิน 0.90 ยังแทงทีมต่อ
            return ("up_ok90", s, info) if wn <= FL_HDP_WMAX + 1e-9 else ("up_hi90", None, info)
        if wn >= wo + FL_W - 1e-9:
            return "up_high", ("b" if s == "a" else "a"), info
        return "up_same", None, info
    return res, side, info


def update(fl, snaps, sched, now):
    """เรียกทุกครั้งที่ apiodds ดึง odds/main -> fl (dict ใน api_odds.json) {"path", "flags", "skips", "day"}"""
    import apimove as MV
    import livescore as LS
    if fl.get("reset") != FL_RESET:                    # ล้างข้อมูลในเครื่องครั้งเดียว: ไม้รุ่นเก่า เส้นทาง คู่ที่ข้าม ตัวนับรายวัน
        old = fl.get("flags") or {}                    # ไม้รุ่นปัจจุบันเก็บไว้ (เช่น ที่เติมกลับจาก state หลังรีบูต)
        fl.clear()
        fl["flags"] = {k: f for k, f in old.items() if counted(f)}
        fl["reset"] = FL_RESET
    path, flags = fl.setdefault("path", {}), fl.setdefault("flags", {})
    skips, day = fl.setdefault("skips", {}), fl.setdefault("day", {})
    t = _t(now)
    for mid, s in snaps.items():
        m = sched.get(mid)
        ko = LS.kick(m) if m else None
        if ko is None:
            continue
        lead = (ko - now).total_seconds() / 60
        if not (0 < lead <= FL_AHEAD):
            continue
        for kind in ("hdp", "ou"):
            rows = s.get(kind) or []
            c = MV.cons(rows)
            if not c:
                continue
            k = f"{mid}|{kind}"
            if k in flags or k in skips:
                continue                                   # ตัดสินแล้ว ไม่ต้องเก็บเส้นทางต่อ
            pe = path.setdefault(k, {"ko": _t(ko), "pts": []})
            if not pe.get("open"):
                op = opening(rows)
                if op:
                    pe["open"] = op
            pts = pe["pts"]
            ld = int(lead)
            if not pts or pts[-1][0] != ld:
                pts.append([ld, c[0], round(c[1], 4)])
                del pts[:-FL_PATH_MAX]
            if not (FL_DEC[0] <= lead <= FL_DEC[1]) or not pe.get("open"):
                continue
            path.pop(k, None)
            if c[2] < FL_MIN_BOOKS:                        # รุ่น 3: ราคาเคลื่อนไหวน้อย
                skips[k] = {"why": "fewbooks", "at": t, "ko": _t(ko)}
                continue
            rule, side, info = evaluate(kind, rows, pe["open"], pts, c, ld)
            if side is None:
                skips[k] = {"why": rule, "at": t, "ko": _t(ko)}
                continue
            why, info = water_gate(kind, rows, pe["open"], c, info)   # รุ่น 4: น้ำฝั่งหลักเปิด ≥ 0.80 · ตอนนี้ ≤ 0.90
            if why:
                skips[k] = {"why": why, "rule": rule, "at": t, "ko": _t(ko)}
                continue
            why, xi = cross_check(kind, rule, s)           # รุ่น 3: อีกตลาดยืนยัน
            if why:
                skips[k] = {"why": why, "rule": rule, "at": t, "ko": _t(ko)}
                continue
            info = {**info, **xi}
            w, bk = MV._best(rows, c[0], side)
            if w is None:
                skips[k] = {"why": "noprice", "at": t, "ko": _t(ko)}
                continue
            f = {"mid": mid, "kind": kind, "side": side, "rule": rule, "line": c[0], "w": w, "book": bk, "n": c[2],
                 "open": pe["open"][:3], "p": round(c[1], 4), "at": t, "ko": _t(ko), "lead": int(lead),
                 "name": f'{m.get("homeName", "")} v {m.get("awayName", "")}',
                 "league": m.get("leagueShortName") or m.get("leagueName") or "", **info}
            f["rv"] = FL_HDP_RV if kind == "hdp" else FL_OU_RV
            dk = f"{t[:10]}|{kind}|v{f['rv']}"                       # เก็บเต็มไม่เกิน FL_DAY_MAX ไม้/ตลาด/วัน (ตามลำดับที่ตัดสิน) ที่เหลือนับจำนวน
            if FL_DAY_MAX and day.get(dk, 0) >= FL_DAY_MAX:
                skips[k] = {"why": "cap", "rule": rule, "at": t, "ko": _t(ko)}
                continue
            day[dk] = day.get(dk, 0) + 1
            flags[k] = f
    for k, f in flags.items():                          # ราคาล่าสุดก่อนเตะ = ราคาปิด
        if f.get("close_final"):
            continue
        if f["ko"] <= t:
            cl = f.get("close") or {}
            ok = cl.get("at") and (_parse(f["ko"]) - _parse(cl["at"])).total_seconds() / 60 <= FL_CLOSE_MAX
            f["close_final"] = True
            if not ok:
                f["close"] = None
            continue
        s = snaps.get(f["mid"])
        c = MV.cons((s or {}).get(f["kind"]) or [])
        if not c:
            continue
        cl = {"at": t, "line": c[0], "n": c[2]}
        if abs(c[0] - f["line"]) < 1e-9:
            pc = c[1] if f["side"] == "a" else 1 - c[1]
            cl.update(p=round(pc, 4), clv=round((1 + f["w"]) * pc - 1, 4))
        else:
            up = c[0] > f["line"]                          # ฝั่งที่แทงแพงขึ้น = ตลาดเข้าข้าง
            cl["dir"] = "for" if (f["kind"], f["side"], up) in (("hdp", "b", True), ("hdp", "a", False), ("ou", "a", True), ("ou", "b", False)) else "against"
        f["close"] = cl
    lim = _t(now - timedelta(days=2))
    for k in [k for k, v in path.items() if v.get("ko", "") <= t]:
        path.pop(k, None)
    for d in (flags, skips):
        for k in [k for k, v in d.items() if v.get("ko", "") < lim]:
            d.pop(k, None)
    for x in [x for x in day if x[:10] < lim[:10]]:
        day.pop(x, None)
    return fl


def fresh(fl):
    """ข้อมูลในเครื่องล้างแล้วหรือยัง (ยังไม่ล้าง = ไม่ใช้ เพื่อไม่ให้ข้อมูลเก่ากลับมา)"""
    return (fl or {}).get("reset") == FL_RESET


def reset_state(state):
    """ล้าง ⑦ ใน state (ซิงก์ชีต) ครั้งเดียว -> True ถ้าล้างรอบนี้"""
    if state.get("api_flow_reset") == FL_RESET:
        return False
    for k in ("api_flow", "api_flow_skip"):
        state.pop(k, None)
    op = state.get("api_open") or {}
    op.pop("flow", None)
    op.pop("flow_day", None)
    state["api_flow_reset"] = FL_RESET
    return True


def counted(f):
    return f.get("at", "") >= FL_FROM and f.get("rv") == (FL_HDP_RV if f.get("kind") == "hdp" else FL_OU_RV)


def watch_kos(fl, now):
    """เวลาเตะของไม้ที่นับและยังไม่มีราคาปิดในช่วง FL_CLOSE_MAX นาที -> ให้ apiodds ดึงเพิ่มครั้งเดียวก่อนเตะ"""
    t = _t(now)
    out = set()
    for f in (fl.get("flags") or {}).values():
        if f.get("close_final") or f.get("ko", "") <= t or not counted(f):
            continue
        cl = (f.get("close") or {}).get("at")
        if cl and (_parse(f["ko"]) - _parse(cl)).total_seconds() / 60 <= FL_CLOSE_MAX:
            continue
        out.add(f["ko"])
    return sorted(out)


def keep(state, fl):
    """ไม้ที่นับและเตะแล้ว -> state["api_flow"] (รวมไม้ที่ไม่มีราคาปิด · noclose · 20 ธ.ค. 2026 ผู้ใช้ขอ: เดิมทิ้งเงียบ ๆ)
    ผลจริงที่มาทีหลังก็อัปเดต · สรุปคู่ที่ข้ามรายวัน -> state["api_flow_skip"] -> True ถ้ามีของใหม่"""
    if not fresh(fl):
        return False
    kept = state.setdefault("api_flow", [])
    have = {(x.get("mid"), x.get("kind")): x for x in kept}
    new = False
    for f in (fl.get("flags") or {}).values():
        k2 = (f["mid"], f["kind"])
        if f.get("close_final") and counted(f) and k2 not in have:
            kept.append({k: f.get(k) for k in ("mid", "kind", "side", "rule", "line", "w", "book", "n", "open", "p", "at", "ko",
                                               "lead", "name", "league", "w_open", "w_now", "close", "res", "rv", "x_open", "x_now", "pe")}
                        | ({"noclose": True} if not f.get("close") else {}))
            new = True
        elif k2 in have and f.get("res") is not None and have[k2].get("res") is None:
            have[k2]["res"] = f["res"]
            new = True
    if _skip_days(state, fl):
        new = True
    return new


def _skip_days(state, fl):
    """วันที่จบแล้ว (เตะก่อนวันนี้): จำนวนไม้ที่แทง + คู่ที่ข้ามแยกเหตุ ต่อตลาด -> state["api_flow_skip"][วัน] (เขียนครั้งเดียวต่อวัน
    · นับเฉพาะตอนเซิร์ฟเวอร์ทำงาน และมีรอบดึงราคาในช่วงตัดสิน · ไม่ใช้โควตา)"""
    import football_quant_v58 as q
    today = q.now_th("%Y-%m-%d")
    sk = state.setdefault("api_flow_skip", {})
    days = {}
    for k, v in (fl.get("skips") or {}).items():
        d, kind = v.get("ko", "")[:10], k.rsplit("|", 1)[-1]
        if d and d < today and d not in sk:
            c = days.setdefault(d, {}).setdefault(kind, {})
            c[v.get("why", "?")] = c.get(v.get("why", "?"), 0) + 1
    for f in (fl.get("flags") or {}).values():
        d = f.get("ko", "")[:10]
        if d and d < today and d not in sk and counted(f):
            c = days.setdefault(d, {}).setdefault(f["kind"], {})
            c["bet"] = c.get("bet", 0) + 1
    for d, c in days.items():
        sk[d] = c
    for d in sorted(sk)[:-60]:
        sk.pop(d, None)
    return bool(days)


def _calc(xs):
    n = len(xs)
    mean = sum(xs) / n if n else None
    sd = _st.pstdev(xs) if n > 1 else None
    z = mean / (sd / math.sqrt(n)) if n > 1 and sd else None
    return n, mean, z


def stats(done):
    """done = state["api_flow"] -> {"hdp": {...}, "ou": {...}, "verdict"}"""
    done = [f for f in done if counted(f) and f.get("close")]
    out = {}
    for kind in ("hdp", "ou"):
        rows = [f for f in done if f["kind"] == kind]
        same = [f["close"]["clv"] for f in rows if f["close"].get("clv") is not None]
        n, mean, z = _calc(same)
        crit = [("ไม้ที่ราคาปิดเรตเดิม", f"≥ {FL_NEED}", str(n), n >= FL_NEED),
                ("CLV เฉลี่ย (ราคาดีที่สุดตอนตัดสิน เทียบราคายุติธรรมตอนปิด)", f"≥ {FL_CLV:+.1%}", "—" if mean is None else f"{mean:+.2%}",
                 None if mean is None else mean >= FL_CLV),
                ("z", f"≥ {FL_Z:g}", "—" if z is None else f"{z:.2f}", None if z is None else z >= FL_Z)]
        if n < FL_NEED:
            v = f"รอข้อมูล: {n}/{FL_NEED} ไม้"
        else:
            v = "ผ่าน" if all(c[3] for c in crit) else "ไม่ผ่าน"
        by = {}
        for r in RULES[kind]:
            xs = [f["close"]["clv"] for f in rows if f.get("rule") == r and f["close"].get("clv") is not None]
            by[r] = _calc(xs)
        moved = [f["close"]["dir"] for f in rows if "dir" in f["close"]]
        out[kind] = {"n": n, "mean": mean, "z": z, "crit": crit, "verdict": v, "rows": rows, "by_rule": by,
                     "moved": (moved.count("for"), moved.count("against"))}
    out["verdict"] = f"แฮนดิแคป {out['hdp']['verdict']} · สูง/ต่ำ {out['ou']['verdict']}"
    return out


def skip_counts(fl, since=None):
    """เหตุที่ข้าม (ดูประกอบ) -> {เหตุ: จำนวน}"""
    out = {}
    for v in (fl.get("skips") or {}).values():
        if since and v.get("at", "") < since:
            continue
        out[v["why"]] = out.get(v["why"], 0) + 1
    return out


def all_flags(state, fl=None):
    """ไม้ ⑦ ทั้งหมดที่ยังมีอยู่: ที่เก็บในชีต (state["api_flow"]) + ในเครื่อง (ยังไม่เตะ/รอราคาปิด/ไม่นับ) · ไม่ซ้ำคู่+ตลาด · ใหม่ก่อน"""
    out = {(f.get("mid"), f.get("kind")): f for f in ((fl or {}).get("flags", {}).values() if fresh(fl) else [])}
    for f in (state or {}).get("api_flow") or []:
        out[(f.get("mid"), f.get("kind"))] = f             # ที่เก็บในชีตมีผลจริงล่าสุด
    return sorted(out.values(), key=lambda f: f.get("at", ""), reverse=True)


RES_TH = {1: "ได้เต็ม", 0.5: "ได้ครึ่ง", 0: "เสมอ", -0.5: "เสียครึ่ง", -1: "เสียเต็ม"}


def export_row(f):
    """หนึ่งแถวสำหรับดาวน์โหลด CSV (มีผลได้เสียและกำไร · สกอร์แยกช่อง)"""
    import apiresult as AR
    op = f.get("open") or [None, None, None]
    cl = f.get("close") or {}
    r = f.get("res")
    hs = as_ = res = pf = ""
    if isinstance(r, list):
        hs, as_ = r
        b = AR.bet(f, line_flow(f))
        if b:
            hv, p = b
            res, pf = RES_TH.get(sum(hv) / len(hv), ""), round(p, 3)
    elif r in ("void", "none"):
        res = "ยกเลิก/เลื่อน" if r == "void" else "ไม่มีผล"
    L = f["line"] if f["kind"] == "ou" or f["side"] == "a" else -f["line"]
    return {"นับเข้าการทดสอบ": "ใช่" if counted(f) else "ไม่", "รุ่นกฎ": f.get("rv") or 1, "ตัดสินเมื่อ": f.get("at"), "เตะ": f.get("ko"),
            "นาทีก่อนเตะ": f.get("lead"), "คู่": f.get("name"), "ลีก": f.get("league"), "ตลาด": "แฮนดิแคป" if f["kind"] == "hdp" else "สูง/ต่ำ",
            "ฝั่งที่แทง": SIDE_TH.get((f["kind"], f["side"]), f["side"]), "เรตที่แทง": L, "กฎ": RULE_TH.get(f.get("rule"), f.get("rule")),
            "เรตเปิด": op[0], "น้ำเปิด a": op[1], "น้ำเปิด b": op[2], "น้ำฝั่งหลักตอนเปิด": f.get("w_open"), "น้ำฝั่งหลักตอนตัดสิน": f.get("w_now"),
            "อีกตลาด เรตเปิด": f.get("x_open"), "อีกตลาด เรตตอนตัดสิน": f.get("x_now"), "ราคาที่แทง(ดีสุด)": f.get("w"), "เจ้า": f.get("book"), "จำนวนเจ้า": f.get("n"), "เรตปิด": cl.get("line"), "CLV": cl.get("clv"),
            "ทิศเรตปิด": {"for": "ขยับเข้าทางเรา", "against": "ขยับหนีเรา"}.get(cl.get("dir"), ""),
            "สกอร์ เหย้า": hs, "สกอร์ เยือน": as_, "ผล": res, "กำไร (หน่วย)": pf}


def line_flow(f):
    return f["kind"], f["line"]


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

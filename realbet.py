"""💵 ขั้นตัดสินใจไม้จริง (30 ธ.ค. 2026 เจ้าของสั่ง "เริ่มทำขั้นตัดสินใจสำหรับ ④ เลยครับ")
· ใช้เฉพาะระบบที่ผ่านเกณฑ์ที่ลงทะเบียนไว้ และยังไม่โดนด่านระยะยาว ⛔ (gate.long_term) · ตอนนี้มี ④ ระบบเดียว
· ขนาดเงิน (เจ้าของเลือก): ¼ Kelly เพดาน 2% ของทุน · Kelly = ได้เปรียบเทียบ Pinnacle ÷ น้ำ (ev / w)
  เช่น ได้เปรียบ 4% น้ำ 0.90 -> Kelly 4.4% -> ¼ = 1.1% ของทุน
· ทุน (บาท) กรอกในตั้งค่า Telegram -> state["bankroll"] · ไม่กรอก = แสดงเฉพาะ %
· ไม้ ④ เลือกเจ้าที่ได้เปรียบสูงสุดของคู่นั้นอยู่แล้ว (apiscan.find4 เรียงตาม ev)
· แสดงผล/ส่งข้อความเท่านั้น ไม่เปลี่ยนกฎหรือการนับของระบบใด"""
from pmark import pm as _pm
import json
import os

RB_KELLY = 0.25
RB_CAP = 0.02
RB_ROUND = 10          # ปัดเงินเป็นหลักสิบบาท
LIVE = {}              # {"ok", "why", "bank"} (ตั้งใน load จาก state.json)
_AT = [None]


def live4(state):
    """④ ใช้เป็นไม้จริงได้ไหม -> (ok, เหตุผล)"""
    import apiscan as SC
    import gate as G
    r = SC.stats((state or {}).get("api_scan") or [])
    if not str(r.get("verdict") or "").startswith("ผ่าน"):
        return False, f'④ ยังไม่ผ่านเกณฑ์ ({r.get("n") or 0}/{SC.AS_NEED})'
    lt = G.long_term(r["rows"], SC.AS_NEED)
    if lt and lt["st"] == "stop":
        return False, f'④ โดนด่านระยะยาว ⛔ (หลังผ่าน {lt["n"]} ไม้ ROI {lt["roi"]:+.1%})'
    return True, "④ ผ่านเกณฑ์ CLV" + (f' · หลังผ่าน {lt["n"]} ไม้ {_pm(lt["profit"], 1)} หน่วย' if lt and lt["n"] else "")


def bank_of(state):
    try:
        b = float((state or {}).get("bankroll") or 0)
        return b if b > 0 else None
    except (TypeError, ValueError):
        return None


def stake(f, bank=None):
    """ไม้ ④ -> {"kelly", "frac", "baht"} หรือ None"""
    ev, w = f.get("ev"), f.get("w")
    if ev is None or not w or w <= 0 or ev <= 0:
        return None
    k = ev / w
    fr = min(RB_KELLY * k, RB_CAP)
    baht = int(round(bank * fr / RB_ROUND) * RB_ROUND) if bank else None
    return {"kelly": k, "frac": fr, "baht": baht}


def text(f, bank=None):
    s = stake(f, bank)
    if not s:
        return ""
    return (f'💰 เงินแนะนำ {s["frac"]:.1%} ของทุน' + (f' ≈ {s["baht"]:,} บาท' if s["baht"] else "")
            + f' (¼ Kelly เพดาน {RB_CAP:.0%})')


def load(data_dir):
    """อ่าน state.json เมื่อไฟล์เปลี่ยน -> LIVE (ใช้ในเธรด apiodds/telebot)"""
    p = os.path.join(data_dir, "state.json")
    try:
        mt = os.path.getmtime(p)
        if _AT[0] == mt:
            return LIVE
        with open(p, "r", encoding="utf-8") as fh:
            stt = json.load(fh)
        ok, why = live4(stt)
        LIVE.clear()
        LIVE.update(ok=ok, why=why, bank=bank_of(stt))
        _AT[0] = mt
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        pass
    return LIVE

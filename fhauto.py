"""⑫ สูงครึ่งแรกอัตโนมัติจาก API (21 ธ.ค. 2026 · เจ้าของสั่ง: แท็บครึ่งแรกให้ API หาคู่เอง ราคาปิด/สกอร์ครึ่งแรกเติมเอง)
ใช้ odds/main ที่ apiodds ดึงอยู่แล้ว (ราคาสูง/ต่ำครึ่งแรก "ouh" ทุกคู่ในครั้งเดียว) · ไม่ใช้โควตาเพิ่ม
ยกเว้นดึงราคาปิด 1 ครั้งก่อนเตะสำหรับคู่ที่ตอนนี้เข้าเงื่อนไข (เหมือน ⑦ ⑧ ⑨) · สกอร์ครึ่งแรกจาก apiresult

เกณฑ์ (เขียนไว้ก่อนเริ่มนับ 21 ธ.ค. 2026 ห้ามขยับ)
· จักรวาล = ทุกคู่ที่ API มีราคาสูง/ต่ำครึ่งแรก ≥ FHA_MIN_BOOKS เจ้า (ทั้งตอนเปิดและตอนปิด)
· ราคาเปิด = เรตเปิดของแต่ละเจ้า (เรตที่เจ้าส่วนใหญ่อยู่) + ค่ากลางน้ำสูง/ต่ำที่เรตนั้น (apiodds.summary)
· ราคาปิด = รอบดึงสุดท้ายก่อนเตะ ≤ FHA_CLOSE_MAX นาที (ค่ากลางที่เรตส่วนใหญ่) · ไม่มีรอบในช่วงนี้ = ข้าม (noclose)
· เงื่อนไขแทง (ทั้งหมด):
  1) เรตปิด ≥ เรตเปิด (เท่าเดิมหรือไหลขึ้น) · ไหลลง = ข้าม (down)
  2) น้ำสูงตอนปิด < น้ำสูงตอนเปิด และ น้ำต่ำตอนปิด > น้ำต่ำตอนเปิด (เทียบตรง ๆ ไม่มีระยะเผื่อ) · ไม่เข้า = ข้าม (water)
· แทง = สูงครึ่งแรก ที่เรตปิด ราคา = ค่ากลางน้ำสูงตอนปิด (นับจริง) · ราคาดีสุดในเรตนั้นเก็บไว้ดูประกอบ
· ผล = สกอร์ครึ่งแรกจาก API (apiresult เติมเอง) · ยกเลิก/ไม่มีผล ไม่นับ
· ผ่าน = ครบ FHA_NEED 150 ไม้ · กำไร > 0 · z ≥ 2 (เทียบคนแทงสุ่มที่ราคาตลาด q._vs_noskill · เหมือนแท็บครึ่งแรก)
· นับคู่ที่เตะตั้งแต่ FHA_FROM · ไม้ที่เตะแล้วเก็บใน state["fh_auto"] · ข้ามรายวันใน state["fh_auto_skip"]

กฎ v2 (FHA_RV = 2 · 23 ธ.ค. 2026 เจ้าของสั่ง "เพิ่มจากกฎเดิม" · เขียนก่อนนับ · นับใหม่ตั้งแต่ FHA_FROM · ไม้ v1 ไม่นับแล้ว ดูเทียบได้):
  3) แฮนดิแคปครึ่งแรก (ชุดราคาเดียวกัน "hdph" ≥ FHA_MIN_BOOKS เจ้าทั้งเปิดและปิด): น้ำฝั่งต่อตอนปิด < ตอนเปิด
     และ น้ำฝั่งรองตอนปิด > ตอนเปิด (เทียบตรง ๆ · เทียบน้ำทีมเดิมแม้เรตเปลี่ยน) · ไม่เข้า = ข้าม (hcp)
     ฝั่งต่อ = ทีมที่ต่อตอนเปิด (เรตมุมเจ้าบ้าน < 0 = เจ้าบ้าน) · เปิด 0 -> ดูเรตปิด · ปิดก็ 0 / ไม่มีข้อมูล / เจ้าไม่พอ = ข้าม (hcpnone)
· ทุกคู่เก็บแฮนดิแคปครึ่งแรก (hh) และเต็มเวลา (hf) เปิด/ปิด ไว้ดูประกอบ

โหมด b "ต่อ ≥ 1.5 + สูง ≥ 3.5" (⑫b · 23 ธ.ค. 2026 เจ้าของสั่ง: แยกอีกโหมด ไม่ยุ่งกับเงื่อนไขเดิม · เขียนก่อนนับ ห้ามขยับ):
  · จักรวาลและราคาปิดเหมือนเดิม (ราคาสูง/ต่ำครึ่งแรก ≥ FHA_MIN_BOOKS เจ้าทั้งเปิดและปิด · รอบสุดท้าย ≤ FHA_CLOSE_MAX นาทีก่อนเตะ)
  · เงื่อนไข (ไม่ใช้เงื่อนไขเรต/น้ำของ v2 เลย): ราคาปิดเต็มเวลา (ค่ากลางที่เรตส่วนใหญ่ ≥ FHA_MIN_BOOKS เจ้า)
    แฮนดิแคป ทีมต่อ ≥ FHB_HDP 1.5 (ฝั่งไหนก็ได้) และ สูง/ต่ำ ≥ FHB_OU 3.5 · ไม่เข้า = ข้าม (big) · ข้อมูลเต็มเวลาไม่พอ = ข้าม (bignone)
  · แทง/ราคา/ผล/เกณฑ์ผ่าน เหมือน ⑫ (สูงครึ่งแรกที่เรตปิด น้ำค่ากลาง · ครบ 150 ไม้ กำไร > 0 z ≥ 2)
  · นับคู่ที่เตะตั้งแต่ FHB_FROM · ไม้เดียวกับ v2 ได้ (ไม้หนึ่งคู่ ติด mb = True) · ข้ามรายวันแยกใน skip_b / state["fh_auto_skip_b"]

กฎ v3 (FHA_RV = 3 · 27 ธ.ค. 2026 เจ้าของเลือก "ออกกฎ ⑫ v3" · เขียนก่อนนับ · นับใหม่ตั้งแต่ FHA_FROM · ไม้ v2 ไม่นับแล้ว ดูเทียบได้):
  · เงื่อนไขทุกข้อของ v2 เหมือนเดิม (เรตไม่ลง · น้ำสูงลด/น้ำต่ำขึ้น · แฮนดิแคปครึ่งแรกฝั่งต่อน้ำลด/ฝั่งรองขึ้น · ≥ 4 เจ้า)
  · เปลี่ยนเฉพาะราคาเปิด: ใช้ราคาแรกสุดที่แอปเห็นจาก API-Football ของแต่ละเจ้า (afodds.note_early · ราว 12–36 ชม. ก่อนเตะ
    จากหน้าที่สแกนอยู่แล้ว ไม่เรียก API เพิ่ม · แบบเดียวกับ ⑬ v2) ทั้งสูง/ต่ำครึ่งแรก (ouh) และแฮนดิแคปครึ่งแรก (hdph)
    เจ้าที่ไม่มีราคาแรกสุด -> ใช้ราคาแรกที่เห็นเดิม (afopen) · ไม้เก็บ osrc = "early" ถ้าราคาเปิดสูง/ต่ำครึ่งแรกมาจากราคาแรกสุด
  · เหตุผล: API-Football ไม่มีราคาเปิดจริง ราคาแรกที่เห็นในช่วง 12 ชม. แทบเท่าราคาปิด -> 26 ธ.ค. ข้าม "น้ำไม่เข้า" 118 จาก 245 คู่
  · ⑫b ไม่เปลี่ยน (ยังใช้ราคาเดิมทุกอย่าง)"""
from pmark import pm as _pm
from datetime import datetime, timedelta

FHA_RV = 3
FHA_FROM = "2026-12-28 00:00"   # v3 (27 ธ.ค. 2026 เจ้าของเลือก) นับใหม่ · v2 เดิม "2026-12-24 00:00"
FHA_FROM_RV = {1: "2026-12-22 00:00", 2: "2026-12-24 00:00", 3: FHA_FROM}   # v1/v2 = กฎเดิม (ไม่นับแล้ว ดูเทียบ)
FHA_MIN_BOOKS = 4
FHA_WATCH = 180              # นาทีก่อนเตะ: เริ่มติดตามคู่ (เก็บรอบล่าสุดไว้ตัดสินตอนเตะ)
FHA_CLOSE_MAX = 15           # นาที: รอบสุดท้ายก่อนเตะต้องใกล้เตะพอถึงเป็นราคาปิด
FHA_CLOSE_FETCH = 12         # นาทีก่อนเตะ: คู่ที่ตอนนี้เข้าเงื่อนไขแต่ยังไม่มีรอบในช่วงปิด -> apiodds ดึงเพิ่ม 1 ครั้ง
FHA_NEED, FHA_Z = 150, 2.0
FHB_FROM = "2026-12-24 00:00"      # ⑫b โหมดต่อ ≥ 1.5 + สูง ≥ 3.5 (เวลาเตะ · ไทย)
FHB_HDP, FHB_OU = 1.5, 3.5
FHA_KEEP_DAYS = 60
SKIP_TH = {"few": "เจ้าไม่ถึง 4", "down": "เรตไหลลง", "water": "น้ำไม่เข้า", "noclose": "ไม่มีราคาปิด",
           "hcp": "น้ำแฮนดิแคปครึ่งแรกไม่เข้า", "hcpnone": "ไม่มีแฮนดิแคปครึ่งแรก/ไม่มีฝั่งต่อ",
           "big": "ต่อไม่ถึง 1.5 หรือสูงไม่ถึง 3.5", "bignone": "ไม่มีราคาเต็มเวลา/เจ้าไม่พอ"}


def _t(now):
    return now.strftime("%Y-%m-%d %H:%M")


def _parse(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None


def judge(rows):
    """แถวราคาสูง/ต่ำครึ่งแรกทุกเจ้า -> (ok, เหตุผล, open, close, (น้ำดีสุด, เจ้า))"""
    import apiodds as AO
    sm = AO.summary(rows or [])
    op, cl = sm.get("open"), sm.get("close")
    if not op or not cl or op[3] < FHA_MIN_BOOKS or cl[3] < FHA_MIN_BOOKS:
        return False, "few", op, cl, None
    best = max(((float(r[5]), str(r[0])) for r in rows if abs(round(float(r[4]) * 4) / 4 - cl[0]) < 1e-9), default=None)
    if cl[0] < op[0] - 1e-9:
        return False, "down", op, cl, best
    if not (cl[1] < op[1] and cl[2] > op[2]):
        return False, "water", op, cl, best
    return True, "", op, cl, best


def _hcp(rows):
    """แฮนดิแคปทุกเจ้า -> {"o": [เรต, น้ำเหย้า, น้ำเยือน, เจ้า], "c": [...]} (เรตมุมเจ้าบ้าน ลบ = เจ้าบ้านต่อ) หรือ None
    · 23 ธ.ค. 2026 เจ้าของสั่ง: ใช้ในกฎ v2 (hh) · hf เก็บไว้ดูเทียบ"""
    import apiodds as AO
    sm = AO.summary(rows or [])
    return {"o": sm["open"], "c": sm["close"]} if sm.get("open") and sm.get("close") else None


def hcp_ok(h):
    """แฮนดิแคปครึ่งแรก {"o","c"} -> True (ฝั่งต่อน้ำลด + ฝั่งรองน้ำขึ้น) / False · ไม่มีข้อมูล/เจ้าไม่พอ/ไม่มีฝั่งต่อ -> None"""
    o, c = (h or {}).get("o"), (h or {}).get("c")
    if not o or not c or o[3] < FHA_MIN_BOOKS or c[3] < FHA_MIN_BOOKS:
        return None
    ref = o[0] if abs(o[0]) > 1e-9 else c[0]
    if abs(ref) < 1e-9:
        return None
    g = 1 if ref < 0 else 2                             # 1 = เจ้าบ้านต่อ (น้ำเหย้า) · 2 = ทีมเยือนต่อ (น้ำเยือน)
    u = 3 - g
    return c[g] < o[g] and c[u] > o[u]


def big_ok(hf, fo):
    """⑫b: ราคาเต็มเวลาตอนนี้ (ปิด) แฮนดิแคป {"o","c"} + สูง/ต่ำ {"o","c"} -> True / False · ข้อมูลไม่พอ -> None"""
    h, o = (hf or {}).get("c"), (fo or {}).get("c")
    if not h or not o or h[3] < FHA_MIN_BOOKS or o[3] < FHA_MIN_BOOKS:
        return None
    return abs(h[0]) >= FHB_HDP - 1e-9 and o[0] >= FHB_OU - 1e-9


def early_rows(rows, early_k):
    """v3: แทนราคาเปิดของแต่ละเจ้าด้วยราคาแรกสุด early_k {เจ้า: [เรต, น้ำ a, น้ำ b]} -> (แถวใหม่, ใช้ราคาแรกสุดไหม)"""
    if not early_k:
        return rows, False
    out, used = [], False
    for r in rows or []:
        e = early_k.get(str(r[0]))
        if e and len(e) >= 3:
            out.append([r[0], float(e[0]), float(e[1]), float(e[2])] + list(r[4:7]))
            used = True
        else:
            out.append(r)
    return out, used


def update(fa, snaps, sched, now, early=None):
    """เรียกทุกครั้งที่ apiodds ดึง odds/main -> fa (dict ใน api_odds.json) {"cand", "flags", "skip"}
    early = db["afearly"] (v3 ราคาเปิด = ราคาแรกสุด · ⑫b ยังใช้แถวเดิม)"""
    import livescore as LS
    cand = fa.setdefault("cand", {})
    t = _t(now)
    for mid, s in snaps.items():
        m = sched.get(mid)
        ko = LS.kick(m) if m else None
        if ko is None:
            continue
        lead = (ko - now).total_seconds() / 60
        if not (0 < lead <= FHA_WATCH):
            continue
        rows = s.get("ouh") or []
        if not rows:
            continue
        ea = (early or {}).get(mid) or {}
        rows3, osrc = early_rows(rows, ea.get("ouh"))
        ok, why, op, cl, best = judge(rows3)            # ⑫ v3: ราคาเปิด = ราคาแรกสุด
        why_b = judge(rows)[1] if osrc else why         # ⑫b: แถวเดิม (ไม่เปลี่ยน)
        hh, hf, fo = _hcp(early_rows(s.get("hdph"), ea.get("hdph"))[0]), _hcp(s.get("hdp")), _hcp(s.get("ou"))
        if why_b == "few":                              # ⑫b ใช้จักรวาลเดียวกัน (ราคาสูง/ต่ำครึ่งแรกเจ้าพอ)
            okb, whyb = False, "few"
        else:
            b = big_ok(hf, fo)
            okb, whyb = b is True, ("" if b else ("bignone" if b is None else "big"))
        if ok:                                          # v2: + น้ำแฮนดิแคปครึ่งแรก ฝั่งต่อลด ฝั่งรองขึ้น
            h = hcp_ok(hh)
            if h is not True:
                ok, why = False, ("hcpnone" if h is None else "hcp")
        ob = judge(rows)[2] if osrc else None           # ⑫b แสดงราคาเปิดเดิม · ⑫ ใช้ราคาแรกสุด
        cand[mid] = {"mid": mid, "ko": _t(ko), "at": t, "ok": ok, "why": why, "open": op, "close": cl, "best": best,
                     "osrc": "early" if osrc else "first", "open_b": ob,
                     "hh": hh, "hf": hf, "fo": fo, "okb": okb, "whyb": whyb,
                     "name": f'{m.get("homeName", "")} v {m.get("awayName", "")}',
                     "league": m.get("leagueShortName") or m.get("leagueName") or ""}
    finalize(fa, now)
    return fa


def finalize(fa, now):
    """คู่ที่เลยเวลาเตะ -> ไม้ (เข้าเงื่อนไขด้วยราคาปิดจริง) หรือนับข้ามรายวัน"""
    cand, flags = fa.setdefault("cand", {}), fa.setdefault("flags", {})
    skip = fa.setdefault("skip", {})
    t = _t(now)
    for mid in [k for k, c in cand.items() if c.get("ko", "") <= t]:
        c = cand.pop(mid)
        near = (_parse(c["ko"]) - _parse(c["at"])).total_seconds() / 60 <= FHA_CLOSE_MAX
        why = c["why"] if near else "noclose"
        in_a, in_b = c["ko"] >= FHA_FROM, c["ko"] >= FHB_FROM
        ok_a = in_a and near and c["ok"]
        ok_b = in_b and near and bool(c.get("okb"))
        if in_a and not ok_a:
            d = skip.setdefault(c["ko"][:10], {})
            d[why] = d.get(why, 0) + 1
        if in_b and not ok_b:                           # ⑫b ข้ามรายวันแยก
            wb = (c.get("whyb") or "big") if near else "noclose"
            d = fa.setdefault("skip_b", {}).setdefault(c["ko"][:10], {})
            d[wb] = d.get(wb, 0) + 1
        if ok_a or ok_b:
            op, cl = c["open"], c["close"]
            flags[mid] = {"mid": mid, "ko": c["ko"], "at": c["at"], "name": c["name"], "league": c["league"],
                          "open": op, "line": cl[0], "w": cl[1], "wu": cl[2], "n": cl[3], "best": c.get("best"),
                          "kind": "ou", "side": "a", "half": True, "hh": c.get("hh"), "hf": c.get("hf"), "fo": c.get("fo")}
            if not ok_a and c.get("open_b"):            # ⑫b อย่างเดียว -> ราคาเปิดเดิม
                flags[mid]["open"] = c["open_b"]
            if ok_a:
                flags[mid]["rv"] = FHA_RV
                flags[mid]["osrc"] = c.get("osrc")
            if ok_b:
                flags[mid]["mb"] = True
    lim = _t(now - timedelta(days=2))
    for k in [k for k, f in flags.items() if f.get("ko", "") < lim]:
        flags.pop(k, None)
    lim_d = (now - timedelta(days=FHA_KEEP_DAYS)).strftime("%Y-%m-%d")
    for sk_ in (skip, fa.get("skip_b") or {}):
        for d in [d for d in sk_ if d < lim_d]:
            sk_.pop(d, None)


def counted(f, rv=None):
    """rv = 1/2/3 (กฎ v1/v2/v3) · "b" = ⑫b ต่อ ≥ 1.5 + สูง ≥ 3.5"""
    rv = rv or FHA_RV
    if rv == "b":
        return bool(f.get("mb")) and f.get("ko", "") >= FHB_FROM
    return f.get("rv") == rv and f.get("ko", "") >= FHA_FROM_RV[rv]


def watch_kos(fa, now):
    """เวลาเตะของคู่ที่รอบล่าสุดเข้าเงื่อนไข แต่ยังไม่มีรอบในช่วงปิด -> apiodds ดึงเพิ่มครั้งเดียวก่อนเตะ"""
    t = _t(now)
    out = set()
    for c in (fa.get("cand") or {}).values():
        a_ = c.get("ok") and c.get("ko", "") >= FHA_FROM
        b_ = c.get("okb") and c.get("ko", "") >= FHB_FROM
        if not (a_ or b_) or c.get("ko", "") <= t:
            continue
        if (_parse(c["ko"]) - _parse(c["at"])).total_seconds() / 60 <= FHA_CLOSE_MAX:
            continue
        out.add(c["ko"])
    return sorted(out)


KEEP_KEYS = ("rv", "osrc", "mb", "mid", "ko", "at", "name", "league", "open", "line", "w", "wu", "n", "best", "half", "res", "ft", "hh", "hf", "fo")


def keep(state, fa, now=None):
    """ไม้ที่เตะแล้ว -> state["fh_auto"] · ผลที่มาทีหลังก็อัปเดต · ข้ามรายวัน (วันที่จบแล้ว) -> state["fh_auto_skip"] -> True ถ้ามีของใหม่"""
    kept = state.setdefault("fh_auto", [])
    have = {x.get("mid"): x for x in kept}
    new = False
    for f in (fa.get("flags") or {}).values():
        if not any(counted(f, rv) for rv in list(FHA_FROM_RV) + ["b"]):   # v1 ที่ยังรอผลก็อัปเดตต่อ (ดูเทียบ) · ⑫b
            continue
        if f["mid"] not in have:
            x = {k: f.get(k) for k in KEEP_KEYS if f.get(k) is not None}
            kept.append(x)
            have[f["mid"]] = x
            new = True
        elif f.get("res") is not None and have[f["mid"]].get("res") is None:
            have[f["mid"]]["res"] = f["res"]
            if f.get("ft") is not None:
                have[f["mid"]]["ft"] = f["ft"]
            new = True
    today = (now or datetime.now()).strftime("%Y-%m-%d")
    sk = state.setdefault("fh_auto_skip", {})
    for d, v in (fa.get("skip") or {}).items():
        if d < today and sk.get(d) != v:
            sk[d] = dict(v)
            new = True
    skb = state.setdefault("fh_auto_skip_b", {})          # ⑫b
    for d, v in (fa.get("skip_b") or {}).items():
        if d < today and skb.get(d) != v:
            skb[d] = dict(v)
            new = True
    lim_d = ((now or datetime.now()) - timedelta(days=FHA_KEEP_DAYS)).strftime("%Y-%m-%d")
    for sk_ in (sk, skb):
        for d in [d for d in sk_ if d < lim_d]:
            sk_.pop(d, None)
    return new


def bet(f):
    """-> (halves, กำไรต่อหน่วย) หรือ None"""
    import football_quant_v58 as q
    res = f.get("res")
    if not isinstance(res, list) or f.get("w") is None:
        return None
    hv = q.halves_ou("over", f["line"], res[0], res[1])
    return hv, q.profit(hv, f["w"])


def stats(done, rv=None):
    import football_quant_v58 as q
    done = [f for f in done if counted(f, rv)]
    items, open_ = [], 0
    for f in done:
        b = bet(f)
        if b:
            items.append((b[0], f["w"], f["wu"]))
        elif f.get("res") is None:
            open_ += 1
    m = q._vs_noskill(items)
    n = m["n"]
    crit = [("ไม้ที่มีสกอร์ครึ่งแรก", f"≥ {FHA_NEED}", str(n), n >= FHA_NEED),
            ("กำไร (น้ำสูงค่ากลางตอนปิด)", "> 0", f'{_pm(m["profit"], 2)} หน่วย' if n else "—", (m["profit"] > 0) if n else None),
            ("z เทียบคนแทงสุ่ม", f"≥ {FHA_Z:g}", f'{m["z"]:.2f}' if n else "—", (m["z"] >= FHA_Z) if n else None)]
    if n < FHA_NEED:
        verdict = f"รอข้อมูล: {n}/{FHA_NEED} ไม้"
    else:
        verdict = "ผ่าน: สูงครึ่งแรกตามเงื่อนไขนี้ได้กำไรเกินโชค" if all(c[3] for c in crit) else "ไม่ผ่าน: กำไรไม่เกินโชค"
    return {"n": n, "w": m["w"], "l": m["l"], "profit": m["profit"], "roi": (m["profit"] / n) if n else None,
            "z": m["z"] if n else None, "mean": None, "crit": crit, "verdict": verdict, "rows": done, "wait": open_,
            "void": sum(1 for f in done if f.get("res") in ("void", "none"))}


def open_rows(fa, now, mode=None):
    """คู่ที่ยังไม่เตะและรอบล่าสุดเข้าเงื่อนไข (ยังไม่ใช่ไม้จนกว่าราคาปิดจะยืนยัน) · mode "b" = ⑫b"""
    t = _t(now)
    k = "okb" if mode == "b" else "ok"
    return sorted([c for c in (fa.get("cand") or {}).values() if c.get(k) and c.get("ko", "") > t], key=lambda c: c["ko"])


_LOADED_AT = __import__("time").time()  # app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

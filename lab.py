# -*- coding: utf-8 -*-
"""ห้องทดลอง (lab): กฎตายตัวทุกแบบที่ทดสอบย้อนหลังมาแล้ว เก็บผลแบบเงาไปข้างหน้าพร้อมกัน

- ตอนวิเคราะห์ (ก่อนเตะ) บันทึกไม้ของทุกกฎลงใน pick["lab"] = {"v": LAB_VER, "b": "id:H,id:O,..."}
  (H = แฮนดิแคปเจ้าบ้าน, A = แฮนดิแคปทีมเยือน, O = สูง, U = ต่ำ) · ไม่มีผลต่อการฟันธง/ข้าม/ตัดสินใจสุดท้าย
- กฎกลุ่ม "รอราคาปิด" ตัดสินจากราคาปิดที่กรอกไว้ (rec["clv"]) และแทงที่ราคาปิด จึงคำนวณตอนดูผล
- นิยามแช่แข็งตาม LAB_VER (ห้ามแก้ย้อนหลัง ถ้าจะเปลี่ยนให้เพิ่มรุ่นใหม่) · นับผลเฉพาะคู่ใหม่ตั้งแต่ LAB_FROM
- ไม่รวมตัวเรียนรู้ (ไม่ใช่กฎตายตัว)
"""
import math

import football_quant_v58 as q

LAB_VER = 1
LAB_FROM = "2026-12-02 00:00"
LAB_NEED = 150          # ไม้ขั้นต่ำต่อกฎก่อนตัดสิน
LAB_PASS_Z = 3.0        # ทดสอบ ~200 กฎพร้อมกัน: ดวงล้วนทำ z สูงสุดได้ราว 2.5–3 จึงต้องสูงกว่านั้น

MK = ["HDP_HOME", "HDP_AWAY", "OU_OVER", "OU_UNDER"]
CODE = {"HDP_HOME": "H", "HDP_AWAY": "A", "OU_OVER": "O", "OU_UNDER": "U"}
DECODE = {v: k for k, v in CODE.items()}
OPP = {"HDP_HOME": "HDP_AWAY", "HDP_AWAY": "HDP_HOME", "OU_OVER": "OU_UNDER", "OU_UNDER": "OU_OVER"}


# ---------------------------------------------------------------------------- ตัวช่วย
def _n(v, d=None):
    try:
        return float(v)
    except Exception:  # noqa
        return d


def _fav(f):
    return f["fav_hdp"]


def _dog(f):
    return f["dog_hdp"]


def _side(f, m):
    return q.side_of(f, m)


def _sh(f):
    return _n(f.get("hdp_shift_fav"), 0) or 0


def _xp(f):
    return _n(f.get("x12_pp"), 0) or 0


def _fd(f):
    return (_n(f.get("fav_drop"), 0) or 0) - (_n(f.get("dog_drop"), 0) or 0)


def _od(f):
    return (_n(f.get("over_drop"), 0) or 0) - (_n(f.get("under_drop"), 0) or 0)


def _fl(f):
    return abs(f["line_c"])


def _favp(f):
    try:
        x = [float(v) for v in f["x12_cur"]]
        inv = [1 / v for v in x]
        p = [v / sum(inv) for v in inv]
        return p[0] if f["fav"] == "home" else p[2]
    except Exception:  # noqa
        return 0.0


def _ou(f):
    return f.get("has_ou") and f.get("ou_c") is not None


class _Ctx:
    """ค่าที่คำนวณครั้งเดียวต่อคู่ (EV จากโมเดลสกอร์, ราคาดีสุด, โมเดลฟอร์มทีม)"""

    def __init__(self, f, p, contribs, created=None, match=None):
        self.f, self.p, self.c, self.created, self.m = f, p or {}, contribs or [], created, match or {}
        self._ev = self._val = self._form = None

    def ps(self):
        """สถานะราคา (pricestate.classify) ของคู่นี้ จากรูปตอนวิเคราะห์ · คำนวณครั้งเดียว"""
        if not hasattr(self, "_ps"):
            try:
                import pricestate as _PS
                self._ps = _PS.classify({"id": None, "match": self.m, "features": self.f, "pick": {}}) if self.m else {}
            except Exception:  # noqa
                self._ps = {}
        return self._ps

    def ev(self):
        if self._ev is None:
            self._ev = _ev_grid(self.f, None)
        return self._ev

    def form(self):
        if self._form is None:
            f = self.f
            g = [_n(f.get(k)) for k in ("home_gf5", "home_ga5", "away_gf5", "away_ga5")]
            self._form = {} if any(x is None for x in g) else _ev_grid(
                f, (max(0.2, (g[0] + g[3]) / 2) * 1.08, max(0.2, (g[2] + g[1]) / 2) * 0.92))
        return self._form

    def val(self):
        if self._val is None:
            out = {}
            for m in MK:
                if m.startswith("OU") and not _ou(self.f):
                    continue
                w, wo = q._mk_waters(self.f, m)
                if not w or not wo:
                    continue
                b = _best(self.f, m, w)
                p_ = q._devig_p(w, wo)
                out[m] = p_ * b - (1 - p_)
            self._val = out
        return self._val


def _best(f, m, w):
    bp = ((f.get("best_price") or {}).get(m) or {}).get("price")
    return bp if isinstance(bp, (int, float)) and 0.5 < bp < 1.6 and bp >= w else w


def _ev_grid(f, lam):
    """EV ต่อ 1 หน่วยของแต่ละตลาดที่ราคากลาง ภายใต้เมทริกซ์สกอร์ (lam=None: โมเดลจากราคาตลาด)"""
    try:
        import numpy as np
        if lam is None:
            sm = f.get("score_model") or q.score_model(f)
            if not sm or sm.get("lh") is None:
                return {}
            lam = (sm["lh"], sm["la"])
        M = np.asarray(q._score_grid(lam[0], lam[1]), float)
        M = M / M.sum()
    except Exception:  # noqa
        return {}
    out = {}
    for m in MK:
        if m.startswith("OU") and not _ou(f):
            continue
        w, _ = q._mk_waters(f, m)
        if w is None:
            continue
        if m.startswith("HDP"):
            out[m] = q._ev_line(M, "hdp", "home" if m == "HDP_HOME" else "away", f["line_c"], w)[0]
        else:
            out[m] = q._ev_line(M, "ou", "over" if m == "OU_OVER" else "under", f["ou_c"], w)[0]
    return out


def _argmax(d, keys=None):
    items = [(k, v) for k, v in d.items() if keys is None or k in keys]
    return max(items, key=lambda kv: kv[1]) if items else (None, None)


def _sysm(x):
    m = x.p.get("market")
    return m if m in MK else None


def _layer(x, key):
    v = x.p.get(key)
    m = v.get("market") if isinstance(v, dict) else None
    return m if m in MK else None


def _final(x):
    try:
        fv = q.final_apply(x.p.get("final"), x.f) if x.p.get("final") else None
    except Exception:  # noqa
        fv = None
    m = (fv or {}).get("market")
    return m if m in MK else None


def _rule_mk(x, rid):
    agg = {}
    for c in x.c:
        if c.get("rule") != rid:
            continue
        m = {"X12_HOME": "HDP_HOME", "X12_AWAY": "HDP_AWAY"}.get(c.get("market"), c.get("market"))
        if m in MK:
            agg[m] = agg.get(m, 0.0) + (c.get("eff") or c.get("raw") or 0)
    if not agg:
        return None
    m, v = max(agg.items(), key=lambda kv: kv[1])
    return m if v > 0 else None


def _votes(x):
    agg = {}
    for c in x.c:
        m = {"X12_HOME": "HDP_HOME", "X12_AWAY": "HDP_AWAY"}.get(c.get("market"), c.get("market"))
        if m in MK and (c.get("raw") or 0) > 0:
            agg[m] = agg.get(m, 0) + 1
    return agg


def _ptag(x):
    m = _sysm(x)
    try:
        return (q.price_tag(x.f, {"market": m}) or {}).get("verdict") if m else None
    except Exception:  # noqa
        return None


# ---------------------------------------------------------------------------- กฎทั้งหมด
# (id, หมวด, ชื่อ, ฟังก์ชัน(ctx) -> ตลาด/None, แทงที่ราคาดีสุด?)
RULES = []
_OPP4 = q._PAIR4


def _add(fam, name, fn, best=False):
    RULES.append((f"L{len(RULES) + 1:03d}", fam, name, fn, best))


F = "ตลาดพื้นฐาน"
_add(F, "แทงต่อทุกคู่", lambda x: _fav(x.f))
_add(F, "แทงรองทุกคู่", lambda x: _dog(x.f))
_add(F, "แทงเจ้าบ้านทุกคู่", lambda x: "HDP_HOME")
_add(F, "แทงทีมเยือนทุกคู่", lambda x: "HDP_AWAY")
_add(F, "แทงสูงทุกคู่", lambda x: "OU_OVER" if _ou(x.f) else None)
_add(F, "แทงต่ำทุกคู่", lambda x: "OU_UNDER" if _ou(x.f) else None)
_add(F, "รองที่เล่นในบ้าน", lambda x: "HDP_HOME" if x.f["fav"] == "away" else None)
_add(F, "รองที่เป็นทีมเยือน", lambda x: "HDP_AWAY" if x.f["fav"] == "home" else None)
_add(F, "ต่อที่เป็นทีมเยือน", lambda x: "HDP_AWAY" if x.f["fav"] == "away" else None)
_add(F, "ต่อที่เล่นในบ้าน", lambda x: "HDP_HOME" if x.f["fav"] == "home" else None)
F = "ช่วงเรต"
for lo, hi, lab in [(0, .25, "เสมอ–ปป"), (.5, .75, "ครึ่ง–ครึ่งควบลูก"), (1, 1.25, "ลูก–ลูกควบลูกครึ่ง"), (1.5, 9, "ลูกครึ่งขึ้นไป")]:
    _add(F, f"ต่อ เรต {lab}", lambda x, lo=lo, hi=hi: _fav(x.f) if lo <= _fl(x.f) <= hi else None)
    _add(F, f"รอง เรต {lab}", lambda x, lo=lo, hi=hi: _dog(x.f) if lo <= _fl(x.f) <= hi else None)
for lo, hi, lab in [(0, 2.25, "ต่ำกว่า 2.5"), (2.5, 2.75, "2.5–2.75"), (3, 99, "3 ขึ้นไป")]:
    _add(F, f"สูง เรต {lab}", lambda x, lo=lo, hi=hi: "OU_OVER" if _ou(x.f) and lo <= x.f["ou_c"] <= hi else None)
    _add(F, f"ต่ำ เรต {lab}", lambda x, lo=lo, hi=hi: "OU_UNDER" if _ou(x.f) and lo <= x.f["ou_c"] <= hi else None)
F = "ค่าน้ำ"
_add(F, "รอง น้ำ ≥ 0.97", lambda x: _dog(x.f) if x.f["dog_water_c"] >= .97 else None)
_add(F, "ต่อ น้ำ ≥ 0.97", lambda x: _fav(x.f) if x.f["fav_water_c"] >= .97 else None)
_add(F, "สูง น้ำ ≥ 0.97", lambda x: "OU_OVER" if _ou(x.f) and x.f["over_water_c"] >= .97 else None)
_add(F, "ต่ำ น้ำ ≥ 0.97", lambda x: "OU_UNDER" if _ou(x.f) and x.f["under_water_c"] >= .97 else None)
_add(F, "HDP ฝั่งน้ำสูงกว่า", lambda x: _fav(x.f) if x.f["fav_water_c"] > x.f["dog_water_c"] else _dog(x.f))
_add(F, "HDP ฝั่งน้ำต่ำกว่า", lambda x: _fav(x.f) if x.f["fav_water_c"] < x.f["dog_water_c"] else _dog(x.f))
_add(F, "OU ฝั่งน้ำสูงกว่า", lambda x: ("OU_OVER" if x.f["over_water_c"] > x.f["under_water_c"] else "OU_UNDER") if _ou(x.f) else None)
_add(F, "OU ฝั่งน้ำต่ำกว่า", lambda x: ("OU_OVER" if x.f["over_water_c"] < x.f["under_water_c"] else "OU_UNDER") if _ou(x.f) else None)
_add(F, "ต่อน้ำต่ำ (≤ 0.85) → รอง", lambda x: _dog(x.f) if x.f["fav_water_c"] <= .85 else None)
F = "การขยับราคา (ก่อนวิเคราะห์)"
_add(F, "ตามเรต HDP ที่ขยับ", lambda x: (_fav(x.f) if _sh(x.f) > 0 else _dog(x.f)) if _sh(x.f) else None)
_add(F, "สวนเรต HDP ที่ขยับ", lambda x: (_dog(x.f) if _sh(x.f) > 0 else _fav(x.f)) if _sh(x.f) else None)
_add(F, "ตามเงินเงียบ (เรตนิ่ง น้ำลด)", lambda x: (_fav(x.f) if _fd(x.f) > 0 else _dog(x.f)) if not _sh(x.f) and abs(_fd(x.f)) >= .08 else None)
_add(F, "สวนเงินเงียบ", lambda x: (_dog(x.f) if _fd(x.f) > 0 else _fav(x.f)) if not _sh(x.f) and abs(_fd(x.f)) >= .08 else None)
_add(F, "ตามเรต OU ที่ขยับ", lambda x: ("OU_OVER" if x.f["ou_shift"] > 0 else "OU_UNDER") if _ou(x.f) and x.f.get("ou_shift") else None)
_add(F, "สวนเรต OU ที่ขยับ", lambda x: ("OU_UNDER" if x.f["ou_shift"] > 0 else "OU_OVER") if _ou(x.f) and x.f.get("ou_shift") else None)
_add(F, "ตามน้ำ OU ที่ลด (เรตนิ่ง)", lambda x: ("OU_OVER" if _od(x.f) > 0 else "OU_UNDER") if _ou(x.f) and not x.f.get("ou_shift") and abs(_od(x.f)) >= .08 else None)
_add(F, "สวนน้ำ OU ที่ลด (เรตนิ่ง)", lambda x: ("OU_UNDER" if _od(x.f) > 0 else "OU_OVER") if _ou(x.f) and not x.f.get("ou_shift") and abs(_od(x.f)) >= .08 else None)
_add(F, "ตาม 1X2 ที่ไหล ≥ 3pp", lambda x: (_fav(x.f) if _xp(x.f) > 0 else _dog(x.f)) if abs(_xp(x.f)) >= 3 else None)
_add(F, "สวน 1X2 ที่ไหล ≥ 3pp", lambda x: (_dog(x.f) if _xp(x.f) > 0 else _fav(x.f)) if abs(_xp(x.f)) >= 3 else None)
_add(F, "เรตสวนทาง 1X2 → ตาม 1X2", lambda x: (_fav(x.f) if _xp(x.f) > 0 else _dog(x.f)) if _xp(x.f) * _sh(x.f) < 0 else None)
_add(F, "เรตสวนทาง 1X2 → ตามเรต", lambda x: (_fav(x.f) if _sh(x.f) > 0 else _dog(x.f)) if _xp(x.f) * _sh(x.f) < 0 else None)
_add(F, "เรตไม่ขยับเลย → รอง", lambda x: _dog(x.f) if not _sh(x.f) else None)
_add(F, "เรตไม่ขยับเลย → ต่อ", lambda x: _fav(x.f) if not _sh(x.f) else None)
_add(F, "เรตไหลเข้าต่อ ≥ 0.5 → รอง", lambda x: _dog(x.f) if _sh(x.f) >= .5 else None)
_add(F, "เงินไหลเข้าต่อทั้งเรต + 1X2 → รอง", lambda x: _dog(x.f) if _sh(x.f) > 0 and _xp(x.f) >= 2 else None)
_add(F, "OU ไหลขึ้น ≥ 0.5 → ต่ำ", lambda x: "OU_UNDER" if _ou(x.f) and (_n(x.f.get("ou_shift"), 0) or 0) >= .5 else None)
F = "สถิติทีม"
_et = lambda f: _n(f.get("exp_total"))
_ht = lambda f: _n(f.get("h2h_avg_total")) if (f.get("h2h_n") or 0) >= 3 else None
_add(F, "ฟอร์มประตูรวม > เรต OU → สูง", lambda x: "OU_OVER" if _ou(x.f) and _et(x.f) is not None and _et(x.f) > x.f["ou_c"] else None)
_add(F, "ฟอร์มประตูรวม < เรต OU → ต่ำ", lambda x: "OU_UNDER" if _ou(x.f) and _et(x.f) is not None and _et(x.f) < x.f["ou_c"] else None)
_add(F, "ฟอร์มประตูรวม ≥ เรต + 0.5 → สูง", lambda x: "OU_OVER" if _ou(x.f) and _et(x.f) is not None and _et(x.f) >= x.f["ou_c"] + .5 else None)
_add(F, "ฟอร์มประตูรวม ≤ เรต − 0.5 → ต่ำ", lambda x: "OU_UNDER" if _ou(x.f) and _et(x.f) is not None and _et(x.f) <= x.f["ou_c"] - .5 else None)
_add(F, "H2H ประตูเฉลี่ย > เรต → สูง", lambda x: "OU_OVER" if _ou(x.f) and _ht(x.f) is not None and _ht(x.f) > x.f["ou_c"] else None)
_add(F, "H2H ประตูเฉลี่ย < เรต → ต่ำ", lambda x: "OU_UNDER" if _ou(x.f) and _ht(x.f) is not None and _ht(x.f) < x.f["ou_c"] else None)
_add(F, "H2H ต่อชนะมากกว่า → ต่อ", lambda x: _fav(x.f) if (x.f.get("h2h_n") or 0) >= 3 and (x.f.get("h2h_fav_w") or 0) > (x.f.get("h2h_dog_w") or 0) else None)
_add(F, "H2H รองไม่แพ้ → รอง", lambda x: _dog(x.f) if (x.f.get("h2h_n") or 0) >= 3 and (x.f.get("h2h_dog_w") or 0) >= (x.f.get("h2h_fav_w") or 0) else None)
_add(F, "อันดับรองดีกว่าต่อ → รอง", lambda x: _dog(x.f) if x.f.get("rank_fav") and x.f.get("rank_dog") and x.f["rank_dog"] < x.f["rank_fav"] else None)
_add(F, "อันดับห่าง ≥ 8 → ต่อ", lambda x: _fav(x.f) if x.f.get("rank_gap") and abs(x.f["rank_gap"]) >= 8 and x.f["rank_fav"] < x.f["rank_dog"] else None)
_add(F, "มูลค่าทีมต่าง ≥ 3 เท่า → ต่อ", lambda x: _fav(x.f) if (_n(x.f.get("value_ratio"), 0) or 0) >= 3 else None)
_add(F, "มูลค่าทีมใกล้กัน (< 1.5) → รอง", lambda x: _dog(x.f) if _n(x.f.get("value_ratio")) and float(x.f["value_ratio"]) < 1.5 else None)
_add(F, "ฟอร์มรองดีกว่าต่อ → รอง", lambda x: _dog(x.f) if x.f.get("dog_win_rate") is not None and x.f.get("fav_win_rate") is not None and x.f["dog_win_rate"] > x.f["fav_win_rate"] else None)
_add(F, "ต่อฟอร์มดี ≥ 60% รองแย่ ≤ 20% → ต่อ", lambda x: _fav(x.f) if (x.f.get("fav_win_rate") or 0) >= 60 and x.f.get("dog_win_rate") is not None and x.f["dog_win_rate"] <= 20 else None)
_add(F, "ต่อฟอร์มชนะ ≥ 80% → รอง", lambda x: _dog(x.f) if (x.f.get("fav_win_rate") or 0) >= 80 else None)
_add(F, "ต่อโอกาสชนะ 1X2 ≥ 70% → รอง", lambda x: _dog(x.f) if _favp(x.f) >= .70 else None)
_add(F, "ทั้งคู่เสียประตูเยอะ → สูง", lambda x: "OU_OVER" if _ou(x.f) and (x.f.get("fav_ga") or 0) >= 1.5 and (x.f.get("dog_ga") or 0) >= 1.5 else None)
_add(F, "ยักษ์ปลอม → รอง", lambda x: _dog(x.f) if x.f.get("false_giant") else None)
_add(F, "ชั้นเหนือกว่า → ต่อ", lambda x: _fav(x.f) if x.f.get("class_sup") else None)
F = "บริบทนัด / กลุ่มลีก"
_add(F, "บอลถ้วย → รอง", lambda x: _dog(x.f) if x.f.get("ctx_type") == "cup" else None)
_add(F, "บอลถ้วย → ต่ำ", lambda x: "OU_UNDER" if _ou(x.f) and x.f.get("ctx_type") == "cup" else None)
_add(F, "น็อคเอาต์ → ต่ำ", lambda x: "OU_UNDER" if _ou(x.f) and x.f.get("knockout") else None)
_add(F, "น็อคเอาต์ → รอง", lambda x: _dog(x.f) if x.f.get("knockout") else None)
_add(F, "ดาร์บี้ → รอง", lambda x: _dog(x.f) if x.f.get("derby") else None)
_add(F, "ลีกเสมอเยอะ → ต่ำ", lambda x: "OU_UNDER" if _ou(x.f) and x.f.get("high_draw") else None)
_add(F, "ลีกประตูเยอะ → สูง", lambda x: "OU_OVER" if _ou(x.f) and x.f.get("high_scoring") else None)
_add(F, "ถ้วยทวีป → รอง", lambda x: _dog(x.f) if x.f.get("continental") else None)
for g, gt in (("cup", "บอลถ้วย/กระชับมิตร"), ("senior", "ลีกผู้ใหญ่"), ("women", "หญิง/ลีกรอง"), ("youth", "เยาวชน/ทีมสำรอง")):
    _add(F, f"กลุ่ม{gt} → รอง", lambda x, g=g: _dog(x.f) if q.league_group(x.f) == g else None)
    _add(F, f"กลุ่ม{gt} → ต่ำ", lambda x, g=g: "OU_UNDER" if _ou(x.f) and q.league_group(x.f) == g else None)
F = "ราคา: โมเดลข้ามตลาด / ราคาดีสุด"
_add(F, "ตลาดที่ EV โมเดลสกอร์ดีสุด > 0%", lambda x: (lambda k, v: k if v is not None and v > 0 else None)(*_argmax(x.ev())))
_add(F, "ตลาดที่ EV โมเดลสกอร์ดีสุด > 2%", lambda x: (lambda k, v: k if v is not None and v > .02 else None)(*_argmax(x.ev())))
_add(F, "ตลาดที่ EV โมเดลสกอร์ดีสุด > 4%", lambda x: (lambda k, v: k if v is not None and v > .04 else None)(*_argmax(x.ev())))
_add(F, "HDP ฝั่ง EV โมเดลสกอร์ > 0", lambda x: (lambda k, v: k if v is not None and v > 0 else None)(*_argmax(x.ev(), MK[:2])))
_add(F, "OU ฝั่ง EV โมเดลสกอร์ > 0", lambda x: (lambda k, v: k if v is not None and v > 0 else None)(*_argmax(x.ev(), MK[2:])))
_add(F, "สวน EV โมเดลสกอร์ (ตลาดแย่สุด)", lambda x: (min(x.ev().items(), key=lambda kv: kv[1])[0] if x.ev() else None))
_add(F, "โมเดลสกอร์ EV > 2% + แทงที่ราคาดีสุด", lambda x: (lambda k, v: k if v is not None and v > .02 else None)(*_argmax(x.ev())), True)
_add(F, "ราคาดีสุดคุ้มกว่าราคากลาง > 0%", lambda x: (lambda k, v: k if v is not None and v > 0 else None)(*_argmax(x.val())), True)
_add(F, "ราคาดีสุดคุ้มกว่าราคากลาง ≥ 2%", lambda x: (lambda k, v: k if v is not None and v >= .02 else None)(*_argmax(x.val())), True)
_add(F, "ราคาดีสุดคุ้มกว่าราคากลาง > 4%", lambda x: (lambda k, v: k if v is not None and v > .04 else None)(*_argmax(x.val())), True)
_add(F, "ระบบหลัก + แทงที่ราคาดีสุด", lambda x: _sysm(x), True)
F = "โมเดลฟอร์มทีม (ไม่ดูตลาด)"
for th in (.05, .10, .20):
    _add(F, f"ฟอร์มทีม EV > {th:.0%} ตลาดที่ดีสุด", lambda x, th=th: (lambda k, v: k if v is not None and v > th else None)(*_argmax(x.form())))
    _add(F, f"ฟอร์มทีม EV > {th:.0%} เฉพาะแฮนดิแคป", lambda x, th=th: (lambda k, v: k if v is not None and v > th else None)(*_argmax(x.form(), MK[:2])))
    _add(F, f"ฟอร์มทีม EV > {th:.0%} เฉพาะสูง/ต่ำ", lambda x, th=th: (lambda k, v: k if v is not None and v > th else None)(*_argmax(x.form(), MK[2:])))
_add(F, "ฟอร์มทีม EV > 10% + ราคาดีสุดไม่แพงกว่ายุติธรรม",
     lambda x: (lambda k, v: k if v is not None and v > .10 and (x.val().get(k) or -1) >= 0 else None)(*_argmax(x.form())), True)
F = "ระบบหลักและชั้นต่าง ๆ"
_add(F, "ระบบหลัก ทุกคู่", lambda x: _sysm(x))
_add(F, "ระบบหลัก เฉพาะที่เล่น", lambda x: _sysm(x) if not x.p.get("skip") else None)
_add(F, "ระบบหลัก เฉพาะที่ข้าม", lambda x: _sysm(x) if x.p.get("skip") else None)
for t in ("สูง", "กลาง", "ต่ำ"):
    _add(F, f"ระบบหลัก ระดับ{t}", lambda x, t=t: _sysm(x) if x.p.get("tier") == t else None)
for th in (2, 3):
    _add(F, f"ระบบหลัก คะแนน ≥ {th}", lambda x, th=th: _sysm(x) if (x.p.get("strength") or 0) >= th else None)
_add(F, "ระบบหลัก เฉพาะแฮนดิแคป", lambda x: _sysm(x) if str(_sysm(x))[:3] == "HDP" else None)
_add(F, "ระบบหลัก เฉพาะสูง/ต่ำ", lambda x: _sysm(x) if str(_sysm(x))[:2] == "OU" else None)
_add(F, "ระบบหลัก เฉพาะฝั่งรอง/ต่ำ", lambda x: _sysm(x) if _sysm(x) and _side(x.f, _sysm(x)) in ("DOG", "UNDER") else None)
_add(F, "ระบบหลัก เฉพาะฝั่งต่อ/สูง", lambda x: _sysm(x) if _sysm(x) and _side(x.f, _sysm(x)) in ("FAV", "OVER") else None)
_add(F, "ตัวเลือกอันดับ 2 ของระบบ",
     lambda x: (lambda r: r[0][0] if r and r[0][0] in MK else None)(x.p.get("runner_up") or []))
_add(F, "ตาราง v6", lambda x: _layer(x, "v6"))
_add(F, "ตาราง ตาม/สวน/ข้าม (v6c)", lambda x: _layer(x, "v6c"))
_add(F, "ระบบแยก v6d", lambda x: _layer(x, "v6d"))
_add(F, "กลุ่มส่วนผสม", lambda x: _layer(x, "grp"))
_add(F, "ตัดสินใจสุดท้าย", _final)
_add(F, "ตัดสินใจสุดท้ายขัดกับระบบหลัก → ตามตัดสินใจ", lambda x: _final(x) if _final(x) and _final(x) != _sysm(x) else None)
F = "Rule เดี่ยว ๆ / โหวต Rule"
for rid in ("R1", "R2", "R4", "R5", "R6", "R7", "R8", "R11", "R14", "R18", "R21", "R23", "R26", "X1", "X2"):
    _add(F, f"Rule {rid} เดี่ยว ๆ", lambda x, rid=rid: _rule_mk(x, rid))
_add(F, "Rule ส่วนใหญ่ (นับเสียง)", lambda x: (lambda v: max(v, key=v.get) if v else None)(_votes(x)))
_add(F, "สวน Rule ส่วนใหญ่", lambda x: (lambda v: OPP[max(v, key=v.get)] if v else None)(_votes(x)))
_add(F, "Rule เห็นพ้อง ≥ 3 เสียง ไม่มีค้าน",
     lambda x: (lambda v: (lambda m: m if v[m] >= 3 and not v.get(OPP[m]) else None)(max(v, key=v.get)) if v else None)(_votes(x)))
F = "ไม้สวนระบบ"
_fade = lambda x: OPP[_sysm(x)] if _sysm(x) else None
_sd = lambda x: _side(x.f, _sysm(x)) if _sysm(x) else None
_tags = lambda x: set(x.f.get("tags") or [])
_add(F, "สวนระบบทุกคู่", _fade)
_add(F, "สวนไม้ที่ระบบสั่งข้าม", lambda x: _fade(x) if x.p.get("skip") else None)
_add(F, "สวนไม้ที่ระบบเล่น", lambda x: _fade(x) if not x.p.get("skip") else None)
for sd, th in (("FAV", "ต่อ"), ("DOG", "รอง"), ("OVER", "สูง"), ("UNDER", "ต่ำ")):
    _add(F, f"ระบบเลือก{th} → สวน", lambda x, sd=sd: _fade(x) if _sd(x) == sd else None)
_add(F, "ระบบเลือกต่อ/สูง → สวน", lambda x: _fade(x) if _sd(x) in ("FAV", "OVER") else None)
_add(F, "คะแนนระบบ ≥ 3 → สวน", lambda x: _fade(x) if (x.p.get("strength") or 0) >= 3 else None)
_add(F, "คะแนนระบบ < 1.2 → สวน", lambda x: _fade(x) if (x.p.get("strength") or 0) < 1.2 else None)
_add(F, "ระบบเลือกต่อ คะแนน ≥ 2.5 → สวน", lambda x: _fade(x) if _sd(x) == "FAV" and (x.p.get("strength") or 0) >= 2.5 else None)
for t, th in (("ctx:cup", "บอลถ้วย"), ("hdp:crash", "เรตร่วงแรง"), ("decoupled", "เรต/1X2 ไม่ไปทางเดียวกัน"), ("x12:fav_up", "1X2 ต่อไหลเข้า"),
              ("water:fav_drop", "น้ำต่อลด"), ("line:big", "เรตลึก"), ("class_sup", "ชั้นเหนือกว่า"), ("h2h:fav_dom", "H2H ต่อเหนือ"),
              ("table:fav_above", "ต่ออันดับดีกว่า")):
    _add(F, f"ระบบเลือกต่อ + {th} → สวน", lambda x, t=t: _fade(x) if _sd(x) == "FAV" and t in _tags(x) else None)
for t, th in (("ou:high", "เรต OU สูง"), ("exp:over", "สถิติเชียร์สูง"), ("ou_move:up", "OU ไหลขึ้น"), ("ctx:cup", "บอลถ้วย")):
    _add(F, f"ระบบเลือกสูง + {th} → สวน", lambda x, t=t: _fade(x) if _sd(x) == "OVER" and t in _tags(x) else None)
for g, gt in (("cup", "บอลถ้วย/กระชับมิตร"), ("women", "หญิง/ลีกรอง"), ("youth", "เยาวชน/ทีมสำรอง"), ("senior", "ลีกผู้ใหญ่")):
    _add(F, f"ระบบเลือกต่อ + กลุ่ม{gt} → สวน", lambda x, g=g: _fade(x) if _sd(x) == "FAV" and q.league_group(x.f) == g else None)
_add(F, "ป้ายราคา 'ควรเลี่ยง' → สวนระบบ", lambda x: _fade(x) if _ptag(x) == "ควรเลี่ยง" else None)
_add(F, "สวนตัดสินใจสุดท้าย", lambda x: OPP[_final(x)] if _final(x) else None)
_add(F, "ระบบเล่น แต่ตัดสินใจสุดท้ายข้าม → สวน", lambda x: _fade(x) if not x.p.get("skip") and x.p.get("final") is not None and not _final(x) else None)
_add(F, "สวนตาราง v6c", lambda x: OPP[_layer(x, "v6c")] if _layer(x, "v6c") else None)
_add(F, "สวนกลุ่มส่วนผสม", lambda x: OPP[_layer(x, "grp")] if _layer(x, "grp") else None)
_add(F, "สวน Rule ที่ระบบเรียนรู้เอง (เงา)", lambda x: (lambda c: OPP[max(c, key=c.get)] if c else None)(
    {s["market"]: 1 for s in (x.p.get("shadow") or []) if s.get("kind") == "learned" and s.get("market") in MK}))
F = "สมมุติฐานของคุณ (เรต OU ≥ 3)"
_add(F, "A: ระบบต่ำ + ตัดสินใจต่ำ → สวนเป็นสูง",
     lambda x: "OU_OVER" if _sysm(x) == "OU_UNDER" and _ou(x.f) and x.f["ou_c"] >= 3 and _final(x) == "OU_UNDER" else None)
_add(F, "B: ระบบสูง + ตัดสินใจต่ำ → ตามต่ำ",
     lambda x: "OU_UNDER" if _sysm(x) == "OU_OVER" and _ou(x.f) and x.f["ou_c"] >= 3 and _final(x) == "OU_UNDER" else None)
_add(F, "A': ระบบต่ำ → สวนเป็นสูง", lambda x: "OU_OVER" if _sysm(x) == "OU_UNDER" and _ou(x.f) and x.f["ou_c"] >= 3 else None)

# ---- หลักการ (ไม่อิงผลแพ้ชนะในอดีต): ความไม่สอดคล้องข้ามตลาด, ความเอนเอียงของตลาด, ความเห็นต่างของเจ้ามือ, จังหวะเวลา
F = "หลักการตลาด (ไม่อิงผลในอดีต)"


def _x12_ah(x, th):
    """ราคา 1X2 บอกค่าน้ำยุติธรรมของแฮนดิแคป -> แทงฝั่งที่ได้น้ำเกินยุติธรรม >= th"""
    f = x.f
    fit = q._fit_x12(f, (f["ou_c"] + 0.2) if _ou(f) else 2.6)
    if not fit:
        return None
    M = q._score_grid(*fit)
    hw, aw = q._mk_waters(f, "HDP_HOME")
    fh, fa = q._fair_from(M, "hdp", "home", f["line_c"]), q._fair_from(M, "hdp", "away", f["line_c"])
    if fh is None or fa is None or hw is None:
        return None
    eh, ea = hw - fh, aw - fa
    return ("HDP_HOME" if eh > ea else "HDP_AWAY") if max(eh, ea) >= th else None


def _x12_total(x, gap):
    """ประตูรวมที่ราคา 1X2 บอก (จากโอกาสเสมอ) เทียบเส้นสูง/ต่ำ"""
    f = x.f
    if not _ou(f):
        return None
    fit = q._fit_x12(f, None)
    if not fit:
        return None
    t = fit[0] + fit[1]
    return "OU_OVER" if t >= f["ou_c"] + gap else "OU_UNDER" if t <= f["ou_c"] - gap else None


def _x12_fav(f):
    try:
        x = [float(v) for v in f["x12_cur"]]
        return x[0] if f["fav"] == "home" else x[2]
    except Exception:  # noqa
        return None


def _hrs(x):
    ko = x.f.get("kickoff_th")
    if not ko:
        return None
    try:
        import datetime as _dt
        t0 = _dt.datetime.strptime(x.created or q.now_th("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M")
        return (_dt.datetime.strptime(str(ko)[:16], "%Y-%m-%d %H:%M") - t0).total_seconds() / 3600
    except Exception:  # noqa
        return None


def _steam(x):
    """เรตขยับ + 1X2 ไหลทางเดียวกัน (เงินก้อนใหญ่) -> ฝั่งที่เงินเข้า"""
    s_, p_ = _sh(x.f), _xp(x.f)
    if abs(s_) >= .25 and abs(p_) >= 2 and s_ * p_ > 0:
        return _fav(x.f) if s_ > 0 else _dog(x.f)
    return None


_add(F, "1X2 บอกว่าแฮนดิแคปให้น้ำเกินยุติธรรม ≥ 0.06", lambda x: _x12_ah(x, .06))
_add(F, "1X2 บอกว่าแฮนดิแคปให้น้ำเกินยุติธรรม ≥ 0.03", lambda x: _x12_ah(x, .03))
_add(F, "ประตูรวมจาก 1X2 ต่างจากเส้นสูง/ต่ำ ≥ 0.25", lambda x: _x12_total(x, .25))
_add(F, "ประตูรวมจาก 1X2 ต่างจากเส้นสูง/ต่ำ ≥ 0.5", lambda x: _x12_total(x, .5))
_add(F, "ต่อหนัก (1X2 ≤ 1.35) → ต่อ (ตลาดมักกดราคาทีมรองโอกาสน้อยเกินจริง)",
     lambda x: _fav(x.f) if (_x12_fav(x.f) or 9) <= 1.35 else None)
_add(F, "เจ้ามือเห็นต่างกัน + ราคาดีสุดคุ้ม → แทงเจ้าที่หลุด",
     lambda x: (lambda k, v: k if v is not None and v > 0 and (x.f.get("hdp_agree") or 1) < .67 else None)(*_argmax(x.val(), MK[:2])), True)
_add(F, "ตลาดค่าน้ำต่ำ (น้ำรวม ≥ 1.92) + ฝั่งที่โมเดลสกอร์ EV > 0",
     lambda x: (lambda k, v: k if v is not None and v > 0 and x.f["fav_water_c"] + x.f["dog_water_c"] >= 1.92 else None)(*_argmax(x.ev(), MK[:2])))
_add(F, "ตามเงินก้อนใหญ่ (เรต + 1X2 ไหลทางเดียวกัน)", _steam)
_add(F, "ต่อฟอร์มแย่ (≤ 20%) แต่ยังต่อ ≥ 0.5 → ต่อ (คนแทงตามฟอร์มเกินไป)",
     lambda x: _fav(x.f) if x.f.get("fav_win_rate") is not None and x.f["fav_win_rate"] <= 20 and _fl(x.f) >= .5 else None)
_add(F, "รองฟอร์มร้อน (≥ 80%) → ต่อ (คนแทงตามฟอร์มเกินไป)",
     lambda x: _fav(x.f) if (x.f.get("dog_win_rate") or 0) >= 80 else None)
_add(F, "รองเล่นในบ้าน เรตตื้น (0.25–0.5) → รองเจ้าบ้าน",
     lambda x: "HDP_HOME" if x.f["fav"] == "away" and .25 <= _fl(x.f) <= .5 else None)
_add(F, "วิเคราะห์ ≥ 6 ชม. ก่อนเตะ (ราคายังไม่นิ่ง) + ระบบหลักที่เล่น",
     lambda x: _sysm(x) if not x.p.get("skip") and (_hrs(x) or -1) >= 6 else None)
_add(F, "วิเคราะห์ ≤ 1 ชม. ก่อนเตะ (ราคานิ่งแล้ว) + ระบบหลักที่เล่น",
     lambda x: _sysm(x) if not x.p.get("skip") and _hrs(x) is not None and 0 <= _hrs(x) <= 1 else None)


def _ensemble(x):
    v = {}
    for fn in (lambda: _x12_ah(x, .03), lambda: _x12_total(x, .25), _steam_x(x),
               lambda: (lambda k, w: k if w is not None and w > 0 else None)(*_argmax(x.ev())),
               lambda: (lambda k, w: k if w is not None and w >= .02 else None)(*_argmax(x.val()))):
        try:
            m = fn()
        except Exception:  # noqa
            m = None
        if m:
            v[m] = v.get(m, 0) + 1
    if not v:
        return None
    m = max(v, key=v.get)
    return m if v[m] >= 2 and not v.get(OPP[m]) else None


def _steam_x(x):
    return lambda: _steam(x)


_add(F, "หลักการเห็นพ้อง ≥ 2 ข้อ ไม่มีค้าน (1X2-แฮนดิแคป, 1X2-ประตูรวม, เงินก้อนใหญ่, โมเดลสกอร์, ราคาดีสุด)", _ensemble)

# ---- แบ่งย่อย (เพิ่ม 4 ธ.ค. 2026 ตามคำขอผู้ใช้): วัดผลจริงไปข้างหน้าแยกตามช่วงคะแนนระบบ × ฝั่ง และอันดับตาราง
#      ช่องย่อยมีหลายช่อง จะมีช่องที่ดูดีโดยบังเอิญเสมอ · ต้องครบเกณฑ์ (150 ไม้ z ≥ 3) ก่อนเชื่อ
F = "แบ่งย่อย: คะแนนระบบ × ฝั่ง"
_SB = ((0, 1, "< 1"), (1, 1.5, "1–1.5"), (1.5, 2, "1.5–2"), (2, 2.5, "2–2.5"), (2.5, 3, "2.5–3"),
       (3, 4, "3–4"), (4, 5, "4–5"), (5, 6, "5–6"), (6, 1e9, "≥ 6"))
_str = lambda x: x.p.get("strength") if isinstance(x.p.get("strength"), (int, float)) else None
for sd, th in (("DOG", "รอง"), ("UNDER", "ต่ำ"), ("FAV", "ต่อ"), ("OVER", "สูง")):
    for lo, hi, nm in _SB:
        _add(F, f"ระบบเลือก{th} คะแนน {nm} → ตาม",
             lambda x, sd=sd, lo=lo, hi=hi: _sysm(x) if _sd(x) == sd and _str(x) is not None and lo <= _str(x) < hi else None)
for th in (1.5, 3, 4, 5):
    _add(F, f"ระบบเลือกต่อ คะแนน ≥ {th:g} → สวน (แทงรอง)",
         lambda x, th=th: _fade(x) if _sd(x) == "FAV" and (_str(x) or 0) >= th else None)
F = "แบ่งย่อย: อันดับตาราง → แทงรอง"


def _rk(f):
    """(อันดับต่อ, อันดับรอง) เฉพาะตารางลีกจริง (ไม่ใช่บอลถ้วย/อันดับโลก: อันดับเกิน 30 ไม่นับ)"""
    a, b = f.get("rank_fav"), f.get("rank_dog")
    if not isinstance(a, int) or not isinstance(b, int) or a < 1 or b < 1 or max(a, b) > 30:
        return None
    return a, b


for lo, hi, nm in ((-99, -3, "แย่กว่ารอง ≥ 4 อันดับ"), (-3, 0, "แย่กว่ารอง 1–3 อันดับ"), (0, 1, "อันดับเท่ารอง"),
                   (1, 4, "ดีกว่ารอง 1–3 อันดับ"), (4, 8, "ดีกว่ารอง 4–7 อันดับ"), (8, 12, "ดีกว่ารอง 8–11 อันดับ"),
                   (12, 99, "ดีกว่ารอง ≥ 12 อันดับ")):
    _add(F, f"ต่อ{nm} → รอง",
         lambda x, lo=lo, hi=hi: (lambda r: _dog(x.f) if r and lo <= r[1] - r[0] < hi else None)(_rk(x.f)))
for lo, hi, nm in ((1, 2, "1"), (2, 4, "2–3"), (4, 7, "4–6"), (7, 11, "7–10"), (11, 99, "11 ขึ้นไป")):
    _add(F, f"ต่ออยู่อันดับ {nm} → รอง", lambda x, lo=lo, hi=hi: (lambda r: _dog(x.f) if r and lo <= r[0] < hi else None)(_rk(x.f)))
_add(F, "ต่ออยู่ท็อป 6 → รอง", lambda x: (lambda r: _dog(x.f) if r and r[0] <= 6 else None)(_rk(x.f)))
for lo, hi, nm in ((1, 2, "1"), (2, 4, "2–3"), (4, 7, "4–6"), (7, 11, "7–10"), (11, 99, "11 ขึ้นไป")):
    _add(F, f"รองอยู่อันดับ {nm} → รอง", lambda x, lo=lo, hi=hi: (lambda r: _dog(x.f) if r and lo <= r[1] < hi else None)(_rk(x.f)))

# ---- รอง/ต่ำ เฉพาะค่าน้ำดี (เพิ่ม 6 ธ.ค. 2026 · จากการทดสอบความยั่งยืน 1,377 คู่: บวก 4/5 ช่วงเวลา z +2.19 · คิดหลังเห็นข้อมูล จึงดูดีเกินจริงเล็กน้อย)
F = "ค่าน้ำดี: รอง/ต่ำ น้ำ ≥ 0.95"


def _wat(f, m):
    return q._mk_waters(f, m)[0] or 0


def _dogu95(f):
    c = [(_wat(f, m), m) for m in (_dog(f), "OU_UNDER" if _ou(f) else None) if m and _wat(f, m) >= .95]
    return max(c)[1] if c else None


_add(F, "รอง น้ำ ≥ 0.95", lambda x: _dog(x.f) if _wat(x.f, _dog(x.f)) >= .95 else None)
_add(F, "ต่ำ น้ำ ≥ 0.95", lambda x: "OU_UNDER" if _ou(x.f) and _wat(x.f, "OU_UNDER") >= .95 else None)
_add(F, "รอง/ต่ำ น้ำ ≥ 0.95 (ถ้าเข้าทั้งคู่ เลือกน้ำสูงกว่า)", lambda x: _dogu95(x.f))

def _mixm(x):
    b = x.p.get("blend")
    m = b.get("m") if isinstance(b, dict) else None
    return m if m in MK else None


def _mix_flow_ok(x):
    """ไม้มิกซ์ ถ้า CLV อัตโนมัติ (ราคาเปิด -> ราคาตอนวิเคราะห์) ไหลเข้าฝั่งมิกซ์"""
    m = _mixm(x)
    if not m or not x.m:
        return None
    return m if q.flow_rel({"id": None, "match": x.m, "features": x.f, "pick": x.p}, m) == "ตรง" else None


# ---- ระบบมิกซ์ × CLV อัตโนมัติ (เพิ่ม 6 ธ.ค. 2026)
F = "มิกซ์ × CLV อัตโนมัติ"
_add(F, "มิกซ์ + CLV อัตโนมัติตรงกัน (ราคาเปิด → ตอนวิเคราะห์ ไหลเข้าฝั่งมิกซ์)", _mix_flow_ok)


def _dogu95_away(x):
    """รอง/ต่ำ น้ำ ≥ 0.95 ที่ราคาไหลออกจากฝั่งนั้น (CLV อัตโนมัติสวน)"""
    m = _dogu95(x.f)
    if not m or not x.m:
        return None
    return m if q.flow_rel({"id": None, "match": x.m, "features": x.f, "pick": x.p}, m) == "สวน" else None


_add(F, "รอง/ต่ำ น้ำ ≥ 0.95 + ราคาไหลออกจากฝั่งนั้น (CLV อัตโนมัติสวน)", _dogu95_away)
F = "ระบบสวนต่อ"
_add(F, "ระบบสวนต่อ: ระบบหลักเลือกทีมต่อ → แทงรอง (ราคาดีสุด)",
     lambda x: _OPP4.get(_sysm(x)) if _sysm(x) and _sysm(x).startswith("HDP") and q.side_of(x.f, _sysm(x)) == "FAV" else None, best=True)


def _fade_mix(x):
    """สวนต่อ (ระบบหลักเลือกต่อ → รอง) · คู่อื่นใช้ไม้มิกซ์"""
    m = _sysm(x)
    if m and m.startswith("HDP") and q.side_of(x.f, m) == "FAV":
        return _OPP4.get(m)
    return _mixm(x)


_add(F, "สวนต่อ + มิกซ์ในคู่ที่ระบบหลักไม่ได้เลือกต่อ (ราคาดีสุด)", _fade_mix, best=True)


def _dog_flow10(x):
    """CLV อัตโนมัติแฮนดิแคป ไหลเข้าทีมรอง ≥ 10% → แทงรอง"""
    if not x.m:
        return None
    fl = q.flow_lean({"id": None, "match": x.m, "features": x.f, "pick": x.p}).get("HDP")
    if fl and fl["market"] and fl["move"] >= 0.10 and q.side_of(x.f, fl["market"]) == "DOG":
        return fl["market"]
    return None


F = "CLV อัตโนมัติ: ความแรงของการไหล"
_add(F, "CLV อัตโนมัติไหลเข้าทีมรอง ≥ 10% → แทงรอง", _dog_flow10)



# ---- CLV ล้วน: สถานะราคา (เพิ่ม 8 ธ.ค. 2026) · ตลาด × ทิศที่ไหลเข้า × ความแรง × ตาม/สวน (จากแท็บสถานะราคา)
def _ps_rule(k, side, band, follow):
    """k = HDP/OU · side = ฝั่งที่ราคาไหลเข้า (ต่อ/รอง/สูง/ต่ำ) · band = เล็กน้อย/แรง/แรงมาก · follow True = ตาม, False = สวน"""
    def fn(x):
        e = x.ps().get(k)
        if not e or not e.get("lm") or e.get("side") != side or e.get("band") != band:
            return None
        return e["lm"] if follow else q._PAIR4.get(e["lm"])
    return fn


F = "CLV ล้วน: สถานะราคา (ช่วงแรก)"
PS_IDS = set()
for _k, _sides in (("HDP", ("ต่อ", "รอง")), ("OU", ("สูง", "ต่ำ"))):
    _mn = "แฮนดิแคป" if _k == "HDP" else "สูง/ต่ำ"
    for _sd in _sides:
        _op = {"ต่อ": "รอง", "รอง": "ต่อ", "สูง": "ต่ำ", "ต่ำ": "สูง"}[_sd]
        for _b, _rng in (("เล็กน้อย", "0.5–3%"), ("แรง", "3–10%"), ("แรงมาก", "≥ 10%")):
            for _fo in (True, False):
                _add(F, f"{_mn} ไหลเข้า{_sd} {_b} ({_rng}) → {'ตาม แทง' + _sd if _fo else 'สวน แทง' + _op}",
                     _ps_rule(_k, _sd, _b, _fo))
                PS_IDS.add(RULES[-1][0])

# ---- เอนรอง/ต่ำ (เพิ่ม 8 ธ.ค. 2026) · ต่อ/สูงขาดทุนเกินค่าต๋งทุกช่วงเวลา · ไม้ต่อของระบบหลัก 345 ไม้ −52.0 z −2.37
def _lean_du(x):
    """ระบบหลักเลือกต่อ/สูง -> แทงฝั่งตรงข้าม · เลือกรอง/ต่ำ -> ตาม (ทุกคู่ รวมที่ข้าม)"""
    m = _sysm(x)
    if not m or m not in q._PAIR4:
        return None
    return q._PAIR4[m] if _side(x.f, m) in ("FAV", "OVER") else m


F = "เอนรอง/ต่ำ"
_add(F, "ระบบหลัก เฉพาะรอง/ต่ำ ที่เล่น (ไม่ข้าม)",
     lambda x: _sysm(x) if _sysm(x) and not x.p.get("skip") and _side(x.f, _sysm(x)) in ("DOG", "UNDER") else None)
_add(F, "เอนรอง/ต่ำเสมอ: ระบบเลือกต่อ/สูง → สวน · รอง/ต่ำ → ตาม (ราคาดีสุด)", _lean_du, best=True)

# ---- กฎที่ตัดสินตอนราคาปิด (แทงที่ราคาปิด) · fn(clv%, ฝั่งไม้ระบบ) -> "m" (ไม้ระบบ) / "o" (อีกฝั่ง) / None
CLOSE = [
    ("C01", "รอปิด: แทงไม้ระบบที่ราคาปิด", lambda c, sd, *_: "m"),
    ("C02", "รอปิด: ไม้ระบบ เฉพาะราคาไหลมาทางเรา", lambda c, sd, *_: "m" if c > 0 else None),
    ("C03", "รอปิด: ไม้ระบบ เฉพาะราคาไหลหนี", lambda c, sd, *_: "m" if c < 0 else None),
    ("C04", "รอปิด: ตามทางที่ราคาไหล", lambda c, sd, *_: "m" if c > 0 else "o"),
    ("C05", "รอปิด: สวนทางที่ราคาไหล", lambda c, sd, *_: "o" if c > 0 else "m"),
    ("C06", "รอปิด: ตามทางที่ราคาไหลแรง (≥ 3%)", lambda c, sd, *_: ("m" if c > 0 else "o") if abs(c) >= .03 else None),
    ("C07", "รอปิด: สวนทางที่ราคาไหลแรง (≥ 3%)", lambda c, sd, *_: ("o" if c > 0 else "m") if abs(c) >= .03 else None),
    ("C08", "รอปิด: สวนทางที่ราคาไหลแรง (≥ 5%)", lambda c, sd, *_: ("o" if c > 0 else "m") if abs(c) >= .05 else None),
    ("C09", "รอปิด: เงินไหลเข้าทีมต่อแรง (≥ 3%) → แทงรอง",
     lambda c, sd, *_: ("o" if c > 0 else "m") if abs(c) >= .03 and sd in ("FAV", "DOG") and ((sd == "FAV") == (c > 0)) else None),
    ("C10", "รอปิด: แฮนดิแคป สวนทางที่ราคาไหลแรง (≥ 3%)",
     lambda c, sd, *_: ("o" if c > 0 else "m") if abs(c) >= .03 and sd in ("FAV", "DOG") else None),
    # ราคาปิด × ตัดสินใจสุดท้าย (เพิ่ม 4 ธ.ค. 2026) · fin = ฝั่งของตัดสินใจสุดท้ายเทียบไม้ระบบ "m"/"o"/None
    # ราคาไหลหนีไม้ระบบ (CLV <= -0.5%) แล้วแทงตามตัดสินใจสุดท้าย
    ("C11", "รอปิด: ราคาสวนระบบหลัก + ตัดสินใจสุดท้ายตรงราคา → ตามตัดสินใจสุดท้าย",
     lambda c, sd, fin=None, *_: "o" if c <= -q.CLV_LEAN_FLAT and fin == "o" else None),
    ("C12", "รอปิด: ราคาสวนทั้งระบบหลักและตัดสินใจสุดท้าย → ตามตัดสินใจสุดท้าย",
     lambda c, sd, fin=None, *_: "m" if c <= -q.CLV_LEAN_FLAT and fin == "m" else None),
    # ราคาปิด × ระบบมิกซ์ (เพิ่ม 6 ธ.ค. 2026) · mix = ฝั่งมิกซ์เทียบไม้ระบบ "m"/"o"/None · ca = CLV ตัดฐานค่าต๋งแล้ว (ราคาไม่ขยับ = 0)
    ("C13", "รอปิด: ราคาปิดไหลออกจากฝั่งมิกซ์ (ตัดค่าต๋งแล้ว) → ตามมิกซ์",
     lambda c, sd, fin=None, mix=None, ca=None, *_: mix if mix and ca is not None and abs(ca) >= q.CLV_LEAN_FLAT
     and ((ca > 0) != (mix == "m")) else None),
    ("C14", "รอปิด: มิกซ์ที่ CLV อัตโนมัติตรง + ราคาปิดไหลออก (ตัดค่าต๋งแล้ว) → ตามมิกซ์",
     lambda c, sd, fin=None, mix=None, ca=None, mf=None: mix if mix and mf == "ตรง" and ca is not None
     and abs(ca) >= q.CLV_LEAN_FLAT and ((ca > 0) != (mix == "m")) else None),
    ("C15", "รอปิด: สวนทางราคาปิด (ตัดค่าต๋งแล้ว) ทุกคู่",
     lambda c, sd, fin=None, mix=None, ca=None, *_: ("o" if ca > 0 else "m") if ca is not None and abs(ca) >= q.CLV_LEAN_FLAT else None),
    ("C16", "รอปิด: ราคาปิดไหลออกจากตัดสินใจสุดท้าย (ตัดค่าต๋งแล้ว) → ตามตัดสินใจสุดท้าย",
     lambda c, sd, fin=None, mix=None, ca=None, *_: fin if fin and ca is not None and abs(ca) >= q.CLV_LEAN_FLAT
     and ((ca > 0) != (fin == "m")) else None),
]

# ---- รูปแบบราคาไหล 2 ช่วง (เพิ่ม 6 ธ.ค. 2026): ช่วงแรก = CLV อัตโนมัติ (ราคาเปิด -> ตอนวิเคราะห์) · ช่วงหลัง = ราคาปิด (ตัดค่าต๋งแล้ว)
# ครบทุกแบบ (แฮนดิแคป 9 + สูง/ต่ำ 9) ไม่ดูระบบไหนเลย · ฝั่งที่แทง = ฝั่งที่ดีกว่าในย้อนหลัง (ณ 6 ธ.ค.) · แทงที่ราคาปิด
_OPPS = {"FAV": "DOG", "DOG": "FAV", "OVER": "UNDER", "UNDER": "OVER"}
_SIDE_NM = {"FAV": "ต่อ", "DOG": "รอง", "OVER": "สูง", "UNDER": "ต่ำ", "flat": "ไม่ขยับ"}


def _flow_pat(sd, fa, ca):
    """(ฝั่งของไม้ระบบ, CLV อัตโนมัติของไม้ระบบ ตรง/สวน/ไม่ขยับ, CLV ราคาปิดตัดค่าต๋ง) -> (ช่วงแรก, ช่วงหลัง) เป็นฝั่งจริง หรือ None"""
    if sd not in _OPPS or fa not in ("ตรง", "สวน", "ไม่ขยับ") or ca is None:
        return None
    a = sd if fa == "ตรง" else _OPPS[sd] if fa == "สวน" else "flat"
    b = "flat" if abs(ca) < q.CLV_LEAN_FLAT else (sd if ca > 0 else _OPPS[sd])
    return a, b


def _pat_rule(a, b, tgt):
    def fn(c, sd, fin=None, mix=None, ca=None, mf=None, fa=None, *_):
        pt = _flow_pat(sd, fa, ca)
        if not pt or pt != (a, b) or (sd in ("FAV", "DOG")) != (tgt in ("FAV", "DOG")):
            return None
        return "m" if sd == tgt else "o"
    return fn


_PATS = [   # (ช่วงแรก, ช่วงหลัง, ฝั่งที่แทง, ย้อนหลัง (ไม้, กำไร, z))
    ("FAV", "FAV", "DOG", (73, 15.9, 2.07)), ("FAV", "DOG", "FAV", (75, 2.7, 0.52)), ("FAV", "flat", "DOG", (11, 5.4, 1.71)),
    ("DOG", "FAV", "DOG", (45, 8.3, 1.41)), ("DOG", "DOG", "FAV", (58, 3.3, 0.61)), ("DOG", "flat", "DOG", (10, 0.3, 0.18)),
    ("flat", "FAV", "DOG", (5, -0.1, 0.01)), ("flat", "DOG", "FAV", (8, 1.9, 0.76)), ("flat", "flat", "DOG", (3, 0.8, 0.53)),
    ("UNDER", "UNDER", "UNDER", (46, 6.6, 1.15)), ("UNDER", "OVER", "UNDER", (35, 1.6, 0.40)), ("UNDER", "flat", "OVER", (19, 0.1, 0.12)),
    ("OVER", "UNDER", "OVER", (18, -0.1, 0.10)), ("OVER", "OVER", "UNDER", (28, 3.7, 0.83)), ("OVER", "flat", "UNDER", (8, 3.3, 1.23)),
    ("flat", "UNDER", "UNDER", (8, 1.1, 0.47)), ("flat", "OVER", "UNDER", (4, 2.4, 1.23)), ("flat", "flat", "UNDER", (3, 0.8, 0.53)),
    ("UNDER", "OVER", "OVER", (35, -3.0, -0.38)),   # ตามที่ผู้ใช้สังเกต (ข้อ 6) ไว้เทียบกับแบบที่แทงต่ำ
]
_PAT_REF = {}
PAT_FROM = "2026-12-06 00:00"   # นับผลเฉพาะคู่หลังข้อมูลที่ใช้คิดย้อนหลัง (ไปข้างหน้าจริง)
for _i, (_a, _b, _t, _ref) in enumerate(_PATS):
    _cid = f"C{17 + _i}"
    _mt = "แฮนดิแคป" if _t in ("FAV", "DOG") else "สูง/ต่ำ"
    _nm = (f"รอปิด: {_mt} · ช่วงแรก{'ไม่ขยับ' if _a == 'flat' else 'เข้า' + _SIDE_NM[_a]} + "
           f"ราคาปิด{'ไม่ขยับ' if _b == 'flat' else 'เข้า' + _SIDE_NM[_b]} → แทง{_SIDE_NM[_t]}"
           + (" (ตามที่ผู้ใช้สังเกต)" if _i == len(_PATS) - 1 else ""))
    CLOSE.append((_cid, _nm, _pat_rule(_a, _b, _t)))
    _PAT_REF[_cid] = _ref

# ---- ไหล 2 ช่วงแบบดูความแรง (เพิ่ม 7 ธ.ค. 2026) · fm = CLV อัตโนมัติของไม้ระบบหลัก (มีเครื่องหมาย) · นับตั้งแต่ STRONG_FROM
STRONG_FROM = "2026-12-07 09:00"


def _strong_cont(side_in, tgt):
    """ช่วงแรกไหลเข้า side_in แรง ≥ 3% + ราคาปิดไหลเข้า side_in เพิ่ม (ตัดค่าต๋ง ≥ 0.5%) -> แทง tgt"""
    def fn(c, sd, fin=None, mix=None, ca=None, mf=None, fa=None, fm=None, *_):
        if sd not in _OPPS or fm is None or ca is None or abs(fm) < 0.03 or abs(ca) < q.CLV_LEAN_FLAT:
            return None
        x_ = sd if fm > 0 else _OPPS[sd]
        if x_ != side_in or (ca > 0) != (x_ == sd):
            return None
        return "m" if sd == tgt else "o"
    return fn


STRONG_IDS = ("C36", "C37")
CLOSE.append(("C36", "รอปิด: ไหลเข้าทีมต่อแรง ≥ 3% + ราคาปิดไหลเข้าต่อเพิ่ม → แทงรอง", _strong_cont("FAV", "DOG")))
CLOSE.append(("C37", "รอปิด: ไหลเข้าต่ำแรง ≥ 3% + ราคาปิดไหลเข้าต่ำเพิ่ม → แทงต่ำ", _strong_cont("UNDER", "UNDER")))
SPLIT_FAMS = ("แบ่งย่อย: คะแนนระบบ × ฝั่ง", "แบ่งย่อย: อันดับตาราง → แทงรอง")
SPLIT_IDS = {r[0]: r[2] for r in RULES if r[1] in SPLIT_FAMS}   # แสดงบนการ์ด (กฎแบ่งย่อยที่เข้าคู่นี้)
FAM_CLOSE = "รอราคาปิด (ตัดสินตอนปิด)"
FAMS = []
for _r in RULES:
    if _r[1] not in FAMS:
        FAMS.append(_r[1])
FAMS.append(FAM_CLOSE)


# ---------------------------------------------------------------------------- บันทึก / ตัดสินผล
def lab_picks(f, pick=None, contribs=None, created=None, match=None):
    """ไม้ของทุกกฎสำหรับนัดนี้ (เรียกตอนวิเคราะห์ · created = เวลาวิเคราะห์ ถ้าไม่ส่งใช้เวลาปัจจุบัน) -> {"v", "b": "L001:H,..."}"""
    x = _Ctx(f, pick, contribs, created, match)
    out = []
    for rid, _, _, fn, _ in RULES:
        try:
            m = fn(x)
        except Exception:  # noqa
            m = None
        if m in CODE:
            out.append(f"{rid}:{CODE[m]}")
    return {"v": LAB_VER, "b": ",".join(out)}


def _items_add(acc, key, hv, w, wo, wb=None, clv=None):
    p = q._devig_p(w, wo)
    price = wb or w
    a = acc.setdefault(key, {"n": 0, "w": 0, "l": 0, "profit": 0.0, "exp": 0.0, "var": 0.0, "clv": []})
    r = sum(hv) / len(hv)
    a["n"] += 1
    a["w"] += r > 0
    a["l"] += r < 0
    a["profit"] += q.profit(hv, price)
    e = p * price - (1 - p)
    a["exp"] += e
    a["var"] += p * price * price + (1 - p) - e * e
    if clv is not None:
        a["clv"].append(clv)




def _calc(history):
    acc = {}
    meta = {"matches": 0, "close_matches": 0}
    bestf = {rid: b for rid, _, _, _, b in RULES}
    for r in history:
        if r.get("status") != "settled" or not r.get("score") or str(r.get("created", "")) < LAB_FROM:
            continue
        p, f = r.get("pick") or {}, r.get("features") or {}
        try:
            out = q.settle_all(r, *r["score"])
        except Exception:  # noqa
            continue
        c = r.get("clv") or {}
        cv = {p.get("market"): c.get("clv"), **(c.get("alt") or {})}
        lab = p.get("lab") or {}
        if lab.get("v") == LAB_VER:
            meta["matches"] += 1
            for tok in (lab.get("b") or "").split(","):
                if ":" not in tok:
                    continue
                rid, code = tok.split(":", 1)
                m = DECODE.get(code)
                if not m or m not in out:
                    continue
                w, wo = q._mk_waters(f, m)
                if not w or not wo:
                    continue
                _items_add(acc, rid, out[m][1], w, wo, _best(f, m, w) if bestf.get(rid) else None, cv.get(m))
        # กฎตอนราคาปิด
        mk = p.get("market")
        if c.get("clv") is None or mk not in OPP or q.clv_suspect(r):
            continue
        meta["close_matches"] += 1
        hg, ag = r["score"]
        L = float(c["line"])
        if mk.startswith("HDP"):
            hl = L if mk == "HDP_HOME" else -L
            hv_m = q.halves_hdp("home" if mk == "HDP_HOME" else "away", hl, hg, ag)
            hv_o = q.halves_hdp("away" if mk == "HDP_HOME" else "home", hl, hg, ag)
        else:
            hv_m = q.halves_ou("over" if mk == "OU_OVER" else "under", L, hg, ag)
            hv_o = q.halves_ou("under" if mk == "OU_OVER" else "over", L, hg, ag)
        wm, wo = float(c["w_mine"]), float(c["w_other"])
        sd = q.side_of(f, mk)
        try:
            fm = (q.final_apply(p["final"], f) or {}).get("market") if p.get("final") else None
        except Exception:  # noqa
            fm = None
        fin = "m" if fm == mk else ("o" if fm == OPP[mk] else None)
        bm = _mixm(_Ctx(f, p, None))
        mix = "m" if bm == mk else ("o" if bm == OPP[mk] else None)
        try:
            ca = (q.clv_lean(r) or {}).get("clv")
        except Exception:  # noqa
            ca = None
        mf = q.flow_rel(r, bm) if bm else None
        fa = q.flow_rel(r, mk)
        fmv = q.flow_move(r, mk)
        for cid, _, fn in CLOSE:
            if cid in _PAT_REF and str(r.get("created", "")) < PAT_FROM:
                continue
            if cid in STRONG_IDS and str(r.get("created", "")) < STRONG_FROM:
                continue
            try:
                k = fn(float(c["clv"]), sd, fin, mix, ca, mf, fa, fmv)
            except Exception:  # noqa
                k = None
            if k == "m":
                _items_add(acc, cid, hv_m, wm, wo)
            elif k == "o":
                _items_add(acc, cid, hv_o, wo, wm)
    rows = []
    for rid, fam, name, _, best in RULES:
        rows.append(_row(rid, fam, name, acc.get(rid), best))
    for cid, name, _ in CLOSE:
        rows.append(_row(cid, FAM_CLOSE, name, acc.get(cid), False))
    return {"rows": rows, **meta}


def _row(rid, fam, name, a, best):
    a = a or {"n": 0, "w": 0, "l": 0, "profit": 0.0, "exp": 0.0, "var": 0.0, "clv": []}
    z = (a["profit"] - a["exp"]) / math.sqrt(a["var"]) if a["var"] > 0 else 0.0
    return {"id": rid, "fam": fam, "name": name, "best": best, "n": a["n"], "w": a["w"], "l": a["l"],
            "profit": a["profit"], "excess": a["profit"] - a["exp"], "z": z,
            "clv": (sum(a["clv"]) / len(a["clv"])) if a["clv"] else None, "clv_n": len(a["clv"]),
            "ref": REF.get(rid)}


def split_picks(f, pick=None, contribs=None):
    """กฎแบ่งย่อยที่เข้าคู่นี้ [(id, ตลาด)] (คำนวณสด ใช้แสดงบนการ์ด · ไม่นับในสถิติ)"""
    x = _Ctx(f, pick, contribs)
    out = []
    for rid, _, _, fn, _ in RULES:
        if rid not in SPLIT_IDS:
            continue
        try:
            m = fn(x)
        except Exception:  # noqa
            m = None
        if m in CODE:
            out.append((rid, m))
    return out


def lab_fwd(history):
    """ผลจริงไปข้างหน้าของแต่ละกฎ {id: (ไม้, กำไร, z)} ใช้แสดงบนการ์ด"""
    return {x["id"]: (x["n"], x["profit"], x["z"]) for x in lab_stats(history)["rows"]}


def lab_stats(history):
    return q._hist_memo("lab_stats", history, lambda: _calc(history), LAB_VER)


# ผลย้อนหลัง 800 คู่ (17 พ.ย. – 2 ธ.ค. 2026) ตอนทดสอบ (กฎหลักการ L181–L194 ไม่ได้คิดจากผลนี้): (ไม้, กำไร, z) · กฎตอนราคาปิด: 361 คู่ที่มีราคาปิด
# ใช้ดูประกอบเท่านั้น (ข้อมูลชุดที่ใช้คิดกฎ จึงดูดีเกินจริง)
REF = {"C01": (361, 4.1, 0.67), "C02": (91, -5.2, -0.35), "C03": (269, 8.9, 0.95), "C04": (361, -25.5, -0.92),
       "C05": (361, 11.4, 1.06), "C06": (214, -20.7, -1.1), "C07": (214, 11.8, 1.18), "C08": (135, 19.7, 2.02),
       "C09": (69, 13.6, 1.86), "C10": (146, 16.6, 1.69), "L001": (800, -51.9, -1.02), "L002": (800, 9.1, 1.2),
       "L003": (800, -45.9, -0.79), "L004": (800, 3.1, 0.99), "L005": (800, -48.8, -0.88), "L006": (800, 5.6, 1.1),
       "L007": (294, -5.0, 0.22), "L008": (506, 14.2, 1.35), "L009": (294, -11.0, -0.14), "L010": (506, -40.8, -1.17),
       "L011": (311, -20.9, -0.66), "L012": (311, 4.6, 0.83), "L013": (212, -23.9, -1.25), "L014": (212, 12.3, 1.31),
       "L015": (150, -6.3, -0.16), "L016": (150, -1.0, 0.28), "L017": (127, -0.7, 0.28), "L018": (127, -6.8, -0.27),
       "L019": (116, -12.9, -0.89), "L020": (116, 7.1, 1.02), "L021": (341, -14.3, -0.2), "L022": (341, -5.1, 0.31),
       "L023": (343, -21.6, -0.63), "L024": (343, 3.6, 0.77), "L025": (326, 2.6, 0.65), "L026": (285, -25.6, -1.03),
       "L027": (267, -3.2, 0.29), "L028": (320, 6.8, 0.9), "L029": (800, -27.1, -0.11), "L030": (800, -9.9, 0.53),
       "L031": (800, -27.5, -0.1), "L032": (800, -16.7, 0.3), "L033": (125, -0.7, 0.29), "L034": (388, -4.8, 0.35),
       "L035": (388, -16.9, -0.29), "L036": (248, 2.8, 0.7), "L037": (248, -14.8, -0.46), "L038": (382, -13.4, -0.1),
       "L039": (382, -5.7, 0.3), "L040": (221, -9.0, -0.14), "L041": (221, -4.9, 0.14), "L042": (337, 13.7, 1.34),
       "L043": (337, -32.2, -1.23), "L044": (33, 1.0, 0.36), "L045": (33, -1.9, -0.18), "L046": (412, 3.6, 0.81),
       "L047": (412, -24.6, -0.62), "L048": (47, 4.9, 0.95), "L049": (177, -12.1, -0.53), "L050": (30, 2.1, 0.57),
       "L051": (484, -40.5, -1.2), "L052": (290, -9.1, -0.02), "L053": (239, 0.8, 0.56), "L054": (111, -3.3, -0.0),
       "L055": (293, -3.1, 0.35), "L056": (305, 3.7, 0.78), "L057": (345, -15.2, -0.28), "L058": (271, 13.4, 1.33),
       "L059": (198, 3.9, 0.71), "L060": (183, 1.0, 0.48), "L061": (193, 3.7, 0.69), "L062": (279, 15.7, 1.48),
       "L063": (209, 7.0, 0.95), "L064": (138, 7.1, 0.97), "L065": (167, 3.1, 0.64), "L066": (102, -5.3, -0.23),
       "L067": (134, -7.7, -0.32), "L068": (95, 16.7, 2.06), "L069": (106, -8.9, -0.58), "L070": (146, 3.7, 0.71),
       "L071": (146, -18.7, -1.19), "L072": (90, -6.2, -0.36), "L073": (90, -2.1, 0.08), "L074": (26, -1.6, -0.17),
       "L075": (3, -3.0, -1.71), "L076": (25, 1.1, 0.38), "L077": (125, 6.9, 0.99), "L078": (200, 15.3, 1.54),
       "L079": (200, 10.9, 1.23), "L080": (487, -0.3, 0.66), "L081": (487, 6.3, 0.98), "L082": (64, -4.1, -0.29),
       "L083": (64, -2.2, -0.01), "L084": (49, -1.7, -0.0), "L085": (49, -9.5, -1.15), "L086": (96, -1.5, 0.1),
       "L087": (28, 9.5, 1.93), "L088": (16, 7.0, 1.86), "L089": (95, -0.5, 0.2), "L090": (3, 0.4, 0.29),
       "L091": (800, -46.7, -0.78), "L092": (28, 9.7, 1.93), "L093": (328, -0.3, -0.35), "L094": (101, 12.4, 0.82),
       "L095": (35, -0.8, -0.46), "L096": (800, -5.0, 0.1), "L097": (689, -20.1, 0.01), "L098": (606, 14.3, 1.34),
       "L099": (547, -31.7, -0.67), "L100": (625, -8.9, 0.39), "L101": (523, 3.4, 0.86), "L102": (439, -11.7, 0.07),
       "L103": (470, -2.0, 0.56), "L104": (376, 5.8, 0.9), "L105": (238, -11.5, -0.3), "L106": (80, 16.3, 1.7),
       "L107": (800, -19.8, 0.17), "L108": (612, -13.9, 0.19), "L109": (188, -5.9, 0.0), "L110": (441, -6.7, 0.33),
       "L111": (222, -12.3, -0.38), "L112": (137, -0.7, 0.31), "L113": (531, -7.1, 0.41), "L114": (347, 0.9, 0.64),
       "L115": (525, -5.2, 0.48), "L116": (275, -14.6, -0.38), "L117": (407, 13.6, 1.36), "L118": (393, -33.4, -1.15),
       "L119": (534, 9.1, 1.14), "L120": (254, -8.4, -0.04), "L121": (133, -3.7, 0.03), "L122": (25, -5.0, -0.9),
       "L123": (142, -2.0, 0.21), "L124": (20, 2.4, 0.72), "L125": (2, 2.0, 1.44), "L126": (158, -15.6, -0.91),
       "L127": (324, -6.5, 0.21), "L128": (85, 0.4, 0.34), "L129": (409, 12.6, 1.28), "L130": (42, -1.8, -0.09),
       "L131": (90, -6.2, -0.36), "L132": (452, -19.5, -0.27), "L133": (216, 4.4, 0.77), "L134": (106, -8.9, -0.58),
       "L135": (322, 3.7, 0.74), "L136": (105, -8.8, -0.55), "L137": (89, 0.6, 0.35), "L138": (95, 16.7, 2.06),
       "L139": (199, 4.9, 0.8), "L140": (719, -9.3, 0.48), "L141": (799, -20.4, 0.14), "L142": (799, -23.1, 0.04),
       "L143": (187, -9.8, -0.33), "L144": (800, -23.7, 0.02), "L145": (188, -4.4, 0.11), "L146": (612, -19.3, -0.04),
       "L147": (271, 5.9, 0.85), "L148": (254, -28.4, -1.32), "L149": (122, 7.4, 1.02), "L150": (153, -8.7, -0.31),
       "L151": (393, 13.3, 1.28), "L152": (347, -20.2, -0.53), "L153": (137, -6.7, -0.22), "L154": (169, 8.4, 1.03),
       "L155": (48, 5.6, 1.04), "L156": (57, 5.3, 0.91), "L157": (98, 10.7, 1.36), "L158": (140, 8.3, 1.06),
       "L159": (90, 5.3, 0.85), "L160": (40, -4.9, -0.59), "L161": (93, 2.1, 0.51), "L162": (45, -2.5, -0.16),
       "L163": (108, 2.5, 0.55), "L164": (37, 1.5, 0.43), "L165": (85, 5.0, 0.84), "L166": (9, 1.0, 0.43),
       "L167": (20, -8.3, -1.7), "L168": (71, 11.3, 1.6), "L169": (12, -3.1, -0.81), "L170": (21, -9.0, -1.8),
       "L171": (167, 6.7, 0.9), "L172": (330, 18.7, 1.58), "L173": (20, -3.6, -0.67), "L174": (19, -2.4, -0.41),
       "L175": (133, -2.9, 0.1), "L176": (142, -4.4, -0.0), "L177": (557, -48.0, -1.35), "L178": (8, 1.8, 0.74),
       "L179": (1, 1.0, 1.01), "L180": (94, -4.9, -0.21), "L181": (135, -1.3, 0.23), "L182": (196, -10.3, -0.34),
       "L183": (354, -17.5, -0.37), "L184": (85, 1.7, 0.48), "L185": (105, 2.0, 0.52), "L186": (42, -3.2, -0.62),
       "L187": (49, -0.1, 0.13), "L188": (288, 1.0, 0.58), "L189": (101, -15.7, -1.3), "L190": (72, -6.5, -0.52),
       "L191": (131, -4.9, -0.09), "L192": (1, 0.7, 0.91), "L193": (60, 7.0, 1.19), "L194": (88, 4.3, 0.73)}
# L195–L252 (แบ่งย่อย): ผลย้อนหลังจากข้อมูลจริง 1,304 คู่ (ถึง 3 ธ.ค. 2026) ชุดเดียวกับที่ใช้เลือกช่วง จึงดูดีเกินจริง
REF.update({"L253": (682, 21.4, 1.58), "L254": (674, 19.5, 1.52), "L255": (1018, 50.9, 2.5)})   # 1,377 คู่ถึง 5 ธ.ค. (คิดหลังเห็นข้อมูล)
REF.update({"C11": (86, 12.1, 1.56), "C12": (80, 15.4, 1.96)})
REF.update({"L256": (748, 13.8, 1.41), "C13": (156, 29.6, 2.7), "L257": (506, 32.2, 2.07),
            "C14": (63, 15.1, 2.11), "C15": (403, 29.6, 1.96), "C16": (34, 6.4, 1.24)})
REF.update(_PAT_REF)
REF.update({"L258": (462, 31.1, 1.90), "L259": (1477, 67.4, 2.66)})
REF.update({"L260": (165, 16.1, 1.71), "C36": (66, 16.2, 2.21), "C37": (47, 7.4, 1.26)})   # ถึงเช้า 7 ธ.ค. (คิดหลังเห็นข้อมูล) · C36/C37 แทงที่ราคาปิด   # L259 มิกซ์จำลองตามเวลา (ผลจริงมิกซ์ส่วนคู่อื่น 109 ไม้ −5.3)   # ระบบสวนต่อ ย้อนหลัง 1,477 คู่ถึง 7 ธ.ค. ราคาดีสุด (เลือกหลังเห็นข้อมูล)   # รูปแบบราคาไหล 2 ช่วง: 457 คู่ที่มีราคาปิด 21 พ.ย.–5 ธ.ค. แทงที่ราคาปิด (คิดหลังเห็นข้อมูล)   # มิกซ์จำลองเดินตามเวลา 1,388 คู่ถึง 6 ธ.ค. (คิดหลังเห็นข้อมูล)   # จำลองโหวตย้อนหลังด้วยสูตรปัจจุบัน (ดูดีเกินจริง)
REF.update({"L195": (36, -1.8, -0.13), "L196": (31, -0.3, 0.11), "L197": (32, -0.6, 0.07), "L198": (46, 8.9, 1.56),
            "L199": (50, -2.1, -0.08), "L200": (80, 10.0, 1.45), "L201": (64, -2.9, -0.13), "L202": (41, 2.0, 0.54),
            "L203": (77, 7.4, 1.16), "L204": (45, 8.9, 1.6), "L205": (33, 2.5, 0.65), "L206": (31, 0.7, 0.33),
            "L207": (24, -5.0, -0.9), "L208": (16, -2.7, -0.57), "L209": (37, 6.0, 1.23), "L210": (22, 0.5, 0.27),
            "L211": (18, -0.2, 0.1), "L212": (2, 1.7, 1.34), "L213": (46, 3.4, 0.73), "L214": (29, 6.9, 1.54),
            "L215": (27, -3.6, -0.55), "L216": (43, -3.8, -0.39), "L217": (52, -0.6, 0.14), "L218": (69, -6.4, -0.58),
            "L219": (49, -11.4, -1.5), "L220": (33, -10.0, -1.67), "L221": (55, -9.7, -1.17), "L222": (45, -3.0, -0.26),
            "L223": (28, 1.9, 0.56), "L224": (36, -13.0, -2.11), "L225": (21, -3.2, -0.58), "L226": (22, 0.4, 0.25),
            "L227": (25, 2.2, 0.62), "L228": (13, -1.2, -0.25), "L229": (15, 1.0, 0.4), "L230": (11, -1.2, -0.28),
            "L231": (328, 31.0, 2.25), "L232": (206, 30.6, 2.53), "L233": (137, 26.6, 2.61), "L234": (88, 16.2, 1.99),
            "L235": (125, -2.0, 0.13), "L236": (192, 14.9, 1.53), "L237": (25, 3.4, 0.85), "L238": (246, -0.6, 0.45),
            "L239": (239, 14.0, 1.4), "L240": (168, -12.5, -0.6), "L241": (94, -1.7, 0.1), "L242": (139, 5.5, 0.83),
            "L243": (214, 16.2, 1.58), "L244": (289, 13.6, 1.33), "L245": (222, -26.3, -1.36), "L246": (225, 6.5, 0.89),
            "L247": (642, 35.3, 2.2), "L248": (62, 3.3, 0.67), "L249": (113, 12.2, 1.47), "L250": (178, 5.4, 0.83),
            "L251": (267, -1.8, 0.4), "L252": (469, -3.6, 0.47)})
# ผลย้อนหลังของกฎ CLV ล้วน (L261–L284) บนข้อมูล 1,516 คู่ ถึง 8 ธ.ค. 2026
REF.update({"L261": (164, 10.7, 1.27), "L262": (164, -18.3, -1.07), "L263": (371, -22.7, -0.64), "L264": (371, 5.9, 0.89), "L265": (294, -11.2, -0.15), "L266": (294, -4.1, 0.28), "L267": (146, 11.2, 1.32), "L268": (146, -18.3, -1.2), "L269": (271, -3.2, 0.3), "L270": (271, -11.4, -0.21), "L271": (167, 13.0, 1.47), "L272": (167, -22.3, -1.35), "L273": (214, -24.3, -1.24), "L274": (214, 12.2, 1.33), "L275": (257, -4.4, 0.22), "L276": (257, -10.4, -0.16), "L277": (131, -16.5, -1.14), "L278": (131, 11.6, 1.38), "L279": (191, -19.8, -1.03), "L280": (191, 8.1, 1.06), "L281": (392, 11.0, 1.2), "L282": (392, -33.6, -1.12), "L283": (180, 7.5, 1.01), "L284": (180, -18.0, -0.95)})  # CLV ล้วน: สถานะราคา (ย้อนหลังถึง 8 ธ.ค.)
REF.update({"L285": (656, 25.4, 1.86), "L286": (1517, 85.7, 2.79)})  # เอนรอง/ต่ำ: 1,517 คู่ถึง 8 ธ.ค. (คิดหลังเห็นข้อมูล) · L286 ราคาดีสุด

_LOADED_AT = __import__("time").time()  # เวลาที่โหลดโมดูลนี้เสร็จ · app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

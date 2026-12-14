"""เช็กตัวจริงก่อนเตะ (เริ่ม 14 ธ.ค. 2026) · ค้นรายชื่อตัวจริงที่ประกาศแล้วด้วย Gemini + Google Search
ใช้ตอนใกล้เตะ (ราว 30–60 นาที) จากหน้าต่างของคู่ที่รอผล · บันทึกใน rec["lineups"]

ตอนนี้เป็น "เงา": แสดงตัวหลักที่หายไปบนการ์ด + นับผลไปข้างหน้า · ไม่เปลี่ยนไม้ของระบบใด
สัญญาณ (ตั้งไว้ก่อนเห็นผล · ใช้เฉพาะตัวจริงที่ประกาศแล้วและแหล่งยืนยันได้):
  ทีมต่อขาดตัวหลักมากกว่าทีมรอง ≥ 2 คน (หรือขาดผู้รักษาประตูตัวหลักและขาดมากกว่า ≥ 1) -> รอง
  ทีมรองขาดตัวหลักมากกว่าทีมต่อ ≥ 2 คน (หรือขาดผู้รักษาประตูตัวหลักและขาดมากกว่า ≥ 1) -> ต่อ
วัดผล: แทงที่ราคาปิดจริง (ตัวจริงออกก่อนราคาปิด จึงไม่ใช้ราคาตอนวิเคราะห์ที่ได้มาก่อนรู้ตัวจริง)
  + CLV ตัดค่าต๋ง (ตอนวิเคราะห์ -> ปิด) ของฝั่งสัญญาณ: บวก = ตลาดปรับราคาตามตัวจริงไปทางสัญญาณ
เกณฑ์ (ตั้งไว้ก่อนเห็นผล): ครบ 100 ไม้ที่ราคาปิด · กำไรบวก · z ≥ 2
"""
import football_quant_v58 as q

LU_VER = 1
LU_FROM = "2026-12-14 00:00"
LU_DIFF = 2                       # ขาดตัวหลักมากกว่าอีกฝั่งอย่างน้อยกี่คน
LU_NEED, LU_Z = 100, 2.0
LU_MAX_LIST = 6                   # เก็บตัวหลักที่หายไปไม่เกินกี่คนต่อทีม

LINEUP_PROMPT = """คุณคือผู้ช่วยค้นข้อมูลฟุตบอล ใช้ Google Search ค้น "รายชื่อตัวจริงที่ประกาศอย่างเป็นทางการ" ของนัดนี้:
เจ้าบ้าน: @HOME@
ทีมเยือน: @AWAY@
รายการแข่งขัน: @LEAGUE@
วันนี้ (เวลาไทย): @NOW@

กฎเหล็ก:
- ห้ามเดา ห้ามแต่งชื่อนักเตะ ทุกข้อมูลต้องมาจากหน้าเว็บที่ค้นเจอจริงในครั้งนี้
- confirmed = true เฉพาะเมื่อพบรายชื่อ 11 ตัวจริงที่ประกาศแล้วของนัดนี้ (ไม่ใช่ตัวจริงคาดการณ์ / predicted lineup)
  ถ้ายังไม่ประกาศ ให้ confirmed = false, xi = [] , key_absent = []
- xi = ชื่อ 11 ตัวจริงตามที่ประกาศ
- key_absent = นักเตะที่ "ปกติเป็นตัวจริงประจำ" (ลงตัวจริงส่วนใหญ่ของนัดหลังๆ) แต่ไม่อยู่ใน 11 ตัวจริงนัดนี้
  ใส่เฉพาะคนที่มีหลักฐานว่าเป็นตัวหลักจริง · position: GK | DF | MF | FW · reason: injury | suspension | bench | unknown
- source = โดเมนของเว็บที่ใช้ (เช่น flashscore.com) · published = เวลาประกาศ/เวลาของหน้าเว็บ (YYYY-MM-DD HH:MM) ถ้าไม่รู้ null

ตอบเป็น JSON ล้วน ไม่มีข้อความอื่น:
{"home":{"confirmed":false,"xi":[],"key_absent":[{"name":"...","position":"MF","reason":"injury"}],"source":null,"published":null},
 "away":{"confirmed":false,"xi":[],"key_absent":[],"source":null,"published":null},
 "kickoff":null,
 "missing":["เหตุผลสั้นๆ ถ้าหาไม่เจอ"]}"""


def _grounded(sources):
    import re
    g = set()
    for s_ in sources or []:
        for txt in (s_.get("title"), s_.get("uri")):
            for mt in re.findall(r"[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)+", str(txt or "").lower()):
                d_ = q._domain(mt)
                if d_ and "vertexaisearch" not in d_ and "googleapis" not in d_:
                    g.add(d_)
    return g


def _team(raw, grounded, searched):
    t = raw if isinstance(raw, dict) else {}
    xi = [str(x)[:40] for x in (t.get("xi") or []) if str(x).strip()][:11]
    ab = []
    for a in t.get("key_absent") or []:
        if isinstance(a, dict) and str(a.get("name") or "").strip():
            pos = str(a.get("position") or "").upper()
            ab.append({"name": str(a["name"])[:40], "pos": pos if pos in ("GK", "DF", "MF", "FW") else "?",
                       "why": str(a.get("reason") or "unknown")[:12]})
    d, ok = q._src_check(t.get("source"), grounded)
    claimed = t.get("confirmed") is True and len(xi) >= 10
    if not claimed:
        status = "none"
    elif ok:
        status = "ok"                                   # แหล่งที่อ้างอยู่ในผลค้นหาจริง -> ใช้นับสัญญาณได้
    elif searched and d:
        status = "reported"                             # ค้นจริง แต่จับคู่แหล่งไม่ได้ -> แสดงอย่างเดียว
    else:
        status = "unverified"
    return {"status": status, "xi": xi if claimed else [], "absent": ab[:LU_MAX_LIST] if claimed else [],
            "src": d, "pub": str(t.get("published") or "")[:16] or None}


def check(rec, model, api_key):
    """ค้นตัวจริงของคู่ใน rec -> dict ที่จะเก็บใน rec["lineups"] (raise เมื่อเรียก API ไม่ได้)"""
    f = rec.get("features") or {}
    m = rec.get("match") or {}
    prompt = (LINEUP_PROMPT.replace("@HOME@", str(f.get("home"))).replace("@AWAY@", str(f.get("away")))
              .replace("@LEAGUE@", str(f.get("league") or m.get("league") or "ไม่ระบุ")).replace("@NOW@", q.now_th()))
    r = q.gemini_search(prompt, model, api_key, 4096, temperature=0)
    raw = q.parse_json_reply(r["text"])
    raw = raw if isinstance(raw, dict) else {}
    g = _grounded(r.get("sources"))
    searched = bool(r.get("searched") or g or r.get("queries"))
    out = {"ver": LU_VER, "at": q.now_th(), "searched": searched,
           "home": _team(raw.get("home"), g, searched), "away": _team(raw.get("away"), g, searched),
           "missing": [str(x)[:120] for x in (raw.get("missing") or [])][:3]}
    out["sig"] = signal(f, out)
    return out


def _n_abs(t):
    return len(t.get("absent") or []), any(a.get("pos") == "GK" for a in t.get("absent") or [])


def signal(f, lu):
    """-> {"m": ตลาด/None, "fav_out", "dog_out", "why"} · นับเฉพาะเมื่อตัวจริงทั้งสองทีมยืนยันแหล่งได้ (status ok)"""
    fav, dog = f.get("fav"), f.get("dog")
    if not lu or fav not in ("home", "away") or not f.get("fav_hdp"):
        return {"m": None, "why": "ไม่มีข้อมูลทีมต่อ/รอง"}
    tf, td = lu.get(fav) or {}, lu.get(dog) or {}
    if tf.get("status") != "ok" or td.get("status") != "ok":
        return {"m": None, "why": "ตัวจริงยังไม่ประกาศ/ยืนยันแหล่งไม่ได้ครบสองทีม"}
    (a, ga), (b, gb) = _n_abs(tf), _n_abs(td)
    o = {"fav_out": a, "dog_out": b}
    if a - b >= LU_DIFF or (ga and a - b >= 1):
        return dict(o, m=f["dog_hdp"], why=f"ทีมต่อขาดตัวหลัก {a} คน (ทีมรอง {b}){' รวมผู้รักษาประตู' if ga else ''} -> รอง")
    if b - a >= LU_DIFF or (gb and b - a >= 1):
        return dict(o, m=f["fav_hdp"], why=f"ทีมรองขาดตัวหลัก {b} คน (ทีมต่อ {a}){' รวมผู้รักษาประตู' if gb else ''} -> ต่อ")
    return dict(o, m=None, why=f"ขาดตัวหลักใกล้กัน (ต่อ {a} · รอง {b}) -> ไม่มีสัญญาณ")


def lines(rec):
    """ข้อความสั้นสำหรับแสดงผลการเช็กตัวจริงของคู่นี้ -> [str]"""
    lu = rec.get("lineups")
    if not lu:
        return []
    f = rec.get("features") or {}
    tag = {"ok": "✅ ยืนยันแหล่ง", "reported": "🟡 AI รายงาน (ยืนยันแหล่งไม่ได้)", "unverified": "⚪ ไม่มีหลักฐาน", "none": "⏳ ยังไม่ประกาศ"}
    out = [f"เช็กเมื่อ {lu.get('at')}"]
    for side in ("home", "away"):
        t = lu.get(side) or {}
        ab = ", ".join(f"{a['name']} ({a['pos']})" for a in t.get("absent") or []) or "-"
        out.append(f"{f.get(side)}: {tag.get(t.get('status'), '?')}" + (f" · {t['src']}" if t.get("src") else "")
                   + (f" · ตัวหลักที่ไม่อยู่ในตัวจริง: {ab}" if t.get("status") != "none" else ""))
    sg = lu.get("sig") or signal(f, lu)
    out.append("สัญญาณ (เงา ไม่เปลี่ยนไม้): " + (sg.get("why") or "-"))
    return out


def _clv_side(r, m):
    """CLV ตัดค่าต๋งของฝั่ง m (แบบเดียวกับการ์ด CLV แยกตามระบบ) · None = วัดไม่ได้"""
    c = r.get("clv") or {}
    if c.get("clv") is None or q.clv_suspect(r):
        return None
    ln = q.clv_lean(r)
    mk = (r.get("pick") or {}).get("market")
    if not ln or ln.get("clv") is None or mk not in q._PAIR4:
        return None
    v = float(ln["clv"])
    return v if m == mk else -v if m == q._PAIR4[mk] else None


def stats(history):
    """-> {"checked", "confirmed", "signals", "close": _vs_noskill ที่ราคาปิด, "clv": (n, mean), "pass", "items"}"""
    import clvgroup as CG
    chk = conf = 0
    items, clvs = [], []
    for r in sorted(history, key=lambda x: str(x.get("created", ""))):
        lu = r.get("lineups")
        if not lu or str(r.get("created", "")) < LU_FROM:
            continue
        chk += 1
        conf += (lu.get("home") or {}).get("status") == "ok" and (lu.get("away") or {}).get("status") == "ok"
        sg = signal(r.get("features") or {}, lu)
        if not sg.get("m"):
            continue
        it = {"id": r["id"], "t": str(r.get("created", ""))[:16], "m": sg["m"], "why": sg["why"], "settled": r.get("status") == "settled"}
        if it["settled"] and r.get("score"):
            it["close"] = CG._at_close(r, sg["m"])
        v = _clv_side(r, sg["m"])
        if v is not None:
            clvs.append(v)
        items.append(it)
    st = q._vs_noskill([x["close"] for x in items if x.get("close")])
    ok = st["n"] >= LU_NEED and st["profit"] > 0 and st["z"] >= LU_Z
    return {"checked": chk, "confirmed": conf, "signals": len(items), "close": st,
            "clv": (len(clvs), sum(clvs) / len(clvs) if clvs else None), "pass": ok, "items": items}


_LOADED_AT = __import__("time").time()  # เวลาที่โหลดโมดูลนี้เสร็จ · app.py ใช้ตรวจว่าไฟล์บนเซิร์ฟเวอร์ใหม่กว่า (ต้องโหลดใหม่)

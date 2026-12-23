"""⑪ AI ทายทิศราคาปิด (21 ธ.ค. 2026 เจ้าของเลือกข้อ 3: เปลี่ยนคำถามของ AI จาก "แทงไหม" เป็น "ราคาจะไหลไปฝั่งไหนก่อนเตะ")

เกณฑ์เขียนไว้ก่อนเริ่มนับ (ห้ามเปลี่ยนภายหลัง):
· คู่ที่นับ = คู่ในคิว ⚡ วิเคราะห์จาก API (apiauto · เจ้าของเลือกคู่เอง) ที่เตะตั้งแต่ AID_FROM
· ตัดสินครั้งเดียวต่อคู่ ช่วง AID_WIN 90–180 นาทีก่อนเตะ ใช้ราคาชุดล่าสุดของ apiodds (LAST_SNAPS ไม่เก่ากว่า AID_SNAP_AGE 60 นาที
  · ค่ากลางตลาด ≥ 4 เจ้า) · Gemini + Google Search 1 ครั้ง ทายแยกตลาด แฮนดิแคป/สูงต่ำ: ฝั่งที่ราคาจะไหลไปหา หรือ "ไม่ทาย"
  · นับเฉพาะคำตอบที่ค้นเว็บจริง · ไม่เกิน AID_DAY_MAX 40 คู่/วัน
· หน่วยนับ = คู่/ตลาด · ราคาเข้า = น้ำดีที่สุดที่เรตค่ากลางตอนตัดสิน
· ราคาปิด = ชุดราคาสุดท้ายก่อนเตะที่ห่างเวลาเตะ ≤ AID_CLOSE_MAX 15 นาที · CLV = (1 + น้ำ) × โอกาสยุติธรรมค่ากลางตอนปิดของฝั่งที่ทาย − 1
  (เรตปิดต้องเท่าเรตตอนตัดสิน · เรตเปลี่ยน = ดูทิศอย่างเดียว ไม่นับ CLV)
· ผ่านเมื่อครบ AID_NEED 60 หน่วยที่มี CLV: CLV เฉลี่ย ≥ +1.0% และ z ≥ 2 · ครบแล้วไม่ถึง = ไม่ผ่าน
· ทายทิศถูก (โอกาส/เรตขยับไปทางที่ทาย) และแยกตลาด = ดูประกอบเท่านั้น
"""
import math
import statistics as _st
from datetime import datetime, timedelta

import football_quant_v58 as q

AID_FROM = "2026-12-24 00:00"   # 23 ธ.ค. 2026 ย้ายราคาไป API-Football -> นับใหม่ (เกณฑ์เดิม) · เดิม "2026-12-22 00:00"
AID_WIN = (90, 180)              # นาทีก่อนเตะที่ตัดสิน
AID_SNAP_AGE = 60                # นาที
AID_DAY_MAX = 40
AID_PER_TICK = 2
AID_CLOSE_MAX = 15               # นาทีก่อนเตะ
AID_CLOSE_FETCH = 12             # นาทีก่อนเตะ: คู่ที่ทายแล้วยังไม่มีรอบราคาในช่วงปิด -> apiodds ดึงเพิ่ม 1 ครั้ง (ต่ำกว่า SCAN_BUDGET)
AID_NEED = 60
AID_CLV = 0.01
AID_Z = 2.0
AID_KEEP_DAYS = 3                # ไฟล์: เก็บคู่ที่เตะแล้วไว้กี่วัน
AID_DONE_MAX = 3000              # state["ai_dir_done"]
KINDS = ("hdp", "ou")
KIND_TH = {"hdp": "แฮนดิแคป", "ou": "สูง/ต่ำ"}

PROMPT = """คุณคือนักวิเคราะห์ตลาดราคาฟุตบอลที่เคร่งครัดเรื่องข้อเท็จจริง ใช้ Google Search ค้นข่าวจริงเท่านั้น
คู่: @HOME@ (เจ้าบ้าน) v @AWAY@ (ทีมเยือน) · ลีก @LEAGUE@ · เตะ @KO@ (เวลาไทย UTC+7) · ตอนนี้ @NOW@ (เหลือราว @LEAD@ นาที)

ราคาตลาดตอนนี้ (ค่ากลางหลายเจ้า):
@MARKETS@

งาน: ทายว่าจาก "ตอนนี้" ถึง "ก่อนเตะ" ราคาแต่ละตลาดจะไหลไปทางฝั่งไหน (เรตขยับ หรือค่าน้ำเปลี่ยนจนฝั่งนั้นมีโอกาสสูงขึ้น)
· ค้นสิ่งที่ตลาดอาจยังไม่สะท้อน: รายชื่อตัวจริงที่ประกาศ/หลุด ตัวเจ็บ/แบน การหมุนทีม แรงจูงใจ โปรแกรม สภาพอากาศ ข่าวล่าสุด
· ข่าวที่ทุกคนรู้มานานแล้ว ราคาน่าจะสะท้อนไปแล้ว ไม่ใช่เหตุผลให้ราคาไหลต่อ
· ห้ามใช้ผลการแข่งขัน · ห้ามเดา · ข้อเท็จจริงทุกข้อต้องมีแหล่ง (ชื่อเว็บหรือ URL) และวันที่เผยแพร่
· ถ้าไม่มีเหตุผลชัดเจนให้ตอบ "none" ในตลาดนั้น

ตอบเป็น JSON อย่างเดียว:
{"hdp": "home" | "away" | "none", "ou": "over" | "under" | "none",
 "conf": "low" | "mid" | "high",
 "facts": [{"fact": "...", "team": "home|away|both", "source": "...", "date": "YYYY-MM-DD HH:MM หรือ YYYY-MM-DD"}],
 "why": "เหตุผลสั้น ๆ ภาษาไทย 1–2 ประโยค"}"""

SIDE_IN = {"hdp": {"home": "a", "away": "b"}, "ou": {"over": "a", "under": "b"}}


def _AIA():
    import aiauto as AIA
    return AIA


def _fmt(t):
    return t.strftime("%Y-%m-%d %H:%M")


def _pt(s):
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None


def side_text(kind, side, name=""):
    nm = str(name or " v ").split(" v ", 1)
    if kind == "hdp":
        return (nm[0] if side == "a" else (nm[1] if len(nm) > 1 else "")) or ("เจ้าบ้าน" if side == "a" else "ทีมเยือน")
    return "สูง" if side == "a" else "ต่ำ"


def _line_text(kind, L, home, away):
    if kind == "ou":
        return f"สูง/ต่ำ {L:g} ประตู"
    if abs(L) < 1e-9:
        return "แฮนดิแคป 0 (เสมอ)"
    return f"{home if L < 0 else away} ต่อ {abs(L):g}"


def market(rows):
    """แถวราคาหลายเจ้า -> {"L", "p" (โอกาสฝั่ง a), "n", "open"} หรือ None (ใช้ค่ากลางแบบ ⑤)"""
    import apimove as MV
    c = MV.cons(rows or [])
    if not c:
        return None
    return {"L": c[0], "p": c[1], "n": c[2], "open": c[3]}


def due_items(data_dir, now):
    """คู่ในคิว apiauto ที่ถึงช่วงตัดสิน -> [(mid, item)]"""
    import apiauto as AA
    out = []
    for mid, it in (AA.load(data_dir).get("q") or {}).items():
        ko = _pt(it.get("ko"))
        if not ko or it.get("st") == "cancel" or _fmt(ko) < AID_FROM:
            continue
        lead = (ko - now).total_seconds() / 60
        if AID_WIN[0] <= lead <= AID_WIN[1]:
            out.append((str(mid), it))
    return out


def ask(it, snap, now, opts):
    """Gemini 1 ครั้ง -> รายการที่เก็บ (picks ว่าง = ไม่ทาย/ไม่นับ)"""
    import apimove as MV
    import askai as A
    home, away = it.get("home") or "", it.get("away") or ""
    mk, lines = {}, []
    for kind in KINDS:
        m = market(snap.get(kind))
        if not m:
            continue
        mk[kind] = m
        op = f" (ราคาเปิด {_line_text(kind, m['open'], home, away)})" if m.get("open") is not None else ""
        pa = m["p"]
        lines.append(f"- {KIND_TH[kind]}: {_line_text(kind, m['L'], home, away)}{op} · โอกาสยุติธรรม "
                     + (f"{home} {pa:.1%} / {away} {1 - pa:.1%}" if kind == "hdp" else f"สูง {pa:.1%} / ต่ำ {1 - pa:.1%}")
                     + f" · {m['n']} เจ้า")
    ko = _pt(it.get("ko"))
    base = {"mid": str(it.get("mid")), "ko": it.get("ko"), "name": f"{home} v {away}", "league": it.get("lg") or "",
            "at": _fmt(now), "lead": int((ko - now).total_seconds() // 60) if ko else None, "picks": {}}
    if not mk:
        return dict(base, err="ราคาค่ากลางไม่พอ (ต้อง ≥ 4 เจ้า)")
    rep = {"@HOME@": home, "@AWAY@": away, "@LEAGUE@": it.get("lg") or "ไม่ระบุ", "@KO@": it.get("ko"), "@NOW@": _fmt(now),
           "@LEAD@": base["lead"], "@MARKETS@": "\n".join(lines)}
    p = PROMPT
    for k, v in rep.items():
        p = p.replace(k, str(v))
    model = opts.get("model_ai") or A.MODEL_AI
    res = q.gemini_search(p, model, opts["api_key"], max_tokens=4096, temperature=0.1)
    raw = q.parse_json_reply(res.get("text") or "")
    raw = raw if isinstance(raw, dict) else {}
    facts = [x for x in (raw.get("facts") or []) if isinstance(x, dict) and str(x.get("source") or "").strip()][:5]
    out = dict(base, model=model, searched=bool(res.get("searched")), conf=str(raw.get("conf") or "")[:8],
               why=str(raw.get("why") or "")[:300], n_src=len(res.get("sources") or []),
               facts=[{k: str(x.get(k) or "")[:200] for k in ("fact", "team", "source", "date")} for x in facts])
    if not out["searched"]:
        out["err"] = "ไม่ได้ค้นเว็บจริง (ไม่นับ)"
        return out
    for kind, m in mk.items():
        side = SIDE_IN[kind].get(str(raw.get(kind) or "").strip().lower())
        if not side:
            continue
        w, bk = MV._best(snap.get(kind) or [], m["L"], side)
        if w is None:
            continue
        out["picks"][kind] = {"side": side, "L": m["L"], "w": round(w, 3), "book": bk, "p": m["p"], "n": m["n"]}
    return out


def watch_kos(data_dir):
    """เวลาเตะของคู่ที่ทายไว้และยังไม่ปิดผล (apiodds ใช้ตัดสินว่าต้องดึงราคาปิดเพิ่มไหม)"""
    AIA = _AIA()
    d = AIA.load(data_dir)
    return sorted({e.get("ko") for e in (d.get("dir") or {}).values() if e.get("picks") and not e.get("final") and e.get("ko")})


def track_close(d, now):
    """ราคาชุดล่าสุดของ apiodds ที่อยู่ในช่วงปิด -> เก็บเป็นราคาปิดของคู่ที่ทายไว้ · เลยเวลาเตะ -> ปิดผล"""
    import apiodds as AO
    ls_ = getattr(AO, "LAST_SNAPS", None) or {}
    at, snaps = ls_.get("at"), ls_.get("snaps") or {}
    ch = False
    ats = ls_.get("ats") or {}
    at0 = at
    for mid, e in (d.get("dir") or {}).items():
        if e.get("final") or not e.get("picks"):
            continue
        ko = _pt(e.get("ko"))
        if not ko:
            continue
        at = ats.get(str(mid), at0) if ats else at0          # ราคา API-Football: เวลาที่ดึงคู่นี้จริง (afodds.merge_last)
        if at and at < ko and (ko - at).total_seconds() / 60 <= AID_CLOSE_MAX and _fmt(at) > (e.get("at") or "") \
                and (e.get("close") or {}).get("at", "") < _fmt(at):
            s = snaps.get(mid) or {}
            cl = {"at": _fmt(at)}
            for kind in e["picks"]:
                m = market(s.get(kind))
                if m:
                    cl[kind] = [m["L"], m["p"], m["n"]]
            if len(cl) > 1:
                e["close"] = cl
                ch = True
        if now >= ko:
            e["final"] = True
            e["res"] = result(e)
            ch = True
    return ch


def _line_dir(kind, L0, L1):
    """เรตเปลี่ยน -> ฝั่งที่ตลาดหนุน ("a"/"b") หรือ None"""
    if abs(L1 - L0) < 1e-9:
        return None
    if kind == "hdp":
        return "a" if L1 < L0 else "b"
    return "a" if L1 > L0 else "b"


def result(e):
    """-> {ตลาด: {"clv", "hit", "line"}} (clv None = ไม่มีราคาปิดเรตเดิม)"""
    out = {}
    cl = e.get("close") or {}
    for kind, pk in (e.get("picks") or {}).items():
        c = cl.get(kind)
        if not c:
            out[kind] = {"clv": None, "hit": None, "line": None, "noclose": True}
            continue
        L1, p1 = c[0], c[1]
        if abs(L1 - pk["L"]) < 1e-9:
            ps1 = p1 if pk["side"] == "a" else 1 - p1
            ps0 = pk["p"] if pk["side"] == "a" else 1 - pk["p"]
            out[kind] = {"clv": round((1 + pk["w"]) * ps1 - 1, 4), "hit": (None if abs(ps1 - ps0) < 1e-9 else ps1 > ps0),
                         "dp": round(ps1 - ps0, 4), "line": None}
        else:
            ld = _line_dir(kind, pk["L"], L1)
            out[kind] = {"clv": None, "hit": ld == pk["side"], "line": L1}
    return out


def step(data_dir, opts, now=None):
    """เธรด aiauto เรียกทุกรอบ -> จำนวนคู่ที่ถาม AI รอบนี้"""
    import apiodds as AO
    AIA = _AIA()
    now = now or AIA._now()
    with AIA._LOCK:
        d = AIA.load(data_dir)
        d.setdefault("dir", {})
        if track_close(d, now):
            AIA.save(data_dir, d)
    if not (opts or {}).get("api_key"):
        return 0
    ls_ = getattr(AO, "LAST_SNAPS", None) or {}
    at, snaps = ls_.get("at"), ls_.get("snaps") or {}
    if not at or (now - at).total_seconds() / 60 > AID_SNAP_AGE:
        return 0
    todo = [(mid, it) for mid, it in due_items(data_dir, now) if mid not in d["dir"] and mid in snaps]
    todo.sort(key=lambda x: str(x[1].get("ko") or ""))
    done = 0
    for mid, it in todo[:AID_PER_TICK]:
        if AIA._used(d, "dir", now) >= AID_DAY_MAX:
            break
        AIA._bump(d, "dir", now)
        try:
            out = ask(dict(it, mid=mid), snaps[mid], now, opts)
        except (SystemExit, Exception) as e:  # noqa
            out = {"mid": mid, "ko": it.get("ko"), "name": f'{it.get("home", "")} v {it.get("away", "")}', "at": _fmt(now),
                   "picks": {}, "err": f"{type(e).__name__}: {str(e)[:160]}"}
        with AIA._LOCK:
            dd = AIA.load(data_dir)
            dd.setdefault("dir", {})[mid] = out
            dd["day"] = d["day"]
            AIA.save(data_dir, dd)
        done += 1
    with AIA._LOCK:                                      # ล้างของเก่าที่ปิดผลแล้ว (ผลอยู่ใน state แล้ว)
        dd = AIA.load(data_dir)
        lim = _fmt(now - timedelta(days=AID_KEEP_DAYS))
        old = [k for k, v in (dd.get("dir") or {}).items() if (v.get("ko") or "") < lim and v.get("final")]
        if old:
            for k in old:
                dd["dir"].pop(k)
            AIA.save(data_dir, dd)
    return done


# ----------------------------------------------------------------------------- state (ซิงก์ขึ้นชีต) + ผล
def mirror(state, data_dir):
    """ไฟล์ -> state: ที่ยังไม่ปิด state["ai_dir"] (กันถามซ้ำหลังรีบูต) · ปิดแล้ว state["ai_dir_done"] -> True ถ้าเปลี่ยน"""
    AIA = _AIA()
    with AIA._LOCK:
        d = AIA.load(data_dir)
    op = state.setdefault("ai_dir", {})
    done = state.setdefault("ai_dir_done", [])
    have = {x[0] for x in done}
    ch = False
    for mid, e in (d.get("dir") or {}).items():
        if e.get("final"):
            for kind, r in (e.get("res") or {}).items():
                k = f"{mid}|{kind}"
                if k not in have:
                    pk = e["picks"][kind]
                    done.append([k, pk["side"], r.get("clv"), e.get("at"), r.get("hit"), e.get("ko"), str(e.get("name") or "")[:60]])
                    have.add(k)
                    ch = True
            if mid in op:
                op.pop(mid)
                ch = True
        elif mid not in op:
            op[mid] = {"ko": e.get("ko"), "at": e.get("at"), "name": str(e.get("name") or "")[:60],
                       "picks": {k: [v["side"], v["L"], v["w"], v["p"]] for k, v in (e.get("picks") or {}).items()}}
            ch = True
    lim = _fmt(datetime.strptime(q.now_th("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M") - timedelta(days=AID_KEEP_DAYS))
    for mid in [m for m, v in op.items() if (v.get("ko") or "") < lim]:
        op.pop(mid)
        ch = True
    if len(done) > AID_DONE_MAX:
        del done[:len(done) - AID_DONE_MAX]
        ch = True
    return ch


def restore(state, data_dir):
    """หลังรีบูต: คู่ที่ทายแล้วใน state -> ไฟล์ (ไม่ถามซ้ำ · ราคาปิดเก็บต่อจากราคาชุดถัดไป)"""
    op = state.get("ai_dir") or {}
    done_mids = {x[0].split("|")[0] for x in state.get("ai_dir_done") or []}
    if not op and not done_mids:
        return
    AIA = _AIA()
    with AIA._LOCK:
        d = AIA.load(data_dir)
        dr = d.setdefault("dir", {})
        add = 0
        for mid, v in op.items():
            if mid not in dr:
                dr[mid] = {"mid": mid, "ko": v.get("ko"), "at": v.get("at"), "name": v.get("name"), "restored": True,
                           "picks": {k: {"side": x[0], "L": x[1], "w": x[2], "p": x[3]} for k, x in (v.get("picks") or {}).items()}}
                add += 1
        for mid in done_mids:
            if mid not in dr:
                dr[mid] = {"mid": mid, "final": True, "restored": True, "picks": {}}
                add += 1
        if add:
            AIA.save(data_dir, d)


def _grp(xs):
    n = len(xs)
    mean = sum(xs) / n if n else None
    sd = _st.pstdev(xs) if n > 1 else None
    z = mean / (sd / math.sqrt(n)) if n > 1 and sd else None
    if n < AID_NEED:
        status, verdict = "wait", f"รอข้อมูล: {n}/{AID_NEED} ไม้"
    elif mean is not None and mean >= AID_CLV and z is not None and z >= AID_Z:
        status, verdict = "pass", "ผ่าน"
    else:
        status, verdict = "fail", "ไม่ผ่าน"
    return {"n": n, "mean": mean, "z": z, "status": status, "verdict": verdict}


def stats(state):
    """-> {"all": ผลตามเกณฑ์, "hdp"/"ou": แยกตลาด (ดูประกอบ), "hit": (ถูก, ทั้งหมด), "line": เรตเปลี่ยน, "noclose", "open"}"""
    done = [x for x in state.get("ai_dir_done") or [] if (x[5] or "") >= AID_FROM]
    out = {"all": _grp([float(x[2]) for x in done if x[2] is not None])}
    for kind in KINDS:
        out[kind] = _grp([float(x[2]) for x in done if x[2] is not None and x[0].endswith("|" + kind)])
    hs = [x[4] for x in done if x[4] is not None]
    out["hit"] = (sum(1 for h in hs if h), len(hs))
    out["noclose"] = sum(1 for x in done if x[2] is None and x[4] is None)
    out["line"] = sum(1 for x in done if x[2] is None and x[4] is not None)
    out["open"] = len(state.get("ai_dir") or {})
    return out

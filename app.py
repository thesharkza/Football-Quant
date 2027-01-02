# -*- coding: utf-8 -*-
"""Football Quant V5.9 — หน้าเว็บ Streamlit (ใช้ engine จาก football_quant_v58.py)"""
from pmark import pm as _pm
import hmac
import html as _html
import json
import os
import tempfile
import time

import streamlit as st

st.set_page_config(page_title="Football Quant", page_icon="⚽", layout="centered",
                   initial_sidebar_state="collapsed")

# ---- หน้าตรวจสอบระบบ: เปิดด้วยการเติม ?diag=1 ท้ายลิงก์ (ไม่แสดงข้อมูลลับ) ----
if st.query_params.get("diag") == "1":
    import platform
    st.write("✓ เซิร์ฟเวอร์ Streamlit ทำงาน และส่งหน้านี้ถึงเบราว์เซอร์ได้")
    st.write(f"Streamlit {st.__version__} · Python {platform.python_version()}")
    try:
        import football_quant_v58 as _q
        st.write(f"✓ โหลดตัวคำนวณได้ (Rule {len(_q.RULES)} ข้อ)")
    except Exception as _e:  # noqa
        st.write(f"✕ โหลดตัวคำนวณไม่ได้: {str(_e)[:200]}")
    st.write("ถ้าเห็นหน้านี้ แสดงว่าปัญหาอยู่ที่ส่วนหน้าตา/การแสดงผลของแอปหลัก ไม่ใช่เซิร์ฟเวอร์หรือเครือข่าย")
    st.stop()



def _fresh_code():
    """เซิร์ฟเวอร์ดึงโค้ดใหม่ (หลัง merge) แต่ยังจำโมดูลรุ่นเก่าในหน่วยความจำ -> app.py ใหม่เรียกฟังก์ชันที่โมดูลเก่าไม่มี
    (AttributeError) · โหลดใหม่เฉพาะไฟล์ที่แก้หลังเวลาที่โมดูลถูกโหลด · งานเบื้องหลัง/การล็อกอินคงอยู่ (globals().get)"""
    import importlib
    import sys
    for nm in ("football_quant_v58", "theme", "blend", "fadefav", "pricestate", "lab", "clvgroup", "health",
               "dashboard", "backtest", "access", "mix2", "outlier", "flowsrc", "fhalf", "dpick", "rank", "regime", "verdict", "review", "askai", "livescore", "apiodds", "apiscan", "apiteam", "apimove", "apipar", "apihist", "apiresult", "apiflow", "apitrend", "shadow", "telebot", "autosettle", "afb", "apisharp", "apivalue", "greenflow", "apiauto", "aiauto", "teammap", "daily", "weekly", "aidir", "gate", "story", "story_pages"):
        m_ = sys.modules.get(nm)
        try:
            if m_ is not None and os.path.getmtime(m_.__file__) > getattr(m_, "_LOADED_AT", 0):
                importlib.reload(m_)
        except Exception:  # noqa
            pass


_fresh_code()
import football_quant_v58 as q
import dashboard as d
import theme as _theme
import backtest as bt
import access
import story as STORY
import story_pages as SP

DATA_DIR = os.environ.get("QUANT_DATA_DIR", "quant_data")
_PAGE = {}                                          # รีเซ็ตทุกครั้งที่รันหน้าใหม่ (สคริปต์รันใหม่ทั้งไฟล์)


def page_store():
    """Store เดียวต่อการรันหน้า: อ่านไฟล์ประวัติครั้งเดียวแทนหลายครั้ง (ไฟล์ใหญ่ขึ้นเรื่อยๆ)
    หน้าต่างใส่ผล และงานวิเคราะห์เบื้องหลัง ยังสร้าง Store ของตัวเอง (ข้อมูลล่าสุด ไม่เขียนทับกัน)"""
    if "s" not in _PAGE:
        _PAGE["stamp"] = _file_stamp()
        _PAGE["s"] = q.Store(DATA_DIR)
    return _PAGE["s"]


def _file_stamp():
    """ลายเซ็นไฟล์ข้อมูล (เวลาแก้ไข + ขนาด) ของ history.json / state.json"""
    out = []
    for fn in ("history.json", "state.json"):
        try:
            s_ = os.stat(os.path.join(DATA_DIR, fn))
            out.append((s_.st_mtime_ns, s_.st_size))
        except OSError:
            out.append(None)
    return tuple(out)


def dlg_store():
    """Store สำหรับหน้าต่างใส่ผล (23 ธ.ค. 2026 แตะการ์ดช้า): ใช้ Store ของหน้านี้ซ้ำถ้าไฟล์ยังไม่เปลี่ยนตั้งแต่อ่าน
    (เดิมอ่าน history.json ~30 MB ใหม่ทุกครั้งที่หน้าต่างรัน) · ไฟล์เปลี่ยน (บันทึกจากที่อื่น/เธรดเบื้องหลัง) -> อ่านใหม่"""
    if "s" in _PAGE and _PAGE.get("stamp") == _file_stamp():
        return _PAGE["s"]
    _PAGE["stamp"] = _file_stamp()
    _PAGE["s"] = q.Store(DATA_DIR)
    return _PAGE["s"]

CSS = """
<style>
html, body, [class*="css"], .stMarkdown, button, input, textarea { font-family: -apple-system, BlinkMacSystemFont, 'Sukhumvit Set', 'Thonburi', 'Noto Sans Thai', 'Segoe UI', Tahoma, sans-serif !important; }
.stApp { background: radial-gradient(900px 420px at 12% -8%, rgba(45,212,191,.14), transparent 60%),
                     radial-gradient(800px 380px at 100% 0%, rgba(139,147,248,.13), transparent 55%),
                     linear-gradient(180deg, #0b0f15 0%, #0b0f15 100%); }
header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"],
.stDeployButton { display: none !important; visibility: hidden !important; }
.block-container { padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1040px; }
h1, h2, h3 { letter-spacing: -.01em; }

.hero { display:flex; align-items:center; gap:14px; margin: 4px 0 18px; }
.hero .logo { width:46px; height:46px; border-radius:14px; display:flex; align-items:center; justify-content:center;
  font-size:24px; background: linear-gradient(135deg,#2dd4bf,#8b93f8); box-shadow: 0 8px 24px rgba(45,212,191,.35); }
.hero .t { font-size:1.45rem; font-weight:700; line-height:1.1; }
.hero .s { color:#a9b4c4; font-size:.86rem; margin-top:2px; }
.pill { display:inline-block; padding:2px 10px; border-radius:99px; font-size:.72rem; font-weight:600;
  background:rgba(45,212,191,.16); color:#2dd4bf; border:1px solid rgba(45,212,191,.3); margin-left:8px; vertical-align:middle; }

.card { background: rgba(255,255,255,.045); border:1px solid rgba(255,255,255,.09); border-radius:18px;
  padding:16px 18px; margin: 12px 0; backdrop-filter: blur(6px); }
.card h4 { margin:0 0 10px; font-size:.82rem; font-weight:600; color:#a9b4c4; letter-spacing:.06em; text-transform:uppercase; }
.muted { color:#a9b4c4; font-size:.84rem; }

.match { text-align:center; }
.match .lg { color:#a9b4c4; font-size:.8rem; margin-bottom:10px; }
.teams { display:flex; align-items:flex-start; justify-content:space-between; gap:8px; }
.team { flex:1; min-width:0; }
.team .nm { font-size:1.15rem; font-weight:700; margin:4px 0 2px; }
.team .tg { font-size:.74rem; color:#a9b4c4; }
.team .rk { display:inline-block; font-size:.74rem; padding:1px 9px; border-radius:99px; background:rgba(255,255,255,.08); color:#a9b4c4; }
.vs { align-self:center; font-weight:700; color:#7f8ba0; font-size:.9rem; padding:0 6px; }
.fc { display:inline-flex; width:22px; height:22px; border-radius:50%; align-items:center; justify-content:center;
  font-size:.68rem; font-weight:700; margin:6px 2px 0; color:#0b0f15; }
.fc.w { background:#3ddc97; } .fc.d { background:#f5b942; } .fc.l { background:#ff6b6b; }

.pick { position:relative; overflow:hidden; border-radius:22px; padding:22px 24px; margin:14px 0;
  background: linear-gradient(135deg, #2dd4bf 0%, #2dd4bf 55%, #2dd4bf 120%); color:#042f2b;
  box-shadow: 0 18px 50px rgba(45,212,191,.28); }
.pick.low { background: linear-gradient(135deg, #3b4560 0%, #56627f 60%, #6b7aa0 120%); color:#e9eef5; box-shadow: 0 18px 50px rgba(80,95,130,.3); }
.pick .top { display:flex; justify-content:space-between; align-items:center; }
.pick .badge { font-size:.74rem; font-weight:600; letter-spacing:.08em; text-transform:uppercase; opacity:.85; }
.pick .tier { font-size:.74rem; font-weight:700; padding:3px 11px; border-radius:99px; background:rgba(4,47,43,.16); }
.pick.low .tier { background:rgba(255,255,255,.16); }
.pick .lb { font-size:1.75rem; font-weight:700; line-height:1.2; margin:10px 0 4px; }
.pick .sub { font-size:.86rem; opacity:.85; }
.bar { height:8px; border-radius:99px; background:rgba(4,47,43,.2); margin:12px 0 4px; overflow:hidden; }
.bar > div { height:100%; border-radius:99px; background:#042f2b; }
.pick.low .bar { background:rgba(255,255,255,.2); } .pick.low .bar > div { background:#fff; }
.flags { margin-top:10px; display:flex; flex-wrap:wrap; gap:6px; }
.flag { font-size:.74rem; padding:3px 10px; border-radius:99px; background:rgba(4,47,43,.18); }
.pick.low .flag { background:rgba(255,255,255,.14); }

.grid3 { display:grid; grid-template-columns:repeat(3,1fr); gap:10px; }
.tile { background:rgba(255,255,255,.05); border-radius:14px; padding:12px 8px; text-align:center; }
.tile .k { font-size:.72rem; color:#a9b4c4; } .tile .v { font-size:1.25rem; font-weight:700; margin:2px 0; } .tile .p { font-size:.74rem; color:#2dd4bf; }
.row { display:flex; justify-content:space-between; align-items:center; padding:7px 0; border-bottom:1px solid rgba(255,255,255,.06); font-size:.92rem; }
.row:last-child { border-bottom:none; } .row .l { color:#9fb2cf; } .row .r { font-weight:600; text-align:right; }
.up { color:#3ddc97; } .down { color:#ff6b6b; } .flat { color:#a9b4c4; }

.sig { padding:10px 0; border-bottom:1px solid rgba(255,255,255,.06); }
.sig:last-child { border-bottom:none; }
.sig .h { display:flex; justify-content:space-between; gap:10px; font-size:.9rem; font-weight:600; }
.sig .h .m { color:#2dd4bf; font-weight:500; font-size:.82rem; }
.sig .b { height:5px; border-radius:99px; background:rgba(255,255,255,.08); margin:7px 0 5px; overflow:hidden; }
.sig .b > div { height:100%; background:linear-gradient(90deg,#2dd4bf,#2dd4bf); border-radius:99px; }
.sig .n { font-size:.8rem; color:#a9b4c4; line-height:1.45; }

.chips { display:flex; flex-wrap:wrap; gap:7px; }
.chip { font-size:.8rem; padding:4px 12px; border-radius:99px; background:rgba(139,147,248,.16); color:#8b93f8; border:1px solid rgba(139,147,248,.25); }
.chip.ok { background:rgba(61,220,151,.14); color:#3ddc97; border-color:rgba(61,220,151,.3); }
.chip.bad { background:rgba(255,107,107,.14); color:#ff6b6b; border-color:rgba(255,107,107,.3); }
.chip.off { background:rgba(255,255,255,.05); color:#a9b4c4; border-color:rgba(255,255,255,.08); }
ul.ev { margin:10px 0 0; padding-left:18px; color:#a9b4c4; font-size:.86rem; line-height:1.6; }

.stat { background:rgba(255,255,255,.05); border:1px solid rgba(255,255,255,.08); border-radius:16px; padding:14px 10px; text-align:center; }
.stat .v { font-size:1.45rem; font-weight:700; } .stat .k { font-size:.74rem; color:#a9b4c4; }
.res { border-radius:16px; padding:14px 18px; margin:12px 0; font-weight:600; }
.res.win { background:rgba(61,220,151,.14); border:1px solid rgba(61,220,151,.35); color:#3ddc97; }
.res.lose { background:rgba(255,107,107,.13); border:1px solid rgba(255,107,107,.35); color:#ff6b6b; }
.res.push { background:rgba(245,185,66,.12); border:1px solid rgba(245,185,66,.3); color:#f5b942; }
.hist { display:flex; justify-content:space-between; gap:10px; padding:9px 0; border-bottom:1px solid rgba(255,255,255,.06); font-size:.88rem; }
.hist:last-child { border-bottom:none; } .hist .a { min-width:0; } .hist .a small { color:#a9b4c4; display:block; }

.stButton > button { width:100%; border-radius:14px; font-weight:600; padding:.65rem 1rem; border:1px solid rgba(255,255,255,.12); }
.stButton > button[kind="primary"] { background:linear-gradient(135deg,#2dd4bf,#8b93f8); border:none; color:#fff;
  box-shadow:0 10px 28px rgba(45,212,191,.28); }
.stButton > button[kind="primary"]:hover { filter:brightness(1.08); }
.stButton > button:disabled { opacity:.42; box-shadow:none !important; cursor:not-allowed; filter:none !important; }
[data-testid="stFileUploader"] section { border:1.5px dashed rgba(45,212,191,.4); border-radius:16px; background:rgba(255,255,255,.03); }
.stTabs [data-baseweb="tab-list"] { gap:6px; border-bottom:none; }
.stTabs [data-baseweb="tab"] { border-radius:12px; padding:8px 14px; background:rgba(255,255,255,.04); }
.stTabs [aria-selected="true"] { background:rgba(45,212,191,.18) !important; }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display:none; }
@media (max-width: 640px) {                     /* มือถือ: ให้แท็บทั้งหมดพอดีจอ ไม่ต้องเลื่อน (12 ธ.ค. 2026) */
  .stTabs [role="tablist"] { gap:2px !important; column-gap:2px !important; }
  .stTabs [role="tab"] { padding-left:5px !important; padding-right:5px !important; }
  .stTabs [role="tab"] p { font-size:.86rem !important; }
}
[data-testid="stExpander"] { border:1px solid rgba(255,255,255,.08); border-radius:14px; background:rgba(255,255,255,.03); }
.tbl { overflow-x:auto; } .tbl table { width:100%; border-collapse:collapse; font-size:.82rem; }
.tbl th { text-align:left; color:#a9b4c4; font-weight:600; padding:6px 8px; border-bottom:1px solid rgba(255,255,255,.12); }
.tbl td { padding:6px 8px; border-bottom:1px solid rgba(255,255,255,.06); }
@media (max-width: 640px) { .pick .lb { font-size:1.4rem; } .grid3 { gap:6px; } .team .nm { font-size:1rem; } }
</style>
"""
CSS = CSS.replace("</style>", d.CSS + bt.CSS + STORY.RUNTIME_CSS.replace(":host { display:block; }", "") + "</style>")
CSS = CSS.replace("<style>", "<style>" + _theme.FONT_IMPORT, 1).replace("</style>", _theme.APP_CSS + "</style>")   # design system V2
if st.query_params.get("plain") != "1":      # ?plain=1 = ปิดการตกแต่ง CSS (ไว้ทดสอบ)
    st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------- เครื่องมือช่วย
def esc(x):
    return _html.escape(str(x))


def secret(name):
    try:
        v = st.secrets[name]
    except Exception:
        v = os.environ.get(name)
    if v is None:
        return None
    v = str(v).strip().strip('"').strip("'").strip()
    return v or None


for _k in ("SHEETS_URL", "SHEETS_TOKEN", "GITHUB_TOKEN", "GIST_ID"):          # ส่งค่าจาก Secrets ให้ตัวซิงก์ข้อมูล
    _v = secret(_k)
    if _v:
        os.environ[_k] = _v


def show(html_str, key, on_act=False):
    """แสดงหน้าเรื่องเล่า (มีแอนิเมชัน/กราฟโต้ตอบ) · ถ้าเบราว์เซอร์/เวอร์ชันไม่รองรับ จะแสดงแบบนิ่งแทน"""
    try:
        return STORY.mount(html_str, key=key, on_act=on_act)
    except Exception:  # noqa
        st.markdown(html_str, unsafe_allow_html=True)
        return None


def cloud_warn():
    rs = q.REMOTE_STATE
    if rs.get("enabled") and rs.get("ok") is False:
        st.warning(f"บันทึกในเครื่องแล้ว แต่ซิงก์ขึ้นคลาวด์ไม่สำเร็จ: {rs.get('error')}")


def card(title, body):
    st.markdown(f'<div class="card"><h4>{esc(title)}</h4>{body}</div>', unsafe_allow_html=True)


def html_table(headers, rows):
    th = "".join(f"<th>{esc(h)}</th>" for h in headers)
    tr = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tbl"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def chips_html(items):
    return '<div class="chips">' + "".join(f'<span class="chip {c}">{esc(t)}</span>' for t, c in items) + "</div>"


def form_chips(seq):
    cls = {"W": "w", "D": "d", "L": "l"}
    return "".join(f'<span class="fc {cls.get(c, "d")}">{esc(c)}</span>' for c in str(seq or "").upper())


def market_th(mk, f):
    return {"HDP_HOME": f"แฮนดิแคป {f['home']}", "HDP_AWAY": f"แฮนดิแคป {f['away']}", "OU_OVER": "สูง (Over)",
            "OU_UNDER": "ต่ำ (Under)", "X12_HOME": f"1X2 {f['home']} ชนะ", "X12_AWAY": f"1X2 {f['away']} ชนะ"}.get(mk, mk)


def arrow(v, eps=1e-9):
    return ("up", "▲") if v > eps else (("down", "▼") if v < -eps else ("flat", "■"))


CTX_LABELS = [("derby", "ดาร์บี้"), ("high_scoring_league", "ลีกประตูเยอะ"), ("high_draw_league", "ลีกเสมอสูง"),
              ("high_volatility", "ลีกผันผวนสูง"), ("cup_group_stage", "ถ้วยรอบแบ่งกลุ่ม"), ("knockout", "น็อคเอาต์"),
              ("continental_cup", "ถ้วยทวีป"), ("late_goal_tendency", "ยิงท้ายเกมสูง"),
              ("women_or_regional", "ฟุตบอลหญิง/ลีกรอง"), ("asian_cup", "ถ้วยเอเชีย")]
TYPE_TH = {"league": "ลีก", "cup": "ถ้วย", "playoff": "เพลย์ออฟ"}


# ---------------------------------------------------------------- รหัสผ่าน + หมดเวลาเมื่อไม่ได้ใช้งาน
_pw = secret("APP_PASSWORD")
# 21 ธ.ค. 2026 เจ้าของสั่ง: อยู่ในระบบตลอดจนกว่าจะกดออกจากระบบหรือหลุดเอง (ให้แอปเปิดค้างไว้ดึงข้อมูลได้)
# -> ไม่มีหมดเวลาเมื่อไม่ได้ใช้งาน (IDLE_SEC = None) · ใช้หมดเวลาแบบเดิมได้โดยตั้ง Secrets IDLE_LOGOUT_MINUTES (นาที)
try:
    IDLE_SEC = 60 * int(secret("IDLE_LOGOUT_MINUTES")) if secret("IDLE_LOGOUT_MINUTES") else None
    if IDLE_SEC is not None and IDLE_SEC <= 0:
        IDLE_SEC = None
except ValueError:
    IDLE_SEC = None


def _clear_token_param():
    if "s" in st.query_params:
        del st.query_params["s"]


def _auth_configured():
    try:
        return "auth" in st.secrets and bool(st.secrets["auth"].get("client_id"))
    except Exception:  # noqa
        return False


AUTH_ON = _auth_configured()
if not getattr(q, "_GEM_PAUSE_LOADED", False):      # ⏸️ พัก AI (24 ธ.ค. 2026): อ่านสวิตช์จาก state ครั้งเดียวต่อเซิร์ฟเวอร์ (ไม่มี = พักไว้)
    try:
        _sp = os.path.join(DATA_DIR, "state.json")
        _sj = q._json_read(_sp) if os.path.exists(_sp) else {}
        q.GEM_PAUSED = bool(_sj.get("ai_pause", True))
        q.GEM_OFF = set(_sj.get("gem_off") or [])
        q._GEM_PAUSE_LOADED = True
    except Exception:  # noqa
        pass
class LoadPop:
    """หน้าต่างเด้งบอกว่ากำลังโหลดอะไร (25 ธ.ค. 2026 เจ้าของขอ: ให้รู้ว่าโปรแกรมทำอะไรอยู่ จะได้รอจนเสร็จ ไม่กดซ้ำ/เปลี่ยนหน้า)
    ทับทั้งจอ (กดข้างหลังไม่ได้ · ซ่อนเองถ้าค้างขั้นเดียวเกิน 5 นาที เช่นหน้าเกิด error) · แสดงทุกขั้น ✅ เสร็จ (วินาที) / ⏳ กำลังทำ / ▫️ รอ · ปิดด้วย done()"""
    CSS = ("<style>.fq-pop{position:fixed;inset:0;z-index:999999;background:rgba(5,8,14,.72);display:flex;align-items:center;"
           "justify-content:center;animation:fqhide 0s 300s forwards}@keyframes fqhide{to{visibility:hidden;opacity:0}}.fq-card{background:#121823;border:1px solid #2a3446;border-radius:14px;padding:22px 26px;"
           "width:min(92vw,440px);box-shadow:0 10px 40px rgba(0,0,0,.5);color:#e6edf3;font-size:15px;line-height:1.55}"
           ".fq-h{display:flex;align-items:center;justify-content:flex-start;gap:12px;font-weight:700;font-size:17px;margin-bottom:12px}"
           ".fq-sp{width:22px;height:22px;border:3px solid #2a3446;border-top-color:#2dd4bf;border-radius:50%;"
           "animation:fqspin .8s linear infinite;flex:none}@keyframes fqspin{to{transform:rotate(360deg)}}"
           ".fq-s{margin:3px 0}.fq-now{color:#2dd4bf;font-weight:600}.fq-wait{color:#6b7686}.fq-done{color:#9aa7b4}"
           ".fq-f{margin-top:14px;padding-top:10px;border-top:1px solid #2a3446;color:#f6c177;font-size:13px}</style>")

    def __init__(self, steps, title="⏳ กำลังเตรียมแอป"):
        self.steps, self.title, self.i, self.t0, self.took = list(steps), title, -1, time.time(), []
        self.ph = st.empty()

    def step(self, i):
        now = time.time()
        while len(self.took) < min(i, len(self.steps)):
            self.took.append(now - self.t0)
            self.t0 = now
        self.t0, self.i = now, i
        rows = []
        for k, name in enumerate(self.steps):
            if k < i:
                rows.append(f'<div class="fq-s fq-done">✅ {name} <small>({self.took[k]:.0f} วิ)</small></div>')
            elif k == i:
                rows.append(f'<div class="fq-s fq-now">⏳ {name} ...</div>')
            else:
                rows.append(f'<div class="fq-s fq-wait">▫️ {name}</div>')
        self.ph.markdown(self.CSS + f'<div class="fq-pop"><div class="fq-card"><div class="fq-h"><div class="fq-sp"></div>{self.title}</div>'
                         + "".join(rows) + '<div class="fq-f">กรุณารอจนเสร็จ · ไม่ต้องกดซ้ำหรือเปลี่ยนหน้า<br>'
                         "ครั้งแรกหลังอัปเดตหรือรีบูตอาจใช้เวลา 1-3 นาที</div></div></div>", unsafe_allow_html=True)

    def done(self):
        self.ph.empty()


try:                                                # 🤖 บอทเบื้องหลัง (22 ธ.ค. 2026): เริ่มเธรดตั้งแต่หน้าแรก (รวมหน้าล็อกอิน) หลังเซิร์ฟเวอร์รีบูต
    import telebot as _TB                           # ไม่ต้องรอ admin เปิดหน้า · Telegram token/chat จาก Secrets (หน่วยความจำเท่านั้น)
    _TB.set_conf(secret("TELEGRAM_BOT_TOKEN"), secret("TELEGRAM_CHAT_ID"))
    try:
        import weekly as _WK0
        _WK0.set_mail(secret("SMTP_USER"), secret("SMTP_PASSWORD"), secret("REPORT_EMAIL_TO"), secret("SMTP_HOST"), secret("SMTP_PORT"))
    except Exception:  # noqa
        pass
    import apiodds as _AO0
    import livescore as _LS0
    _k0 = [k for k in (secret(n) for n in _LS0.KEY_NAMES) if k]
    if _k0:
        _LS0.set_keys(_k0)
    if not os.path.exists(os.path.join(DATA_DIR, "state.json")):
        _boot0 = LoadPop(["ดึงข้อมูลจาก Google Sheets (เซิร์ฟเวอร์เพิ่งรีบูต)"])   # ดึงจากชีตก่อน (กันเธรดกับหน้าเว็บดึงชนกัน)
        _boot0.step(0)
        try:
            q.Store(DATA_DIR)
        finally:
            _boot0.done()
    _AO0.ensure(DATA_DIR, _k0[0] if _k0 else None)   # ราคา API-Football ไม่ต้องมี key iSports
except Exception:  # noqa
    pass


def _boot_bg(k0):
    """24 ธ.ค. 2026 เจ้าของขอให้รันเบื้องหลังได้ตลอดโดยไม่ต้องเข้าแอป (หุ่นยนต์ GitHub Actions เปิดหน้าแรกเป็นระยะ):
    เริ่มเธรด API-Football / ⚡ วิเคราะห์อัตโนมัติ / 🤖 งาน AI เบื้องหลัง ตั้งแต่หน้าล็อกอิน ด้วยค่าที่บันทึกใน state (ชื่อโมเดล สวิตช์ ลีก)
    · ทำเฉพาะตอนเธรดยังไม่ทำงาน (หลังรีบูต) · หน้าแอดมินยังส่งค่าล่าสุดให้เธรดทุกครั้งที่โหลดเหมือนเดิม"""
    import threading as _th
    import afb as _AFBb
    import apiauto as _AAb
    import aiauto as _AIAb
    afk = secret("APIFOOTBALL_KEY")
    _AFBb.ensure(DATA_DIR, afk)
    alive = {t.name for t in _th.enumerate() if t.is_alive()}
    need_aa = f"{_AAb._THREAD_NAME}-{_AAb.AA_VER}" not in alive
    need_ai = f"{_AIAb._THREAD_NAME}-{_AIAb.AIA_VER}" not in alive
    if not (need_aa or need_ai):
        return
    import askai as _Ab
    import weekly as _Wb
    import re as _re
    s0 = q.Store(DATA_DIR)
    stt = s0.state
    mods = stt.get("models") or {}
    md = lambda k, d: (str(mods.get(k) or "").strip() or d)
    m_ai = md("opt_model_ai", _Ab.MODEL_AI)
    opts = {"api_key": q.get_api_key(secret), "model_ctx": md("opt_model_ctx", q.MODEL_CONTEXT),
            "model_ai": _Ab.MODEL_AI if m_ai == "gemini-4-neon" else m_ai, "model_sum": md("opt_model_sum", _Wb.MODEL_SUM),
            "team_news": bool(s0.params.get("team_news_enabled", False))}
    kw = lambda t: [w.strip().lower() for w in _re.split(r"[,\n]", str(t or "")) if w.strip()]
    if need_aa:
        aa_on, leg = stt.get("aa_auto", True) is not False, bool(stt.get("legacy_ui"))
        if card_off(stt):                              # ✂️ ปิดโหมดการ์ด: ไม่เริ่มคิววิเคราะห์
            aa_on = leg = False
        _AAb.set_paused(DATA_DIR, not (leg or aa_on))
        _AAb.restore(stt, DATA_DIR)
        if leg or aa_on:
            _AAb.ensure(DATA_DIR, k0, opts, {"on": aa_on, "keys": list(_AAb.hist_keys(s0.history)),
                                            "add": kw(stt.get("aa_lg_add")), "block": kw(stt.get("aa_lg_block"))})
    if need_ai:
        _AIAb.restore(stt, DATA_DIR)
        try:
            import teammap as _TMb
            _TMb.restore(stt, DATA_DIR)
        except Exception:  # noqa
            pass
        _AIAb.ensure(DATA_DIR, k0, opts, on=stt.get("ai_auto", True), af_key=afk)


try:
    _boot_bg(_k0[0] if _k0 else None)
except Exception:  # noqa
    pass
ADMINS = access.admin_emails(secret)
ROLE, EMAIL = "admin", None
_GKEY = None


def _hero(sub):
    st.markdown('<div class="hero"><div class="logo">FQ</div><div><div class="t">Football Quant</div>'
                f'<div class="s">{esc(sub)}</div></div></div>', unsafe_allow_html=True)


if AUTH_ON:
    # ---- ล็อกอินด้วย Google + สิทธิ์ 3 ระดับ (Admin / User / Local) ----
    if not st.user.is_logged_in:
        _hero("เข้าสู่ระบบด้วยบัญชี Google ที่ได้รับเชิญ")
        if st.session_state.pop("idle_out", False) and IDLE_SEC:
            st.info(f"หมดเวลาเพราะไม่ได้ใช้งานเกิน {IDLE_SEC // 60} นาที กรุณาเข้าสู่ระบบใหม่")
        st.button("เข้าสู่ระบบด้วย Google", type="primary", on_click=st.login)
        st.stop()
    EMAIL = access.norm(st.user.get("email"))
    ROLE = access.role_of(EMAIL, ADMINS, access.load(DATA_DIR))
    if ROLE is None:
        _hero("บัญชีนี้ยังไม่ได้รับเชิญ")
        st.warning(f"อีเมล {EMAIL or '(ไม่ทราบ)'} ยังไม่ได้รับเชิญให้ใช้งาน · ส่งอีเมลนี้ให้ผู้ดูแลระบบเพื่อขอสิทธิ์")
        st.button("ออกจากระบบ", on_click=st.logout)
        st.stop()
    _GKEY = "g:" + EMAIL
    if _GKEY in q.SESSIONS and not q.session_touch(_GKEY, IDLE_SEC):
        st.session_state["idle_out"] = True       # หมดเวลา -> ออกจากระบบ ต้องล็อกอินใหม่
        st.logout()
        st.stop()
    q.SESSIONS[_GKEY] = time.time()
elif _pw:
    def _login_key():
        """นับการใส่รหัสผิดแยกตาม IP (ฝั่งเซิร์ฟเวอร์ รีโหลดหน้าก็ไม่รีเซ็ต) · ไม่ทราบ IP = นับรวม"""
        try:
            ip = st.context.ip_address
        except Exception:  # noqa
            ip = None
        return "ip:" + (ip if isinstance(ip, str) and ip else "unknown")

    def _try_password(key):
        """ตรวจรหัสผ่านครั้งเดียวต่อการกด Enter (on_change) แล้วล้างช่อง"""
        v = str(st.session_state.get("pw_in") or "")
        st.session_state["pw_in"] = ""
        if not v or q.login_locked(key):
            return
        if hmac.compare_digest(v, str(_pw)):
            q.login_ok(key)
            st.session_state["tok"] = q.session_new()      # ส่วนบนของสคริปต์จะใส่ ?s= ให้เองในรอบถัดไป
        else:
            st.session_state["pw_left"] = q.login_fail(key)

    # โทเค็นอยู่ในลิงก์ (?s=...) จึงรอดเมื่อมือถือพับแอป/เชื่อมต่อใหม่ แต่หมดอายุทันทีเมื่อเว้นว่างเกินเวลา
    _tok = st.session_state.get("tok") or st.query_params.get("s")
    if _tok and q.session_touch(_tok, IDLE_SEC):
        st.session_state["tok"] = _tok
        if st.query_params.get("s") != _tok:
            st.query_params["s"] = _tok
    else:
        st.session_state.pop("tok", None)
        _clear_token_param()
        st.markdown('<div class="hero"><div class="logo">FQ</div><div><div class="t">Football Quant</div>'
                    '<div class="s">กรุณาใส่รหัสผ่านเพื่อเข้าใช้งาน</div></div></div>', unsafe_allow_html=True)
        if _tok:
            st.info(f"หมดเวลาเพราะไม่ได้ใช้งานเกิน {IDLE_SEC // 60} นาที กรุณาใส่รหัสผ่านใหม่" if IDLE_SEC
                    else "หลุดจากระบบ (เซิร์ฟเวอร์เริ่มใหม่หรือลงชื่อออกแล้ว) กรุณาใส่รหัสผ่านใหม่")
        _lk = _login_key()
        _wait = q.login_locked(_lk)
        if _wait:
            st.session_state.pop("pw_left", None)
            st.error(f"ใส่รหัสผ่านผิดครบ {q.LOGIN_MAX_FAILS} ครั้ง · ลองใหม่ได้ในอีก {(_wait + 59) // 60} นาที")
            st.stop()
        st.text_input("รหัสผ่าน", type="password", label_visibility="collapsed", placeholder="รหัสผ่าน",
                      key="pw_in", on_change=_try_password, args=(_lk,))
        _left = st.session_state.pop("pw_left", None)
        if _left:
            st.error(f"รหัสผ่านไม่ถูกต้อง · ใส่ผิดได้อีก {_left} ครั้ง")
        st.stop()


@st.fragment(run_every=60)
def keep_alive():
    """ไม่มีหมดเวลา (IDLE_SEC None): รันเบาๆ ทุก 60 วินาทีให้หน้าเว็บที่เปิดค้างยังเชื่อมต่อกับเซิร์ฟเวอร์ (แอปไม่หลับ)"""
    try:
        q.session_touch(_GKEY if AUTH_ON else st.session_state.get("tok"), IDLE_SEC)
    except Exception:  # noqa
        pass


@st.fragment(run_every=15)
def idle_guard():
    """ตรวจเบื้องหลังทุก 15 วินาที: ถ้าเกินเวลาไม่ได้ใช้งาน ให้กลับหน้าเข้าสู่ระบบทันที (ไม่ต่ออายุเอง)"""
    if not q.session_alive(_GKEY if AUTH_ON else st.session_state.get("tok"), IDLE_SEC):
        st.rerun()


st.markdown('<div class="hero"><div class="logo">FQ</div><div><div class="t">Football Quant'
            '<span class="pill">V5.9</span></div><div class="s">วิเคราะห์ราคาบอลอัตโนมัติ · ฟันธงเดี่ยว · เรียนรู้จากผลจริง</div></div></div>',
            unsafe_allow_html=True)
ss = st.session_state
IS_ADMIN = ROLE == "admin"
if not AUTH_ON and not _pw:
    st.warning("! ยังไม่ได้ตั้งค่าการเข้าสู่ระบบ (ไม่มี [auth] และไม่มี APP_PASSWORD ใน Secrets) — ทุกคนที่มีลิงก์เข้าใช้ได้เต็มสิทธิ์ Admin "
               "รวมถึงใช้ API key ของคุณ ถ้าแอปนี้เปิดสาธารณะ ให้ตั้งค่าใน Secrets ทันที")
if AUTH_ON:
    idle_guard() if IDLE_SEC else keep_alive()
    _acc = access.load(DATA_DIR)
    _rem = access.remaining(EMAIL, ROLE, _acc)
    _quota = "ไม่จำกัด" if _rem is None else f"เหลือ {_rem}/{access.limit_of(ROLE, _acc)} ครั้งวันนี้"
    _c1, _c2 = st.columns([5, 1])
    _c1.markdown(f'<div class="chips"><span class="chip">{esc(EMAIL)}</span><span class="chip ok">{access.ROLE_TH[ROLE]}</span>'
                 f'<span class="chip">{esc(_quota)}</span></div>', unsafe_allow_html=True)
    if _c2.button("ออกจากระบบ", key="logout"):
        q.session_revoke(_GKEY)
        st.logout()
elif _pw:
    idle_guard() if IDLE_SEC else keep_alive()
    _c1, _c2 = st.columns([5, 1])
    if _c2.button("ออกจากระบบ", key="logout"):
        q.session_revoke(ss.get("tok"))
        ss.pop("tok", None)
        _clear_token_param()
        st.rerun()


# ---------------------------------------------------------------- ตัวประมวลผลหลัก
MODEL_KEYS = ("opt_model", "opt_model_ctx", "opt_model_clv", "opt_model_ai", "opt_model_sum")
OLD_AI_NEON = "gemini-4-neon"   # 23 ธ.ค. 2026: ช่อง 🤖 กลับไปใช้รุ่นเดิม · neon ย้ายไปช่องวิเคราะห์สรุปผล


def _model_saved(k, default):
    """ชื่อโมเดลที่บันทึกถาวร (state["models"] · ซิงก์ชีต) > ค่าเริ่มต้นในโค้ด (22 ธ.ค. 2026 เจ้าของขอ)"""
    try:
        v = ((page_store().state.get("models") or {}).get(k) or "").strip()
    except Exception:  # noqa
        v = ""
    return v or default


def _model_save(k):
    """on_change ของช่องโมเดล -> บันทึกถาวร (ช่องว่าง = กลับไปใช้ค่าเริ่มต้น)"""
    v = (ss.get(k) or "").strip()
    stt = page_store().state
    m = dict(stt.get("models") or {})
    if v:
        m[k] = v
    else:
        m.pop(k, None)
    if m != (stt.get("models") or {}):
        stt["models"] = m
        page_store().save()


MODEL_DEF = {"opt_model": lambda: q.MODEL_IMAGES, "opt_model_ctx": lambda: q.MODEL_CONTEXT,
             "opt_model_clv": lambda: q.MODEL_CLV, "opt_model_ai": lambda: _askai_model(), "opt_model_sum": lambda: _sum_model()}


def _sum_model():
    try:
        import weekly as _W
        return _W.MODEL_SUM
    except Exception:  # noqa
        return "gemini-4-neon"


def _model_migrate():
    """ครั้งเดียวต่อเซสชัน: ช่อง 🤖 ที่ยังค้าง gemini-4-neon (จากก่อน 23 ธ.ค.) -> ค่าเริ่มต้นใหม่ ไม่ให้ _model_sync บันทึก neon กลับ"""
    if ss.get("_mig_ai_v2"):
        return
    ss["_mig_ai_v2"] = True
    try:
        if (ss.get("opt_model_ai") or "").strip() == OLD_AI_NEON:
            ss["opt_model_ai"] = _askai_model()
    except Exception:  # noqa
        pass
    try:
        stt = page_store().state
        m = dict(stt.get("models") or {})
        if m.get("opt_model_ai") == OLD_AI_NEON:
            m.pop("opt_model_ai")
            stt["models"] = m
            page_store().save()
    except Exception:  # noqa
        pass


def _model_sync():
    """บันทึกช่องโมเดลที่ต่างจากค่าที่บันทึกไว้ (on_change ไม่ทำงานถ้าค่าในช่องไม่เปลี่ยน เช่น พิมพ์ไว้ก่อนอัปเดต) + แสดงสถานะ"""
    stt = page_store().state
    m = dict(stt.get("models") or {})
    for k, df in MODEL_DEF.items():
        v = (ss.get(k) or "").strip()
        if not v:
            continue
        if v != m.get(k, df()):
            m[k] = v
    if m != (stt.get("models") or {}):
        stt["models"] = m
        page_store().save()
    if m:
        st.caption("💾 บันทึกชื่อโมเดลถาวรแล้ว (ซิงก์ชีต): " + " · ".join(f"`{v}`" for v in m.values())
                   + " · ลบข้อความในช่องให้ว่างแล้วกด Enter = กลับไปใช้ค่าเริ่มต้น")
    else:
        st.caption("ใช้ชื่อโมเดลค่าเริ่มต้นทั้งหมด · แก้ชื่อในช่องแล้วกด Enter = บันทึกถาวร")


def _model(k, default):
    return ((ss.get(k) or "").strip() or _model_saved(k, default)).strip()


def get_opts():
    _model_migrate()
    ctx = {k: bool(ss.get("opt_" + k)) for k, _ in CTX_LABELS}
    return {"model": _model("opt_model", q.MODEL_IMAGES),
            "model_ctx": _model("opt_model_ctx", q.MODEL_CONTEXT),
            "model_clv": _model("opt_model_clv", q.MODEL_CLV),
            "model_ai": _model("opt_model_ai", _askai_model()),
            "model_sum": _model("opt_model_sum", _sum_model()),
            "api_key": q.get_api_key(secret) or (ss.get("opt_key") or "").strip() or None,
            "ctx": ctx, "league_size": int(ss.get("opt_league_size") or 0),
            "desp": ss.get("opt_desp") or "ไม่มี",
            "team_news": bool(page_store().params.get("team_news_enabled", False))}


def make_result(m, opts, ext_warn=(), research_err=None, save=True):
    m.pop("warnings", None)
    m.pop("_need_research", None)
    m, warns = q.validate_match(m)
    ctx = m["context"]
    ctx.update({k: True for k, v in opts["ctx"].items() if v})
    if opts["desp"] != "ไม่มี":
        ctx["desperation"] = "home" if opts["desp"] == "เจ้าบ้าน" else "away"
    if opts["league_size"] > 0:
        m["league_size"] = opts["league_size"]
    if not m.get("id"):
        m["id"] = q.slug(f"{m['home']}-vs-{m['away']}-{q.now_th('%Y%m%d-%H%M')}")
    # เก็บสถานะการค้นบริบทไว้ในระเบียน (เดิมไม่เก็บ ทำให้ดูย้อนหลังไม่ได้ว่านัดไหนค้นไม่สำเร็จ)
    m["research_status"] = ("ok" if m.get("research") else "missing") if research_err is None else f"error: {str(research_err)[:120]}"
    store = q.Store(DATA_DIR)
    f, contribs, pick = q.analyze_match(m, store)
    crit = ["ร้ายแรง: " + x for x in (m.get("critical") or [])]
    fit_w = q.price_fit_warn(f)                     # ตัวตรวจชั้นที่สอง: ราคาทุกตลาดฟิตเข้ากันยากผิดปกติ (อ่านเครื่องหมาย/ฝั่งผิด)
    all_w = crit + ([fit_w] if fit_w else []) + list(ext_warn) + warns
    saved = None
    if save:
        saved = q.record_prediction(store, m, f, contribs, pick, all_w)   # เก็บคำเตือนครบ (รวมร้ายแรง/จากการอ่านรูป) เพื่อเปิดรายงานย้อนหลังได้ตรงกัน
    return {"m": m, "f": f, "contribs": contribs, "pick": pick, "warns": all_w,
            "research_err": research_err, "saved": saved, "report": q.render_report(m, f, contribs, pick, store)}


def run_research(m, opts, do_research=True, step=None):
    """ค้นบริบทแมตช์ (+ข้อมูลทีมถ้าเปิดไว้) ใส่ลงใน m คืนข้อความผิดพลาดของการค้นบริบท (None = สำเร็จ)"""
    m.pop("_need_research", None)
    if not do_research:
        return None
    research_err = None
    if step:
        step("กำลังค้นหาข้อมูลบริบทแมตช์ (Google Search) ...")
    try:
        r, srcs, qs = q.research_context(m.get("home"), m.get("away"), m.get("league"), opts["model_ctx"], opts["api_key"])
        q.apply_research(m, r, srcs, qs)
    except SystemExit as e:
        research_err = str(e.code)
    except Exception as e:  # noqa
        research_err = f"{type(e).__name__}: {str(e)[:150]}"
    if opts.get("team_news"):
        if step:
            step("กำลังค้นข้อมูลทีม: xG/xGA, ตัวเจ็บ, บอลถ้วย, วันพัก ...")
        try:
            r2, srcs2, qs2 = q.research_team_news(m.get("home"), m.get("away"), m.get("league"), opts["model_ctx"], opts["api_key"])
            q.apply_team_news(m, r2, srcs2, qs2)
        except SystemExit as e:
            m["team_news"] = {"error": str(e.code)}
        except AttributeError:
            m["team_news"] = {"error": "ไฟล์ football_quant_v58.py บน GitHub ยังเป็นรุ่นเก่า — อัปโหลดไฟล์รุ่นล่าสุดแล้วรีบูตแอป"}
        except Exception as e:  # noqa  (ข้อมูลทีมเป็นส่วนเสริม ห้ามทำให้การวิเคราะห์ล้ม)
            m["team_news"] = {"error": f"{type(e).__name__}: {str(e)[:150]}"}
    return research_err


def pipeline_job(job, blobs, opts, do_research, save):
    """ขั้นตอนวิเคราะห์ทั้งหมด (รันในเธรดเบื้องหลัง ห้ามเรียกคำสั่งแสดงผลของ Streamlit) คืนผลลัพธ์หรือ raise"""
    step = job["steps"].append
    research_err = None
    step("กำลังอ่านรูปด้วย Gemini ...")
    with tempfile.TemporaryDirectory() as td:
        paths = []
        for i, (name, data) in enumerate(blobs, 1):
            p = os.path.join(td, f"{i}_{os.path.basename(name)}")
            with open(p, "wb") as fh:
                fh.write(data)
            paths.append(p)
        m = q.extract_from_images(paths, opts["model"], opts["api_key"])
    blobs.clear()                                   # ไม่เก็บรูปไว้ในหน่วยความจำ
    ext_warn = m.pop("warnings", None) or []
    # ตรวจราคาที่อ่านได้ก่อนค้นบริบท: ถ้าผิดปกติร้ายแรงจะหยุดไว้ก่อน ไม่เสียโควตา API ค้นบริบทไปฟรี ๆ
    step("กำลังตรวจความสมเหตุสมผลของราคาที่อ่านได้ ...")
    chk = json.loads(json.dumps(m))
    chk.pop("warnings", None)
    q.validate_match(chk)
    if chk.get("critical"):
        if do_research:
            m["_need_research"] = True              # ค้นบริบทภายหลัง เมื่อผู้ใช้กดวิเคราะห์ต่อ/แก้ตัวเลขแล้ว
        return {"_gate": True, "m": m, "ext_warn": ext_warn, "research_err": None,
                "critical": chk["critical"], "save": save,
                "match_json": json.dumps(m, ensure_ascii=False, indent=2, default=str)}
    research_err = run_research(m, opts, do_research, step) if do_research else None
    q._job_check()                                  # ถูกยกเลิก/หมดเวลา -> ไม่บันทึกผล
    step("กำลังวิเคราะห์ราคาและฟันธง ...")
    res = make_result(m, opts, ext_warn, research_err, save)
    res["match_json"] = json.dumps({k: v for k, v in res["m"].items() if k != "warnings"}, ensure_ascii=False, indent=2, default=str)
    return res


JOB_OWNER = (_GKEY if AUTH_ON else st.session_state.get("tok")) or None


def current_job():
    """งานวิเคราะห์ของหน้านี้: จากรหัสในลิงก์ (?job=) หรืองานล่าสุดของผู้ใช้ (กู้คืนหลังหน้าเว็บหลุด/เปิดใหม่)"""
    j = q.job_get(ss.get("job_id") or st.query_params.get("job"))
    if j is None and JOB_OWNER:
        j = q.job_latest(JOB_OWNER)
    if j is not None and (j.get("dismissed") or (JOB_OWNER and j["owner"] not in (None, JOB_OWNER))):
        return None                                  # ปิดไปแล้ว หรือเป็นงานของผู้ใช้อื่น
    return j


def dismiss_job():
    jx = q.job_get(ss.get("job_id") or st.query_params.get("job"))
    if jx and jx["status"] != "running":
        jx["dismissed"] = True
    ss.pop("job_id", None)
    if "job" in st.query_params:
        del st.query_params["job"]


@st.fragment(run_every=2)
def job_watch(jid):
    """แสดงความคืบหน้าของงานเบื้องหลัง ตรวจทุก 2 วินาที เสร็จเมื่อไหร่โหลดผลทันที"""
    j = q.job_get(jid)
    if j is None or j["status"] != "running":
        st.rerun()
    sec = int(time.time() - j["started"])
    steps = "".join(f'<div style="opacity:{1 if i == len(j["steps"]) - 1 else .55}">{"→" if i == len(j["steps"]) - 1 else "✓"} {esc(s_[2:].strip())}</div>'
                    for i, s_ in enumerate(j["steps"]))
    note = f'<div style="color:#f5b942;font-size:.85rem;margin-top:6px">! {esc(j["note"])}</div>' if j.get("note") else ""
    st.markdown(f'<div class="card"><h4>กำลังวิเคราะห์เบื้องหลัง · {sec} วินาที (ไม่เกิน {q.JOB_MAX_SEC // 60} นาที)</h4>{steps}{note}'
                '<div class="muted" style="margin-top:8px">ปกติใช้ 1–2 นาที · สลับไปแอปอื่นหรือปิดหน้าจอได้ งานยังเดินต่อบนเซิร์ฟเวอร์ กลับมาหน้านี้เมื่อไหร่ก็เห็นผล</div></div>',
                unsafe_allow_html=True)
    if st.button("✕ ยกเลิกการวิเคราะห์นี้", key=f"job_cancel_{jid}"):
        j["cancelled"] = True                       # เธรดจะหยุดเองเมื่อคำขอที่ค้างอยู่จบ และไม่บันทึกผล · สิทธิ์ถูกคืนอัตโนมัติ
        j["dismissed"] = True
        ss.pop("job_id", None)
        if "job" in st.query_params:
            del st.query_params["job"]
        st.rerun()


_F_DEFAULTS = {"rank_off": "", "rank_home": None, "rank_away": None, "league_size": None, "verify": [], "verify_fail": False,
               "fav_drop_adj": 0.0, "dog_drop_adj": 0.0, "value_ratio": None, "conflict": 0.0, "x12_pp": 0.0,
               "hdp_shift_fav": 0.0, "has_ou": False, "form": None}


def res_from_record(rec, store):
    f = {**_F_DEFAULTS, **rec["features"]}
    m = dict(rec.get("match") or {})
    if not m:                                   # รายการเก่าที่ยังไม่ได้เก็บข้อมูลแมตช์ทั้งก้อน
        m = {"context": {"type": f.get("ctx_type", "league"), "derby": f.get("derby"), "high_volatility": f.get("high_vol"),
                         "high_scoring_league": f.get("high_scoring"), "cup_group_stage": f.get("cup_group"),
                         "knockout": f.get("knockout"), "continental_cup": f.get("continental"),
                         "high_draw_league": f.get("high_draw"), "late_goal_tendency": f.get("late_goal"),
                         "desperation": f.get("desperation")}, "form": f.get("form")}
    try:
        report = q.render_report(m, f, rec["contribs"], rec["pick"], store)
    except Exception:  # noqa
        report = "(รายงานฉบับเต็มไม่พร้อมใช้งานสำหรับรายการเก่านี้)"
    return {"m": m, "f": f, "contribs": rec["contribs"], "pick": rec["pick"], "warns": rec.get("warns", []),
            "research_err": None, "saved": None, "report": report, "rid": rec.get("id")}


# ---------------------------------------------------------------- แสดงผลลัพธ์
def add_blend(res, history, rid=None):
    """ระบบมิกซ์ของการ์ด: ที่บันทึกไว้ หรือคำนวณย้อนหลังสำหรับรายการเก่า (ใช้ผลก่อนคู่นั้นเท่านั้น)"""
    try:
        import blend as _BL
        if isinstance(res["pick"].get("blend"), dict):
            res["blend"] = res["pick"]["blend"]
            return
        rid = rid or res.get("rid")
        rec = next((r for r in history if r.get("id") == rid), None) if rid else None
        if rec:
            res["blend"] = _BL.for_record(history, rec)
    except Exception:  # noqa
        pass


def add_fade(res, history):
    """ผลของระบบสวนต่อ (ผลจริง + ย้อนหลัง) ไว้แสดงบนหัวการ์ด"""
    try:
        import fadefav as _FF
        res["fade_st"] = _FF.stats(history)
        import flowsrc as _FS
        res["flow_st"] = _FS.stats(history)              # ผลย้อนหลังของหมวดย่อย -> ต่อท้ายบรรทัดที่มาการไหลบนการ์ด
        import dpick as _DP
        res["dp_st"] = _DP.stats(history)                # ระบบสวนต่อไม่ผ่าน -> หัวการ์ดใช้ไม้ต่อไม้ V2
        import verdict as _V
        res["verd_st"] = _V.stats(stat_hist(page_store()))               # ผลจริงของบทสรุปไม้เดียว (หัวการ์ด)
        import review as _RV
        res["score_bias"] = _RV.bias_map(history)        # สกอร์จริงเทียบที่ตลาดคาด แยกกลุ่ม (ตัวชี้วัดในบทสรุป)
    except Exception:  # noqa
        pass


def add_side_live(res, history, rid=None):
    """ตัวเลข "ไม้ฝั่งนี้ที่ผ่านมา" บนการ์ดเป็นผลล่าสุด (ไม่นับคู่ของการ์ดเอง)"""
    try:
        sd = (res["pick"].get("side_rec") or {}).get("side")
        if sd:
            rid = rid or res.get("rid")
            res["side_live"] = q.side_record_live(history, sd, rid)
    except Exception:  # noqa
        pass


def flow_lean_view(rec, mix_m=None):
    """CLV อัตโนมัติจากรูปตอนวิเคราะห์: ราคาเปิด (แถวน้ำเงิน) -> ราคาปัจจุบัน (แถวส้ม) ไหลเข้าฝั่งไหน
    และตรง/สวนกับระบบมิกซ์ ระบบหลัก และตัดสินใจสุดท้ายไหม (แต่ละระบบเทียบในตลาดของตัวเอง ไม่มีปัญหาคนละตลาด)"""
    try:
        fl = q.flow_lean(rec)
    except Exception:  # noqa
        return
    if not any(fl.values()):
        return
    f, pk = rec["features"], rec["pick"]
    head = []
    for k_, nm_ in (("HDP", "แฮนดิแคป"), ("OU", "สูง/ต่ำ")):
        x_ = fl.get(k_)
        if not x_:
            continue
        head.append(f"{nm_}: ไหลเข้า **{q._mk_name(f, x_['market'])}** · {x_['strength']} ({x_['move'] * 100:.1f}%)"
                    if x_["market"] else f"{nm_}: แทบไม่ขยับ ({x_['move'] * 100:.1f}%)")
    rel_ic = {"ตรง": "✅ ตรงกัน", "สวน": "⚠️ สวนทาง", "ไม่ขยับ": "➖ ราคาแทบไม่ขยับ"}
    lines = ["🧭 CLV อัตโนมัติ (ราคาเปิด → ราคาปัจจุบัน จากรูปตอนวิเคราะห์) · " + " · ".join(head)]
    fv = q.final_apply(pk.get("final"), f) if pk.get("final") else None
    sysm = pk.get("market") if not pk.get("skip") else None
    try:
        import fadefav as _FF
        fd_m = _FF.for_record(rec).get("m")
    except Exception:  # noqa
        fd_m = None
    rows = (("ระบบสวนต่อ", fd_m), ("ระบบมิกซ์", mix_m), ("ระบบหลัก", pk.get("market")), ("ตัดสินใจสุดท้าย", (fv or {}).get("market")))
    rels = {}
    for nm_, m_ in rows:
        if not m_:
            lines.append(f"- {nm_}: ข้ามคู่นี้")
            continue
        try:                                           # วัดจากฝั่งของระบบนั้นเอง (เหมือนชีตประวัติและการจัดกลุ่ม) กันตัดสินต่างกันตรงขอบ 0.5%
            v_ = q.flow_move(rec, m_) if m_ in q._PAIR4 else None
        except Exception:  # noqa
            v_ = None
        r_ = None if v_ is None else "ไม่ขยับ" if abs(v_) < q.CLV_LEAN_FLAT else "ตรง" if v_ > 0 else "สวน"
        rels[nm_] = r_
        sk_ = " · ข้าม" if nm_ == "ระบบหลัก" and not sysm else ""
        lines.append(f"- {nm_} ({q._mk_name(f, m_)}{sk_}): {rel_ic.get(r_, 'ไม่มีข้อมูลราคาเปิด')}")
    rel = rels.get("ระบบสวนต่อ") or rels.get("ระบบมิกซ์") or rels.get("ตัดสินใจสุดท้าย") or rels.get("ระบบหลัก")
    try:                                               # กรอบ 🧭 6 กฎ นับไปข้างหน้า (greenflow · 20–21 ธ.ค. 2026)
        import greenflow as _GF
        _s = _GF.signal(rec)                           # กฎเดียวกับที่นับ (อ่านกรอบนี้แบบเดียวกัน)
        for _rule, _gm in (_GF.rule_of(_s), _GF.main_rule(_s)):
            if not _rule:
                continue
            _g = _GF.stats(stat_hist(page_store()))[_rule]
            lines += ["", f"{_GF.RULES[_rule]['name']} **{q._mk_name(f, _gm)}** · ไม้ทดสอบ (ไม้กระดาษ) · นับแล้ว {_g['n']}/{_GF.GF_NEED} ไม้"
                      + (f" CLV {_g['mean']:+.2%}" if _g["mean"] is not None else "") + f" · {_GF.RULES[_rule]['ref']} (ยังไม่มีหลักฐานว่าได้เปรียบ)"]
    except Exception:  # noqa
        pass
    _bar = ""
    try:                                               # รูปแบบ CLV อัตโนมัติเดียวกันทุกเงื่อนไขในอดีต -> ผลลัพธ์
        import clvgroup as _CG
        _ms = {k_: (m_ if m_ in q._PAIR4 else None) for k_, m_ in
               (("fade", fd_m), ("mix", mix_m), ("main", pk.get("market")), ("final", (fv or {}).get("market")))}
        _sg, _info = _CG.lookup(_CG.stats(stat_hist(page_store())), rec, _ms)
        if _sg is not None:
            lines += [""] + _CG.view_lines(_info, _sg)
            if _info:
                _bar = _CG.bar_html(_info.get("res"))
    except Exception:  # noqa
        pass
    (st.success if rel == "ตรง" else st.warning if rel == "สวน" else st.info)("\n".join(lines))
    if _bar:                                           # แท่งสี ชนะเต็ม → แพ้เต็ม ของคู่ในอดีตที่เหมือนกัน
        st.markdown(_bar, unsafe_allow_html=True)
    try:
        import pricestate as _PS
        ps_ = _PS.now_state(rec)
        if ps_:
            st.caption("🗺️ สถานะราคา: " + " · ".join(ps_) + " · ผลของแต่ละสถานะดูที่แท็บ “สถานะราคา”")
    except Exception:  # noqa
        pass
    st.caption("คิดแบบเดียวกับ CLV: ถ้าแทงที่ราคาเปิด แล้วราคาปัจจุบัน (ตัดค่าต๋ง) คือราคายุติธรรม ได้เปรียบ/เสียเปรียบกี่ % "
               "(ราคาไม่ขยับ = 0) · ระบบหลักใช้การไหลของราคาเป็นส่วนหนึ่งของคะแนนอยู่แล้ว จึง “ตรงกัน” บ่อยกว่าธรรมชาติ · "
               "ผลจริงของแต่ละกรณีดูที่แท็บสถิติ บท “ราคาไหล × ระบบ”")


def stat_hist(store_):
    """ประวัติสำหรับนับสถิติ (21 ธ.ค. 2026 เจ้าของสั่ง: นับใหม่เฉพาะคู่ที่วิเคราะห์จาก API · ข้อมูลเก่าไม่ได้ลบ)
    ตัวเลือก "ดูประวัติเก่าด้วย" ในตั้งค่าขั้นสูง (state["hist_all"]) -> ทั้งหมด"""
    return q.stat_history(store_.history, store_.state)


def card_off(state=None):
    """✂️ ปิดโหมดการ์ด (25 ธ.ค. 2026 เจ้าของสั่ง: ส่วนวิเคราะห์ในการ์ดไม่มีระบบไหนชนะราคาปิด ตัดทิ้งเพื่อลดการกินสเปค)
    state["card_off"] ไม่มีค่า = ปิดการ์ด · ไม่สร้างระเบียนวิเคราะห์ใหม่ (หยุดคิว ⚡ + เลือกคู่อัตโนมัติ + ส่งรูป) · โค้ดยังอยู่ เปิดกลับได้"""
    return (page_store().state if state is None else state).get("card_off", True) is not False


def legacy_on():
    """ระบบวิเคราะห์เดิม (ส่งรูป + ⚡ วิเคราะห์จาก API) แสดงอยู่ไหม · 20 ธ.ค. 2026 ผู้ใช้สั่งซ่อน (ค่าเริ่มต้น = ซ่อน)"""
    return bool(page_store().state.get("legacy_ui")) and not card_off()


def aa_auto_on():
    return page_store().state.get("aa_auto", True) is not False and not card_off()


def _kw_list(txt):
    import re
    return [w.strip().lower() for w in re.split(r"[,\n]", str(txt or "")) if w.strip()]


def aa_auto_cfg():
    """ค่าเลือกคู่อัตโนมัติสำหรับเธรด apiauto: ลีกที่เคยวิเคราะห์ ≥ AA_HIST_MIN คู่ + คำเพิ่ม/คำไม่เอา"""
    import apiauto as AA
    st_ = page_store().state
    return {"on": aa_auto_on(), "keys": list(AA.hist_keys(page_store().history)),
            "add": _kw_list(st_.get("aa_lg_add")), "block": _kw_list(st_.get("aa_lg_block"))}


def _ls_key():
    """key หลักของ API สกอร์ (livescore.py) · ตั้งรายการ key ทั้งหมด (หลัก + THSCORE_API_KEY_2) ให้ livescore สลับเองเมื่อโควตาใกล้หมด"""
    import livescore as LS
    keys = [secret(n) for n in LS.KEY_NAMES] + [(ss.get("opt_ls_key") or "").strip() or None]
    keys = [k for k in keys if k]
    try:
        LS.set_keys(keys)
    except Exception:  # noqa
        pass
    return keys[0] if keys else None


def _by_ko(fs, recent=False):
    """เรียงตามเวลาเตะ (เจ้าของขอ 20 ธ.ค. 2026): ตารางคู่ที่ยังไม่เตะ -> ใกล้เตะก่อน · ตารางที่มีคู่เตะแล้ว (recent=True) -> เตะล่าสุดก่อน"""
    return sorted(fs, key=lambda f: (f.get("ko") or ""), reverse=recent)


def _ls_cap(n):
    import livescore as LS
    return LS.cap(n)


def HI_limits():
    import apihist as HI
    return HI.limits() if hasattr(HI, "limits") else (HI.HIST_MAX, HI.HIST_GAP)


def refresh_button(store_, key):
    """🔄 ค้นหาใหม่ (22 ธ.ค. 2026 เจ้าของขอ): ① กู้ไม้ที่หายจากไฟล์กลับจากชีตทันที ② สั่งเธรดเบื้องหลังดึงราคาทุกคู่รอบใหม่เดี๋ยวนี้"""
    import apiodds as AO
    a_, b_ = st.columns([3, 1])
    try:
        at_ = (AO.load(DATA_DIR).get("odds_at") or "")[5:]
    except Exception:  # noqa
        at_ = ""
    a_.caption(f"ดึงราคาทุกคู่ล่าสุด {at_ or '-'}" + (f" · {AO.STATUS['refresh_msg']}" if AO.STATUS.get("refresh_msg") else "")
               + f" · ปกติระบบค้นหาเองทุก ≤ {AO.AO_SCAN_GAP} นาที")
    if b_.button("🔄 ค้นหาใหม่", key=f"refresh_{key}", use_container_width=True,
                 help=f"กู้ไม้ที่รอเตะกลับจากชีต แล้วดึงราคาทุกคู่ใหม่ทันที (กดได้ทุก {AO.REFRESH_GAP // 60} นาที · ใช้โควตา 1 ครั้ง)"):
        try:
            AO.apply(store_)
        except Exception:  # noqa
            pass
        ok_, why_ = AO.request_refresh()
        if ok_:
            st.toast("🔄 กำลังค้นหาใหม่ · ผลขึ้นในไม่ถึง 1 นาที (กดดูอีกครั้งหรือเปลี่ยนแท็บเพื่อรีเฟรช)")
        else:
            st.toast("กู้ข้อมูลจากชีตแล้ว · " + why_)


def quota_line():
    """จำนวนครั้งที่เรียก API วันนี้ แยกตามประเภท + แจ้งเมื่อ API บอกว่าโควตาหมด"""
    try:
        import apiodds as AO
        import livescore as LS
        by = (getattr(LS, "CALLS_BY", {}) or {}).get(LS._now().strftime("%Y-%m-%d")) or {}
        ks = LS.key_status() if hasattr(LS, "key_status") else []
        kt = (" · ".join(f"{'▶ ' if x['active'] else ''}key {x['label']} {x['used']}/{x.get('limit', LS.DAY_LIMIT)}{' (API แจ้งว่าหมด)' if x['out'] else ''}"
                         for x in ks) if len(ks) > 1 else f"{LS.calls_today()}/{LS.day_limit()}")
        st.caption(f"เรียก API วันนี้ {kt} ครั้ง"
                   + (" (" + " · ".join(f"{k} {n}" for k, n in sorted(by.items(), key=lambda x: -x[1])) + ")" if by else "")
                   + (" · ไม่จำกัดเพดานของแอป: ใช้จน API แจ้งว่าหมด" + (" แล้วสลับไป key ถัดไปเอง" if len(ks) > 1 else "")
                      if getattr(LS, "NO_LIMIT", False) else
                      f" · งานเบื้องหลังหยุดที่ {LS.cap(AO.BG_BUDGET)}"
                      + (f" · ใช้ถึง {LS.cap(LS.SWITCH_AT)} หรือ API แจ้งว่าหมด -> สลับไป key ถัดไปเอง" if len(ks) > 1 else " (เหลือให้ปุ่มกดเอง)")))
        if LS.boost_on() and LS.day_limit() > LS.DAY_LIMIT:
            st.caption(f"🚀 โควตาพิเศษ key หลัก {LS.BOOST_LIMIT:,} ครั้ง/วัน ถึง {LS.BOOST_UNTIL} · เพดานทุกงานขยายตามสัดส่วน · "
                       f"เว้นระยะ {LS.gap()} วินาที · คลังย้อนหลังเก็บได้ {HI_limits()[0]} ครั้ง/วัน")
        ac_ = (page_store().state.get("api_cache") or {})
        st.caption("☁️ สำรองข้อมูลชั่วคราวขึ้นชีต (ตัวนับ call · ราคารอบก่อน ④⑤⑧ · เส้นทางราคา ⑦): "
                   + (f"ล่าสุด {ac_['at'][11:]} · {len(ac_.get('move_prev') or {})} คู่ · เส้นทาง ⑦ {len(ac_.get('flow_path') or {})}"
                      if ac_.get("at") else "ยังไม่มี")
                   + f" · สำรองทุก ≥ {AO.AC_GAP} นาที · หลังรีบูตเติมกลับเองถ้าไม่เก่ากว่า {AO.AC_MAX_AGE} นาที")
        try:
            afodds_line()
        except Exception:  # noqa
            pass
        if getattr(LS, "quota_out", lambda: None)():
            if getattr(AO, "PX_SRC", "isp") == "af":
                st.warning(f"iSports แจ้งว่าโควตาวันนี้หมดแล้ว ({LS.quota_out()[:80]}) · ลองใหม่ทุก {LS.LS_OUT_WAIT // 60} นาที · "
                           "ราคา ④–⑬ + ราคาปิด ใช้ API-Football ไม่กระทบ · ที่หยุดรอ: ตารางแข่ง/จับคู่ระเบียนของ iSports, คลังย้อนหลัง, "
                           "วิเคราะห์อัตโนมัติ (ข้อมูลฟอร์มทีม), สกอร์จาก iSports (บันทึกผลอัตโนมัติใช้ API-Football สำรอง)")
            else:
                st.error(f"API แจ้งว่าโควตาวันนี้หมดแล้ว ({LS.quota_out()[:80]}) · ทุกระบบหยุดเรียก API แล้วลองใหม่ทุก {LS.LS_OUT_WAIT // 60} นาที")
    except Exception:  # noqa
        pass


def isp_probe_ui():
    """ตั้งค่าขั้นสูง: ตรวจว่า key ใช้กับ api.isportsapi.com หน้าไหนได้บ้าง (ราคา/สถิติ/รายชื่อ/ชื่ออังกฤษ)"""
    import livescore as LS
    key = _ls_key()
    if st.button("🔎 ตรวจสิทธิ์ iSportsAPI (ใช้ key THSCORE_API_KEY · ใช้โควตา 10 ครั้ง)", key="isp_go", disabled=not key):
        mid = next((r["ls"]["mid"] for r in reversed(q.Store(DATA_DIR).history) if (r.get("ls") or {}).get("mid")), None)
        with st.spinner("กำลังเรียกทีละหน้า (~30 วินาที)..."):
            try:
                ss["isp_res"] = LS.probe(LS.active_key() or key, mid=mid)
            except LS.LSError as e_:
                st.warning(str(e_))
    try:
        import apiodds as AO
        s_ = AO.STATUS
        db_ = AO.load(DATA_DIR)
        st.caption(f"📈 เก็บราคาเปิด/ปิดจาก API อัตโนมัติ: {s_.get('state')}"
                   + (f" · เก็บราคาล่าสุด {s_['at']}" if s_.get("at") else "")
                   + f" · จับคู่ไว้ {len(db_['map'])} คู่ · มีราคาเก็บไว้ {len(db_['odds'])} คู่"
                   + (f" · ⚠️ {s_['err']}" if s_.get("err") else "")
                   + f" · เก็บราคาชุดแรกเมื่อจับคู่ได้ และทุก {AO.AO_EVERY // 60} นาทีในช่วง {AO.AO_CLOSE_WIN} นาทีก่อนเตะ (ทำงานเมื่อแอปตื่นอยู่)")
        import livescore as LS
        quota_line()
    except Exception:  # noqa
        pass
    res = ss.get("isp_res")
    if res:
        ok_n = sum(1 for x in res if x["ok"])
        st.caption(f"ใช้ได้ {ok_n}/{len(res)} หน้า · api.isportsapi.com")
        for x in res:
            st.markdown(f'{"✅" if x["ok"] else "❌"} **{x["name"]}** `{x["path"]}` · {x["note"]}'
                        + (f' · {x["n"]} รายการ' if x["ok"] else ""))
            if x["sample"]:
                st.code(x["sample"], language="json", wrap_lines=True)


def _fx_ln(x):
    return "-" if x is None else f"{x:+g}" if isinstance(x, (int, float)) and x else str(x)


def my_books_ui(stt):
    """🏦 เจ้าที่แทงได้จริง (realbet · 2 ม.ค. 2027 เจ้าของสั่ง) -> state["my_books"]"""
    import realbet as RB
    import telebot as TB
    import apiodds as AO
    db_ = AO.load(DATA_DIR)
    seen_ = {}
    for _nm, dbk_, stk_ in RB.REAL_SYS:
        for f in list(stt.get(stk_) or []) + list(((db_.get(dbk_) or {}).get("flags") or {}).values()):
            c_ = str(f.get("cid") or "")
            if c_ and c_ != "47":
                seen_[c_] = seen_.get(c_, 0) + 1
    cur_ = [str(x) for x in stt.get("my_books") or []]
    opts_ = sorted(set(seen_) | set(cur_), key=lambda c: -seen_.get(c, 0))
    pick_ = st.multiselect("🏦 เจ้าที่คุณแทงได้จริง (ว่าง = ทุกเจ้า)", opts_, default=[c for c in cur_ if c in opts_], key="rb_books",
                           format_func=lambda c: f"{TB._book(c)} ({seen_.get(c, 0)} ไม้)")
    if sorted(pick_) != sorted(cur_):
        stt["my_books"] = pick_ or None
        page_store().save()
    st.caption("ใช้กรองแจ้งเตือน ④ ใน Telegram และขาสเตปเท่านั้น · ระบบยังเจอและนับทุกเจ้าเหมือนเดิม · "
               "④ เลือกเจ้าที่ได้เปรียบสูงสุดของคู่ ถ้าเจ้านั้นไม่อยู่ในรายการ คู่นั้นจะไม่ถูกแจ้ง")


def telegram_ui():
    """ตั้งค่าขั้นสูง: 📨 แจ้งเตือน Telegram (telebot · 22 ธ.ค. 2026 เจ้าของขอ)"""
    import telebot as TB
    import apiodds as AO
    tok, chats = TB.conf()
    st.markdown("**📨 แจ้งเตือน Telegram** · 🔎 ราคาหลุด ④ · 🌊 ราคาไหล ⑦ · 🌊 ⑬ ราคาไหลต่อเนื่อง · ⑫ สูงครึ่งแรก (หลังมีราคาปิด) "
                "· ส่งจากเธรดเบื้องหลัง ไม่ต้องเปิดแอป (ต้องให้เซิร์ฟเวอร์ตื่นอยู่)")
    if not tok:
        st.caption("ยังไม่ได้ตั้งค่า: สร้างบอทกับ @BotFather ใน Telegram แล้วใส่ token ใน Streamlit Secrets ชื่อ `TELEGRAM_BOT_TOKEN` "
                   "· ส่งข้อความหาบอท 1 ครั้ง แล้วกด “🔍 หา chat id” · ใส่ค่าที่ได้ใน Secrets ชื่อ `TELEGRAM_CHAT_ID` (หลายห้องคั่นด้วย ,)")
        return
    sent = len(((AO.load(DATA_DIR).get("tg") or {}).get("sent")) or {})
    st.caption(f'token ✓ · ห้อง: {", ".join(chats) if chats else "ยังไม่ได้ตั้ง TELEGRAM_CHAT_ID"} · สถานะ: {TB.STATUS.get("state", "-")} '
               f'· ส่งไปแล้ว (36 ชม.) {sent} คู่' + (f' · ล่าสุด {TB.STATUS["last"]}' if TB.STATUS.get("last") else "")
               + (f' · ⚠️ {TB.STATUS["err"]}' if TB.STATUS.get("err") else ""))
    stt = page_store().state
    off = TB.off_of(stt)
    st.caption("ระบบที่ส่งแจ้งเตือน (ปิด = ระงับการส่งเท่านั้น ระบบยังเก็บไม้และนับผลตามปกติ · เปิดกลับแล้วคู่ที่ยังไม่เตะจะถูกส่ง):")
    cols_ = st.columns(3)                              # 3 คอลัมน์ (ระบบเยอะขึ้น · 26 ธ.ค. 2026)
    new_off = []
    for i_, (k_, lb_) in enumerate(TB.SYSTEMS.items()):
        if not cols_[i_ % 3].toggle(lb_, value=k_ not in off, key=f"tg_on_{k_}"):
            new_off.append(k_)
    if new_off != off:
        stt["tg_off2"] = new_off
        page_store().save()
    try:                                               # 💵 ขั้นตัดสินใจไม้จริง ④ (realbet · 30 ธ.ค. 2026)
        import realbet as RB
        ok_, why_ = RB.live4(stt)
        b0_ = RB.bank_of(stt) or 0.0
        b1_ = st.number_input("💵 ทุน (บาท) สำหรับคำนวณเงินต่อไม้จริง (0 = แสดงเป็น % อย่างเดียว)", min_value=0.0, value=float(b0_),
                              step=1000.0, key="rb_bank")
        if b1_ != b0_:
            stt["bankroll"] = b1_ or None
            page_store().save()
        st.caption(("✅ " if ok_ else "⏸️ ") + why_ + f" · ไม้ ④ ที่ส่งตอนระบบผ่านจะขึ้นหัว 💵 ไม้จริง พร้อมเงินแนะนำ ¼ Kelly เพดาน {RB.RB_CAP:.0%} ของทุน "
                   "(Kelly = ได้เปรียบเทียบ Pinnacle ÷ น้ำ) · ถ้าด่านระยะยาวขึ้น ⛔ จะกลับเป็นไม้กระดาษเอง")
        my_books_ui(stt)
    except Exception as e_:  # noqa
        st.caption(f"💵 คำนวณไม่ได้: {type(e_).__name__}")
    bad_ = TB.bad_of(stt)                              # 27 ธ.ค. 2026: ระบบ/ตลาดที่แพ้ราคาปิดชัด ไม่นับใน 🔥
    mk_ = {"hdp": "แฮนดิแคป", "ou": "สูง/ต่ำ"}
    st.caption(f"📋 สรุปรายคู่: ส่งทุกคู่ที่มีไม้ (ไม่ต้องตรงกัน · ไม่รวม ⑭) · ไม่นับระบบ/ตลาดที่แพ้ราคาปิดชัด (ไม้ตั้งแต่ {TB.BAD_FROM[:10]} มี CLV ≥ {TB.BAD_MIN_N} ไม้ และ z ≤ {TB.BAD_Z:g} · "
               "ดีขึ้นแล้วกลับมาเอง · ไม่กระทบการนับ) · ตอนนี้ไม่นับ: "
               + (" · ".join(f"{k} {mk_.get(m, m)} (CLV {v[1]:+.1%}, {v[0]} ไม้, z {v[2]:.1f})" for (k, m), v in sorted(bad_.items())) or "ไม่มี"))
    a_, b_ = st.columns(2)
    if a_.button("🔍 หา chat id", key="tg_find", use_container_width=True, help="อ่านข้อความล่าสุดที่ส่งหาบอท (getUpdates)"):
        try:
            cs = TB.find_chats()
            if cs:
                st.success("ห้องที่พบ: " + " · ".join(f"`{i}` {n}" for i, n in cs) + " → ใส่เลขใน Secrets `TELEGRAM_CHAT_ID`")
            else:
                st.info("ยังไม่พบ: ส่งข้อความอะไรก็ได้หาบอท (หรือเพิ่มบอทเข้ากลุ่มแล้วพิมพ์ในกลุ่ม) แล้วกดอีกครั้ง")
        except Exception as e:  # noqa
            st.error(f"ไม่สำเร็จ: {str(e)[:200]}")
    if b_.button("📨 ส่งข้อความทดสอบ", key="tg_test", use_container_width=True, disabled=not chats):
        n_ = TB.send("✅ ทดสอบจาก Football Quant · บอทแจ้งเตือนพร้อมทำงาน")
        (st.success if n_ else st.error)(f"ส่งสำเร็จ {n_}/{len(chats)} ห้อง" + ("" if n_ else f' · {TB.STATUS.get("err", "")}'))


def afodds_line():
    """สถานะแหล่งราคา (afodds · 23 ธ.ค. 2026 ย้ายราคา ④–⑬ ไป API-Football)"""
    import afodds as AFO
    import apiodds as AO
    if getattr(AO, "PX_SRC", "isp") != "af":
        st.caption("แหล่งราคา: iSports odds/main")
        return
    db = AO.load(DATA_DIR)
    s = AFO.STATUS
    now = AO._now()
    nk = AFO.key()
    st.caption(f"💱 แหล่งราคาระบบ ④–⑬ + ราคาปิด: **API-Football** · นับใหม่ตั้งแต่ {AO.PX_FROM} (เกณฑ์เดิม · ไม่รวมกับยุค iSports) "
               f"· เรียกวันนี้ {AFO.used(db, now):,}/{AFO.AFS_FIX_DAY:,} ครั้ง (สแกนทุกคู่หยุดที่ {AFO.AFS_DAY:,})"
               + f" · ตารางแข่ง API-Football {sum(len(v) for v in (db.get('afsx') or {}).values())} คู่"
               + (f" · สแกนล่าสุด {s['scan_at'][11:]} ได้ราคา {s.get('scan_n', 0)} คู่ที่เตะภายใน {AFO.AFS_AHEAD} ชม. ({s.get('scan_calls', 0)} หน้า)" if s.get("scan_at") else " · ยังไม่ได้สแกน")
               + (f" · ดึงเฉพาะคู่ล่าสุด {s['fix_at'][11:]} ({s.get('fix_n', 0)}/{s.get('fix_calls', 0)})" if s.get("fix_at") else "")
               + ("" if nk else " · ⚠️ ยังไม่มี APIFOOTBALL_KEY (เปิดแอปหนึ่งครั้ง)")
               + (f" · ⚠️ {s['err']}" if s.get("err") else "")
               + " · ราคาเปิด = ราคาแรกที่แอปเห็น (API-Football ไม่มีราคาเปิดของเจ้ามือ) · ชื่อ/เวลาเตะ/ผลจากตารางแข่ง API-Football เอง (ไม่พึ่ง iSports)")


def afb_ui():
    """API-Football สำรอง + 🧪 ทดสอบความถี่ราคา (afb.py · 23 ธ.ค. 2026 เจ้าของสั่ง)"""
    import afb as AFB
    import pandas as pd
    d = AFB.load(DATA_DIR)
    now = AFB._now()
    import apifootball as AF
    if AF.AF_OFF:
        st.caption("🛟 API-Football สำรอง: ⏸️ งดใช้ (สกอร์สำรอง · ข้อมูลทีมสำรอง · ทดสอบความถี่ราคา · ตารางจับคู่ทีม 🔗 หยุดหมด)")
        return
    st.markdown("**🛟 API-Football** (แผน 7,500 ครั้ง/วัน · แหล่งราคาหลักตั้งแต่ 23 ธ.ค. 2026)")
    try:
        afodds_line()
    except Exception as e:  # noqa
        st.caption(f"⚠️ แสดงสถานะราคา API-Football ไม่ได้: {e}")
    st.caption(f"สกอร์ให้บันทึกผลอัตโนมัติ: คู่ที่เตะแล้ว ≥ {AFB.AFB_AFTER} นาที ที่ iSports ยังไม่มีผล และ iSports หมดโควตา หรือเตะไปแล้ว ≥ {AFB.AFB_LATE} นาที "
               "· จับคู่ด้วยตารางจับคู่ทีม 🔗 (ไม่ใช้ชื่อ) · ต่อเวลา/จุดโทษ = บันทึกเอง · ข้อมูลทีมให้ AI: ผู้เล่นเจ็บ + ตัวจริงเมื่อ iSports ล้มเหลว "
               f"· งานในไฟล์นี้ใช้วันนี้ {AFB.used(d, now):,}/{AFB.AFB_DAY:,} ครั้ง (โควตา API-Football แยกจาก iSports)"
               + (f" · ⚠️ {d['err']}" if d.get("err") else ""))
    import apifootball as AF2
    qt = AF2.QUOTA
    st.caption("โควตา API-Football: " + (f"เหลือ {qt['left']:,}/{qt.get('limit') or AF2.AF_PLAN_DAY:,} (จาก API เวลา {qt.get('at')})" if qt.get("left") is not None
                                         else f"แผน {AF2.AF_PLAN_DAY:,} ครั้ง/วัน · ยังไม่ได้อ่านจาก API")
               + f" · แอปเรียกวันนี้ (UTC) {qt.get('n', 0):,} ครั้ง · งานเบื้องหลังหยุดเมื่อเหลือ < {AF2.AF_RESERVE}"
               + (f" · ⚠️ {AFB.STATUS['afo_err']}" if AFB.STATUS.get("afo_err") else "")
               + (f" · ตารางจับคู่ทีม ⚠️ {AFB.STATUS['tm_err']}" if AFB.STATUS.get("tm_err") else ""))
    mg = AFB.migrate_check(d)
    st.markdown(f"**🚚 เกณฑ์ย้ายแหล่งราคาไป API-Football** · ⏹️ ยกเลิก (เจ้าของสั่งย้ายทันที 23 ธ.ค. 2026 · ดูประวัติเท่านั้น) · {mg['verdict']}")
    st.caption(f"ตั้งก่อนมีผล (23 ธ.ค. 2026 · ห้ามเปลี่ยนตัวเลข) · นับคู่ที่เตะตั้งแต่ {AFB.AFM_FROM} · ตัดสินเมื่อมีราคาปิดทั้งสองแหล่ง (ดึง ≤ {AFB.AFO_CLOSE} นาทีก่อนเตะ) "
               f"≥ {AFB.AFM_NEED} คู่ · ต้องผ่านทุกข้อ · ผ่านแล้วระบบราคา ④–⑬ เริ่มนับใหม่ด้วยเกณฑ์เดิม (ไม่รวมข้อมูลสองแหล่ง)")
    def _val(r, x):
        if x is None:
            return "—"
        return f"{x * 100:.0f}%" if r["kind"] == "pct" else (f"{x:.3f}" if r["kind"] == "w" else f"{x:.0f} นาที")
    st.dataframe(pd.DataFrame([{"ข้อ": r["name"], "ตอนนี้": _val(r, r["v"]), "เกณฑ์": f"{r['op']} {_val(r, r['th'])}",
                                "ผล": "—" if r["ok"] is None else ("✅" if r["ok"] else "❌")} for r in mg["items"]]),
                 hide_index=True, use_container_width=True)
    rf = mg["ref"]
    st.caption(f"ดูเทียบ (ไม่ใช้ตัดสิน): คู่ที่จบ {rf['rows']} (ของเรา {rf['ours']}) · มี Sbobet ตอนปิด "
               + (f"{rf['sbo'] * 100:.0f}%" if rf["sbo"] is not None else "—") + " · มี Bet365 "
               + (f"{rf['b365'] * 100:.0f}%" if rf["b365"] is not None else "—") + " · จำนวนเจ้า (ค่ากลาง) "
               + (f"{rf['books']:.0f}" if rf["books"] else "—"))
    summ, rows = AFB.odds_summary(d)
    with st.expander(f"🧪 ทดสอบความถี่ราคา API-Football · รอเตะ {summ['open']} คู่ · จบแล้ว {summ['done']} คู่ · ดึง {summ['pulls']:,} ครั้ง"):
        st.caption(f"เธรด API-Football ดึงราคาทุกคู่ที่จะเตะใน {AFB.AFO_AHEAD} ชม.: คู่ของเรา ทุก {AFB.AFO_GAP_OUR} นาที (≤ 60 นาทีก่อนเตะ ทุก {AFB.AFO_GAP} นาที) · "
                   f"นัดอื่นที่จับคู่ทีมแล้ว ทุก {AFB.AFO_GAP_OTHER} นาที · ≤ {AFB.AFO_CLOSE} นาทีก่อนเตะ ทุก {AFB.AFO_GAP_CLOSE} นาที (ราคาปิด) · ≤ {AFB.AFO_DAY:,} ครั้ง/วัน · "
                   "เทียบกับราคา iSports ล่าสุด · เจ้า: P = Pinnacle · S = Sbobet · B = Bet365"
                   + (f" · ดึงล่าสุด {AFB.STATUS['afo_at']}" if AFB.STATUS.get("afo_at") else ""))
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        else:
            st.caption("ยังไม่มีผล (ต้องมี APIFOOTBALL_KEY และคู่ที่อยู่ในตารางจับคู่ทีม 🔗)")


def apifb_probe_ui():
    """ตั้งค่าขั้นสูง: ทดสอบ API-Football (21 ธ.ค. 2026 เจ้าของขอ) · key จาก Secrets APIFOOTBALL_KEY · โควตาของ API-Football เอง"""
    import apifootball as AF
    if AF.AF_OFF:
        st.caption("🧪 ทดสอบ API-Football: ⏸️ งดใช้แล้ว (เจ้าของสั่ง 23 ธ.ค. 2026 · แผนฟรีดึงข้อมูลปัจจุบันไม่ได้) · ไม่มีงานไหนเรียก API-Football")
        return
    key = secret(AF.AF_KEY_NAME)
    if not key:
        st.caption(f"🧪 ทดสอบ API-Football: ใส่ key ใน Streamlit Secrets ชื่อ `{AF.AF_KEY_NAME}` แล้วโหลดหน้าใหม่")
    if st.button(f"🧪 ทดสอบ API-Football (ใช้โควตา API-Football ไม่เกิน {AF.AF_CALLS} ครั้ง · ไม่แตะโควตา iSports)",
                 key="afb_go", disabled=not key):
        import livescore as LS
        import rank as RK
        from datetime import timedelta as _td, timezone as _tz
        now = LS._now()
        ours = []
        for r_ in page_store().history:
            try:
                ko = RK.kickoff(r_)
            except Exception:  # noqa
                ko = None
            if ko is not None and now - _td(hours=12) <= ko <= now + _td(hours=24):
                ours.append((r_, (ko - _td(hours=7)).replace(tzinfo=_tz.utc).timestamp()))
        try:
            import apiodds as AO
            snaps = (AO.LAST_SNAPS or {}).get("snaps") or {}
        except Exception:  # noqa
            snaps = {}
        with st.spinner("กำลังเรียก API-Football (~15 วินาที)..."):
            res = AF.probe(key, now.strftime("%Y-%m-%d"), ours, LS.sim, snaps)
        ss["afb_res"] = res
        try:
            store_ = page_store()
            store_.state["apifb_probe"] = AF.summary(res, now.strftime("%Y-%m-%d %H:%M"))
            store_.save()
        except Exception:  # noqa
            pass
    res = ss.get("afb_res")
    if not res:
        last = page_store().state.get("apifb_probe")
        if last:
            st.caption(f"ทดสอบ API-Football ล่าสุด {last.get('at')} · แพ็กเกจ {last.get('plan')} · ใช้ไป {last.get('req')}")
        return
    st.markdown("**🧪 ผลทดสอบ API-Football** (v3.football.api-sports.io)")
    for x in res["steps"]:
        st.markdown(f'{"✅" if x["ok"] else "❌"} **{x["name"]}** `{x["path"]}` · {x["note"]}'
                    + (f' · {x["n"]} รายการ' if x["ok"] and x["n"] is not None else ""))
    if res.get("plan") is not None or res.get("req"):
        rq = res.get("req") or (None, None)
        st.caption(f"แพ็กเกจ **{res.get('plan')}** (หมดอายุ {res.get('end') or '-'}) · วันนี้ใช้ไป {rq[0]}/{rq[1]} ครั้ง · ปุ่มนี้ใช้ {res['calls']} ครั้ง")
    if "fixtures" in res:
        st.caption(f"ตารางวันนี้ {res['fixtures']} คู่ · {res['leagues']} ลีก · สถานะ {res['status']}"
                   f" · จบแล้ว {res['ft_n']} คู่ มีสกอร์ครึ่งแรก {res['ht_ok']} คู่"
                   f" · คู่ของเรา (เตะใน −12..+24 ชม.) จับคู่ได้ {res['ours_hit']}/{res['ours']}")
    if res.get("bookmakers") is not None:
        st.caption(f"เจ้ามือที่ API-Football มีราคา {res['bookmakers']} เจ้า · เจ้าที่เราสนใจ: {', '.join(res.get('bk_sharp') or []) or 'ไม่มี'}")
    for p_ in res.get("pairs") or []:
        isp = p_.get("isp")
        st.markdown(f"**ราคา {p_['name']}** ({p_['league']}, เตะ {str(p_['ko'])[:16].replace('T', ' ')})"
                    + (" · คู่ที่เราวิเคราะห์" if p_["ours"] else " · ไม่ใช่คู่ของเรา"))
        st.caption(f"API-Football: {p_['books']} เจ้า · แฮนดิแคป {p_['ah_n']} เจ้า เส้นส่วนใหญ่ {_fx_ln(p_['ah_line'])}"
                   f" · สูงต่ำ {p_['ou_n']} เจ้า เส้นส่วนใหญ่ {p_['ou_line'] if p_['ou_line'] is not None else '-'}"
                   f" · Pinnacle/Sbobet ฯลฯ: {', '.join(p_['sharp']) or 'ไม่มี'} · อัปเดต {p_['upd'] or '-'}")
        st.caption("iSports ที่ใช้อยู่ (ชุดล่าสุดในหน่วยความจำ): "
                   + (f"แฮนดิแคป {isp[0]} เจ้า เส้น {_fx_ln(isp[1])} · สูงต่ำ {isp[2]} เจ้า เส้น {isp[3] if isp[3] is not None else '-'}"
                      if isp else "ไม่มีข้อมูลเทียบ (ไม่ใช่คู่ของเรา หรือยังไม่ได้ดึงราคารอบล่าสุด)"))
        if p_["ah"]:
            st.caption("แฮนดิแคปรายเจ้า (เส้นมุมเจ้าบ้าน · น้ำ HK เจ้าบ้าน/เยือน): "
                       + " · ".join(f"{a[0]} {_fx_ln(a[1])} {a[2]:.2f}/{a[3]:.2f}" for a in p_["ah"])
                       + (f" · แบบเครื่องหมาย {p_['ah'][0][4]}" if len(p_["ah"][0]) > 4 else ""))
        if p_.get("ou"):
            st.caption("สูงต่ำรายเจ้า (เส้น · น้ำ HK สูง/ต่ำ): " + " · ".join(f"{a[0]} {a[1]:g} {a[2]:.2f}/{a[3]:.2f}" for a in p_["ou"]))
        if p_.get("raw"):
            with st.expander("ข้อมูลดิบ (ไว้ตรวจรูปแบบ)"):
                st.code(json.dumps(p_["raw"], ensure_ascii=False)[:3000], language="json", wrap_lines=True)
        if p_["bets"]:
            st.caption("ตลาดที่มี: " + ", ".join(p_["bets"]))
    if res.get("injuries") is not None:
        st.caption("ผู้เล่นเจ็บ/แบน (คู่ราคาที่ 1): " + ("; ".join(res["injuries"]) if res["injuries"] else "ไม่มีรายการ"))
    lu = res.get("lineup")
    if lu:
        st.caption(f"ตัวจริง {lu['name']}: " + (" · ".join(f"{t['team']} {t['formation'] or '-'} ตัวจริง {t['xi']} สำรอง {t['sub']}"
                                                         for t in lu["teams"]) if lu.get("teams") else "ยังไม่มี"))


def _crit_df(crit):
    import pandas as pd
    return pd.DataFrame([{"เกณฑ์": a, "ต้องได้": b, "ตอนนี้": c or "—", "ผล": "—" if d is None else ("✅" if d else "❌")}
                         for a, b, c, d in crit])


def _verdict_box(v_):
    (st.success if v_.startswith("ผ่าน") else st.error if v_.startswith("ไม่ผ่าน") else st.info)(v_)


def _hdp_txt(x):
    """เรตแฮนดิแคปมุมฝั่งนั้น: 0 ไม่มีเครื่องหมาย (กัน "-0")"""
    return "0" if abs(x) < 1e-9 else f"{x:+g}"


def _leg_bet(x):
    import telebot as TB
    import apiscan as SC
    return TB._pick(x, SC.SIDE_TH)


def step_section(store_):
    """④h ราคาหลุดครึ่งแรก (ตัวนับใหม่) + 🧩 สเตปประจำวันจากระบบที่ผ่านเกณฑ์ (31 ธ.ค. 2026 เจ้าของสั่ง)"""
    import stepbet as SB
    import apiscan as SC
    import apiodds as AO
    import pandas as pd
    from datetime import datetime
    db_ = AO.load(DATA_DIR)
    now_ = datetime.strptime(q.now_th("%Y-%m-%d %H:%M"), "%Y-%m-%d %H:%M")
    live_ = SB.live_of(store_.state)
    bank_ = SB._bank(store_.state)
    log0_ = store_.state.get("step_log") or []
    sm0_ = SB.summary(log0_)
    st.subheader("🧩 สเตปประจำวัน · วัดผล")
    c1_, c2_, c3_, c4_ = st.columns(4)
    c1_.metric("สเตปที่มีผล", sm0_["n"], help=f"รอผล {sm0_['wait']}")
    c2_.metric("ชนะ / เสียบางส่วน / แพ้", f"{sm0_['win']} / {sm0_['part']} / {sm0_['lose']}")
    c3_.metric("กำไร (หน่วย)", f"{_pm(sm0_['profit'], 2)}")
    c4_.metric("ROI", "—" if sm0_["roi"] is None else f"{sm0_['roi']:+.0%}")
    import realbet as RB
    lg_ = SB.fresh(db_, now_, live_, RB.books_of(store_.state))   # ขาที่ยังไม่เคยอยู่ในสเตปใด (1 ม.ค. 2027) · เฉพาะเจ้าที่แทงได้ (2 ม.ค. 2027)
    log_ = store_.state.get("step_log") or []
    sm_ = SB.summary(log_)
    st.markdown("**🧩 สเตปประจำวัน** · ใช้เฉพาะไม้ของระบบที่ผ่านเกณฑ์: "
                + " · ".join(("✅ " if v[0] else "⏸️ ") + v[1] for v in live_.values())
                + f" · คู่ละ 1 ขา · คู่หนึ่งอยู่ได้สเตปเดียว · ไม่เกิน {SB.STEP_MAX} ขา · ไม่ใช่คำสั่งแทง")
    if len(lg_) >= SB.STEP_MIN:
        c_ = SB.combo(lg_)
        st.dataframe(pd.DataFrame([{"ระบบ": x["sys"], "เตะ": x["ko"][5:], "คู่": x.get("name"), "แทง": _leg_bet(x), "น้ำ": f"{x['w']:.2f}",
                                    "เจ้า": AO.book_label(x.get("cid")), "ได้เปรียบ": f"{x['ev']:+.1%}",
                                    "น้ำต่ำสุดที่ยังคุ้ม": f"{(1 + x['w']) / (1 + x['ev']) - 1:.2f}"} for x in sorted(lg_, key=lambda x: x["ko"])]),
                     hide_index=True, use_container_width=True)
        st.success(f"อัตราจ่ายรวม ×{c_['odds']:.2f} · ได้เปรียบรวม {c_['ev']:+.1%} · เงินแนะนำ {c_['frac']:.2%} ของทุน"
                   + (f" ≈ {int(round(bank_ * c_['frac'] / 10) * 10):,} บาท" if bank_ else "") + " (¼ Kelly เพดาน 2%)")
    else:
        st.caption(f"ตอนนี้มีขาใหม่ที่ใช้ได้ {len(lg_)} คู่ (ต้อง ≥ {SB.STEP_MIN}) · ไม้ต้องเป็นของระบบที่ผ่านเกณฑ์ ยังไม่เตะ และยังไม่เคยอยู่ในสเตปใบก่อน")
    with st.expander(f"🧩 สเตปที่บันทึกไว้ · {sm_['n']} สเตปมีผล · กำไร {_pm(sm_['profit'], 2)} หน่วย"
                     + (f" (ROI {sm_['roi']:+.0%})" if sm_["roi"] is not None else "") + f" · รอผล {sm_['wait']}", expanded=True):
        st.caption("บันทึกทุกครั้งที่มีขาใหม่ (≤ 8 สเตป/วัน) · ผลคิดแบบสเตป: ชนะเต็ม ×(1+น้ำ) · ชนะครึ่ง ×(1+น้ำ/2) · เจ๊า ×1 · เสียครึ่ง ×0.5 · แพ้ ×0 "
                   "· ดูประกอบเท่านั้น ไม่มีเกณฑ์ผ่านแยก (ขึ้นกับไม้ ④/④h ที่นับอยู่แล้ว)")
        if log_:
            st.dataframe(pd.DataFrame([{"บันทึก": s_["at"][5:], "ขา": len(s_["legs"]),
                                        "คู่": " + ".join(f'{x["sys"]} {x.get("name")}' for x in s_["legs"]),
                                        "อัตราจ่าย": f'×{s_["odds"]:.2f}', "ได้เปรียบ": f'{s_["ev"]:+.1%}',
                                        "ผล": "รอผล" if s_.get("pf") is None else f'×{s_["pay"]:.2f} ({_pm(s_["pf"], 2)})'} for s_ in log_[::-1][:60]]),
                         hide_index=True, use_container_width=True)

    try:                                               # 📝 ไม้ที่แทงจริง (2 ม.ค. 2027)
        real_bets_view(store_, db_, now_)
    except Exception as e_:  # noqa
        st.caption(f"📝 แสดงไม่ได้: {type(e_).__name__}: {str(e_)[:160]}")
    try:                                               # ⏳ ราคาหลุดอยู่ได้นานแค่ไหน (1 ม.ค. 2027)
        offlife_view(store_, db_)
    except Exception as e_:  # noqa
        st.caption(f"⏳ คำนวณไม่ได้: {type(e_).__name__}: {str(e_)[:160]}")
    for cfg_ in (("h", "api_scan_h", "scan_h", f"④h ราคาหลุดครึ่งแรก (นับตั้งแต่ {SC.AS_H_FROM})",
                  "ลงทะเบียน 31 ธ.ค. 2026 ก่อนเริ่มนับ · กฎเดียวกับ ④ รุ่น 4 แต่ใช้แฮนดิแคป/สูงต่ำครึ่งแรกเส้นหลัก: ราคายุติธรรม = Pinnacle ครึ่งแรก "
                  f"ตัดค่าต๋ง · เจ้าอื่นเรตเดียวกันได้เปรียบ {SC.AS_EV4:.0%}–{SC.AS_EV_MAX:.0%} · ค่าต๋ง ≥ {SC.AS_MARGIN_MIN:.1%} · คู่ละ 1 ไม้ · "
                  f"≤ {SC.AS_H_MAX} ไม้/วัน · ผลใช้สกอร์ครึ่งแรก · ผ่าน = ไม้ที่ราคาปิดเรตเดิม ≥ {SC.AS_NEED} · CLV ≥ +1% · z ≥ 2 · ผ่านแล้วจึงเข้าสเตป",
                  "ผลจริง (สกอร์ครึ่งแรก): "),
                 ("x", "api_scan_x", "scan_x", f"④x ราคาหลุดตลาด 1X2 (นับตั้งแต่ {SC.AS_X_FROM})",
                  "ลงทะเบียน 1 ม.ค. 2027 ก่อนเริ่มนับ · กฎเดียวกับ ④ รุ่น 4 แต่ใช้ตลาด 1X2 (เจ้าบ้านชนะ/เสมอ/เยือนชนะ): ราคายุติธรรม = ราคา 1X2 ของ Pinnacle "
                  f"ตัดค่าต๋ง 3 ทาง · เจ้าอื่นได้เปรียบ {SC.AS_EV4:.0%}–{SC.AS_EV_MAX:.0%} · ค่าต๋ง ≥ {SC.AS_MARGIN_MIN:.1%} · คู่ละ 1 ไม้ · "
                  f"≤ {SC.AS_X_MAX} ไม้/วัน · ผล 90 นาที · ผ่าน = ไม้ที่มีราคาปิด Pinnacle ≥ {SC.AS_NEED} · CLV ≥ +1% · z ≥ 2 · ผ่านแล้วจึงเข้าสเตป",
                  "ผลจริง: "),
                 ("o", "api_scan_o", "scan_o", f"④o ราคาหลุดครึ่งแรก 0.5 (นับตั้งแต่ {SC.AS_O_FROM})",
                  "ลงทะเบียน 2 ม.ค. 2027 ก่อนเริ่มนับ · กฎเดียวกับ ④ รุ่น 4 แต่ใช้ตลาดสูง/ต่ำครึ่งแรกเรต 0.5 ทั้งสองฝั่ง: ราคายุติธรรม = Pinnacle 0.5 "
                  f"ตัดค่าต๋ง · เจ้าอื่นได้เปรียบ {SC.AS_EV4:.0%}–{SC.AS_EV_MAX:.0%} · ค่าต๋ง ≥ {SC.AS_MARGIN_MIN:.1%} · คู่ละ 1 ไม้ · "
                  f"≤ {SC.AS_O_MAX} ไม้/วัน · ผลใช้สกอร์ครึ่งแรก · ผ่าน = ไม้ที่มีราคาปิด Pinnacle ≥ {SC.AS_NEED} · CLV ≥ +1% · z ≥ 2 · ผ่านแล้วจึงเข้าสเตป "
                  "· วัดด้วย CLV แทนผลจริง (⑭ ต้องใช้ไม้หลายพัน) · ⑭ ทุกตัวนับต่อตามเดิม",
                  "ผลจริง (สกอร์ครึ่งแรก): ")):
        md_, stk_, dbk_, ttl_, cap_, rtx_ = cfg_
        rh = SC.stats(store_.state.get(stk_) or [], half=md_ == "h", x=md_ == "x", o=md_ == "o")
        with st.expander(f"{ttl_} · {rh['verdict']}"):
            st.caption(cap_)
            st.dataframe(_crit_df(rh["crit"]), hide_index=True, use_container_width=True)
            t_ = now_.strftime("%Y-%m-%d %H:%M")
            op_ = [f for f in ((db_.get(dbk_) or {}).get("flags") or {}).values() if f.get("ko", "") > t_]
            if op_:
                st.dataframe(pd.DataFrame([{"เตะ": f["ko"][5:], "คู่": f.get("name"), "แทง": _leg_bet(f),
                                            "น้ำ": f"{f['w']:.2f}" + (f" (ราคา {1 + f['w']:.2f})" if f["kind"] == "x12" else ""),
                                            "เจ้า": AO.book_label(f.get("cid")), "ได้เปรียบ": f"{f['ev']:+.1%}",
                                            "Pinnacle": ("/".join(f"{v:.2f}" for v in f["pw"]) if f.get("pw") else "—"), "เจอเมื่อ": f["at"][11:]}
                                           for f in _by_ko(op_)]), hide_index=True, use_container_width=True)
            else:
                st.caption("ยังไม่มีไม้ที่ยังไม่เตะ")
            if rh["rows"]:
                st.caption(rtx_ + AR_text(rh["rows"]))

def real_bets_view(store_, db_, now_):
    """📝 ไม้ที่แทงจริง (realbet · 2 ม.ค. 2027 เจ้าของสั่ง): กดบันทึกน้ำที่ได้จริง -> วัดน้ำหายและกำไรจริง · แสดงผลเท่านั้น"""
    import realbet as RB
    import apiodds as AO
    import pandas as pd
    rows_ = RB.real_rows(store_.state, db_)
    sm_ = RB.real_summary(rows_)
    with st.expander(f"📝 ไม้ที่แทงจริง · {sm_['n']} ไม้ · มีผล {sm_['settled']} · กำไร {_pm(sm_['pf'], 2)} หน่วย"
                     + (f" ({_pm(sm_['baht'], 0)} บาท)" if sm_["staked"] else ""), expanded=bool(rows_)):
        st.caption("กดบันทึกหลังแทงจริง พร้อมน้ำที่ได้จริงและเงิน · ใช้วัดว่าน้ำจริงต่ำกว่าน้ำที่ระบบเจอแค่ไหน (น้ำหาย) และกำไร/CLV ที่น้ำจริง "
                   "· ไม่เปลี่ยนกฎหรือเกณฑ์ของระบบใด")
        op_ = RB.open_flags(db_, now_)
        if op_:
            lab_ = {i: f'{nm} · {f["ko"][5:]} · {f.get("name")} · {_leg_bet(f)} @{f["w"]:.2f} ({AO.book_label(f.get("cid"))})'
                    for i, (nm, f) in enumerate(op_)}
            with st.form("rb_form", clear_on_submit=True):
                i_ = st.selectbox("ไม้ที่แทง (ยังไม่เตะ)", list(lab_), format_func=lambda i: lab_[i], key="rb_pick")
                a_, b_, c_ = st.columns(3)
                w_ = a_.number_input("น้ำที่ได้จริง (ฮ่องกง เช่น 0.95)", 0.01, 50.0, 0.90, 0.01, key="rb_w")
                bt_ = b_.number_input("เงินที่แทง (บาท · 0 = ไม่ระบุ)", 0.0, 1e8, 0.0, 100.0, key="rb_baht")
                bk_ = c_.text_input("เจ้าที่แทง (ว่าง = เจ้าที่ระบบเจอ)", "", key="rb_bk")
                if st.form_submit_button("✅ บันทึกว่าแทงแล้ว"):
                    nm_, f_ = op_[i_]
                    RB.add_real(store_.state, nm_, f_, w_, bt_ or None, bk_.strip() or f_.get("cid"), now_)
                    store_.save()
                    st.success("บันทึกแล้ว")
                    st.rerun()
            st.caption("น้ำ 1X2 (④x) ให้กรอกเป็นราคายุโรป − 1 เช่น ราคา 3.40 กรอก 2.40")
        else:
            st.caption("ตอนนี้ไม่มีไม้ ④ ④h ④x ④o ที่ยังไม่เตะ")
        if rows_:
            c1_, c2_, c3_, c4_ = st.columns(4)
            c1_.metric("ได้ / เสมอ / เสีย", f"{sm_['w']} / {sm_['d']} / {sm_['l']}")
            c2_.metric("กำไร (หน่วย)", _pm(sm_["pf"], 2), help=f"ที่น้ำจริง · {sm_['settled']} ไม้ที่มีผล")
            c3_.metric("น้ำหาย (ค่ากลาง)", "—" if sm_["slip"] is None else f"{sm_['slip']:+.3f}", help="น้ำจริง − น้ำที่ระบบเจอ (ติดลบ = ได้น้ำแย่กว่า)")
            c4_.metric("CLV ที่น้ำจริง", "—" if sm_["clv_real"] is None else f"{sm_['clv_real']:+.2%}",
                       help=(f"{sm_['n_clv']} ไม้ · CLV ที่น้ำระบบ {sm_['clv_sys']:+.2%}" if sm_["clv_sys"] is not None else ""))
            st.dataframe(pd.DataFrame([{"บันทึก": r["at"][5:], "ระบบ": r["sys"], "เตะ": r["ko"][5:], "คู่": r.get("name"), "แทง": _leg_bet(r),
                                        "เจ้า": AO.book_label(r["cid"]), "น้ำระบบ": f'{r["w_sys"]:.2f}', "น้ำจริง": f'{r["w_real"]:.2f}',
                                        "น้ำหาย": f'{r["slip"]:+.2f}', "เงิน": "—" if not r.get("baht") else f'{r["baht"]:,.0f}',
                                        "CLV น้ำจริง": "—" if r["clv_real"] is None else f'{r["clv_real"]:+.1%}',
                                        "ผล": "รอผล" if r["pf"] is None else _pm(r["pf"], 2) + (f' ({_pm(r["pf_baht"], 0)} บ.)' if r.get("pf_baht") is not None else "")}
                                       for r in rows_[::-1]]), hide_index=True, use_container_width=True)
            with st.popover("🗑️ ลบไม้ที่บันทึกผิด"):
                ids_ = st.multiselect("เลือกไม้", [r["id"] for r in rows_[::-1]], key="rb_del",
                                      format_func=lambda i: next((f'{r["at"][5:]} {r.get("name")}' for r in rows_ if r["id"] == i), i))
                if st.button("ลบ", key="rb_del_go", disabled=not ids_):
                    RB.del_real(store_.state, ids_)
                    store_.save()
                    st.rerun()


def offlife_view(store_, db_):
    """⏳ หลังระบบเจอราคาหลุด ราคาเดิมอยู่ได้อีกกี่นาที (offlife · คลังเส้นทางราคา 🛤️ · ดูประกอบ)"""
    import offlife as OL
    import apiodds as AO
    import pandas as pd
    rs = OL.rows(store_.state, db_, DATA_DIR)
    with st.expander(f"⏳ ราคาหลุดอยู่ได้นานแค่ไหน ({len(rs)} ไม้ที่มีเส้นทางราคา · ดูประกอบ)"):
        st.caption("คุณสั่ง 1 ม.ค. 2027 · จากคลังเส้นทางราคา 🛤️ (เริ่มเก็บ 30 ธ.ค. 2026) · \"ราคาเดิมหาย\" = รอบดึงแรกหลังเจอที่เจ้านั้นเปลี่ยนเรต "
                   f"หรือน้ำฝั่งที่แทงลดเกิน {OL.LIFE_TOL} · \"ได้เปรียบหาย\" = ได้เปรียบเทียบ Pinnacle ตอนนั้นต่ำกว่า 2% · "
                   "รู้ได้ละเอียดเท่าความถี่ที่ดึง (ราว 50 นาที ใกล้เตะ 5 นาที) และ API-Football อัปเดตราว 2 ชม./ครั้ง จึงเป็นค่าประมาณ "
                   "· ไม่เปลี่ยนกฎหรือเกณฑ์ใด")
        if not rs:
            st.caption("ยังไม่มีไม้ที่มีเส้นทางราคาในคลัง")
            return
        tb = []
        for nm in ("ทั้งหมด", "④", "④h", "④x", "④o"):
            sub = rs if nm == "ทั้งหมด" else [r for r in rs if r["sys"] == nm]
            if not sub:
                continue
            for key, lab in (("gone", "ราคาเดิม"), ("lost", "ได้เปรียบ ≥ 2%")):
                sm = OL.summary(sub, key)
                row = {"ระบบ": nm, "วัด": lab, "ไม้": sm["n"],
                       "หายแล้ว (นาทีกลาง)": "—" if sm["med_gone"] is None else f'{sm["n_gone"]} ไม้ ({sm["med_gone"]:.0f} นาที)'}
                for c, (a_, d_) in sm["alive"].items():
                    row[f"ยังอยู่หลัง {c} นาที"] = f"{a_}/{d_} ({a_ / d_:.0%})" if d_ else "—"
                row["อยู่ถึงราคาปิด"] = f'{sm["close"][0]}/{sm["close"][1]}'
                row["ดึงรอบถัดไป (นาทีกลาง)"] = "—" if sm["gap"] is None else f'{sm["gap"]:.0f}'
                tb.append(row)
        st.dataframe(pd.DataFrame(tb), hide_index=True, use_container_width=True)
        st.dataframe(pd.DataFrame([{"ระบบ": r["sys"], "เตะ": r["f"]["ko"][5:], "คู่": r["f"].get("name"), "แทง": _leg_bet(r["f"]),
                                    "น้ำ": f'{r["f"]["w"]:.2f}', "เจ้า": AO.book_label(r["f"].get("cid")), "เจอเมื่อ": r["f"]["at"][11:],
                                    "ราคาเดิมหายหลัง": "ถึงราคาปิด" if r["life"]["gone"] is None else f'{r["life"]["gone"]} นาที',
                                    "ได้เปรียบหายหลัง": "ถึงราคาปิด" if r["life"]["lost"] is None else f'{r["life"]["lost"]} นาที',
                                    "ก่อนเตะตอนเจอ": f'{r["life"]["lead"]} นาที'}
                                   for r in sorted(rs, key=lambda r: r["f"]["at"], reverse=True)[:100]]),
                     hide_index=True, use_container_width=True)


def AR_text(rows):
    import apiresult as AR
    return AR.text(AR.summary([f for f in rows if f.get("res") is not None], AR.line_scan))


def api_scan_open():
    """ราคาหลุดที่กำลังติดตาม (ยังไม่เตะ) จาก api_odds.json"""
    import apiodds as AO
    import apiscan as SC
    t = AO._fmt(AO._now())
    fl = [f for f in ((AO.load(DATA_DIR).get("scan") or {}).get("flags") or {}).values() if f.get("ko", "") > t and f.get("rv") == SC.AS_RV]   # กฎรุ่นปัจจุบันเท่านั้น
    return sorted(fl, key=lambda f: f["ko"]), SC


_RET_SV = {"⑤w", "⑤n", "⑬n", "⑤r"}               # ตัวนับคู่ขนานของระบบไหลราคาที่เลิกใช้ (ย้ายไปท้ายแท็บ 1 ม.ค. 2027)


def api_compare_section(store_):
    """แท็บราคา: ทดลอง key iSportsAPI (19 ธ.ค. 2026) · 4 การทดสอบ เกณฑ์เขียนไว้ก่อนเริ่มนับ · สรุปไว้ตัดสินใจซื้อแพ็กเกจ"""
    import apiodds as AO
    import apiscan as SC
    import pandas as pd
    r_scan = SC.stats(store_.state.get("api_scan") or [])
    import shadow as SV
    st.subheader("🧪 ทดลอง API (ช่วง key ทดลอง)")
    quota_line()
    refresh_button(store_, "ps")
    st.caption(f"เริ่มนับ {AO.AOC_FROM[:10]} · เกณฑ์ทุกข้อเขียนไว้ก่อนเริ่มนับ (ไม่ขยับภายหลัง) · ผ่าน = ใช้ API แทนงานที่ทำเองได้ / มีประโยชน์จริง")
    st.dataframe(pd.DataFrame([{"การทดสอบ": "④ ตัวหาราคาหลุดทั้งตลาด", "ผล": r_scan["verdict"]}]
        + [{"การทดสอบ": nm_ + " (คู่ขนาน)", "ผล": SV.stats(k_, store_.state)["verdict"]} for k_, (nm_, *_x) in SV.SETS.items()
           if nm_.split(" ")[0] not in _RET_SV]),
        hide_index=True, use_container_width=True)
    st.caption("ระบบที่เลิกใช้หรือหมดหน้าที่ (①②③⑥ ⑤ ⑦ ⑧ ⑨ ⑩ ⑪ ⑬ ⑮ ⑤w ⑤n ⑬n ⑤r) อยู่ท้ายแท็บ · เปิดสวิตช์ \"🗄️ แสดงระบบที่เลิกใช้\" เพื่อดู")
    with st.expander("⑤w ⑤n ⑬n ⑤r ⑤p ⑦p ⑧p ⑬p ตัวนับคู่ขนาน (เริ่มนับ " + SV.SV_FROM + " · ตัวกรอง Pinnacle " + SV.PF_FROM + ")"):
        st.caption("ลงทะเบียน 23 ธ.ค. 2026 ก่อนเริ่มนับ · ใช้ไม้ของ ⑤/⑬ เดิม กรองด้วยน้ำตอนเข้า (เท่าเกณฑ์พอดี = ผ่าน) · "
                   "⑤r = แทงฝั่งตรงข้ามของทุกไม้ ⑤ ที่น้ำดีสุดฝั่งตรงข้ามตอนเห็น (เก็บตั้งแต่ 23 ธ.ค.) · "
                   "⑤p ⑦p ⑧p ⑬p (ลงทะเบียน 30 ธ.ค. 2026) = ไม้ของระบบแม่ที่น้ำตอนเข้า ≥ ราคายุติธรรม Pinnacle เรตเดียวกัน (ตัดค่าต๋ง · ไม่มี Pinnacle/คนละเรต = ไม่นับ) · "
                   "ระบบเดิมนับต่อตามปกติ · ผ่าน = ครบ 60 ไม้ที่ราคาปิดเรตเดิม · CLV ≥ +1% · z ≥ 2 (⑦p ⑬p ⑬n แยกตลาด · ⑧p แยกเจ้า)")
        for ln_ in SV.lines(store_.state):
            st.markdown("- " + ln_)

    # ---- ราคาหลุดที่กำลังติดตาม (ใช้งานได้ทันที)
    fl, _ = api_scan_open()
    try:
        import realbet as RB
        _live4, _why4 = RB.live4(store_.state)
        _bank4 = RB.bank_of(store_.state)
        _bk4 = RB.books_of(store_.state)
    except Exception:  # noqa
        RB, _live4, _why4, _bank4, _bk4 = None, False, "", None, None
    if _live4:
        st.success("💵 " + _why4 + " · ไม้ ④ ด้านล่างเป็นไม้จริง (เงินแนะนำ ¼ Kelly เพดาน 2% ของทุน · ตรวจน้ำจริงก่อนแทง)")
    st.markdown("**🔎 ราคาหลุดตอนนี้** · เจ้าที่ให้ค่าน้ำดีกว่าราคายุติธรรมของ Pinnacle (เรตเดียวกัน ตัดค่าต๋งแล้ว) จนได้เปรียบ ≥ "
                f"{SC.AS_EV4:.0%} · ติดตามไม่เกิน {SC.AS_MAX4} คู่/วัน · ไม่ใช่คำสั่งแทง")
    if fl:
        st.dataframe(pd.DataFrame([{
            "เตะ": f["ko"][5:], "คู่": f["name"], "ลีก": f["league"], "ตลาด": "แฮนดิแคป" if f["kind"] == "hdp" else "สูง/ต่ำ",
            "ฝั่ง": SC.SIDE_TH[(f["kind"], f["side"])],
            "เรต": _hdp_txt(f["line"] if f["side"] == "a" else -f["line"]) if f["kind"] == "hdp" else f"{f['line']:g}",
            "เรตรอบก่อน": ("—" if f.get("prev_line") is None else
                           _hdp_txt(f["prev_line"] if f["side"] == "a" else -f["prev_line"]) if f["kind"] == "hdp" else f"{f['prev_line']:g}"),
            "น้ำ": f"{f['w']:.2f}", "เจ้า": AO.book_label(f["cid"]), "ได้เปรียบ": f"{f['ev']:+.1%}",
            "เทียบกับ": (f"Pinnacle {f['pw'][0]:.2f}/{f['pw'][1]:.2f}" if f.get("pw") else f"{f['n']} เจ้า"),
            "เจอเมื่อ": f["at"][11:],
            **({"💰 เงินแนะนำ": (lambda s_: "—" if not s_ else f'{s_["frac"]:.1%}' + (f' ≈ {s_["baht"]:,} บ.' if s_["baht"] else ""))(RB.stake(f, _bank4))}
               if _live4 else {}),
            **({"🏦 แทงได้": "✅" if RB.book_ok(f["cid"], _bk4) else "—"} if _bk4 else {})} for f in _by_ko(fl)]), hide_index=True, use_container_width=True)
    else:
        st.caption("ยังไม่มี (สแกนทุกครั้งที่ดึงราคา อย่างน้อยทุก 90 นาที เมื่อแอปตื่นอยู่)")
    import apiresult as AR
    try:
        _sf = list(((AO.load(DATA_DIR).get("scan") or {}).get("flags") or {}).values())
        _done = [f for f in _sf if f.get("res") is not None]
        if _done:
            st.caption("ผลจริงของราคาหลุดที่เตะแล้ว (3 วันล่าสุด · แทงที่น้ำที่หลุด): " + AR.text(AR.summary(_done, AR.line_scan)))
    except Exception:  # noqa
        pass

    with st.expander(f"④ ตัวหาราคาหลุด · {r_scan['verdict']}"):
        st.caption(f"กฎรุ่น {SC.AS_RV} (26 ธ.ค. 2026 · ปรับให้เข้ากับ API-Football): เจ้าใดก็ได้ยกเว้น Pinnacle ที่อยู่เรตเดียวกับ Pinnacle "
                   f"ให้น้ำดีกว่าราคายุติธรรมของ Pinnacle (ตัดค่าต๋งแล้ว) ≥ {SC.AS_EV4:.0%} · ไม่ต้องรอเรตขยับ · คู่ละ 1 ไม้ ไม่เกิน {SC.AS_MAX4} ไม้/วัน "
                   f"· ตัวกรองราคาค้าง/ผิด: ได้เปรียบไม่เกิน {SC.AS_EV_MAX:.0%} และค่าต๋งของเจ้านั้น (และ Pinnacle) ≥ {SC.AS_MARGIN_MIN:.1%} "
                   f"· CLV เทียบ Pinnacle ตอนปิด · ไม้กฎรุ่น 1–3 ไม่นับแล้ว")
        try:
            _flt = (AO.load(DATA_DIR).get("scan") or {}).get("filt") or {}
            if _flt:
                st.caption("ตัวกรองทิ้งไป (ดูประกอบ): " + " · ".join(
                    f'{d[5:]} ได้เปรียบเกิน {v.get("evmax", 0)} · ค่าต๋งต่ำ {v.get("margin", 0)}' for d, v in sorted(_flt.items())))
        except Exception:  # noqa
            pass
        st.caption(f"ทุกราคาหลุดที่เจอตั้งแต่ {SC.AS_FROM4[:16]} วัดด้วยราคาปิด: CLV = (1 + น้ำที่หลุด) × โอกาสยุติธรรมตอนปิด − 1 "
                   f"(นับเฉพาะคู่ที่ราคาปิดยังเรตเดิม) · ตัดสินเมื่อครบ {SC.AS_NEED} ไม้ · ไม่ต้องรอผลแข่ง")
        st.dataframe(_crit_df(r_scan["crit"]), hide_index=True, use_container_width=True)
        fo, ag = r_scan["moved"]
        if fo or ag:
            st.caption(f"เรตเปลี่ยนก่อนปิด: ไปทางฝั่งที่หลุด {fo} · สวน {ag} (ดูประกอบ ไม่อยู่ในเกณฑ์)")
        st.caption("ผลจริง (ดูประกอบ ไม่อยู่ในเกณฑ์ · แทงที่น้ำที่หลุด): " + AR.text(AR.summary(r_scan["rows"], AR.line_scan)))
        try:                                           # ④e ตัวนับคู่ขนาน (1 ม.ค. 2027)
            import subsets as SS
            st.caption(SS.caption_e4(store_.state))
        except Exception:  # noqa
            pass
        try:                                           # 🏦 ผล ④ แยกตามเจ้า (2 ม.ค. 2027 · ดูประกอบ)
            import realbet as RB_
            _bb = []
            for _c, _fl in RB_.by_book(r_scan["rows"]):
                _n, _m, _z = SC.mzn([f["close"]["clv"] for f in _fl if "clv" in (f.get("close") or {})])
                _bb.append({"เจ้า": AO.book_label(_c), "ไม้": len(_fl), "มี CLV": _n, "CLV เฉลี่ย": "—" if _m is None else f"{_m:+.2%}",
                            "z": "—" if _z is None else f"{_z:+.1f}", "ได้เปรียบตอนเจอ (เฉลี่ย)": f'{sum(f["ev"] for f in _fl) / len(_fl):+.1%}',
                            "ผลจริง": AR.text(AR.summary(_fl, AR.line_scan))})
            if _bb:
                st.markdown("**🏦 แยกตามเจ้า** (ดูประกอบ ไม่อยู่ในเกณฑ์ · ไม้น้อยต่อเจ้า อย่าเพิ่งสรุป)")
                st.dataframe(pd.DataFrame(_bb), hide_index=True, use_container_width=True)
        except Exception as e_:  # noqa
            st.caption(f"🏦 แยกตามเจ้าไม่ได้: {type(e_).__name__}")
        _sp = SC.pin_split(r_scan["rows"])
        if any(g[1] for g in _sp):
            _rw = []
            for _nm, _fl, _cv in _sp:
                _n, _m, _z = SC.mzn(_cv)
                _rw.append({"กลุ่ม": _nm, "ไม้": len(_fl), "CLV เฉลี่ย": "—" if _m is None else f"{_m:+.2%}",
                            "z": "—" if _z is None else f"{_z:+.1f}",
                            "ทิศเรต (ตาม/สวน)": (f'{sum(f["close"]["dir"] == "for" for f in _fl)}/{sum(f["close"]["dir"] == "against" for f in _fl)}'
                                               if _fl and not _cv else ""),
                            "ผลจริง": AR.text(AR.summary(_fl, AR.line_scan)) if _fl else ""})
            st.markdown("**แยกตามว่า Pinnacle ขยับก่อนปิดไหม** (ดูประกอบ ไม่อยู่ในเกณฑ์)")
            st.dataframe(pd.DataFrame(_rw), hide_index=True, use_container_width=True)
            st.caption(f"API-Football อัปเดตราคาราว 2 ชม./ครั้ง · ไม้ที่โอกาสยุติธรรม Pinnacle ตอนปิดต่างจากตอนเจอไม่ถึง {SC.PIN_MOVE_P * 100:.1f} จุด "
                       "นับเป็น \"ค้าง\": CLV เท่ากับได้เปรียบตอนเจอ จึงบอกไม่ได้ว่าตลาดเห็นด้วย · กลุ่ม \"ขยับ\" คือหลักฐานที่เชื่อได้กว่า")
        if r_scan["rows"]:
            st.dataframe(pd.DataFrame([{"เตะ": f["ko"][5:], "คู่": f["name"], "ฝั่ง": SC.SIDE_TH[(f["kind"], f["side"])],
                                        "เรต": _hdp_txt(f["line"] if f["side"] == "a" else -f["line"]) if f["kind"] == "hdp" else f"{f['line']:g}",
                                        "น้ำ": f"{f['w']:.2f}", "เจ้า": AO.book_label(f["cid"]), "ได้เปรียบตอนเจอ": f"{f['ev']:+.1%}",
                                        "CLV": (f"{f['close']['clv']:+.1%}" if "clv" in f["close"] else
                                                "ไม่มีราคาปิด (ดึงห่างเตะเกิน 15 นาที)" if f["close"].get("late") else
                                                "ไม่มีราคาปิด (ไม่มี Pinnacle ตอนปิด)" if f["close"].get("nopin") else
                                                ("เรตขยับเข้าข้าง" if f["close"].get("dir") == "for" else "เรตขยับสวน")),
                                        "ผลจริง": AR.cell(f, AR.line_scan)}
                                       for f in _by_ko(r_scan["rows"], True)]), hide_index=True, use_container_width=True)

    st.divider()
    if not st.toggle("🗄️ แสดงระบบที่เลิกใช้ (①②③⑥ ⑤ ⑦ ⑧ ⑨ ⑩ ⑪ ⑬ ⑮)", key="ps_retired",
                     help="คุณสั่ง 1 ม.ค. 2027: ระบบไหลราคาแพ้ราคาปิดทุกตัว · การทดสอบ ①②③⑥ (รูปเทียบ iSports) หมดหน้าที่ · ⑨ หยุดนับ · ⑩ ⑪ ไม่มีไม้ใหม่ · "
                          "ระบบไหลราคายังนับเบื้องหลัง (ตัวกรอง ⑤p ⑦p ⑧p ⑬p ใช้) · ปิดไว้ = ไม่คำนวณ หน้าเร็วขึ้น"):
        return
    hist = store_.history
    r_close, r_ana, r_fh = AO.compare(hist), AO.compare_ana(hist), AO.compare_fh(hist)
    import apimove as MV
    import apipar as PA
    r_mv = MV.stats(store_.state.get("api_move") or [])
    r_par = PA.stats(hist)
    import apiflow as FL
    r_fl = FL.stats(store_.state.get("api_flow") or [])
    import apisharp as SH
    r_sh = SH.stats(store_.state.get("api_sharp") or [])
    import apivalue as VL
    r_vl = VL.stats(store_.state.get("api_value") or [])
    r_v3 = VL.stats(store_.state.get("api_value365") or [], "Bet365")
    import apitrend as TR
    r_tr = TR.stats(store_.state.get("api_trend") or [])
    st.dataframe(pd.DataFrame([
        {"การทดสอบ": "① ราคาปิด / CLV อัตโนมัติ", "ผล": r_close["verdict"]},
        {"การทดสอบ": "② ราคาตอนวิเคราะห์ (ใส่ชื่อทีมแทนรูป)", "ผล": r_ana["verdict"]},
        {"การทดสอบ": "③ ราคาครึ่งแรกอัตโนมัติ", "ผล": r_fh["verdict"]},
        {"การทดสอบ": "⑤ ตามราคาขยับแรง", "ผล": r_mv["verdict"]},
        {"การทดสอบ": "⑥ วิเคราะห์คู่ขนานด้วยราคา API (เทียบกับรูป)", "ผล": _par_verdict(r_par)},
        {"การทดสอบ": "⑦ ทฤษฎีราคาไหล (ราคาเปิด → ไหลขึ้น/ลง)", "ผล": r_fl["verdict"]},
        {"การทดสอบ": "⑧ เจ้าคมนำตลาด (Sbobet/Pinnacle ขยับก่อน)", "ผล": r_sh["verdict"]},
        {"การทดสอบ": "⑨ Sbobet ดีกว่าราคายุติธรรม Pinnacle", "ผล": r_vl["verdict"]},
        {"การทดสอบ": "⑨b Bet365 ดีกว่าราคายุติธรรม Pinnacle", "ผล": r_v3["verdict"]},
        {"การทดสอบ": "⑩ ข่าวอธิบายราคาขยับ (⑤/⑧ + Gemini)", "ผล": _news_verdict(store_.state)},
        {"การทดสอบ": "⑪ AI ทายทิศราคาปิด (Gemini)", "ผล": _dir_verdict(store_.state)},
        {"การทดสอบ": "⑬ ราคาไหลต่อเนื่อง + น้ำฝั่งที่ไหลไปต่ำกว่าเปิด", "ผล": r_tr["verdict"]}]
        + [{"การทดสอบ": nm_ + " (คู่ขนาน)", "ผล": SV.stats(k_, store_.state)["verdict"]} for k_, (nm_, *_x) in SV.SETS.items()
           if nm_.split(" ")[0] in _RET_SV]),
        hide_index=True, use_container_width=True)
    # ---- ราคาขยับแรง (ทาง ก: เทียบ odds/main ระหว่างรอบ)
    try:
        mvd = AO.load(DATA_DIR).get("move") or {}
    except Exception:  # noqa
        mvd = {}
    now_t = q.now_th("%Y-%m-%d %H:%M")
    mo = _by_ko([f for f in MV.open_rows(mvd, None) if f.get("ko", "") > now_t])[:25]
    st.markdown(f"**📈 ราคาขยับแรงตอนนี้** · ค่ากลางทั้งตลาดเปลี่ยนระหว่างรอบที่ดึงราคา: เรตเปลี่ยน ≥ 0.25 หรือเรตเดิมแต่โอกาสเปลี่ยน ≥ {MV.MV_P:.0%} "
                f"(≥ {MV.MV_MIN_BOOKS} เจ้า) · ไม่ใช้โควตาเพิ่ม · ข้อมูลช้า 2 นาที · ไม่ใช่คำสั่งแทง")
    if mo:
        st.dataframe(pd.DataFrame([_mv_row(f) for f in mo]), hide_index=True, use_container_width=True)
    else:
        st.caption("ยังไม่มี (ต้องมีราคาอย่างน้อย 2 รอบ ห่างไม่เกิน 3 ชม. · รอบดึงราคาเกิดเมื่อแอปตื่นอยู่)")
    try:
        import apiresult as AR
        _md = [f for f in (mvd.get("flags") or {}).values() if f.get("res") is not None]
        if _md:
            st.caption("ผลจริงของราคาขยับแรงที่เตะแล้ว (2 วันล่าสุด · ทุกไม้ที่เห็น · แทงฝั่งที่ตลาดหนุนที่ราคาดีที่สุดตอนเห็น): "
                       + AR.text(AR.summary(_md, AR.line_move)))
    except Exception:  # noqa
        pass

    api_flow_now()
    try:                                               # ⑬ ต่อจาก ⑦ (22 ธ.ค. 2026 เจ้าของขอ)
        trend_now("ps")
    except Exception as e_:  # noqa
        st.warning(f"ส่วน ⑬ มีปัญหา: {type(e_).__name__}: {str(e_)[:160]}")

    with st.expander(f"① ราคาปิด API เทียบกับรูป · {r_close['verdict']}"):
        st.caption(f"นับไม้แฮนดิแคป/สูงต่ำที่เตะตั้งแต่ {AO.AOC_FROM[:10]} · ตัดสินเมื่อมีคู่ที่มีราคาปิดทั้งจากรูปและจาก API ครบ {AO.AOC_NEED} คู่ "
                   "· กรอกเองไม่นับ (ต้องเป็นรูป) · ช่วงทดลองส่งรูปราคาปิดต่อไปตามเดิม")
        st.dataframe(_crit_df(r_close["crit"]), hide_index=True, use_container_width=True)
        if r_close["rows"]:
            df = pd.DataFrame(r_close["rows"])
            df["เรตตรง"] = df.pop("same").map({True: "✅", False: "❌"})
            st.dataframe(df.drop(columns=["dw", "dclv"]).iloc[::-1], hide_index=True, use_container_width=True)
        if r_close["miss"]:
            st.caption(f"ไม่มีราคาปิดจาก API {len(r_close['miss'])} คู่ (แอปหลับช่วงก่อนเตะ · จับคู่ไม่ได้ · เวลาเตะคลาดมาก · โควตาครบ): "
                       + ", ".join(x["คู่"] for x in r_close["miss"][-8:]))
    with st.expander(f"② ราคาตอนวิเคราะห์ · {r_ana['verdict']}"):
        st.caption(f"ทุกคู่ที่วิเคราะห์ตั้งแต่ {AO.AOC_FROM[:10]}: ระบบเก็บราคา API ชุดหนึ่งภายในไม่กี่นาทีหลังวิเคราะห์ แล้วเทียบกับราคาที่อ่านจากรูป "
                   f"(ค่ากลางทุกเจ้า) · ตัดสินเมื่อครบ {AO.AOA_NEED} คู่ · ผ่าน = ต่อไปใส่แค่ชื่อทีมได้")
        st.dataframe(_crit_df(r_ana["crit"]), hide_index=True, use_container_width=True)
        if r_ana["rows"]:
            st.dataframe(pd.DataFrame(r_ana["rows"]).iloc[::-1], hide_index=True, use_container_width=True)
    with st.expander(f"③ ราคาครึ่งแรก · {r_fh['verdict']}"):
        st.caption(f"คู่เข้าเกณฑ์แท็บครึ่งแรกที่เตะตั้งแต่ {AO.AOC_FROM[:10]} · ราคาปิดครึ่งแรกจาก API เทียบกับที่ใส่เอง "
                   f"· คู่ที่ไม่ได้ใส่เอง ระบบเติมจาก API ให้หลังเตะ ({r_fh['auto']} คู่) · ตัดสินเมื่อมีคู่ที่ใส่เองด้วยครบ {AO.AOF_NEED} คู่")
        st.dataframe(_crit_df(r_fh["crit"]), hide_index=True, use_container_width=True)
        if r_fh["rows"]:
            st.dataframe(pd.DataFrame(r_fh["rows"]).iloc[::-1], hide_index=True, use_container_width=True)
    api_move_par_section(store_, r_mv, r_par)
    api_flow_section(r_fl, store_.state)
    api_trend_section(r_tr, store_.state)
    perbook_section(store_.state)
    api_sharp_section(r_sh)
    api_value_section(r_vl)
    api_value_section(r_v3, "Bet365", "⑨b")
    api_news_section(store_)
    api_dir_section(store_)


def _mv_line(kind, c):
    return (f"{_hdp_txt(c[0])} (เจ้าบ้าน {c[1]:.0%})" if kind == "hdp" else f"{c[0]:g} (สูง {c[1]:.0%})")


def _mv_row(f):
    import apimove as MV
    import apiodds as AO
    cl = f.get("close") or {}
    return {"เตะ": f["ko"][5:], "คู่": f["name"], "ลีก": f["league"], "ตลาด": "แฮนดิแคป" if f["kind"] == "hdp" else "สูง/ต่ำ",
            "ตลาดหนุน": MV.SIDE_TH[(f["kind"], f["side"])], "จาก": _mv_line(f["kind"], f["from"]), "เป็น": _mv_line(f["kind"], f["to"]),
            "ราคาดีสุดตอนเห็น": (f"{f['w']:.2f} {AO.book_label(f['book'])}" if f.get("w") is not None else "-"),
            "เห็นเมื่อ": f["at"][11:], "ก่อนเตะ": f"{f.get('lead', 0) // 60}:{f.get('lead', 0) % 60:02d}",
            "คู่ของเรา": {"for": "✅ เข้าข้างไม้ระบบ", "against": "⚠️ สวนไม้ระบบ"}.get(f.get("ours"), "วิเคราะห์ไว้" if f.get("rid") else ""),
            "ราคาปิด": ("" if not cl else (f"CLV {cl['clv']:+.1%}" if cl.get("clv") is not None else
                                         ("ขยับต่อ" if cl.get("dir") == "for" else "ย้อนกลับ" if cl.get("dir") else ""))),
            "ผลจริง": _ar_cell(f)}


def _ar_cell(f):
    try:
        import apiresult as AR
        return AR.cell(f, AR.line_move)
    except Exception:  # noqa
        return ""


def _par_verdict(r):
    import apipar as PA
    if r["verdict"] == "pending":
        return f"รอข้อมูล: {r['n']}/{PA.PAR_NEED} คู่ที่จบแล้ว" + (f" · รอผล {r['pending']}" if r["pending"] else "")
    return "ผ่าน: วิเคราะห์ด้วยราคา API ได้คุณภาพไม่ต่างจากรูป" if r["verdict"] == "pass" else "ไม่ผ่าน: ราคา API ให้ผลวิเคราะห์ต่างจากรูป/แย่กว่า"


def _fl_row(f):
    import apiflow as FL
    import apiodds as AO
    cl = f.get("close") or {}
    op = f.get("open") or [None, None, None]
    if f["kind"] == "hdp":
        o_txt = "-" if op[0] is None else _hdp_txt(op[0])
        n_txt = _hdp_txt(f["line"])
        bet = f'{FL.SIDE_TH[(f["kind"], f["side"])]} {_hdp_txt(f["line"] if f["side"] == "a" else -f["line"])}'
    else:
        o_txt = "-" if op[0] is None else f"{op[0]:g}"
        n_txt = f'{f["line"]:g}'
        bet = f'{FL.SIDE_TH[(f["kind"], f["side"])]} {f["line"]:g}'
    wv = ""
    if f.get("w_open") is not None and f.get("w_now") is not None:
        wv = f'{f["w_open"]:.2f} → {f["w_now"]:.2f}'
    return {"เตะ": f["ko"][5:], "คู่": f["name"], "ลีก": f["league"], "ตลาด": "แฮนดิแคป" if f["kind"] == "hdp" else "สูง/ต่ำ",
            "เปิด": o_txt, "ตอนตัดสิน": n_txt, "น้ำฝั่งหลัก เปิด→ตอนนี้": wv,
            "อีกตลาด เปิด→ตอนนี้": ("" if f.get("x_open") is None else
                                   (f'สูง/ต่ำ {f["x_open"]:g} → {f["x_now"]:g}' if f["kind"] == "hdp" else f'แฮนดิแคป {_hdp_txt(f["x_open"])} → {_hdp_txt(f["x_now"])}')),
            "กฎ": FL.RULE_TH.get(f.get("rule"), f.get("rule")) + ("" if FL.counted(f) or f.get("at", "") < FL.FL_FROM else f" (กฎรุ่น {f.get('rv') or 1} ไม่นับ)"),
            "แทง": bet, "ราคา": f'{f["w"]:.2f} {AO.book_label(f["book"])}' if f.get("w") is not None else "-",
            "ราคาปิด": (("ไม่มีราคาปิด" if f.get("noclose") else "") if not cl else (f"CLV {cl['clv']:+.1%}" if cl.get("clv") is not None else
                                         ("ขยับต่อ" if cl.get("dir") == "for" else "ย้อนกลับ" if cl.get("dir") else ""))),
            "ผลจริง": _fl_res(f)}


def _fl_res(f):
    try:
        import apiflow as FL
        import apiresult as AR
        return AR.cell(f, FL.line_flow)
    except Exception:  # noqa
        return ""


def api_flow_now():
    """⑦ ไม้ทฤษฎีราคาไหลล่าสุด (ตัดสินราว 1 ชม. ก่อนเตะ)"""
    import apiflow as FL
    import apiodds as AO
    import pandas as pd
    try:
        fl = AO.load(DATA_DIR).get("flow") or {}
    except Exception:  # noqa
        fl = {}
    if not FL.fresh(fl): fl = {}                      # ยังไม่ล้างข้อมูลรุ่นเก่า (รอเธรดรอบถัดไป)
    fs = _by_ko((fl.get("flags") or {}).values(), True)
    st.markdown("**🌊 ทฤษฎีราคาไหล (⑦)** · ดูราคาเปิดเป็นหลัก ตัดสินราว 1 ชม. ก่อนเตะ: ไหลขึ้น → ดูน้ำเทียบเปิดและเส้น 0.90 · "
                "ไหลลงเรื่อย ๆ → อีกฝั่ง · ไหลลงแล้วหยุด/เด้งกลับ → ข้าม · "
                + (f"เก็บ {FL.FL_DAY_MAX} ไม้/ตลาด/วัน" if FL.FL_DAY_MAX else "เก็บทุกไม้ ไม่จำกัดต่อวัน") + " · ไม่ใช่คำสั่งแทง")
    if fs:
        st.dataframe(pd.DataFrame([_fl_row(f) for f in fs[:30]]), hide_index=True, use_container_width=True)
    else:
        st.caption("ยังไม่มี (ต้องมีรอบดึงราคาช่วง 30–90 นาทีก่อนเตะ และเส้นทางราคาย้อนหลัง · รอบดึงราคาเกิดเมื่อแอปตื่นอยู่)")
    try:
        import apiresult as AR
        _d = [f for f in fs if f.get("res") is not None]
        if _d:
            st.caption("ผลจริงของไม้ที่เตะแล้ว (2 วันล่าสุด · แทงที่ราคาดีที่สุดตอนตัดสิน): " + AR.text(AR.summary(_d, FL.line_flow)))
        sk = FL.skip_counts(fl)
        if sk:
            st.caption("ข้าม/ไม่เก็บ (2 วันล่าสุด): " + " · ".join(f"{FL.SKIP_TH.get(k, k)} {v}" for k, v in sorted(sk.items(), key=lambda x: -x[1])))
    except Exception:  # noqa
        pass


def _sh_row(f):
    import apiodds as AO
    import apiresult as AR
    import apisharp as SH
    cl = f.get("close") or {}
    return {"เตะ": f["ko"][5:], "คู่": f["name"], "เจ้าคม": SH.SH_BOOKS.get(str(f.get("bid")), f.get("bid")),
            "ตลาด": "แฮนดิแคป" if f["kind"] == "hdp" else "สูง/ต่ำ", "เจ้าคมหนุน": SH.SIDE_TH[(f["kind"], f["side"])],
            "เจ้าคม จาก → เป็น": f'{_mv_line(f["kind"], f["from"])} → {_mv_line(f["kind"], f["to"])}',
            "ตลาดตอนนั้น": _mv_line(f["kind"], f["cons"]),
            "ราคาที่แทง": "—" if f.get("w") is None else f'{f["w"]:.2f} ({AO.book_label(f.get("book"))})',
            "เห็นก่อนเตะ": f'{(f.get("lead") or 0) // 60} ชม. {(f.get("lead") or 0) % 60} น.',
            "CLV": (f'{cl["clv"]:+.1%}' if cl.get("clv") is not None else
                    ("เรตขยับเข้าข้าง" if cl.get("dir") == "for" else "เรตขยับสวน" if cl.get("dir") else "รอราคาปิด")),
            "ผลจริง": AR.cell(f, SH.line_sharp) if f.get("res") is not None else "—",
            "นับ": "✓" if SH.counted(f) else ("เกินโควตาวัน" if f.get("cap") else "ไม่นับ")}


def api_sharp_section(r_sh):
    import apiodds as AO
    import apiresult as AR
    import apisharp as SH
    import pandas as pd
    with st.expander(f"⑧ เจ้าคมนำตลาด · {r_sh['verdict']}"):
        st.caption(f"เริ่มนับ {SH.SH_FROM[:10]} (คุณสั่ง 19 ธ.ค. 2026 · เกณฑ์เขียนไว้ก่อนเริ่มนับ) · ทุกครั้งที่ดึงราคา เทียบราคาของ Sbobet และ Pinnacle กับรอบก่อน "
                   f"(ไม่เกิน {SH.SH_MAX_GAP // 60} ชม.): เรตเปลี่ยน ≥ 0.25 หรือโอกาสเปลี่ยน ≥ {SH.SH_P:.0%} · และค่ากลางของเจ้าอื่น "
                   f"(≥ {SH.SH_MIN_BOOKS} เจ้า) ยังเรตเดิมและตามไปไม่ถึง {SH.SH_LAG:.1%} → สมมติแทงฝั่งที่เจ้าคมหนุน ที่ราคาดีที่สุดในเรตของตลาด "
                   f"· เห็นก่อนเตะ {SH.SH_LEAD[0] // 60}–{SH.SH_LEAD[1] // 60} ชม. · คู่ละตลาดละเจ้าละ 1 ไม้ · ไม่เกิน {SH.SH_DAY_MAX} ไม้/เจ้า/วัน "
                   f"· วัดกับราคายุติธรรมตอนปิด (≤ {SH.SH_CLOSE_MAX} นาทีก่อนเตะ · ดึงเพิ่ม 1 ครั้งถ้ายังไม่มี) "
                   f"· ตัดสินแยกต่อเจ้าเมื่อครบ {SH.SH_NEED} ไม้ที่ราคาปิดเรตเดิม: CLV ≥ +1.0% และ z ≥ 2")
        for bid, nm in SH.SH_BOOKS.items():
            r = r_sh[bid]
            st.markdown(f"**{nm}** · {r['verdict']}")
            st.dataframe(_crit_df(r["crit"]), hide_index=True, use_container_width=True)
            fo, ag = r["moved"]
            if fo or ag:
                st.caption(f"เรตเปลี่ยนก่อนปิด: เข้าข้าง {fo} · สวน {ag} (ดูประกอบ)")
            if r["rows"]:
                st.caption("ผลจริง (ดูประกอบ ไม่อยู่ในเกณฑ์): " + AR.text(AR.summary(r["rows"], SH.line_sharp)))
        try:
            cur = SH.open_rows(AO.load(DATA_DIR).get("sharp") or {})
        except Exception:  # noqa
            cur = []
        if cur:
            st.caption("ไม้ล่าสุด (รวมที่ยังไม่เตะ · ไม่ใช่คำสั่งแทง)")
            st.dataframe(pd.DataFrame([_sh_row(f) for f in _by_ko(cur, True)]), hide_index=True, use_container_width=True)
        else:
            st.caption("ยังไม่มีไม้ (ต้องมีการดึงราคาอย่างน้อย 2 รอบก่อน)")


def _vl_row(f, done=False):
    import apiodds as AO
    import apiresult as AR
    import apivalue as VL
    ln = f["line"]
    row = {"เตะ": f["ko"][5:], "คู่": f["name"], "ลีก": f.get("league", ""), "ตลาด": "แฮนดิแคป" if f["kind"] == "hdp" else "สูง/ต่ำ",
           "ฝั่ง": VL.SIDE_TH[(f["kind"], f["side"])],
           "เรต": _hdp_txt(ln if f["side"] == "a" else -ln) if f["kind"] == "hdp" else f"{ln:g}",
           "น้ำ": f"{f['w']:.2f} {(VL.VAL_BET | VL.VAL365_BET).get(str(f.get('bid')), AO.book_label(f.get('bid')))}",
           "น้ำยุติธรรม (Pinnacle)": f"{1 / f['p'] - 1:.2f}" if f.get("p") else "—",
           "ได้เปรียบ": f"{f['ev']:+.1%}", "เจอเมื่อ": f["at"][5:], "ก่อนเตะ": f"{f['lead'] // 60} ชม. {f['lead'] % 60} น."}
    if done:
        cl = f.get("close") or {}
        row["CLV (Pinnacle ปิด)"] = ("ไม่มีราคาปิด" if not cl else f"{cl['clv']:+.1%}" if cl.get("clv") is not None
                                    else ("Pinnacle ขยับเรตเข้าข้าง" if cl.get("dir") == "for" else "Pinnacle ขยับเรตสวน"))
        row["CLV (ค่ากลางทุกเจ้า)"] = f"{cl['clv_c']:+.1%}" if cl.get("clv_c") is not None else "—"
        row["ผลจริง"] = AR.cell(f, VL.line_value) if f.get("res") is not None else "—"
    return row


def value_panel(store_):
    """หน้าแรก (20 ธ.ค. 2026 รื้อระบบ ขั้นแรก): ราคาของเจ้าที่แทงได้จริง ที่ดีกว่าราคายุติธรรมของ Pinnacle (⑨ apivalue)"""
    import apiodds as AO
    import apivalue as VL
    import pandas as pd
    bk = " / ".join(list(VL.VAL_BET.values()) + list(VL.VAL365_BET.values()))
    st.markdown(f"#### 💰 ราคา {bk} ที่ดีกว่าราคายุติธรรม")
    refresh_button(store_, "vp")
    st.caption(f"ไม่ทายผล ไม่วิเคราะห์ทีม: ทุกครั้งที่ดึงราคา เทียบน้ำของ {bk} กับราคายุติธรรมของ Pinnacle (ตัดค่าต๋ง) ในเรตเดียวกัน "
               f"→ ได้เปรียบ ≥ {VL.VAL_EV:.0%} ขึ้นตาราง · เห็นก่อนเตะ {VL.VAL_LEAD[0]} นาที – {VL.VAL_LEAD[1] // 60} ชม. · ข้อมูลช้า 2 นาที "
               "ราคาอาจเปลี่ยนแล้ว ตรวจน้ำจริงก่อนทุกครั้ง · ตอนนี้เป็นไม้กระดาษจนกว่า ⑨ จะผ่านเกณฑ์")
    try:
        db_ = AO.load(DATA_DIR)
    except Exception:  # noqa
        db_ = {}
    for vk, (books, sk, nm) in VL.SETS.items():         # ⑨ Sbobet · ⑨b Bet365 (ตัวนับแยก เกณฑ์เดียวกัน)
        r = VL.stats(store_.state.get(sk) or [], " / ".join(books.values()))
        st.markdown(f"**{nm}** · {r['verdict']}" + (f" · CLV เฉลี่ย {r['mean']:+.2%}" if r["mean"] is not None else "")
                    + (f" · z {r['z']:.2f}" if r["z"] is not None else ""))
        cur = VL.open_rows(db_.get(vk) or {}, AO._now())
        if cur:
            st.dataframe(pd.DataFrame([_vl_row(f) for f in _by_ko(cur)]), hide_index=True, use_container_width=True)
        else:
            st.caption("ตอนนี้ยังไม่มีคู่ที่ราคาดีกว่าเกณฑ์ (สแกนทุกครั้งที่ดึงราคา อย่างน้อยทุก 50 นาที เมื่อแอปตื่นอยู่)")
        done = sorted(r["rows"], key=lambda f: f.get("ko", ""), reverse=True)[:15]
        if done:
            with st.expander(f"{nm}: ไม้ที่เตะแล้วล่าสุด ({len(r['rows'])} ไม้ทั้งหมด)"):
                st.dataframe(pd.DataFrame([_vl_row(f, True) for f in done]), hide_index=True, use_container_width=True)


def _news_verdict(state):
    try:
        import aiauto as AIA
        r = AIA.stats(state)
        return f'มีข่าว: {r["news"]["verdict"]} · ไม่มีข่าว: {r["none"]["verdict"]}'
    except Exception as e_:  # noqa
        return f"คำนวณไม่ได้: {type(e_).__name__}"


def api_news_section(store_):
    """⑩ ข่าวอธิบายราคาขยับ (aiauto.py · 21 ธ.ค. 2026)"""
    import aiauto as AIA
    import pandas as pd
    r = AIA.stats(store_.state)
    with st.expander(f"⑩ ข่าวอธิบายราคาขยับ · {_news_verdict(store_.state)}"):
        st.caption(f"เริ่มนับ {AIA.AIN_FROM} (คุณสั่ง 21 ธ.ค. 2026 · เกณฑ์เขียนไว้ก่อนเริ่มนับ) · ไม้ ⑤/⑧ ที่นับเข้าการทดสอบ → Gemini + Google Search ค้น 1 ครั้งต่อคู่/ตลาด/ฝั่ง "
                   f"(ต้องเหลือ ≥ {AIA.AIN_MIN_LEAD} นาทีก่อนเตะ · ไม่เกิน {AIA.AIN_DAY_MAX} ครั้ง/วัน): มีข่าวที่เผยแพร่ก่อนเวลาที่เห็นราคาขยับ และหนุนฝั่งที่ขยับไปไหม "
                   "· ป้ายตัดสินจากข้อเท็จจริงที่มีแหล่งและวันที่ ไม่เชื่อป้ายของ AI ตรง ๆ · ไม่ชัด = ไม่นับ "
                   f"· หน่วยนับ = คู่/ตลาด/ฝั่ง (CLV ของไม้ ⑤ ก่อน ไม่งั้น ⑧ ที่เห็นก่อน) · ตัดสินแยก 2 กลุ่มเมื่อครบ {AIA.AIN_NEED} ไม้: CLV ≥ +1.0% และ z ≥ 2")
        rows = [{"กลุ่ม": AIA.LABEL_TH[k], "ไม้ที่ปิดแล้ว": f'{r[k]["n"]}/{AIA.AIN_NEED}',
                 "CLV เฉลี่ย": "—" if r[k]["mean"] is None else f'{r[k]["mean"]:+.2%}',
                 "z": "—" if r[k]["z"] is None else f'{r[k]["z"]:+.2f}', "ผล": r[k]["verdict"]} for k in ("news", "none")]
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        st.caption(f'ไม่ชัด (ไม่นับ) {r["unclear"]} ไม้ · รอราคาปิด {r["open"]} ไม้ · ส่วนต่างระหว่าง 2 กลุ่มดูประกอบเท่านั้น')
        d = AIA.load(DATA_DIR)
        ls = sorted(d["news"].values(), key=lambda x: x.get("seen") or "", reverse=True)[:40]
        if ls:
            st.markdown("**ค้นข่าวล่าสุด**")
            st.dataframe(pd.DataFrame([{
                "เห็นราคาขยับ": (x.get("seen") or "")[5:16], "เตะ": (x.get("ko") or "")[5:16], "คู่": x.get("name") or "",
                "ฝั่งที่ขยับไป": AIA._side_text(x.get("kind"), x.get("side")), "ป้าย": AIA.LABEL_TH.get(x.get("label"), x.get("label")),
                "สรุป": x.get("summary") or x.get("err") or "",
                "ข่าว": " · ".join(f'{f_.get("fact", "")} ({f_.get("source", "")} {f_.get("date", "")})' for f_ in (x.get("facts") or [])[:3])}
                for x in ls]), hide_index=True, use_container_width=True)


def _dir_verdict(state):
    try:
        import aidir as AID
        return AID.stats(state)["all"]["verdict"]
    except Exception as e_:  # noqa
        return f"คำนวณไม่ได้: {type(e_).__name__}"


def api_dir_section(store_):
    """⑪ AI ทายทิศราคาปิด (aidir.py · 21 ธ.ค. 2026)"""
    import aidir as AID
    import aiauto as AIA
    import pandas as pd
    r = AID.stats(store_.state)
    with st.expander(f"⑪ AI ทายทิศราคาปิด · {r['all']['verdict']}"):
        st.caption(f"เริ่มนับคู่ที่เตะตั้งแต่ {AID.AID_FROM} (คุณเลือก 21 ธ.ค. 2026 · เกณฑ์เขียนไว้ก่อนเริ่มนับ) · คู่ในคิว ⚡ วิเคราะห์จาก API "
                   f"→ {AID.AID_WIN[0]}–{AID.AID_WIN[1]} นาทีก่อนเตะ Gemini + Google Search ทาย 1 ครั้งต่อคู่ (ไม่เกิน {AID.AID_DAY_MAX} คู่/วัน) "
                   "ว่าราคาแฮนดิแคป/สูงต่ำจะไหลไปฝั่งไหนก่อนเตะ (หรือไม่ทาย) · ราคาเข้า = น้ำดีสุดที่เรตค่ากลางตอนทาย · "
                   f"ราคาปิด = ชุดสุดท้ายก่อนเตะ ≤ {AID.AID_CLOSE_MAX} นาที เรตเดิม · ผ่านเมื่อครบ {AID.AID_NEED} ไม้: CLV ≥ +1.0% และ z ≥ 2 "
                   "· แยกตลาด/ทายทิศถูก ดูประกอบเท่านั้น")
        rows = [{"กลุ่ม": nm, "ไม้ที่มี CLV": f'{g["n"]}/{AID.AID_NEED}', "CLV เฉลี่ย": "—" if g["mean"] is None else f'{g["mean"]:+.2%}',
                 "z": "—" if g["z"] is None else f'{g["z"]:+.2f}', "ผล": g["verdict"]}
                for nm, g in (("รวม (ตัดสิน)", r["all"]), ("แฮนดิแคป (ดูประกอบ)", r["hdp"]), ("สูง/ต่ำ (ดูประกอบ)", r["ou"]))]
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        h = r["hit"]
        st.caption(f"ทายทิศถูก {h[0]}/{h[1]}" + (f" ({h[0] / h[1]:.0%})" if h[1] else "")
                   + f" · เรตเปลี่ยน (ไม่นับ CLV) {r['line']} · ไม่มีราคาปิด {r['noclose']} · รอราคาปิด {r['open']} คู่")
        d = AIA.load(DATA_DIR)
        ls = sorted((d.get("dir") or {}).values(), key=lambda x: x.get("at") or "", reverse=True)[:40]
        if ls:
            out = []
            for x in ls:
                pk, rs = x.get("picks") or {}, x.get("res") or {}
                tx = []
                for k in AID.KINDS:
                    if k in pk:
                        c = (rs.get(k) or {}).get("clv")
                        tx.append(f'{AID.KIND_TH[k]}: {AID.side_text(k, pk[k]["side"], x.get("name"))} @{pk[k]["w"]:.2f}'
                                  + (f" → CLV {c:+.1%}" if c is not None else ""))
                out.append({"ทาย": (x.get("at") or "")[5:16], "เตะ": (x.get("ko") or "")[5:16], "คู่": x.get("name") or "",
                            "ทายว่าไหลไป": " · ".join(tx) or "ไม่ทาย", "เหตุผล": x.get("why") or x.get("err") or "",
                            "ข่าว": " · ".join(f'{f_.get("fact", "")} ({f_.get("source", "")} {f_.get("date", "")})' for f_ in (x.get("facts") or [])[:3])})
            st.dataframe(pd.DataFrame(out), hide_index=True, use_container_width=True)


def team_map_ui():
    """🔗 ตารางจับคู่ทีม iSports ↔ API-Football (teammap.py · 21 ธ.ค. 2026)"""
    try:
        import teammap as TM
        import pandas as pd
        sm = TM.summary(page_store().state, DATA_DIR)
    except Exception as e_:  # noqa
        st.caption(f"ตารางจับคู่ทีมใช้ไม่ได้: {type(e_).__name__}")
        return
    by = " · ".join(f"{TM.SRC_TH.get(k, k)} {v}" for k, v in sm["by"].items())
    la = sm.get("last") or {}
    st.caption(f"🔗 ตารางจับคู่ทีม iSports ↔ API-Football: {sm['teams']} ทีม ({by or '—'}) · {sm['leagues']} ลีก · ขัดกัน {sm['conf']} "
               f"· ใช้ API-Football วันนี้ {sm['af_today']}/{TM.TM_AF_DAY} ครั้ง · Gemini {sm['gem_today']}/{TM.TM_GEM_DAY} ครั้ง "
               "· ใช้ตารางแข่ง iSports ที่อยู่ในแคช · ทำเองทุก 30 นาทีในเธรด API-Football (Gemini ช่วยคู่ที่กำกวมเมื่อมีค่าตั้ง Gemini)"
               + (f" · รอบล่าสุด {la.get('at')}: ดึง fixtures {la.get('af')} ครั้ง จับได้จากชื่อ {la.get('name')} คู่ · Gemini {la.get('gemini')}/{la.get('amb')} คู่" if la else "")
               + (f" · ⚠️ {sm['err']}" if sm.get("err") else "")
               + (" · ⏸️ หยุดอยู่: งดใช้ API-Football" if getattr(__import__("apifootball"), "AF_OFF", False)
                  else ("" if secret("APIFOOTBALL_KEY") else " · ⚠️ ยังไม่ได้ตั้งค่า APIFOOTBALL_KEY ใน Secrets")))
    if sm["teams"]:
        tr, lr = TM.csv_rows(DATA_DIR)
        c1, c2 = st.columns(2)
        c1.download_button("⬇️ ทีม (CSV)", pd.DataFrame(tr).to_csv(index=False).encode("utf-8-sig"), "team_map_teams.csv", "text/csv", key="tm_dl_t")
        c2.download_button("⬇️ ลีก (CSV)", pd.DataFrame(lr).to_csv(index=False).encode("utf-8-sig"), "team_map_leagues.csv", "text/csv", key="tm_dl_l")


def ai_auto_ui():
    """⏸️ พัก AI ทั้งหมด + 🤖 งาน AI เบื้องหลัง + ตารางงานที่ใช้ Gemini (24 ธ.ค. 2026 เจ้าของขอแยกให้เข้าใจว่าอะไรใช้ Gemini)"""
    try:
        import aiauto as AIA
    except Exception:  # noqa
        return
    import pandas as pd
    stt = page_store().state
    st.markdown("##### 🧠 Gemini (เสียเครดิต Google)")
    pz = bool(stt.get("ai_pause", True))
    q.GEM_PAUSED = pz
    q._GEM_PAUSE_LOADED = True
    p2 = st.toggle("⏸️ พัก Gemini ทั้งหมด (ทุกงานในตารางด้านล่าง รวมปุ่มที่กดเอง)", value=pz, key="ai_pause_t")
    if p2 != pz:
        stt["ai_pause"] = p2
        q.GEM_PAUSED = p2
        page_store().save()
        st.rerun()
    on = bool(stt.get("ai_auto", True))
    t = st.toggle("🤖 งาน Gemini เบื้องหลัง (ทำเองโดยไม่ต้องกด: แถว \"เบื้องหลัง\" ในตาราง)", value=on, key="ai_auto_t", disabled=pz)
    if t != on:
        stt["ai_auto"] = t
        page_store().save()
        st.rerun()
    d = AIA.load(DATA_DIR)
    now = AIA._now()
    try:
        import teammap as _TM
        tmu = _TM._used(_TM.load(DATA_DIR), "gem", now)
    except Exception:  # noqa
        tmu = None
    try:
        q.gem_mirror(stt)
    except Exception:  # noqa
        pass
    today = q.now_th("%Y-%m-%d")
    calls = {}
    for k, v in (stt.get("gem_calls") or {}).items():
        dd, tag, _m = k.split("|", 2)
        if dd == today:
            calls[tag] = calls.get(tag, 0) + v[0]
    o_ = get_opts()
    q.GEM_OFF = set(stt.get("gem_off") or [])
    U = "ตามจำนวนคู่ (≤ 60 คู่ · คู่ละ 2)"
    info = {"ctx": ("⚡ ค้นบริบท/ข่าวทีม ตอนวิเคราะห์อัตโนมัติ", o_["model_ctx"], U, "-"),
            "ai": ("🤖 AI วิเคราะห์ให้เอง 30–90 นาทีก่อนเตะ", o_["model_ai"], AIA.AIA_DAY_MAX, AIA._used(d, "ai", now)),
            "news": ("⑩ ค้นข่าวเมื่อราคาขยับแรง", o_["model_ai"], AIA.AIN_DAY_MAX, AIA._used(d, "news", now)),
            "dir": ("⑪ ทายทิศราคาปิด", o_["model_ai"], 40, AIA._used(d, "dir", now)),
            "daily": ("📰 สรุปรายวัน (08:00)", o_["model_ai"], "1 ครั้ง", "-"),
            "weekly": ("🗓️ ทบทวนรายสัปดาห์ (จันทร์ 09:00)", o_["model_sum"], "1 ครั้ง/สัปดาห์", "-"),
            "tm": ("🔗 ช่วยเลือกคู่ทีมที่กำกวม (ตารางจับคู่ทีม)", o_["model_ai"], 10, tmu if tmu is not None else "-"),
            "btn": ("🤖 ปุ่ม AI วิเคราะห์ / อ่านรูป / ค้นบริบทตอนวิเคราะห์จากรูป", o_["model_ai"], "-", "-"),
            "rp": ("🔬 ปุ่มวิเคราะห์ตามสั่ง", o_["model_sum"], "-", "-")}
    keys, rows = [], []
    for k, tags, bg in q.GEM_JOBS:
        nm, mdl, cap, used = info[k]
        if pz:
            stt_ = "⏸️ พักทั้งหมด"
        elif k in q.GEM_OFF:
            stt_ = "⛔ ปิดรายตัว"
        elif bg and not on:
            stt_ = "⛔ ปิดงานเบื้องหลัง"
        else:
            stt_ = "✅ ทำงาน" if bg else "✅ กดได้"
        keys.append(k)
        rows.append({"เปิด": k not in q.GEM_OFF, "งานที่ใช้ Gemini": nm, "ทำเมื่อ": "เบื้องหลัง" if bg else "กดเอง",
                     "โมเดล": str(mdl), "เพดาน/วัน": str(cap), "ใช้วันนี้": str(used),
                     "ยิงจริงวันนี้": str(sum(calls.get(t, 0) for t in tags)), "สถานะ": stt_})
    st.caption("ติ๊กช่อง \"เปิด\" เพื่อเปิด/ปิดแต่ละงาน (บันทึกทันที) · งานจะทำได้ต้องเปิดรายตัว + ไม่พักทั้งหมด "
               "+ งานเบื้องหลังต้องเปิดสวิตช์ 🤖 ด้วย")
    ed = st.data_editor(pd.DataFrame(rows), hide_index=True, use_container_width=True, key="gem_jobs_ed",
                        disabled=[c for c in rows[0] if c != "เปิด"],
                        column_config={"เปิด": st.column_config.CheckboxColumn("เปิด", width="small")})
    off = sorted(k for k, v in zip(keys, list(ed["เปิด"])) if not bool(v))
    if off != sorted(stt.get("gem_off") or []):
        stt["gem_off"] = off
        q.GEM_OFF = set(off)
        page_store().save()
        st.rerun()
    st.caption("ยิงจริง = นับทุกคำขอที่ส่งถึง Google รวมลองซ้ำ · งานค้นเว็บ (⚡ 🤖 ⑩ ⑪) คิดค่าค้นหาเพิ่ม · "
               f"เธรด AI: {AIA.STATUS.get('state')}" + (f" ({AIA.STATUS['err']})" if AIA.STATUS.get("err") else ""))
    st.caption("✅ ไม่ใช้ Gemini เลย (ไม่เสียเครดิต Google): ราคาทุกระบบ ④–⑬, ตารางแข่ง/สกอร์/บันทึกผลอัตโนมัติ, ⚽ นาทีประตู/ใบแดง/xG, "
               "😴 วันพัก/ตัวเจ็บ, ฟอร์ม/H2H/อันดับ (API-Football) · คลังย้อนหลัง (iSports) · บทสรุป 📌 และสถิติ 🏁 (คำนวณในแอป) · Telegram")
    gem_calls_view(stt)


def gem_calls_view(stt):
    """🧮 การเรียก Gemini จริง แยกงาน/โมเดล (24 ธ.ค. 2026 เจ้าของ: เครดิตลดเร็วผิดปกติ) · รวมลองซ้ำและหมดเวลา"""
    import pandas as pd
    try:
        q.gem_mirror(stt)                                 # รวมตัวนับในหน่วยความจำกับที่เก็บไว้ใน state (ไม่บันทึกจากที่นี่)
    except Exception:  # noqa
        pass
    gc = stt.get("gem_calls") or {}
    with st.expander("🧮 การเรียก Gemini (นับทุกครั้งที่ยิงจริง รวมลองซ้ำ/หมดเวลา)"):
        if not gc:
            st.caption("ยังไม่มีการนับ (เริ่มนับตั้งแต่อัปเดตนี้)")
            return
        days = sorted({k[:10] for k in gc}, reverse=True)
        day = st.selectbox("วัน", days, key="gem_day")
        rows = []
        for k, v in gc.items():
            d, tag, model = k.split("|", 2)
            if d == day:
                rows.append({"งาน": tag, "โมเดล": model, "ยิง": v[0], "หมดเวลา": v[1], "ผิดพลาด": v[2]})
        rows.sort(key=lambda r: -r["ยิง"])
        tot = sum(r["ยิง"] for r in rows)
        st.caption(f"รวม {tot} ครั้ง · หมดเวลา {sum(r['หมดเวลา'] for r in rows)} · ผิดพลาด {sum(r['ผิดพลาด'] for r in rows)} "
                   "· คำขอที่หมดเวลา Google ยังคิดเงิน · งานค้นเว็บ (⑩ ⑪ 🏷️ 🤖 ⚡) คิดค่าค้นหาเพิ่มต่อครั้ง")
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)


def api_value_section(r_vl, book="Sbobet", tag="⑨"):
    import apiresult as AR
    import apivalue as VL
    import pandas as pd
    frm = VL.VAL365_FROM if book == "Bet365" else VL.VAL_FROM
    why = "คุณสั่ง 22 ธ.ค. 2026 ตัวนับแยกของ Bet365 กฎเดียวกับ ⑨ ทุกข้อ" if book == "Bet365" else "คุณสั่งรื้อระบบ 20 ธ.ค. 2026"
    with st.expander(f"{tag} ราคา {book} ดีกว่าราคายุติธรรม Pinnacle · {r_vl['verdict']}"):
        st.caption(f"เริ่มนับ {frm[:10]} ({why} · เกณฑ์เขียนไว้ก่อนเริ่มนับ) · ราคายุติธรรม = Pinnacle ตัดค่าต๋ง "
                   f"· {book} เรตเดียวกันให้น้ำจนได้เปรียบ ≥ {VL.VAL_EV:.0%} · เห็นก่อนเตะ {VL.VAL_LEAD[0]} นาที – "
                   f"{VL.VAL_LEAD[1] // 60} ชม. · คู่ละตลาดละ 1 ไม้ · ไม่เกิน {VL.VAL_DAY_MAX} ไม้/วัน · CLV = (1 + น้ำที่แทง) × โอกาสยุติธรรมของ "
                   f"Pinnacle ตอนปิด (≤ {VL.VAL_CLOSE_MAX} นาทีก่อนเตะ · ดึงเพิ่ม 1 ครั้งถ้ายังไม่มี) − 1 · ตัดสินเมื่อครบ {VL.VAL_NEED} ไม้ที่ "
                   "Pinnacle ปิดเรตเดิม: CLV ≥ +1.0% และ z ≥ 2")
        st.dataframe(_crit_df(r_vl["crit"]), hide_index=True, use_container_width=True)
        fo, ag = r_vl["moved"]
        if fo or ag:
            st.caption(f"Pinnacle เปลี่ยนเรตก่อนปิด: เข้าข้าง {fo} · สวน {ag} (ดูประกอบ)")
        if r_vl["noclose"]:
            st.caption(f"ไม่มีราคาปิด {r_vl['noclose']} ไม้ (ไม่นับใน CLV)")
        if r_vl["rows"]:
            st.caption("ผลจริง (ดูประกอบ ไม่อยู่ในเกณฑ์): " + AR.text(AR.summary(r_vl["rows"], VL.line_value)))
            st.dataframe(pd.DataFrame([_vl_row(f, True) for f in sorted(r_vl["rows"], key=lambda f: f.get("ko", ""), reverse=True)]),
                         hide_index=True, use_container_width=True)


def api_flow_section(r_fl, state=None):
    import apiflow as FL
    import apiresult as AR
    with st.expander(f"⑦ ทฤษฎีราคาไหล · {r_fl['verdict']}"):
        st.caption(f"ทฤษฎีของคุณ (19 ธ.ค. 2026) ทดสอบทุกคู่ใน API ตั้งแต่ {FL.FL_FROM[:10]} · ตัดสินที่รอบดึงราคา {FL.FL_DEC[0]}–{FL.FL_DEC[1]} นาทีก่อนเตะ "
                   f"· สูง/ต่ำ (กฎรุ่น 2 ของคุณ · นับใหม่ตั้งแต่ 19 ธ.ค.): ฝั่งหลัก = สูง · ไหลขึ้น + น้ำสูงเปลี่ยนจากเปิด → น้ำ < {FL.FL_OU_WMAX:.2f} แทงสูง · ≥ {FL.FL_OU_WMAX:.2f} แทงต่ำ "
                   f"· แฮนดิแคป (กฎรุ่น 2 ของคุณ): ต่อมากขึ้น + น้ำทีมต่อต่ำกว่าเปิด หรือไม่เกิน {FL.FL_HDP_WMAX:.2f} → ทีมต่อ · ต่อน้อยลงเรื่อย ๆ → ทีมรอง · ไหลลงเรื่อย ๆ = ไม่เคยเด้งกลับ "
                   f"และยังไหลต่อเทียบราว 3 ชม. ก่อน · แทงที่ราคาดีที่สุดในเรตนั้น วัดกับราคายุติธรรมตอนปิด (≤ {FL.FL_CLOSE_MAX} นาทีก่อนเตะ) "
                   f"· ตัดสินแยกแต่ละตลาดเมื่อครบ {FL.FL_NEED} ไม้ที่ราคาปิดเรตเดิม "
                   f"· **กฎรุ่น 3 (20 ธ.ค.):** เจ้าน้อยกว่า {FL.FL_MIN_BOOKS} → ข้าม · ต้องมีอีกตลาดยืนยันด้วยเรต: "
                   f"แฮนดิแคปไหลขึ้น/ลง ↔ เส้นสูง/ต่ำสูงขึ้น/ต่ำลง · สูง/ต่ำไหลขึ้น ↔ ทีมต่อต่อมากขึ้น · สูง/ต่ำไหลลง ↔ แฮนดิแคปไหลไปทางทีมรอง · อีกตลาดนิ่งหรือสวน → ข้าม "
                   f"· **กฎรุ่น 4 (21 ธ.ค. · นับใหม่ทั้งสองตลาด):** รุ่น 3 + น้ำฝั่งหลักตอนเปิดต้องไม่ต่ำกว่า {FL.FL_WOPEN_MIN:.2f} "
                   f"และตอนตัดสินต้องไม่เกิน {FL.FL_WNOW_MAX:.2f} · ไม่มีน้ำ → ข้าม "
                   f"· **กฎรุ่น 5 (26 ธ.ค. · นับใหม่ทั้งสองตลาดตั้งแต่ {FL.FL_FROM}):** รุ่น 4 ทุกข้อ แต่เจ้าขั้นต่ำ 6 → {FL.FL_MIN_BOOKS} "
                   "(API-Football มีเจ้าน้อย รุ่น 4 จึงไม่มีไม้เลย)")
        f_ = lambda x: "—" if x is None else f"{x:+.2%}"
        for kind, nm in (("hdp", "แฮนดิแคป"), ("ou", "สูง/ต่ำ")):
            r = r_fl[kind]
            st.markdown(f"**{nm}** · {r['verdict']}")
            st.dataframe(_crit_df(r["crit"]), hide_index=True, use_container_width=True)
            st.caption("แยกตามกฎ (ดูประกอบ): " + " · ".join(
                f"{FL.RULE_TH[k]} {v[0]} ไม้ CLV {f_(v[1])}" for k, v in r["by_rule"].items()))
            fo, ag = r["moved"]
            if fo or ag:
                st.caption(f"เรตเปลี่ยนก่อนปิด: เข้าข้าง {fo} · สวน {ag} (ดูประกอบ)")
            st.caption("ผลจริง (ดูประกอบ ไม่อยู่ในเกณฑ์): " + AR.text(AR.summary(r["rows"], FL.line_flow)))
        api_flow_all(state)


def trend_now(key):
    """🌊 ⑬ คู่ที่เข้าเกณฑ์ตอนนี้ (ยังไม่เตะ · ใกล้เตะก่อน) · 22 ธ.ค. 2026 เจ้าของขอให้เห็นโดยไม่ต้องเปิดกล่อง"""
    import apitrend as TR
    import apiodds as AO
    import pandas as pd
    t = AO._fmt(AO._now())
    try:
        tr = AO.load(DATA_DIR).get("trend") or {}
    except Exception:  # noqa
        tr = {}
    fs = _by_ko([f for f in (tr.get("flags") or {}).values() if f.get("ko", "") > t])
    head = f"🌊 ⑬ ราคาไหลต่อเนื่อง · คู่ที่เข้าเกณฑ์ตอนนี้ ({len(fs)})"
    st.markdown(f"**{head}**" if key == "ps" else f"#### {head}")    # แท็บราคา: หัวขนาดเดียวกับ ⑦
    st.caption(f"เรตไหลจากเรตเปิด ≥ {TR.TR_STEP} ช่วงไม่เคยถอยกลับ + น้ำฝั่งที่ไหลไปต่ำกว่าน้ำเปิด → แทงฝั่งนั้น · ตัดสินตอน "
               f"{TR.TR_DEC[0]}–{TR.TR_DEC[1]} นาทีก่อนเตะ (ก่อนหน้านั้นยังไม่ขึ้น) · ข้อมูลช้า 2 นาที ตรวจน้ำจริงก่อนทุกครั้ง "
               "· ไม้กระดาษจนกว่า ⑬ จะผ่านเกณฑ์ · ผลและคู่ที่เตะแล้วอยู่ในกล่อง ⑬ แท็บราคา")
    if not fs:
        st.caption("ยังไม่มีคู่ที่เข้าเกณฑ์ตอนนี้")
        return
    st.dataframe(pd.DataFrame([{
        "เตะ": f["ko"][11:] if f["ko"][:10] == t[:10] else f["ko"][5:], "คู่": f.get("name"), "ลีก": f.get("league"),
        "ตลาด": "แฮนดิแคป" if f["kind"] == "hdp" else "สูง/ต่ำ", "แทง": TR.SIDE_TH.get((f["kind"], f["side"])),
        "เรต": _hdp_txt(f["line"] if f["side"] == "a" else -f["line"]) if f["kind"] == "hdp" else f"{f['line']:g}",
        "น้ำดีสุด": f"{f['w']:.2f}", "เจ้า": AO.book_label(f.get("book")) if f.get("book") is not None else "",
        "เรตเปิด": (_hdp_txt(f["open"][0] if f["side"] == "a" else -f["open"][0]) if f["kind"] == "hdp" else f"{f['open'][0]:g}") if f.get("open") else "",
        "ไหล (ช่วง)": f.get("steps"), "น้ำเปิด → ตอนนี้": f'{(f.get("w_open") or 0):.2f} → {(f.get("w_now") or 0):.2f}',
        "กฎ": TR.RULE_TH.get(f.get("rule"), f.get("rule")), "นับ": "✅" if TR.counted(f) else "—"} for f in fs]),
        hide_index=True, use_container_width=True)


def perbook_section(state):
    """⑮ ราคาไหลรายเจ้า: ⑤ ⑦ ⑬ ⑧ × Pinnacle/Bet365/Sbobet/1xBet วัดด้วยราคาปิด Pinnacle (perbook · 29 ธ.ค. 2026 เจ้าของขอ)"""
    import perbook as PB
    import apiresult as AR
    import pandas as pd
    xs = PB.stats(state)
    nn = sum(len(x["rows"]) for x in xs)
    with st.expander(f"⑮ ราคาไหลรายเจ้า · ⑤ ⑦ ⑬ ⑧ × 4 เจ้า · {nn} ไม้ · ⛔ หยุดสร้างไม้ใหม่ตั้งแต่ {PB.PB_STOP}"):
        st.caption(f"เจ้าของขอ 29 ธ.ค. 2026 (ก่อนยกเลิกระบบที่ไม่ผ่าน ลองกับราคาเจ้าอื่น) · ตัวนับคู่ขนาน 16 ตัว นับตั้งแต่ {PB.PB_FROM} · "
                   "⑤ ⑦ ⑬ ใช้กฎเดิมทุกข้อแต่ดูราคาไหลของเจ้านั้นเจ้าเดียว แล้วแทงที่เรต/น้ำของเจ้านั้น · ⑧ ใช้เจ้านั้นเป็นเจ้านำ "
                   "(แทงราคาดีสุดในเรตค่ากลางเหมือนเดิม) · ราคาปิด ≤ 15 นาทีก่อนเตะ · CLV = (1 + น้ำที่แทง) × โอกาสยุติธรรม Pinnacle ตอนปิด − 1 "
                   f"(เรต Pinnacle เดิมเท่านั้น) · ผ่าน = {PB.PB_NEED} ไม้แรกที่ราคาปิดเรตเดิม CLV ≥ {PB.PB_CLV:+.1%} และ z ≥ {PB.PB_Z:g} · "
                   "ระบบแม่ ⑤ ⑦ ⑬ ⑧ วัดด้วยค่ากลางทุกเจ้า จึงเทียบตัวเลขกันตรง ๆ ไม่ได้ · มี 16 ตัวนับ ผ่านโดยบังเอิญได้ง่ายกว่าตัวเดียว")
        tb = []
        for x in xs:
            hd, ou = x["mk"]["hdp"], x["mk"]["ou"]
            tb.append({"ระบบ × เจ้า": x["name"][2:], "ผล": x["verdict"],
                       "CLV เฉลี่ย": "—" if x["mean"] is None else f'{x["mean"]:+.2%}', "z": "—" if x["z"] is None else f'{x["z"]:+.1f}',
                       "แฮนดิแคป": f"{hd[0]} · {hd[1]:+.1%}" if hd[0] else "—", "สูง/ต่ำ": f"{ou[0]} · {ou[1]:+.1%}" if ou[0] else "—",
                       "เรตปิดเปลี่ยน ตาม/สวน": f'{x["dir"][0]}/{x["dir"][1]}',
                       "ผลจริง": AR.text(AR.summary(x["rows"], PB.line_of)) if x["rows"] else ""})
        st.dataframe(pd.DataFrame(tb), hide_index=True, use_container_width=True)
        rows = sorted([r for x in xs for r in x["rows"]], key=lambda r: r.get("ko") or "", reverse=True)[:150]
        if rows:
            st.dataframe(pd.DataFrame([{"เตะ": (r.get("ko") or "")[5:], "คู่": r.get("name"), "ระบบ": PB.PB_SYS[r["s"]].split(" ")[0],
                                        "เจ้า": PB.PB_BOOKS.get(r["b"], r["b"]), "ฝั่ง": PB.SIDE_TH.get((r["kind"], r["side"]), ""),
                                        "เรต": r.get("line"), "น้ำ": r.get("w"),
                                        "CLV (Pinnacle)": "—" if r.get("clv") is None else f'{r["clv"]:+.1%}',
                                        "ทิศ": {"for": "ตาม", "against": "สวน"}.get(r.get("dir"), ""),
                                        "ผล": "-".join(map(str, r["res"])) if isinstance(r.get("res"), list) else (r.get("res") or "")}
                                       for r in rows]), hide_index=True, use_container_width=True)


def api_trend_section(r_tr, state):
    """⑬ ราคาไหลต่อเนื่อง + น้ำฝั่งที่ไหลไปต่ำกว่าเปิด (apitrend · 22 ธ.ค. 2026 เจ้าของขอ)"""
    import apitrend as TR
    import apiodds as AO
    import apiresult as AR
    import pandas as pd
    with st.expander(f"⑬ ราคาไหลต่อเนื่อง · {r_tr['verdict']}"):
        st.caption(f"กฎของคุณ (22 ธ.ค. 2026 · เขียนไว้ก่อนเริ่มนับ) ทุกคู่ใน API · นับไม้ที่ตัดสินตั้งแต่ {TR.TR_FROM} · ตัดสินที่รอบดึงราคา "
                   f"{TR.TR_DEC[0]}–{TR.TR_DEC[1]} นาทีก่อนเตะ: เรตไหลต่อเนื่องจากเรตเปิด ≥ {TR.TR_STEP} ช่วง (0.25) ไม่เคยถอยกลับ "
                   "และน้ำตอนนี้ของฝั่งที่ราคาไหลไปต่ำกว่าน้ำเปิดของฝั่งนั้น → แฮนดิแคปไหลลง = ทีมรอง · ไหลขึ้น = ทีมต่อ · "
                   "สูง/ต่ำไหลลง = ต่ำ · ไหลขึ้น = สูง · เจ้าน้อยกว่า "
                   f"{TR.TR_MIN_BOOKS} → ข้าม · แทงราคาดีที่สุดในเรตนั้น วัดกับราคายุติธรรมตอนปิด (≤ {TR.TR_CLOSE_MAX} นาทีก่อนเตะ) "
                   f"· ตัดสินแยกแต่ละตลาดเมื่อครบ {TR.TR_NEED} ไม้ที่ราคาปิดเรตเดิม: CLV ≥ {TR.TR_CLV:+.0%} และ z ≥ {TR.TR_Z:g} "
                   f"· **รุ่น {TR.TR_RV} (26 ธ.ค. · นับใหม่ตั้งแต่ {TR.TR_FROM}):** ราคาเปิด = ราคาแรกสุดที่แอปเห็นจาก API-Football "
                   "(ราว 12–36 ชม. ก่อนเตะ · เดิมเห็นแค่ภายใน 12 ชม. เรตจึงเท่าเปิดแทบทุกคู่) · กฎอื่นเหมือนเดิม")
        f_ = lambda x: "—" if x is None else f"{x:+.2%}"
        for kind, nm in (("hdp", "แฮนดิแคป"), ("ou", "สูง/ต่ำ")):
            r = r_tr[kind]
            st.markdown(f"**{nm}** · {r['verdict']}")
            st.dataframe(_crit_df(r["crit"]), hide_index=True, use_container_width=True)
            st.caption("แยกตามกฎ (ดูประกอบ): " + " · ".join(f"{TR.RULE_TH[k]} {v[0]} ไม้ CLV {f_(v[1])}" for k, v in r["by_rule"].items())
                       + (" · แยกตามจำนวนช่วง: " + " · ".join(f"{k} {v[0]} ไม้ CLV {f_(v[1])}" for k, v in r["by_step"].items()) if r["by_step"] else ""))
            fo, ag = r["moved"]
            if fo or ag:
                st.caption(f"เรตเปลี่ยนก่อนปิด: เข้าข้าง {fo} · สวน {ag} (ดูประกอบ)")
            st.caption("ผลจริง (ดูประกอบ ไม่อยู่ในเกณฑ์): " + AR.text(AR.summary(r["rows"], TR.line_of)))
        try:
            tr = AO.load(DATA_DIR).get("trend") or {}
        except Exception:  # noqa
            tr = {}
        sk = TR.skip_counts(tr)
        if sk:
            st.caption("ข้ามช่วง 2 วันล่าสุด: " + " · ".join(f"{TR.SKIP_TH.get(k, k)} {n}" for k, n in sorted(sk.items(), key=lambda x: -x[1])))
        sd = dict(state.get("api_trend_skip") or {})
        if sd:
            st.caption("รายวัน (ไม้ที่แทง / ข้าม): " + " · ".join(
                f'{d[5:]}: ' + " / ".join(f'{"HDP" if kd == "hdp" else "O/U"} แทง {c.get("bet", 0)} ข้าม {sum(v for k, v in c.items() if k != "bet")}'
                                          for kd, c in sorted(v.items())) for d, v in sorted(sd.items())[-7:]))
        rows = TR.all_flags(state, tr)[:200]
        if rows:
            def _ln(f):
                return _hdp_txt(f["line"] if f["side"] == "a" else -f["line"]) if f["kind"] == "hdp" else f"{f['line']:g}"

            def _cl(f):
                c = f.get("close")
                if not c:
                    return "ไม่มีราคาปิด" if f.get("close_final") or f.get("noclose") else "รอปิด"
                return f"{c['clv']:+.1%}" if c.get("clv") is not None else ("เรตขยับเข้าข้าง" if c.get("dir") == "for" else "เรตขยับสวน")
            st.dataframe(pd.DataFrame([{
                "เตะ": (f.get("ko") or "")[5:], "คู่": f.get("name"), "ลีก": f.get("league"),
                "ตลาด": "แฮนดิแคป" if f["kind"] == "hdp" else "สูง/ต่ำ", "กฎ": TR.RULE_TH.get(f.get("rule"), f.get("rule")),
                "ฝั่ง": TR.SIDE_TH.get((f["kind"], f["side"])), "ช่วง": f.get("steps"), "เรต": _ln(f), "น้ำที่แทง": f"{f['w']:.2f}",
                "เจ้า": AO.book_label(f.get("book")) if f.get("book") is not None else "",
                "น้ำเปิด → ตอนนี้": f'{(f.get("w_open") or 0):.2f} → {(f.get("w_now") or 0):.2f}',
                "CLV": _cl(f), "ผลจริง": AR.cell(f, TR.line_of), "นับ": "✅" if TR.counted(f) else "—"} for f in rows]),
                hide_index=True, use_container_width=True)
        else:
            st.caption("ยังไม่มีไม้ (ระบบตัดสินที่รอบดึงราคา 30–90 นาทีก่อนเตะ)")


def api_flow_all(state):
    """📋 ไม้ ⑦ ทั้งหมด (ที่เก็บในชีต + ในเครื่อง) · กรองได้ · ผลได้เสีย · ดาวน์โหลด CSV (19 ธ.ค. 2026 ผู้ใช้ขอ: ดูง่ายแบบในโปรแกรม)"""
    import apiflow as FL
    import apiodds as AO
    import apiresult as AR
    import pandas as pd
    try:
        fl = AO.load(DATA_DIR).get("flow") or {}
    except Exception:  # noqa
        fl = {}
    allf = FL.all_flags(state or {}, fl)
    st.markdown(f"**📋 ไม้ทั้งหมด** · {len(allf)} ไม้ (ที่เก็บในชีต + ที่ยังไม่เตะ)")
    if not allf:
        st.caption("ยังไม่มีไม้")
        return
    c1, c2, c3 = st.columns(3)
    mk = c1.selectbox("ตลาด", ["ทั้งหมด", "แฮนดิแคป", "สูง/ต่ำ"], key="fl_all_mk")
    days = sorted({f.get("ko", "")[:10] for f in allf}, reverse=True)
    dy = c2.selectbox("วันที่เตะ", ["ทุกวัน"] + days, key="fl_all_day")
    only = c3.checkbox("เฉพาะที่นับเข้าการทดสอบ", value=True, key="fl_all_cnt")
    rows = [f for f in allf if (mk == "ทั้งหมด" or (f["kind"] == "hdp") == (mk == "แฮนดิแคป"))
            and (dy == "ทุกวัน" or f.get("ko", "").startswith(dy)) and (not only or FL.counted(f))]
    rl = sorted({f.get("rule") for f in rows if f.get("rule")})
    if len(rl) > 1:
        pick = st.multiselect("กฎ", [FL.RULE_TH.get(r, r) for r in rl], key="fl_all_rule")
        if pick:
            rows = [f for f in rows if FL.RULE_TH.get(f.get("rule"), f.get("rule")) in pick]
    done = [f for f in rows if f.get("res") is not None]
    clv = [f["close"]["clv"] for f in rows if (f.get("close") or {}).get("clv") is not None]
    st.caption(f"{len(rows)} ไม้ · ผลจริง: " + AR.text(AR.summary(done, FL.line_flow))
               + (f" · CLV เฉลี่ย {sum(clv) / len(clv):+.2%} ({len(clv)} ไม้ที่ราคาปิดเรตเดิม)" if clv else ""))
    if rows:
        rows = _by_ko(rows, True)
        view = pd.DataFrame([_fl_row(f) for f in rows])
        st.dataframe(view, hide_index=True, use_container_width=True, height=min(38 * len(rows) + 40, 600))
        d1, d2 = st.columns(2)
        d1.download_button("⬇️ ดาวน์โหลด CSV (แบบในตารางนี้)", view.to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"flow7_{q.now_th('%Y%m%d_%H%M')}.csv", mime="text/csv", key="fl_all_dl", use_container_width=True)
        d2.download_button("⬇️ CSV ละเอียด (ตัวเลขแยกช่อง ไว้คำนวณ)", pd.DataFrame([FL.export_row(f) for f in rows]).to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"flow7_raw_{q.now_th('%Y%m%d_%H%M')}.csv", mime="text/csv", key="fl_all_dl_raw", use_container_width=True)
    sk = (state or {}).get("api_flow_skip") or {}
    if sk:
        st.caption("คู่ที่ตัดสินแล้วรายวัน (แทง + ข้ามแยกเหตุ · นับเฉพาะคู่ที่มีรอบดึงราคาช่วง 30–90 นาทีก่อนเตะ ตอนเซิร์ฟเวอร์ทำงาน)")
        out = []
        for d in sorted(sk, reverse=True):
            for kind, nm in (("hdp", "แฮนดิแคป"), ("ou", "สูง/ต่ำ")):
                c = sk[d].get(kind) or {}
                if c:
                    out.append({"วันที่เตะ": d, "ตลาด": nm, "แทง": c.get("bet", 0), "ข้าม": sum(v for k, v in c.items() if k != "bet"),
                                "เหตุที่ข้าม": " · ".join(f"{FL.SKIP_TH.get(k, k)} {v}" for k, v in sorted(c.items(), key=lambda x: -x[1]) if k != "bet")})
        st.dataframe(pd.DataFrame(out), hide_index=True, use_container_width=True)


def api_move_par_section(store_, r_mv, r_par):
    import apimove as MV
    import apipar as PA
    import pandas as pd
    import verdict as V
    with st.expander(f"⑤ ตามราคาขยับแรง · {r_mv['verdict']}"):
        st.caption(f"ทุกครั้งที่ค่ากลางทั้งตลาดขยับแรง (เริ่มนับ {MV.MV_FROM[:10]}): สมมติแทงฝั่งที่ตลาดหนุนทันทีที่เห็น ที่ราคาดีที่สุดในเรตนั้น "
                   f"แล้ววัดกับราคายุติธรรมตอนปิด · คู่ละตลาดละ 1 ไม้ · นับเฉพาะที่เห็นก่อนเตะ {MV.MV_LEAD[0] // 60}–{MV.MV_LEAD[1] // 60} ชม. "
                   f"และราคาปิดไม่เกิน {MV.MV_CLOSE_MAX} นาทีก่อนเตะ (ไม่ดึงเพิ่มเพื่อไม้เหล่านี้ จึงได้ราคาปิดเฉพาะคู่ที่มีรอบดึงช่วงนั้น) "
                   f"· ตัดสินเมื่อครบ {MV.MV_NEED} ไม้ที่ราคาปิดเรตเดิม")
        st.dataframe(_crit_df(r_mv["crit"]), hide_index=True, use_container_width=True)
        fo, ag = r_mv["moved"]
        if fo or ag:
            st.caption(f"เรตเปลี่ยนอีกก่อนปิด: ขยับต่อ {fo} · ย้อนกลับ {ag} (ดูประกอบ ไม่อยู่ในเกณฑ์)")
        import apiresult as AR
        st.caption("ผลจริง (ดูประกอบ ไม่อยู่ในเกณฑ์ · แทงฝั่งที่ตลาดหนุนที่ราคาดีที่สุดตอนเห็น): " + AR.text(AR.summary(r_mv["rows"], AR.line_move)))
        of, oa = r_mv["ours"]
        if of or oa:
            st.caption(f"คู่ของเรา: ตลาดขยับแรงเข้าข้างไม้ระบบ {of} · สวน {oa}")
        if r_mv["rows"]:
            st.dataframe(pd.DataFrame([_mv_row(f) for f in _by_ko(r_mv["rows"], True)[:60]]), hide_index=True, use_container_width=True)
    with st.expander(f"⑥ วิเคราะห์คู่ขนานด้วยราคา API · {_par_verdict(r_par)}"):
        st.caption(f"ทุกคู่ที่วิเคราะห์ตั้งแต่ {PA.PAR_FROM[:10]} และมีราคา API ตอนวิเคราะห์: ระบบวิเคราะห์ซ้ำทั้งชุดด้วยราคา API (ทุกเจ้า เปิด/ปัจจุบัน) "
                   "โดยใช้ข้อมูลอื่นของการ์ดเดิม แล้วเก็บแยกเป็นชุดข้อมูลใหม่ · การ์ดและไม้เดิมไม่เปลี่ยน · วัดทั้งสองแบบกับราคาปิด API ชุดเดียวกัน")
        img, api = r_par["img"], r_par["api"]
        f_ = lambda x: "—" if x is None else f"{x:+.2%}"
        crit = [("คู่ที่จบแล้วและมีทั้งสองแบบ", f"≥ {PA.PAR_NEED}", str(r_par["n"]), r_par["n"] >= PA.PAR_NEED),
                ("บทสรุปตัดสินเหมือนกัน (แทง/ข้าม/ตรวจ + ไม้เดียวกัน)", f"≥ {PA.PAR_SAME:.0%}",
                 "—" if not r_par["n"] else f"{r_par['same'] / r_par['n']:.0%}", None if not r_par["n"] else r_par["same"] / r_par["n"] >= PA.PAR_SAME),
                ("CLV เฉลี่ยไม้แทง: API ≥ รูป − 0.5 จุด", f"รูป {f_(img['clv'])} ({img['clv_n']})", f"API {f_(api['clv'])} ({api['clv_n']})",
                 None if img["clv"] is None or api["clv"] is None else api["clv"] >= img["clv"] - PA.PAR_CLV_GAP)]
        st.dataframe(_crit_df(crit), hide_index=True, use_container_width=True)
        st.caption(f"ดูประกอบ: ไม้แทง รูป {img['bets']} / API {api['bets']} · กำไรที่ราคาดีสุด รูป {_pm(img['profit'], 2)} ({img['pf_n']}) "
                   f"/ API {_pm(api['profit'], 2)} ({api['pf_n']}) · วิเคราะห์ไม่ได้ {r_par['errs']} คู่")
        rows = []
        for r in [x for x in store_.history if x.get("api_par")][-40:][::-1]:
            par = r["api_par"]
            try:
                di = V.decide(r)
            except Exception:  # noqa
                di = {}
            da = par.get("vd") or {}
            fi, fa = r.get("features") or {}, par.get("f") or {}
            lab = lambda d, f: ("ข้าม" if d.get("act") == "skip" else ("ตรวจราคา" if d.get("act") == "check" else
                                V._lab({"features": f}, d.get("m")) if d.get("m") else "-"))
            rows.append({"วิเคราะห์": str(r.get("created", ""))[5:], "คู่": f'{fi.get("home")} v {fi.get("away")}',
                         "เรต รูป/API": f'{_hdp_txt(fi.get("line_c") or 0)} / {_hdp_txt(fa.get("line_c") or 0)}' if fa else "-",
                         "สูงต่ำ รูป/API": f'{fi.get("ou_c") or "-"} / {fa.get("ou_c") or "-"}' if fa else "-",
                         "บทสรุป รูป": lab(di, fi), "บทสรุป API": (lab(da, fa) if da else ("ผิดพลาด: " + str(par.get("err", ""))[:60])),
                         "ตรงกัน": "" if not da else ("✅" if (di.get("act"), di.get("m")) == (da.get("act"), da.get("m")) else "❌"),
                         "หมายเหตุ": "1X2 จากรูป" if par.get("x12_img") else ""})
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        else:
            st.caption("ยังไม่มี (เกิดหลังระบบได้ราคา API ตอนวิเคราะห์ ภายในไม่กี่นาทีหลังบันทึกการวิเคราะห์)")
    api_hist_section()


def api_hist_section():
    """📚 คลังข้อมูลย้อนหลังจาก analysis (apihist · 18 ธ.ค. 2026)"""
    import apihist as HI
    import pandas as pd
    try:
        d = HI.load(DATA_DIR)
        sm = HI.summary(d)
    except Exception as ex_:  # noqa
        st.caption(f"คลังข้อมูลย้อนหลังอ่านไม่ได้: {type(ex_).__name__}")
        return
    today = q.now_th("%Y-%m-%d")
    with st.expander(f"📚 คลังข้อมูลย้อนหลังจาก API · {sm['n']:,} นัด" + (" · ⏹️ หยุดเก็บแล้ว" if getattr(HI, "HIST_OFF", False) else "")):
        if getattr(HI, "HIST_OFF", False):
            st.caption("⏹️ หยุดเก็บแล้ว (คุณสั่ง 1 ม.ค. 2027): key โบนัส iSports หมด 31 ธ.ค. และเธรดนี้กินเครื่องมากที่สุด · "
                       "ไม่มีระบบไหนใช้ตัดสินใจ · ใช้คลังราคา 📦 และคลังเส้นทางราคา 🛤️ ของ API-Football (แท็บครึ่งแรก) แทน · ข้อมูลเดิมอยู่ครบ ดาวน์โหลดได้ด้านล่าง")
        elif HI.full():
            hs = HI.STATUS
            st.caption(f"🔋 ใช้ iSports เต็มที่ (เจ้าของสั่ง 24 ธ.ค. 2026 · ราคาย้ายไป API-Football แล้ว): เธรดของคลังเรียก analysis ต่อเนื่อง "
                       f"ทีละคู่จาก iSports ตารางแข่งวันนี้ + {HI.HIST_DAYS} วันข้างหน้า (ทีมที่ยังไม่เคยเก็บก่อน · เก็บซ้ำได้เมื่อเกิน {HI.HIST_RESEEN} วัน) "
                       "จน iSports แจ้งว่า key หมด แล้วสลับ key/รอเอง"
                       + (f" · ล่าสุด {hs['at'][11:]}" if hs.get("at") else " · เธรดยังไม่เริ่ม")
                       + (f" · {hs['state']}" if hs.get("state") else "") + (f" · ⚠️ {hs['err']}" if hs.get("err") else ""))
        else:
            st.caption(f"ระบบเบื้องหลังเรียก analysis ของคู่ที่กำลังจะแข่ง (ลีกที่เราวิเคราะห์ก่อน แล้วทีมที่ยังไม่เคยเก็บ) "
                   f"ด้วยโควตาที่เหลือ ไม่เกิน {HI_limits()[0]} ครั้ง/วัน ห่างกัน {HI_limits()[1]} นาที และหยุดเมื่อใช้โควตาทั้งวันถึง {_ls_cap(HI.HIST_STOP)} "
                   "· แต่ละครั้งได้ H2H + 20 นัดล่าสุดของทั้งสองทีม พร้อมราคาเปิด/ปิด แฮนดิแคป 1X2 สูงต่ำ (ราคาของเจ้าเดียวใน API) "
                   "· ใช้หาไอเดียเท่านั้น ไม่ใช้แทนเกณฑ์ไปข้างหน้า")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("นัดที่เก็บ", f"{sm['n']:,}")
        c2.metric("มีราคาแฮนดิแคปเปิด/ปิด", f"{sm['hdp']:,}")
        c3.metric("ลีก / ทีม", f"{sm['leagues']} / {sm['teams']}")
        c4.metric("เรียกวันนี้", f"{sm['day'].get(today, 0)}" + ("" if HI.full() else f"/{HI_limits()[0]}"))
        if sm["span"]:
            st.caption(f"ช่วงวันที่ของนัด: {sm['span'][0]} ถึง {sm['span'][1]} · เรียกล่าสุด {sm['last'] or '-'}"
                       + (f" · ผิดพลาดล่าสุด: {sm['err']}" if sm.get("err") else ""))
        rs_ = HI.RESTORE.get(DATA_DIR) or {}
        if rs_.get("state") == "no_action":
            st.warning("ไฟล์คลังในเซิร์ฟเวอร์มีน้อยกว่าที่เคยส่งขึ้นชีต แต่ดึงกลับไม่ได้: สคริปต์ในชีต (Code.gs) ยังไม่มีคำสั่ง pull_views "
                       "· เพิ่มคำสั่งนี้ใน Apps Script แล้ว Deploy เวอร์ชันใหม่ จากนั้นรีบูตแอป")
        elif rs_.get("state") == "error":
            st.warning(f"ดึงคลังย้อนหลังจากชีตไม่สำเร็จ: {rs_.get('msg', '')}")
        elif rs_.get("state") == "ok":
            st.caption(f"ดึงกลับจากชีตหลังรีบูตแล้ว {rs_.get('n', 0):,} นัด ({rs_.get('tabs', 0)} แท็บ)")
        if IS_ADMIN and q.remote_backend() == "sheets":
            if st.button("🔄 ทดสอบดึงจากชีต", key="api_hist_pulltest", help="อ่านแท็บ \"API ย้อนหลัง ...\" จากชีตอย่างเดียว ไม่แก้ชีตและไม่แก้คลังในเครื่อง"):
                try:
                    with st.spinner("กำลังอ่านแท็บจากชีต ..."):
                        out_ = q._sheets_call({"action": "pull_views", "prefix": HI.SHEET_PREFIX}, timeout=120)
                    got_ = HI.from_tabs(out_.get("views") or {})
                    ss["api_hist_pt"] = {"ok": True, "tabs": len(out_.get("views") or {}), "n": len(got_["m"]),
                                         "miss": len(set(got_["m"]) - set(d["m"]))}
                except Exception as ex_:  # noqa
                    msg_ = str(ex_)
                    ss["api_hist_pt"] = {"ok": False, "msg": ("สคริปต์ในชีตยังไม่มีคำสั่ง pull_views (ตรวจว่า Deploy เป็น New version แล้ว)"
                                                             if "unknown action" in msg_ else msg_[:200])}
            pt_ = ss.get("api_hist_pt")
            if pt_ and pt_["ok"]:
                st.success(f"ดึงจากชีตได้: {pt_['tabs']} แท็บ · {pt_['n']:,} นัด · ในเครื่องยังไม่มี {pt_['miss']:,} นัด")
                if pt_["miss"] and st.button(f"รวม {pt_['miss']:,} นัดที่ขาดเข้าคลังในเครื่อง", key="api_hist_merge"):
                    HI.RESTORE.pop(DATA_DIR, None)
                    r_ = HI.restore(DATA_DIR, {"api_hist_sent": {"_": [len(d["m"]) + 1]}}, q._sheets_call)
                    ss.pop("api_hist_pt", None)
                    st.toast(f"📚 รวมเข้าคลังแล้ว {r_.get('n', 0):,} นัด" if r_.get("state") == "ok" else f"รวมไม่สำเร็จ: {r_.get('msg', '')}")
                    st.rerun()
            elif pt_:
                st.error(f"ทดสอบดึงจากชีตไม่สำเร็จ: {pt_['msg']}")
        if sm["top"]:
            st.dataframe(pd.DataFrame(sm["top"], columns=["ลีก", "นัด"]), hide_index=True, use_container_width=True)
        sent = page_store().state.get("api_hist_sent") or {}
        st.info("ส่งขึ้น Google Sheets ด้วย: แท็บละวันที่เก็บ \"API ย้อนหลัง YYYY-MM-DD\" ไปพร้อมการซิงก์ปกติ "
                "(แท็บของวันนี้ส่งซ้ำได้ทุก 2 ชม. · ส่งเฉพาะเมื่อมีนัดเพิ่ม ไฟล์ในเซิร์ฟเวอร์หายหลังรีบูตจึงไม่เขียนทับแท็บเดิม "
                "และแอปดึงแท็บกลับมาเองหลังรีบูต)"
                + ("\n\nส่งแล้ว: " + " · ".join(f"{k} {v[0]:,} นัด ({v[1][11:]})" for k, v in sorted(sent.items())) if sent else ""))
        if sm["n"]:
            st.download_button("⬇️ ดาวน์โหลด CSV", pd.DataFrame(HI.rows(d)).to_csv(index=False).encode("utf-8-sig"),
                               file_name=f"api_history_{today}.csv", mime="text/csv", key="api_hist_dl")


def _askai_model():
    try:
        import askai as _A
        return _A.MODEL_AI
    except Exception:  # noqa
        return q.MODEL_CONTEXT


def ai_panel(store_, rec, key):
    """🤖 AI วิเคราะห์ (askai.py · 17 ธ.ค. 2026): คู่ที่บทสรุปบอกแทง/ตรวจราคาก่อนแทง -> Gemini ค้นข้อมูล + ตัดสินไม้ ครั้งเดียวต่อคู่ ก่อนเตะ
    ดูเทียบในบทสรุป ไม่เปลี่ยนคำตอบ · เฉพาะผู้ดูแล (ใช้โควตา Gemini)"""
    if not IS_ADMIN or not rec or not rec.get("id"):
        return
    try:
        import askai as _A
    except Exception as ex_:  # noqa
        st.caption(f"AI วิเคราะห์ใช้ไม่ได้: {type(ex_).__name__}")
        return
    a = rec.get("ai") or {}
    d, why = _A.eligible(rec)
    if not a.get("act") and (d is None or d.get("act") not in _A.AI_ACTS):
        return                                      # บทสรุปไม่ได้บอกแทง/ตรวจราคา -> ไม่มีปุ่ม
    in_hist = any(r.get("id") == rec["id"] for r in store_.history)
    with st.container(border=True):
        st.markdown("**🤖 AI วิเคราะห์** · ค้นข้อมูลเพิ่ม + ตัดสินไม้ (ดูเทียบ ไม่เปลี่ยนบทสรุป)")
        if not a.get("act"):
            o_ = get_opts()
            st.caption(f"โมเดล {o_['model_ai']} + Google Search เรียกครั้งเดียว · ค้นตัวเจ็บ ตัวจริง โปรแกรม แรงจูงใจ ฟอร์ม ข่าวที่อธิบายราคา "
                       "แล้วเลือก แทงฝั่งบทสรุป / แทงอีกฝั่ง / ข้าม · ข้อเท็จจริงที่ไม่มีแหล่งถูกตัดทิ้ง · กดได้ครั้งเดียวต่อคู่ และต้องก่อนเตะ")
            if _ls_key():
                st.caption("ก่อนเรียก AI จะดึงข้อมูลทีมจาก API: H2H + นัดล่าสุดพร้อมราคาปิด + โปรแกรมถัดไป (1 ครั้ง) "
                           "และตัวจริงถ้าเหลือไม่เกิน 90 นาทีก่อนเตะ (+1 ครั้ง) · API เว้นระยะราว 1 นาทีต่อครั้ง จึงอาจรอนานขึ้น")
            dis = bool(why) or not in_hist or not o_["api_key"] or not q.gem_job_ok("btn")
            if not q.gem_job_ok("btn"):
                st.caption("กดไม่ได้: " + (q.GEM_PAUSE_MSG if q.GEM_PAUSED else "ปิดงานปุ่ม AI อยู่ (ตั้งค่าขั้นสูง · 🧠 Gemini)"))
            elif why:
                st.caption(f"กดไม่ได้: {why}")
            elif not in_hist:
                st.caption("กดไม่ได้: ต้องบันทึกการวิเคราะห์ก่อน")
            elif not o_["api_key"]:
                st.caption("กดไม่ได้: ยังไม่ได้ตั้งค่า GEMINI_API_KEY")
            if st.button("🤖 AI วิเคราะห์", key=f"ai_go_{key}", type="primary", disabled=dis, use_container_width=True):
                try:
                    with st.spinner("AI กำลังค้นข้อมูลและวิเคราะห์ (อาจใช้เวลา 1-2 นาที) ..."):
                        _A.run(store_, rec["id"], o_["model_ai"], o_["api_key"], isp_key=_ls_key(), data_dir=DATA_DIR)
                    ss.pop("dlg_story", None)
                    st.rerun()
                except (SystemExit, ValueError) as ex_:
                    st.error(str(ex_))
                except Exception as ex_:  # noqa
                    st.error(f"AI วิเคราะห์ไม่สำเร็จ: {type(ex_).__name__}: {str(ex_)[:200]}")
            return
        f_ = rec.get("features") or {}
        lab_ = lambda m: _A._lab(f_, m)
        if a["act"] == "bet":
            rel = "เห็นด้วยกับบทสรุป" if a.get("m") == a.get("v_m") else "สวนบทสรุป (แทงอีกฝั่ง)"
            head = f"AI: **แทง {lab_(a['m'])}** · {rel}"
        else:
            head = f"AI: **ข้าม** · ไม่เห็นด้วยกับบทสรุปที่บอกแทง {lab_(a.get('v_m'))}"
        conf = {"low": "มั่นใจต่ำ", "medium": "มั่นใจกลาง", "high": "มั่นใจสูง"}.get(a.get("conf"), "")
        st.markdown(head + (f" · {conf}" if conf else "") + f" · {a.get('at', '')} · {a.get('model', '')}"
                    + (" · 🤖 กดอัตโนมัติ" if a.get("auto") else ""))
        if a.get("summary"):
            st.markdown(a["summary"])
        for n_ in a.get("notes") or []:
            st.warning(n_)
        if a.get("reasons"):
            st.markdown("**เหตุผล**\n" + "\n".join(f"- {x}" for x in a["reasons"]))
        if a.get("risks"):
            st.markdown("**ความเสี่ยง**\n" + "\n".join(f"- {x}" for x in a["risks"]))
        with st.expander(f"ข้อเท็จจริงที่ค้นเจอ ({len(a.get('facts') or [])} ข้อ) · แหล่งอ้างอิง"):
            for x in a.get("facts") or []:
                tm = {"home": f_.get("home"), "away": f_.get("away"), "both": "ทั้งสองทีม"}.get(x.get("team"), "")
                st.markdown(f"- [{_A.TOPIC_TH.get(x.get('topic'), x.get('topic') or '')}] {tm}: {x.get('fact')} "
                            f"· _{x.get('source')}{(' · ' + x['date']) if x.get('date') and x['date'] != 'null' else ''}_")
            if a.get("not_found"):
                st.caption("ค้นแล้วไม่เจอ: " + " · ".join(a["not_found"]))
            if a.get("sources"):
                st.caption("แหล่งจากการค้นจริง: " + " · ".join(f"[{s_.get('title') or 'ลิงก์'}]({s_.get('uri')})" if s_.get("uri")
                                                              else (s_.get("title") or "") for s_ in a["sources"]))
        if rec.get("api_team"):
            try:
                import apiteam as _AT
                with st.expander("ข้อมูลทีมจาก API ที่ส่งให้ AI (ตัวจริง · H2H · นัดล่าสุดพร้อมราคาปิด)"):
                    st.text("\n".join(_AT.context_lines(rec, _A._ko(rec))[1:]))
            except Exception:  # noqa
                pass
        try:
            s_ = _A.stats(stat_hist(store_))
            o = s_["own"]
            st.caption(f"ผลไปข้างหน้าของ AI (เริ่ม 17 ธ.ค. 2026 · เกณฑ์ {_A.AI_NEED} ไม้ กำไรบวก CLV บวก): "
                       + (f"{o['n']} ไม้ กำไร {_pm(o['profit'], 2)}" if o["n"] else "ยังไม่มีไม้ที่จบ")
                       + (f" · CLV {s_['clv'][1] * 100:+.2f}% ({s_['clv'][0]})" if s_["clv"][1] is not None else "")
                       + (f" · รอผล {s_['pending']} คู่" if s_["pending"] else ""))
        except Exception:  # noqa
            pass


def _rec_of(res):
    """รายการในประวัติของการ์ดนี้ (ถ้าบันทึกแล้ว) หรือประกอบจากผลวิเคราะห์"""
    rid = res.get("rid") or ((res.get("saved") or (None,))[0] if res.get("saved") else None)
    if rid:
        r_ = next((r for r in page_store().history if r.get("id") == rid), None)
        if r_:
            return r_
    return {"id": rid, "created": q.now_th("%Y-%m-%d %H:%M"), "status": "pending", "features": res["f"],
            "match": res.get("m") or {}, "pick": res["pick"], "warns": res.get("warns") or []}


def render_result(res, key="r"):
    f = res["f"]
    if res.get("saved"):
        mid, ok = res["saved"]
        if ok:
            st.success("บันทึกสัญญาณแล้ว → ใส่ผลจริงที่แท็บ “บันทึกผล” หลังจบเกม")
    if "lab_fwd" not in res:
        try:
            import lab as _LAB
            res["lab_fwd"] = _LAB.lab_fwd(page_store().history)
        except Exception:  # noqa
            pass
    add_side_live(res, page_store().history)
    add_blend(res, page_store().history)
    add_fade(res, page_store().history)
    show(SP.analysis_story(res), key=f"story_{key}")
    flow_lean_view({"id": None, "match": res.get("m") or {}, "features": f, "pick": res["pick"]},
                   (res.get("blend") or {}).get("m"))
    st.download_button("ดาวน์โหลดรายงาน (HTML แบบเล่าเรื่อง เปิดได้ทุกเครื่อง)", SP.analysis_document(res),
                       file_name=f"{q.slug(f['home'] + '-vs-' + f['away'])}.html", mime="text/html", key=f"dl_{key}")
    try:
        ai_panel(page_store(), _rec_of(res), key=f"res_{key}")
    except Exception:  # noqa
        pass
    with st.expander("รายงานฉบับเต็ม (ข้อความ)"):
        st.text(res["report"])
    if res.get("saved"):
        mid, ok = res["saved"]
        if not ok:
            st.warning("ไม่บันทึก: รายการนี้ถูกบันทึกผลไปแล้ว")
        cloud_warn()


# ---------------------------------------------------------------- แท็บ
class _NoPop:
    def step(self, i):
        pass

    def done(self):
        pass



# หน้าต่างบอกขั้นการโหลด: เฉพาะการเปิดครั้งแรกของเซสชัน (ช้าสุด) · กดในหน้าแอป (rerun) ไม่เด้ง
_boot = LoadPop(["โหลดประวัติและสถานะ (หลังรีบูต = ดึงจาก Google Sheets)", "เริ่มงานเบื้องหลัง: ราคา / ตารางทีม",
                 "กู้คิว ⚡ วิเคราะห์อัตโนมัติ", "กู้งาน AI / สรุปรายวัน / ตารางจับคู่ทีม", "บันทึกราคาปิดจาก API",
                 "ดึงคลังข้อมูลย้อนหลังจากชีต", "คำนวณระบบที่ผ่านเกณฑ์", "สร้างหน้าแท็บ"]) if not ss.get("_booted") else _NoPop()
_boot.step(0)
page_store()                                       # โหลดข้อมูลก่อน (ครั้งแรกหลังรีบูต = ดึงจากชีต) เพื่อให้รู้ว่าดึงสำเร็จไหม
if IS_ADMIN and q.REMOTE_STATE.get("blocked"):
    # ดึงข้อมูลจากชีตตอนเปิดแอปไม่สำเร็จ: ข้อมูลในเครื่องอาจว่าง/ไม่ครบ และยังไม่ซิงก์ขึ้นชีต (กันเขียนทับ)
    _b1, _b2 = st.columns([4, 1])
    _b1.error("ยังดึงข้อมูลจาก Google Sheets ไม่สำเร็จ · ข้อมูลที่เห็นอาจว่างหรือไม่ครบ และการบันทึกยังไม่ถูกส่งขึ้นชีต "
              "(ข้อมูลในชีตปลอดภัย) · กดลองใหม่ได้ อาจใช้เวลาหลายนาทีเพราะข้อมูลใหญ่"
              + (f" · สาเหตุล่าสุด: {q.REMOTE_STATE.get('pull_error')}" if q.REMOTE_STATE.get("pull_error") else ""))
    if q.REMOTE_STATE.get("empty_cloud"):
        st.warning("ชีตที่สคริปต์เชื่อมอยู่ไม่มีข้อมูลเลย ทั้งที่ควรมีประวัติ · ส่วนใหญ่เกิดจาก SHEET_ID ใน Apps Script ไม่ตรงกับไฟล์ชีตของคุณ "
                   "(รหัสยาวในลิงก์ docs.google.com/spreadsheets/d/<รหัส>/edit) · แก้แล้ว Deploy → Manage deployments → New version แล้วกดลองดึงข้อมูลอีกครั้ง")
        if st.checkbox("ชีตนี้เป็นชีตใหม่จริง ไม่มีข้อมูลเดิม (เริ่มใช้งานจากศูนย์)", key="fresh_ok"):
            if st.button("ยืนยันเริ่มใช้งานกับชีตว่าง", key="fresh_go"):
                q.REMOTE_STATE.update(blocked=False, empty_cloud=False, fresh_ok=True, pull_error=None)
                st.rerun()
    if _b2.button("ลองดึงข้อมูลอีกครั้ง", key="pull_retry", use_container_width=True):
        with st.spinner("กำลังดึงข้อมูลจาก Google Sheets ..."):
            _ok = page_store().pull_remote()
        if _ok:
            _m = getattr(page_store(), "_pull_merged", 0)
            st.success("ดึงข้อมูลสำเร็จ" + (f" · เก็บรายการที่ทำในเครื่องระหว่างนี้ไว้ {_m} รายการ และส่งขึ้นชีตแล้ว" if _m else ""))
            _PAGE.clear()
            st.rerun()
        else:
            st.error("ยังไม่สำเร็จ: " + str(q.REMOTE_STATE.get("pull_error") or q.REMOTE_STATE.get("error")))
try:                                                # ราคาเปิด/ปิดจาก iSportsAPI (apiodds.py · 19 ธ.ค. 2026)
    import apiodds as _AO
    _boot.step(1)
    _AO.ensure(DATA_DIR, _ls_key())                  # เธรดเบื้องหลังเก็บราคาก่อนเตะ (ครั้งเดียวต่อเซิร์ฟเวอร์)
    try:                                             # API-Football (afb.py · แผน 7,500/วัน): ทดสอบราคา + ตารางจับคู่ทีม ในเธรดของตัวเอง
        import afb as _AFB0
        _AFB0.ensure(DATA_DIR, secret("APIFOOTBALL_KEY"))
    except Exception:  # noqa
        pass
    if IS_ADMIN:                                     # วิเคราะห์อัตโนมัติจาก API (apiauto.py · 19 ธ.ค. 2026): เธรด + คิวกันรีบูต
        try:
            _boot.step(2)
            import apiauto as _AA
            _aa_on = aa_auto_on()                       # เลือกคู่อัตโนมัติ (23 ธ.ค. 2026): คิวทำงานแม้ซ่อนระบบส่งรูป
            _AA.set_paused(DATA_DIR, not (legacy_on() or _aa_on))
            if legacy_on() or _aa_on:
                _AA.ensure(DATA_DIR, _ls_key(), get_opts(), aa_auto_cfg())
            _AA.restore(page_store().state, DATA_DIR)
            if _AA.mirror(page_store().state, DATA_DIR):
                page_store().save()
        except Exception:  # noqa
            pass
        try:                                         # 🤖 AI อัตโนมัติ + ⑩ ข่าวอธิบายราคาขยับ (aiauto.py · 21 ธ.ค. 2026)
            _boot.step(3)
            import aiauto as _AIA
            _AIA.ensure(DATA_DIR, _ls_key(), get_opts(), on=page_store().state.get("ai_auto", True), af_key=secret("APIFOOTBALL_KEY"))
            _AIA.restore(page_store().state, DATA_DIR)
            import teammap as _TM
            _TM.restore(page_store().state, DATA_DIR)
            import daily as _DS
            _DS.restore(page_store().state, DATA_DIR)
            import aidir as _AID
            _AID.restore(page_store().state, DATA_DIR)
            import weekly as _WK
            _WK.restore(page_store().state, DATA_DIR)
            try:
                import afb as _AFB
                _AFB.restore(page_store().state, DATA_DIR)
            except Exception:  # noqa
                pass
            if _AIA.mirror(page_store().state, DATA_DIR) | _TM.mirror(page_store().state, DATA_DIR) | _DS.mirror(page_store().state, DATA_DIR) \
                    | _AID.mirror(page_store().state, DATA_DIR) | _WK.mirror(page_store().state, DATA_DIR):
                page_store().save()
        except Exception:  # noqa
            pass
    if IS_ADMIN:
        _boot.step(4)
        _ao_n = _AO.apply(page_store())               # คู่ที่เตะไปแล้ว -> ราคาชุดสุดท้ายก่อนเตะ = ราคาปิด -> บันทึก CLV
        if _ao_n:
            st.toast(f"📈 บันทึกราคาปิดจาก API แล้ว {_ao_n} รายการ")
        if q.remote_backend() == "sheets":            # คลัง API ย้อนหลัง: ไฟล์หายหลังรีบูต -> ดึงแท็บจากชีตกลับ (ครั้งเดียวต่อเซิร์ฟเวอร์)
            import apihist as _HI
            _boot.step(5)
            if DATA_DIR not in _HI.RESTORE:
                _hr = _HI.restore(DATA_DIR, page_store().state, q._sheets_call)
                if _hr.get("n"):
                    st.toast(f"📚 ดึงคลังข้อมูลย้อนหลังจากชีตกลับมา {_hr['n']:,} นัด")
except Exception:  # noqa
    pass
_boot.step(6)
try:                                                # โหมดไม้กระดาษ / ระบบที่ผ่านเกณฑ์ (gate.py · 19 ธ.ค. 2026) · คำนวณใหม่เมื่อประวัติเปลี่ยน
    import gate as _GT
    _GT.refresh(stat_hist(page_store()), page_store().state)
except Exception:  # noqa
    pass
if IS_ADMIN and st.query_params.get("dlg") and not ss.get("dlg_rid"):
    ss["dlg_rid"] = st.query_params.get("dlg")        # มือถือโหลดหน้าใหม่ (เซสชันใหม่) ระหว่างเปิดหน้าต่างใส่ผล -> เปิดคู่เดิมให้อีกครั้ง
    ss["settle_sel"] = ss["dlg_rid"]
    ss["dlg_restored"] = True
_boot.step(7)
if IS_ADMIN:
    # 6 แท็บพอดีจอมือถือ: สำรองข้อมูล + จัดการผู้ใช้ รวมอยู่ในแท็บ "ระบบ" (12 ธ.ค. 2026)
    # แท็บ "ครึ่งแรก" (14 ธ.ค. 2026): เก็บราคา/สกอร์ครึ่งแรก ทดสอบหลักสูงครึ่งแรกในคู่ราคาเต็มเวลาสูง
    # แท็บ "สเตป" (31 ธ.ค. 2026 เจ้าของ: "แยก tab วัดผลใหม่เลยนะครับ"): 🧩 สเตปประจำวัน + ④h ราคาหลุดครึ่งแรก
    _tabs = ["วิเคราะห์", "บันทึกผล", "สถิติ", "ทดลอง", "ราคา", "ครึ่งแรก", "สเตป", "ระบบ" if AUTH_ON else "สำรอง"]
    _tdef = "บันทึกผล" if ss.pop("dlg_restored", False) else None
    try:                                           # แท็บแบบโหลดเฉพาะที่เปิด: รันและส่งเฉพาะแท็บที่ดูอยู่ (เดิมส่งทุกแท็บ ~2 MB ทุกครั้งที่กด/พิมพ์)
        _T = st.tabs(_tabs, default=_tdef, key="main_tabs", on_change="rerun")
    except TypeError:                              # Streamlit รุ่นเก่า: ทุกแท็บรันเหมือนเดิม
        _T = st.tabs(_tabs, default=_tdef)
    tab1, tab2, tab3, tab_lab, tab_ps, tab_fh, tab_step, tab5 = _T[:8]
    tab6 = tab5 if AUTH_ON else None                # ผู้ใช้: แสดงต่อท้ายในแท็บเดียวกับสำรองข้อมูล
else:
    tab1 = st.container()                         # User / Local เห็นเฉพาะหน้าวิเคราะห์

def _tab_open(t):
    """แท็บนี้เปิดอยู่ไหม (ถ้า Streamlit ไม่บอกสถานะ = ถือว่าเปิด รันทุกแท็บแบบเดิม)"""
    o = getattr(t, "open", None)
    return True if o is None else bool(o)


# ================================================================ TAB 1
def risk_banner(store_):
    """แถบเตือนเมื่อถึงเพดานที่ตั้งไว้ (ไม้ที่ลงเงินจริงเท่านั้น)"""
    rk = q.risk_status(stat_hist(store_), store_.params)
    P_ = store_.params
    if rk["day_hit"]:
        st.error(f"ถึงเพดานขาดทุนวันนี้แล้ว ({rk['day']:+.2f} หน่วย · เพดาน −{float(P_['risk_day_limit']):.1f}) · แนะนำหยุดแทงเงินจริงวันนี้ "
                 "(ยังวิเคราะห์และบันทึกเป็นไม้กระดาษได้)")
    if rk["dd_hit"]:
        st.error(f"ช่วงดิ่งถึงเพดานรวมแล้ว ({rk['dd']:+.2f} หน่วย · เพดาน −{float(P_['risk_dd_limit']):.1f}) · แนะนำพักเงินจริง "
                 "แล้วเก็บข้อมูลเป็นไม้กระดาษจนกว่าจะกลับมาทบทวน")
    elif rk.get("dd_pct") is not None and rk["dd_pct"] <= -0.30:
        st.error(f"ตอนนี้ขาดทุนจากจุดสูงสุดไป {-rk['dd_pct']:.0%} ของทุนแล้ว ({rk['dd'] * rk['unit']:+,.0f} บาท จากทุน {rk['bank']:,.0f}) "
                 "แม้จะยังไม่ถึงเพดานที่ตั้งไว้ · ควรลดเงินต่อไม้ หรือพักแทงเงินจริงก่อน")
    return rk


def card_off_panel():
    """✂️ หน้าวิเคราะห์เมื่อปิดโหมดการ์ด (25 ธ.ค. 2026 เจ้าของสั่ง)"""
    st.info("✂️ **ปิดโหมดการ์ดวิเคราะห์แล้ว** (คุณสั่ง 25 ธ.ค. 2026) · ไม่สร้างการ์ดวิเคราะห์ใหม่ (หยุดคิว ⚡ เลือกคู่อัตโนมัติ และส่งรูป) "
            "เพื่อลดการกินสเปคของระบบ · ไม้และสถิติเดิมอยู่ครบ ไม่ได้ลบ")
    st.markdown("**ทำงานอัตโนมัติต่อ:** ระบบราคา ④ ⑤ ⑦ ⑧ ⑬ ⑫ ⑫b ⑭ ⑭u (แท็บราคา/ครึ่งแรก) · ราคาปิดและ 📐 กำไรคาดหวังจากราคาปิด (แท็บสถิติ 🏁) "
                "· บันทึกผลอัตโนมัติของคู่ที่ค้างอยู่ · Telegram แจ้งเตือนระบบราคา · คลังย้อนหลัง")
    st.caption("เหตุผล (ตรวจ 25 ธ.ค. 2026 จากประวัติ 2,169 คู่): ทุกส่วนในการ์ดแพ้ราคาปิด · ระบบหลัก CLV −0.85% (857 ไม้ z −4.1) · "
               "เกรด C −1.26% (590 ไม้ z −4.9) · ไม้ต่อไม้ −1.09% (712 ไม้ z −4.5) · มิกซ์ −0.95% ถึง −1.16% · โหวต −1.22% · "
               "กฎกรอบ 🧭 ย้อนหลังติดลบทุกกฎ · คลังย้อนหลัง ~17,700 นัด: ราคาปิดแม่น สิ่งที่แยกกำไร/ขาดทุนได้คือชนะราคาปิดหรือไม่")
    n_p = sum(1 for r in page_store().history if r.get("status") == "pending")
    if n_p:
        st.caption(f"คู่ที่วิเคราะห์ไว้แล้วและยังรอผล {n_p} คู่ · บันทึกผลอัตโนมัติเมื่อเกมจบ (ดูในแท็บบันทึกผล)")
    if IS_ADMIN:
        if st.toggle("เปิดโหมดการ์ดกลับ (คิว ⚡ + เลือกคู่อัตโนมัติ + ส่งรูป)", value=False, key="card_on_t"):
            page_store().state["card_off"] = False
            page_store().save()
            st.rerun()


def paper_banner():
    try:
        import gate as G
        pn = G.paper_note()
    except Exception:  # noqa
        pn = None
    if pn:
        (st.warning if pn[1] == "paper" else st.success)(pn[0])


_GATE_ST = {"pass": "✅ ผ่าน · ใช้ได้", "wait": "⏳ รอข้อมูล", "fail": "❌ ไม่ผ่าน", "stop": "⛔ หยุดใช้ (ผลจริงระยะยาวแย่)"}


def _res_cell(r):
    """ผลจริง (แพ้ชนะ) ของแถว 🏁"""
    if not r:
        return "—"
    return (f'{r["n"]} ไม้ {r["w"]}-{r["d"]}-{r["l"]} · {_pm(r["profit"], 1)} หน่วย (ROI {r["roi"]:+.1%})'
            + (f' · z {r["z"]:+.1f}' if r["z"] is not None and r["n"] >= 10 else ""))


def _lt_cell(x):
    """ด่านระยะยาว (เฉพาะระบบที่ผ่าน CLV)"""
    import gate as G
    lt = x.get("lt")
    if x["status"] not in ("pass", "stop"):
        return "—"
    if not lt:
        return "ยังไม่มีไม้หลังผ่าน"
    head = {"ok": "✅ ยืนยันระยะยาว", "stop": "⛔ หยุดใช้", "run": "🔄 นับต่อ"}[lt["st"]]
    if not lt["n"]:
        return head + " · ยังไม่มีไม้หลังผ่าน"
    return (f'{head} · หลังผ่าน {lt["n"]}/{G.LT_NEED:,} ไม้ {_pm(lt["profit"], 1)} หน่วย (ROI {lt["roi"]:+.1%})'
            + (f' · z {lt["z"]:+.1f}' if lt["z"] is not None else ""))



def gf_acc_view(hist, mark=()):
    """📏 ตัวชี้วัด: ตารางกฎกรอบ 🧭 อ่านจาก CLV Auto vs อ่านจากราคาปิด แบบไหนแม่นกว่า (คู่เดียวกัน · ผลจริง · ดูประกอบ)"""
    import greenflow as _GF
    o = _GF.auto_vs_close(hist)
    if not o["N"]:
        st.caption("📏 CLV Auto vs ราคาปิด: ยังไม่มีคู่ที่จบแล้วและมีราคาปิด")
        return

    def cell(x):
        if not x["n"]:
            return "—"
        wr = x["w"] / (x["w"] + x["l"]) if x["w"] + x["l"] else 0
        return f'{x["n"]} ไม้ · {x["w"]}-{x["l"]} ({wr:.0%}) · {_pm(x["profit"], 1)} หน่วย ({x["profit"] / x["n"]:+.1%})'

    def win(a, b):
        if not a["n"] or not b["n"]:
            return "—"
        ra, rb = a["profit"] / a["n"], b["profit"] / b["n"]
        return "ราคาปิด" if rb > ra else "CLV Auto" if ra > rb else "เท่ากัน"
    rows = [[("▶ " if k in mark else "") + ru["name"], cell(o["rules"][k]["auto"]), cell(o["rules"][k]["close"]),
             win(o["rules"][k]["auto"], o["rules"][k]["close"])] for k, ru in _GF.RULES.items()]
    rows.append(["รวมทุกกฎ", cell(o["all"]["auto"]), cell(o["all"]["close"]), win(o["all"]["auto"], o["all"]["close"])])
    rows.append(["⚔️ ขัดกัน (Auto แทงฝั่งหนึ่ง ราคาปิดแทงอีกฝั่ง)", cell(o["clash"]["auto"]), cell(o["clash"]["close"]),
                 win(o["clash"]["auto"], o["clash"]["close"])])
    st.markdown(html_table(["กฎ", "อ่านจาก CLV Auto (ก่อนแข่ง)", "อ่านจากราคาปิด", "แม่นกว่า (กำไรต่อไม้)"], rows), unsafe_allow_html=True)
    st.caption(f"คู่เดียวกัน {o['N']} คู่ (จบแล้ว มีราคาปิดที่ขยับชัด) · วัดด้วยผลจริงที่น้ำตอนวิเคราะห์ เพราะ CLV ของฝั่งที่ราคาปิดเข้าข้างเป็นบวกเสมอ "
               "· ราคาปิดรู้หลังเตะ แทงจริงไม่ได้ ตัวชี้วัดนี้บอกแค่ว่าทิศราคาก่อนแข่งเชื่อได้แค่ไหนเทียบกับราคาปิด · ดูประกอบ ไม่ใช้ตัดสิน")
    try:                                               # 🏷️ เหตุผลที่ราคาปิดขยับ x CLV Auto ระบบหลักอ่านถูก/ผิด (aiauto.why_stats)
        import aiauto as _AIA
        ws = _AIA.why_stats(hist)
        if ws:
            rows = []
            for k, lab in _AIA.WHY_CATS.items():
                w = ws.get(k)
                if not w:
                    continue
                m_ = w["ok"] + w["bad"]
                rows.append([lab, w["n"], w["ok"], w["bad"], w["flat"], f"{w['bad'] / m_:.0%}" if m_ else "—"])
            st.markdown("**🏷️ เหตุผลที่ราคาปิดขยับ (Gemini ค้นข่าวหลังจบเกม) · CLV Auto ระบบหลักอ่านทิศถูกไหม**")
            st.markdown(html_table(["เหตุผล", "คู่", "Auto ถูกทิศ", "Auto ผิดทิศ", "Auto แทบไม่ขยับ", "ผิดทิศ %"], rows), unsafe_allow_html=True)
            st.caption("ถูกทิศ = CLV Auto ของระบบหลัก (ราคาเปิด→ตอนวิเคราะห์) ไหลไปทางเดียวกับราคาปิด · ป้ายข่าวต้องมีแหล่งและวันที่ก่อนเตะ "
                       "· ไม่พบข่าว = น่าจะเป็นเงิน/ตลาด · ดูประกอบเท่านั้น")
    except Exception:  # noqa
        pass


def px_age_view(state):
    """⏱️ ความสดของราคาปิด (pxage · 26 ธ.ค. 2026 เจ้าของสั่ง) · ดูประกอบ ไม่เปลี่ยนเกณฑ์"""
    import pandas as pd
    import pxage as PA
    ov = PA.overall(state)
    st.caption("API-Football ไม่ได้อัปเดตราคาก่อนเตะตลอดเวลา: คลัง 17–22 ธ.ค. 1,533 คู่ ราคาอัปเดตครั้งสุดท้ายก่อนเตะห่างเตะมัธยฐาน 110 นาที "
               "มีแค่ 5% ที่อัปเดตภายใน 15 นาทีก่อนเตะ · \"ราคาปิด\" ของทุกระบบ = ราคาที่ดึงได้ ≤ 15 นาทีก่อนเตะ ซึ่งส่วนใหญ่คือราคาที่อัปเดตไว้ราว 2 ชม. ก่อนเตะ "
               "· ตารางนี้วัดว่าราคาปิดของแต่ละไม้เก่ากี่นาที (เวลาเตะ − เวลาอัปเดตล่าสุดที่ API บอก) และแยก CLV ราคาปิดสด/เก่า "
               f"(สด = ≤ {PA.PA_FRESH} นาที) · ดูประกอบเท่านั้น เกณฑ์ผ่านของทุกระบบไม่เปลี่ยน · เริ่มเก็บ 26 ธ.ค. 2026 ไม้ก่อนหน้านี้ไม่รู้เวลาอัปเดต")
    if ov:
        st.markdown(f"ทุกคู่ที่เตะแล้ว ({ov[0]:,} คู่ · {PA.PA_KEEP_D} วันล่าสุด): ราคาปิดเก่ามัธยฐาน **{ov[1]} นาที** · "
                    f"อัปเดตภายใน 15 นาทีก่อนเตะ {ov[2]:.0%} · ภายใน 60 นาที {ov[3]:.0%}")
    else:
        st.caption("ยังไม่มีคู่ที่เตะแล้วพร้อมเวลาอัปเดต (เริ่มเก็บหลังอัปเดตนี้)")
    st.dataframe(pd.DataFrame(PA.table(state)), hide_index=True, use_container_width=True)


def gate_section(store_):
    """🏁 ระบบที่ผ่านเกณฑ์: ทุกระบบในตารางเดียว ตัดสินด้วยเกณฑ์ที่เขียนไว้ล่วงหน้าเท่านั้น"""
    import pandas as pd
    import gate as G
    st.subheader("🏁 ระบบที่ผ่านเกณฑ์")
    _all = bool(store_.state.get("hist_all"))
    _n_api = sum(1 for r in store_.history if r.get("src") == q.STAT_SCOPE_FROM)
    st.caption(("📂 สถิติทุกหน้านับจากประวัติทั้งหมด (รวมคู่จากรูปเดิม)" if _all else
                f"🆕 สถิติทุกหน้านับใหม่เฉพาะคู่ที่วิเคราะห์จาก API ({_n_api} คู่) · ประวัติเก่า "
                f"{len(store_.history) - _n_api} คู่ซ่อนไว้ ไม่ได้ลบ (อยู่ในชีตครบ)"))
    if IS_ADMIN:
        _t = st.toggle("ดูสถิติรวมประวัติเก่าด้วย", value=_all, key="hist_all_t")
        if _t != _all:
            store_.state["hist_all"] = _t
            store_.save()
            st.rerun()
    paper_banner()
    try:
        rows = G.table(stat_hist(store_), store_.state)
    except Exception as e_:  # noqa
        st.caption(f"คำนวณไม่ได้: {type(e_).__name__}: {str(e_)[:160]}")
        return
    st.caption(f"ตัดสินด้วยราคาปิด (CLV) เท่านั้น ไม่ใช้ผลได้เสียช่วงสั้น · ระบบวิเคราะห์ที่ไม่มีเกณฑ์ของตัวเอง นับไปข้างหน้าตั้งแต่ {G.GATE_FROM[:10]} "
               f"(ไม้ที่วัด CLV ที่ราคาดีสุดได้) ผ่านเมื่อครบ {G.GATE_NEED} ไม้ · CLV เฉลี่ย ≥ {G.GATE_CLV:+.1%} · z ≥ {G.GATE_Z:g} "
               "· ระบบที่มีเกณฑ์อยู่แล้ว (บทสรุป AI ④ ⑤ ⑦) ใช้เกณฑ์เดิม · เกณฑ์ทั้งหมดเขียนไว้ก่อนนับ ไม่ขยับภายหลัง "
               "· ตัวเลขย้อนหลังไว้ดูประกอบ ไม่ใช้ตัดสิน")
    try:                                            # 📐 กำไรคาดหวังจากราคาปิด (closeval · 25 ธ.ค. 2026 · ดูประกอบ)
        import closeval as CV
        _bs = CV.by_system(store_.state)
    except Exception:  # noqa
        CV, _bs = None, {}
    def _gdf(rs_):
        return pd.DataFrame([{
            "ระบบ": x["name"], "ประเภท": x["kind"], "สถานะ": _GATE_ST.get(x["status"], x["status"]),
            "ไม้ที่นับ": f'{x["n"]}/{x["need"]}', "CLV เฉลี่ย": "—" if x["mean"] is None else f'{x["mean"]:+.2%}',
            "z": "—" if x["z"] is None else f'{x["z"]:+.2f}',
            "💰 ผลจริง (แพ้ชนะ)": _res_cell(x.get("res")), "🏁 ด่านระยะยาว": _lt_cell(x),
            "📐 กำไรคาดหวังจากราคาปิด": CV.fmt(CV.for_gate(x["name"], _bs)) if CV else "—",
            "เกณฑ์": x["crit"], "ดูประกอบ": x["ref"]} for x in rs_])
    st.dataframe(_gdf([x for x in rows if not x.get("retired")]), hide_index=True, use_container_width=True)
    _ret = [x for x in rows if x.get("retired")]
    if _ret:
        with st.expander(f"🗄️ ระบบที่เลิกใช้หรือไม่มีไม้ใหม่ ({len(_ret)} ตัวนับ · ยังนับอยู่เบื้องหลังถ้ามีไม้)"):
            for k_, t_, c_ in (
                    ("stop", "⏸️ ไม่มีไม้ใหม่", "คุณสั่ง 1 ม.ค. 2027: ⑨ ⑨b หยุดนับตั้งแต่ 23 ธ.ค. · ⑩ อ่านไม้จาก ⑤/⑧ ที่เลิกใช้ และงาน Gemini ส่วนนี้ปิด · "
                                                  "⑪ ใช้คิว ⚡ ที่ปิดไปกับโหมดการ์ด · ⑭ ⑭p นับ 6 วันได้ 0 ไม้ (ราคาฝั่งสูงครึ่งแรกไม่เคยได้เปรียบถึง 3%) · เกณฑ์ไม่เปลี่ยน"),
                    ("card", "✂️ ระบบวิเคราะห์ในโหมดการ์ด", "โหมดการ์ดปิดตั้งแต่ 25 ธ.ค. 2026 จึงไม่มีระเบียนวิเคราะห์ใหม่ · เปิดโหมดการ์ดกลับเมื่อไหร่ แถวเหล่านี้กลับไปตารางหลัก"),
                    ("flow", "🌊 ระบบไหลราคาที่เลิกใช้", "คุณสั่ง 1 ม.ค. 2027: ระบบที่ทายทิศจากการไหลของราคา (⑤ ⑤n ⑤w ⑤r ⑦ ⑧ ⑬ ⑬n ⑮) แพ้ราคาปิดทุกตัว "
                                                        "(⑤ −3.3% และ ⑤r ฝั่งตรงข้ามก็ −4.9% = ทิศไม่มีข้อมูล) · เลิกแสดงในตารางหลักและใน Telegram สรุปรายคู่ · "
                                                        "ยังนับต่อเพราะตัวกรอง ⑤p ⑦p ⑧p ⑬p (น้ำ ≥ ยุติธรรม Pinnacle) อ่านไม้จากระบบเหล่านี้ · ⑮ หยุดสร้างไม้ใหม่แล้ว · เกณฑ์ไม่เปลี่ยน")):
                g_ = [x for x in _ret if x.get("retired") == k_]
                if g_:
                    st.markdown(f"**{t_}** ({len(g_)})")
                    st.caption(c_)
                    st.dataframe(_gdf(g_), hide_index=True, use_container_width=True)
    st.caption(f"💰 ผลจริง = ไม้ที่จบแล้วทั้งหมดในตัวนับ (ได้-เสมอ-เสีย · กำไรที่น้ำที่แทง · z กำไร) วัดคู่กับ CLV ไว้ดูผลระยะยาว · "
               f"🏁 ด่านระยะยาว (ลงทะเบียน 30 ธ.ค. 2026 ก่อนมีระบบผ่าน) ใช้เฉพาะระบบที่ผ่านเกณฑ์ CLV แล้ว: นับไม้ที่มีผลหลังจุดผ่าน "
               f"ตรวจทุก {G.LT_STEP} ไม้ ถ้า z กำไรจริง ≤ {G.LT_Z:g} -> ⛔ หยุดใช้ · ครบ {G.LT_NEED:,} ไม้ ROI > 0 -> ✅ ยืนยันระยะยาว ไม่ถึง -> ⛔ "
               "· กำไรจริงแกว่งมาก ช่วงสั้นจึงไม่ใช้ตัดสินผ่าน · ระบบวิเคราะห์ (โหมดการ์ด) และ ⑩ ⑪ ยังไม่มีคอลัมน์นี้")
    st.caption("📐 = ดูประกอบ ไม่ใช้ตัดสิน · ไม้ที่ราคาปิดอยู่เรตเดิมใช้ CLV ของไม้ · ไม้ที่ราคาปิดเปลี่ยนเรต (เดิมวัด CLV ไม่ได้) "
               "ใช้ผลตอบแทนเฉลี่ยจากคลังย้อนหลัง ~17,700 นัด ตามจำนวนช่วงที่ราคาปิดขยับเข้า/สวนฝั่งที่แทง "
               "(แฮนดิแคป +1 ช่วง +5.2% · −1 ช่วง −14.5% · สูง/ต่ำ +1 ช่วง +3.5% · −1 ช่วง −13.3%) · ตารางจากราคาเจ้าเดียว จึงใช้ดูแนวโน้ม")
    with st.expander("⏱️ ราคาปิดสดแค่ไหน (API-Football อัปเดตราคาไม่ถี่ · ดูประกอบ)"):
        try:
            px_age_view(store_.state)
        except Exception as e_:  # noqa
            st.caption(f"คำนวณไม่ได้: {type(e_).__name__}: {str(e_)[:160]}")
    with st.expander("📏 ตัวชี้วัด: กฎกรอบ 🧭 อ่านจาก CLV Auto หรือราคาปิด แม่นกว่ากัน"):
        try:
            gf_acc_view(stat_hist(store_))
        except Exception as e_:  # noqa
            st.caption(f"คำนวณไม่ได้: {type(e_).__name__}")
    with st.expander("🔬 AI วิเคราะห์ระบบที่เลือก (เลือกกี่ระบบก็ได้ · ส่งเข้า Telegram)"):
        try:
            ai_report_view(store_)
        except Exception as e_:  # noqa
            st.caption(f"แสดงไม่ได้: {type(e_).__name__}: {str(e_)[:160]}")
    with st.expander("🗓️ AI ทบทวนรายสัปดาห์ (เลือกระบบได้) (หาสาเหตุแพ้ชนะ · ลงแท็บ \"สรุปรายสัปดาห์\" บนชีต)"):
        try:
            weekly_view(store_)
        except Exception as e_:  # noqa
            st.caption(f"แสดงไม่ได้: {type(e_).__name__}: {str(e_)[:160]}")
    with st.expander("📰 สรุปรายวัน (Gemini เรียบเรียงจากตัวเลขในแอป · ลงแท็บ \"สรุปรายวัน\" บนชีต)"):
        try:
            daily_view(store_)
        except Exception as e_:  # noqa
            st.caption(f"แสดงไม่ได้: {type(e_).__name__}: {str(e_)[:160]}")


def ai_report_view(store_):
    """🔬 AI วิเคราะห์ตามสั่ง (weekly.report · 22 ธ.ค. 2026 เจ้าของขอ)"""
    from datetime import date, timedelta
    import telebot as TB
    import weekly as WK
    model = get_opts()["model_sum"]
    st.caption(f"เลือกระบบกี่อันก็ได้ + ช่วงวันเตะ → แอปดึงไม้ทั้งหมดของระบบเหล่านั้น คำนวณตัวเลข (ผลรวม แยกกลุ่ม สถานะการทดสอบ รายการไม้) "
               f"แล้วให้ {model} วิเคราะห์ฝีมือ (CLV) vs ดวง และหาสาเหตุแพ้ชนะ · ข้อเสนอเป็นสมมติฐานเท่านั้น ไม่เปลี่ยนกฎหรือเกณฑ์")
    rs = store_.state.get("ai_reports") or []
    if IS_ADMIN:
        opts_ = WK.options(store_.history)
        sel0 = [k for k in (store_.state.get("rp_sel") or WK.sel_of(store_.state)) if k in opts_]
        sel_ = st.multiselect("ระบบที่ต้องการวิเคราะห์", list(opts_), default=sel0, format_func=lambda k: opts_.get(k, k), key="rp_sel_w")
        today = WK._now().date()
        rng = st.radio("ช่วงวันเตะ", ["7 วันล่าสุด", "สัปดาห์นี้", "สัปดาห์ที่แล้ว", "ทั้งหมด (ตั้งแต่ 14 ธ.ค.)", "กำหนดเอง"], horizontal=True, key="rp_rng")
        mon = today - timedelta(days=today.weekday())
        if rng == "7 วันล่าสุด":
            a_, b_ = today - timedelta(days=6), today
        elif rng == "สัปดาห์นี้":
            a_, b_ = mon, today
        elif rng == "สัปดาห์ที่แล้ว":
            a_, b_ = mon - timedelta(days=7), mon - timedelta(days=1)
        elif rng.startswith("ทั้งหมด"):
            a_, b_ = date.fromisoformat(WK.RP_FROM), today
        else:
            c1, c2 = st.columns(2)
            a_ = c1.date_input("ตั้งแต่", today - timedelta(days=6), key="rp_a")
            b_ = c2.date_input("ถึง", today, key="rp_b")
        tg_ = st.checkbox("ส่งผลเข้า Telegram", value=TB.ready(), disabled=not TB.ready(), key="rp_tg",
                          help=None if TB.ready() else "ยังไม่ได้ตั้งค่าบอท (ตั้งค่าขั้นสูง)")
        ml_ = WK.mail_ready() and st.checkbox("ส่งอีเมลด้วย", value=False, key="rp_ml")   # อีเมลแสดงเฉพาะเมื่อใส่ SMTP ใน Secrets
        if not q.gem_job_ok("rp"):
            st.caption("กดไม่ได้: " + (q.GEM_PAUSE_MSG if q.GEM_PAUSED else "ปิดงาน 🔬 อยู่ (ตั้งค่าขั้นสูง · 🧠 Gemini)"))
        if st.button(f"🔬 วิเคราะห์ {len(sel_)} ระบบ · {a_} ถึง {b_}", key="rp_go", disabled=not sel_ or a_ > b_ or not q.gem_job_ok("rp"), use_container_width=True):
            store_.state["rp_sel"] = sel_
            import time as _t
            box_ = st.status("⏳ เริ่มวิเคราะห์...", expanded=True)
            t0_ = _t.time()
            icons_ = {"data": "📥", "ai": "🤖", "sum": "📝"}

            def _step(k, msg):
                lab = f"{icons_.get(k, '⏳')} {msg}" + (" · อาจใช้ 1-4 นาที อย่าปิดหน้า" if k == "ai" else "")
                box_.update(label=lab)
                box_.write(f"{lab}  ({int(_t.time() - t0_)} วินาที)")
                st.toast(lab[:120])
            with box_:
                try:
                    it = WK.report(store_.state, str(a_), str(b_), get_opts(), sel_, store_.history, on_step=_step)
                except (SystemExit, Exception) as e_:  # noqa
                    it = WK.report(store_.state, str(a_), str(b_), None, sel_, store_.history, force_plain=True)
                    it["err"] = f"{type(e_).__name__}: {str(e_)[:200]}"
                if it.get("err") and it.get("text"):
                    st.warning(it["err"])
                elif it.get("err"):
                    st.error(f'AI ไม่สำเร็จ: {it["err"]} · ใช้สรุปแบบตารางแทน')
                if not it["n"]:
                    st.warning("ระบบที่เลือกไม่มีไม้ในช่วงนี้ (ระบบอาจเริ่มนับหลังช่วงที่เลือก) · ลองเลือก \"ทั้งหมด\" หรือระบบอื่น")
                sent = []
                if tg_:
                    _step("send", "กำลังส่งเข้า Telegram")
                    n_, err_ = WK.send_telegram(it)
                    sent.append(f"Telegram {n_} แชท" if n_ else f"Telegram ไม่สำเร็จ ({err_})")
                if ml_:
                    _step("send", "กำลังส่งอีเมล")
                    ok_, err_ = WK.send_email(it)
                    sent.append("อีเมลส่งแล้ว" if ok_ else f"อีเมลไม่สำเร็จ ({err_})")
                done_ = ("✅ เสร็จแล้ว" if it.get("ai") else "⚠️ เสร็จแล้ว (สรุปแบบตาราง)") + f" · {int(_t.time() - t0_)} วินาที" + (" · " + " · ".join(sent) if sent else "")
                box_.write(done_)
            box_.update(label=done_, state="complete" if it.get("ai") or not it["n"] else "error", expanded=False)
            st.toast(done_[:120])
            it["sent"] = " · ".join(sent)
            WK.put_report(store_.state, it)
            store_.save()
            rs = store_.state["ai_reports"]
            st.session_state["rp_pick"] = 0
    if not rs:
        st.info("ยังไม่มีผลวิเคราะห์")
        return
    i = st.selectbox("ผลวิเคราะห์", list(range(len(rs))), key="rp_pick",
                     format_func=lambda j: f'{rs[j]["at"]} · {rs[j]["from"]} ถึง {rs[j]["to"]} · {len(rs[j].get("sys") or [])} ระบบ · {rs[j]["n"]} ไม้')
    v = rs[min(i, len(rs) - 1)]
    st.caption((f'วิเคราะห์โดย {v.get("model") or "Gemini"}' if v.get("ai") else "สรุปแบบตาราง (ไม่ใช้ AI)")
               + " · ระบบ: " + " · ".join(v.get("sys") or []) + (f' · ส่ง: {v["sent"]}' if v.get("sent") else "")
               + (f' · ⚠️ AI ไม่สำเร็จ: {v["err"]}' if v.get("err") else ""))
    if v.get("text"):
        st.markdown(v["text"])
        with st.expander("ตัวเลขดิบ (ไม่ใช้ AI)"):
            st.text(v.get("plain", ""))
    else:
        st.text(v.get("plain", ""))
    if IS_ADMIN:
        if st.button("📨 ส่งผลนี้เข้า Telegram อีกครั้ง", key="rp_rtg", disabled=not TB.ready()):
            n_, err_ = WK.send_telegram(v)
            st.success(f"ส่งแล้ว {n_} แชท") if n_ else st.error(f"ส่งไม่สำเร็จ: {err_}")
        if WK.mail_ready() and st.button("📧 ส่งผลนี้ทางอีเมลอีกครั้ง", key="rp_rml"):
            ok_, err_ = WK.send_email(v)
            st.success("ส่งอีเมลแล้ว") if ok_ else st.error(f"ส่งไม่สำเร็จ: {err_}")
        with st.expander("🗑️ ลบผลวิเคราะห์เก่า"):
            lab_ = lambda j: f'{rs[j]["at"]} · {rs[j]["from"]} ถึง {rs[j]["to"]} · {len(rs[j].get("sys") or [])} ระบบ'
            del_ = st.multiselect("เลือกผลที่จะลบ", list(range(len(rs))), format_func=lab_, key="rp_del_sel")
            c1_, c2_ = st.columns(2)
            sure_ = c1_.checkbox("ยืนยันการลบ", key="rp_del_ok")
            all_ = c2_.checkbox(f"ลบทั้งหมด ({len(rs)})", key="rp_del_all")
            if st.button("ลบ", key="rp_del_go", disabled=not (sure_ and (del_ or all_))):
                n_ = WK.del_reports(store_.state, None if all_ else del_)
                store_.save()
                for k_ in ("rp_pick", "rp_del_sel", "rp_del_ok", "rp_del_all"):
                    st.session_state.pop(k_, None)
                st.toast(f"ลบแล้ว {n_} ผล")
                st.rerun()


def weekly_view(store_):
    """🗓️ AI ทบทวนรายสัปดาห์ (weekly.py · 22 ธ.ค. 2026 เจ้าของขอ)"""
    from datetime import timedelta
    import weekly as WK
    ws = store_.state.get("weekly_sum") or {}
    model = get_opts()["model_sum"]
    st.caption(f"ทำให้เองทุกวันจันทร์หลัง {WK.WK_HOUR:02d}:00 (สัปดาห์ที่แล้ว จันทร์-อาทิตย์ ตามเวลาเตะ) · โมเดล {model} ไม่ค้นเว็บ "
               "· อ่านไม้ที่นับของระบบที่เลือก แยกฝีมือ (CLV) ออกจากดวง (ผลสกอร์) และหารูปแบบแพ้ชนะ · ส่งเข้า Telegram ด้วยถ้าตั้งบอทไว้ "
               "· ข้อเสนอเป็นสมมติฐานเท่านั้น ไม่เปลี่ยนกฎหรือเกณฑ์ของระบบใด")
    opts_ = WK.options(store_.history)
    sel_ = [k for k in WK.sel_of(store_.state) if k in opts_]
    if IS_ADMIN:
        new_ = st.multiselect("ระบบที่ให้ AI ทบทวน (เลือกได้หลายรายการ · บันทึกไว้ใช้กับรอบอัตโนมัติวันจันทร์ด้วย)", list(opts_),
                              default=sel_, format_func=lambda k: opts_.get(k, k), key="wk_sel")
        if new_ and new_ != sel_:
            store_.state["weekly_sel"] = new_
            store_.save()
            sel_ = new_
        elif not new_:
            st.caption("ยังไม่ได้เลือก → ใช้ค่าเริ่มต้น ④ ⑦ ⑬ ⑫")
    else:
        st.caption("ระบบที่ทบทวน: " + " · ".join(opts_.get(k, k) for k in sel_))
    if IS_ADMIN:
        now = WK._now()
        last = WK.week_of((now - timedelta(days=7)).strftime("%Y-%m-%d"))
        cur = WK.week_of(now.strftime("%Y-%m-%d"))
        a_, b_ = st.columns(2)
        pick = None
        if a_.button(f"🔄 สัปดาห์ที่แล้ว ({last})" + (" ทำใหม่" if last in ws else ""), key="wk_last", use_container_width=True):
            pick = last
        if b_.button(f"🔄 สัปดาห์นี้ถึงตอนนี้ ({cur})", key="wk_cur", use_container_width=True):
            pick = cur
        if pick:
            with st.spinner(f"{model} กำลังวิเคราะห์..."):
                try:
                    it = WK.make(store_.state, pick, get_opts(), sel=sel_ or None, history=store_.history)
                except (SystemExit, Exception) as e_:  # noqa
                    st.error(f"AI ไม่สำเร็จ ({type(e_).__name__}: {str(e_)[:160]}) · แสดงสรุปแบบตารางแทน")
                    it = WK.make(store_.state, pick, None, force_plain=True, sel=sel_ or None, history=store_.history)
            WK.put(store_.state, DATA_DIR, pick, it)
            store_.save()
            ws = store_.state["weekly_sum"]
            st.session_state["wk_pick"] = pick
    if not ws:
        st.info("ยังไม่มีสรุป")
        return
    weeks = sorted(ws, reverse=True)
    wk = st.selectbox("สัปดาห์ (วันจันทร์)", weeks, key="wk_pick", format_func=lambda k: f"{k} ถึง {WK.week_end(k)}")
    v = ws[wk]
    st.caption(f'สร้างเมื่อ {v.get("at", "")} · ' + (f'วิเคราะห์โดย {v.get("model") or "Gemini"}' if v.get("ai") else "สรุปแบบตาราง (ไม่ใช้ AI)")
               + (" · ⏳ สัปดาห์ยังไม่จบ (ตัวเลขถึงเวลาที่สร้าง)" if v.get("partial") else "") + f' · {v.get("n", 0)} ไม้'
               + (" · ระบบ: " + " · ".join(v["sys"]) if v.get("sys") else ""))
    if v.get("text"):
        st.markdown(v["text"])
        with st.expander("ตัวเลขดิบ (ไม่ใช้ AI)"):
            st.text(v.get("plain", ""))
    else:
        st.text(v.get("plain", ""))


def daily_view(store_):
    """📰 สรุปรายวัน (daily.py) · ทำอัตโนมัติทุกเช้าหลัง 08:00 สำหรับเมื่อวาน"""
    import daily as DS
    ds = store_.state.get("daily_sum") or {}
    st.caption(f"ทำให้เองทุกเช้าหลัง {DS.DS_HOUR:02d}:00 (สรุปของเมื่อวาน) · ตัวเลขคำนวณจากข้อมูลในแอป Gemini แค่เรียบเรียง ไม่ค้นเว็บ "
               "· ถ้า Gemini ล้มจะใช้สรุปแบบตารางแทน · ดูอย่างเดียว ไม่เปลี่ยนไม้หรือเกณฑ์")
    if IS_ADMIN:
        y = DS.due_day(DS._now().replace(hour=23))
        if st.button(f"🔄 สรุปของ {y} เดี๋ยวนี้" + (" (ทำใหม่)" if y in ds else ""), key="ds_make"):
            with st.spinner("กำลังสรุป..."):
                it = DS.make(store_.history, store_.state, y, get_opts())
            store_.state.setdefault("daily_sum", {})[y] = it
            with DS._LOCK:
                d = DS.load(DATA_DIR)
                d["days"][y] = it
                DS.save(DATA_DIR, d)
            store_.save()
            ds = store_.state["daily_sum"]
    if not ds:
        st.info("ยังไม่มีสรุป")
        return
    days = sorted(ds, reverse=True)
    day = st.selectbox("วันที่", days, key="ds_day")
    v = ds[day]
    st.caption(f'สร้างเมื่อ {v.get("at", "")} · ' + ("เรียบเรียงโดย Gemini" if v.get("ai") else "สรุปแบบตาราง (ไม่ใช้ AI)"))
    if v.get("text"):
        st.markdown(v["text"])
        with st.expander("ตัวเลขดิบ (ไม่ใช้ AI)"):
            st.text(v.get("plain", ""))
    else:
        st.text(v.get("plain", ""))


def auto_pick_panel():
    """🤖 เลือกคู่อัตโนมัติ (23 ธ.ค. 2026 เจ้าของสั่ง แทนกล่อง 💰 ⑨): ลีกใหญ่ + ลีกที่เคยวิเคราะห์ -> คิววิเคราะห์ -> แท็บบันทึกผล"""
    import apiauto as AA
    store_ = page_store()
    st_ = store_.state
    st.markdown("#### 🤖 วิเคราะห์อัตโนมัติจาก API · ลีกใหญ่ + ลีกที่เคยวิเคราะห์")
    on = st.toggle("เลือกคู่ให้อัตโนมัติ", value=aa_auto_on(), key="aa_auto_t")
    if on != aa_auto_on():
        st_["aa_auto"] = on
        store_.save()
        st.rerun()
    hk = AA.hist_keys(store_.history)
    st.caption(f"ทุก {AA.AA_PICK_GAP} นาที ระบบหาคู่ที่จะเตะภายใน {AA.AA_PICK_AHEAD // 60} ชม. จากลีกใหญ่ ({len(AA.BIG)} ชื่อ ไม่รวมเยาวชน/หญิง) "
               f"และลีกที่เคยวิเคราะห์ ≥ {AA.AA_HIST_MIN} คู่ ({len(hk)} ลีก) · ต้องมีราคาแฮนดิแคป ≥ {AA.AA_MIN_BOOKS} เจ้า · "
               f"รวมกับที่ติ๊กเองไม่เกิน {AA.AA_DAY_MAX} คู่/วัน (ลีกใหญ่ก่อน) · วิเคราะห์ช่วง {AA.AA_WIN[1]} นาทีก่อนเตะ · "
               "ไม้ที่ได้ไปอยู่ในแท็บบันทึกผล")
    pk = AA.STATUS.get("pick")
    if not on:
        st.caption("ปิดอยู่: ไม่เลือกคู่ใหม่ (คู่ที่อยู่ในคิวยังวิเคราะห์ต่อ)")
    elif pk:
        st.caption(f"เลือกล่าสุด {pk.get('at')} · " + (f"ผิดพลาด: {pk['err']}" if pk.get("err") else
                   f"เข้าเกณฑ์ {pk.get('cand', 0)} คู่ · เพิ่มเข้าคิว {pk.get('added', 0)} · เกินเพดาน {pk.get('over', 0)}"))
    else:
        st.caption("รอรอบเลือกคู่แรกของเธรด")
    with st.expander("⚙️ ลีกที่ให้เลือก"):
        a_ = st.text_area("คำเพิ่ม (ชื่อลีกที่มีคำนี้ = เลือกด้วย · คั่นด้วย , หรือขึ้นบรรทัดใหม่)", value=st_.get("aa_lg_add") or "",
                          key="aa_lg_add_t", height=70)
        b_ = st.text_area("คำที่ไม่เอา (ชื่อลีกที่มีคำนี้ = ไม่เลือก ชนะทุกข้อ)", value=st_.get("aa_lg_block") or "",
                          key="aa_lg_block_t", height=70)
        if st.button("บันทึกคำ", key="aa_lg_save"):
            st_["aa_lg_add"], st_["aa_lg_block"] = a_.strip(), b_.strip()
            store_.save()
            st.toast("บันทึกแล้ว · ใช้ในรอบเลือกคู่ถัดไป")
        st.caption("ลีกใหญ่: " + " · ".join(AA.BIG))
        names = {}
        for r in store_.history:
            nm = (r.get("match") or {}).get("league")
            k = AA.lg_key(nm)
            if k in hk:
                names.setdefault(k, {}).setdefault(nm, 0)
                names[k][nm] += 1
        st.caption(f"ลีกที่เคยวิเคราะห์ ≥ {AA.AA_HIST_MIN} คู่: " + " · ".join(
            f"{max(names[k], key=names[k].get)} ({n})" for k, n in sorted(hk.items(), key=lambda x: -x[1]) if k in names))


_AA_ST = {"wait": "⏳ รอ", "run": "🔄 กำลังวิเคราะห์", "done": "✅ เสร็จ", "err": "⚠️ มีปัญหา (จะลองใหม่)", "late": "⏰ ไม่ทัน"}


def api_auto_panel():
    """วิเคราะห์อัตโนมัติจาก API: เลือกคู่จากตารางแข่ง -> ระบบวิเคราะห์ให้เอง 1-3 ชม.ก่อนเตะ (ไม่ต้องส่งรูป)"""
    from datetime import timedelta
    import apiauto as AA
    import livescore as LS
    key = _ls_key()
    st.markdown("#### ⚡ วิเคราะห์จาก API · ไม่ต้องส่งรูป")
    if not key:
        st.info("ยังไม่ได้ตั้งค่า THSCORE_API_KEY ใน Secrets")
        return
    now = AA._now()
    d = AA.load(DATA_DIR)
    qq = sorted(d["q"].values(), key=lambda x: (x.get("ko") or "", x.get("home") or ""))
    act = [x for x in qq if x.get("st") in ("wait", "run", "err")]
    quota_line()
    st.caption(f"ติ๊กเลือกคู่จากตารางแข่ง ระบบจะวิเคราะห์ให้เองช่วง {AA.AA_WIN[1] // 60} ชม.ก่อนเตะ "
               f"(ติ๊กช้า: วิเคราะห์ทันทีจนถึง {AA.AA_LATE} นาทีก่อนเตะ) · ราคาทุกเจ้า ฟอร์ม H2H อันดับ จาก API · บริบท/ข่าวทีมค้นด้วย Gemini · "
               f"ไม่เกิน {AA.AA_DAY_MAX} คู่ต่อวัน · ไม้ที่ได้ไปอยู่ในแท็บบันทึกผลเหมือนไม้ที่ส่งรูป · "
               f"API วันนี้ใช้ไป {LS.calls_today()}/{LS.day_limit()} ครั้ง · เธรด: {AA.STATUS.get('state')}"
               + (f" ({AA.STATUS['err']})" if AA.STATUS.get("err") else ""))
    if qq:
        rows = []
        for x in _by_ko(qq[-80:]):
            ko = AA._pt(x.get("ko"))
            stt = _AA_ST.get(x.get("st"), x.get("st") or "")
            if x.get("st") == "wait" and ko:
                stt += f" · วิเคราะห์ราว {max(ko - timedelta(minutes=AA.AA_WIN[1]), now).strftime('%H:%M')}"
            if x.get("st") in ("err", "late") and x.get("err"):
                stt += f" · {x['err']}"
            rows.append([(x.get("ko") or "")[5:16], ("🤖 " if x.get("auto") else "") + f'{x.get("home", "")} v {x.get("away", "")}',
                         x.get("lg", ""), stt])
        n_ = {k: sum(1 for x in qq if x.get("st") == k) for k in _AA_ST}
        st.markdown("**คิว** · " + " · ".join(f"{_AA_ST[k]} {v}" for k, v in n_.items() if v))
        st.markdown(html_table(["เตะ", "คู่", "ลีก", "สถานะ"], rows), unsafe_allow_html=True)
        n_dn = sum(1 for x in qq if x.get("st") in ("done", "late"))
        if n_dn and st.button(f"🧹 ล้างคู่ที่เสร็จ/ไม่ทันออกจากรายการ ({n_dn})", key="aa_clr",
                              help="ไม้ที่วิเคราะห์แล้วยังอยู่ในแท็บบันทึกผลตามเดิม · ยังนับเพดานคู่ต่อวัน และติ๊กคู่เดิมซ้ำไม่ได้"):
            AA.clear_done(DATA_DIR)
            st.rerun()
        rm = [x for x in act if x.get("st") in ("wait", "err")]
        if rm:
            c1, c2 = st.columns([3, 1])
            sel = c1.multiselect("เอาออกจากคิว", [x["mid"] for x in rm], key="aa_rm",
                                 format_func=lambda m_: next((f'{x["ko"][11:16]} {x["home"]} v {x["away"]}' for x in rm if x["mid"] == m_), m_))
            if c2.button("เอาออก", key="aa_rm_go", disabled=not sel):
                for m_ in sel:
                    AA.remove(DATA_DIR, m_)
                if AA.mirror(page_store().state, DATA_DIR):
                    page_store().save()
                st.rerun()
    with st.expander("➕ เลือกคู่ให้วิเคราะห์อัตโนมัติ", expanded=not act):
        if st.button(f"โหลดรายการคู่ที่จะเตะใน {AA.AA_LIST_H} ชม.", key="aa_load"):
            try:
                ss["aa_list"] = AA.choices(key, now, DATA_DIR)
            except LS.LSError as e_:
                st.error(f"ดึงตารางแข่งไม่ได้: {e_}")
        lst, snap_at = ss.get("aa_list") or ([], None)
        if not lst:
            st.caption("กดปุ่มด้านบนเพื่อโหลดตารางแข่ง (ใช้ตารางที่ระบบดึงไว้แล้ว ส่วนใหญ่ไม่ใช้โควตาเพิ่ม)")
            return
        inq = set(d["q"])
        lst = [x for x in lst if x["mid"] not in inq and (AA._pt(x["ko"]) or now) > now + timedelta(minutes=AA.AA_LATE)]
        f1, f2, f3 = st.columns([2, 2, 1])
        txt = f1.text_input("ค้นชื่อทีม/ลีก", key="aa_txt").strip().lower()
        lgs = sorted({x["lg"] for x in lst})
        lsel = f2.multiselect("ลีก", lgs, key="aa_lg")
        has_snap = any(x.get("nb") is not None for x in lst)
        only = f3.toggle(f"มีราคา ≥{AA.AA_MIN_BOOKS} เจ้า", value=has_snap, key="aa_only", disabled=not has_snap)
        view = [x for x in lst if (not txt or txt in f'{x["home"]} {x["away"]} {x["lg"]}'.lower())
                and (not lsel or x["lg"] in lsel) and (not only or (x.get("nb") or 0) >= AA.AA_MIN_BOOKS)]
        st.caption(f"{len(view)} คู่ (จาก {len(lst)})" + (f" · จำนวนเจ้าจากราคาชุด {snap_at.strftime('%H:%M')}" if snap_at else
                                                       " · ยังไม่มีราคาชุดล่าสุดในหน่วยความจำ (ไม่กรองจำนวนเจ้า)"))
        if not view:
            return
        view = _by_ko(view)
        import pandas as pd
        df = pd.DataFrame([{"เลือก": False, "เตะ": x["ko"][5:16], "ลีก": x["lg"], "เจ้าบ้าน": x["home"], "ทีมเยือน": x["away"],
                            "อันดับ": f'{x.get("hr") or "-"}/{x.get("ar") or "-"}', "เจ้า": x.get("nb"), "_mid": x["mid"]} for x in view[:400]]).set_index("_mid")
        ed = st.data_editor(df, key="aa_ed", hide_index=True, column_order=["เลือก", "เตะ", "ลีก", "เจ้าบ้าน", "ทีมเยือน", "อันดับ", "เจ้า"],
                            disabled=["เตะ", "ลีก", "เจ้าบ้าน", "ทีมเยือน", "อันดับ", "เจ้า"], height=min(420, 38 + 35 * len(df)))
        pick = {str(i) for i in ed.index[ed["เลือก"].fillna(False).astype(bool)]} if len(ed) else set()
        if st.button(f"เพิ่ม {len(pick)} คู่เข้าคิว", type="primary", key="aa_add", disabled=not pick):
            n_add, over = AA.add(DATA_DIR, [x for x in view if x["mid"] in pick], now)
            if AA.mirror(page_store().state, DATA_DIR):
                page_store().save()
            ss["aa_msg"] = f"เพิ่มเข้าคิว {n_add} คู่" + (f" · เกินเพดาน {AA.AA_DAY_MAX} คู่/วัน {len(over)} คู่: " + ", ".join(over[:5]) if over else "")
            ss.pop("aa_ed", None)
            st.rerun()
    if ss.get("aa_msg"):
        st.success(ss.pop("aa_msg"))


with tab1:
    if _tab_open(tab1) and card_off():                # ✂️ ปิดโหมดการ์ด (25 ธ.ค. 2026)
        card_off_panel()
    elif _tab_open(tab1):
        risk_banner(page_store())
        if IS_ADMIN:
            paper_banner()
            try:                                    # 💰 ⑨ ยกเลิก 23 ธ.ค. 2026 -> เลือกคู่อัตโนมัติ + คิววิเคราะห์
                auto_pick_panel()
                api_auto_panel()
            except Exception as e_:  # noqa  (ส่วนใหม่ ห้ามทำให้หน้าวิเคราะห์ล้ม)
                st.warning(f"ส่วนวิเคราะห์อัตโนมัติมีปัญหา: {type(e_).__name__}: {str(e_)[:160]}")
            if st.button("✂️ ปิดโหมดการ์ด (ลดการกินสเปค)", key="card_off_b"):
                page_store().state["card_off"] = True
                page_store().save()
                st.rerun()
            _lg = st.toggle("แสดงระบบส่งรูปแบบเดิม", value=legacy_on(), key="legacy_ui_t",
                            help="ซ่อนไว้ตั้งแต่ 20 ธ.ค. 2026 · ไม้และสถิติเดิมอยู่ครบในแท็บอื่น · "
                                 "คิววิเคราะห์จาก API ทำงานเมื่อเปิดเลือกคู่อัตโนมัติหรือเปิดระบบเดิม")
            if _lg != legacy_on():
                page_store().state["legacy_ui"] = _lg
                page_store().save()
                st.rerun()
            if _lg:
                st.markdown("#### 🖼️ หรือส่งรูปแบบเดิม")
    if _tab_open(tab1) and not card_off() and (not IS_ADMIN or legacy_on()):   # ระบบวิเคราะห์เดิม (ผู้ดูแลซ่อนได้ · ผู้ใช้ทั่วไปเห็นตามเดิม)
        ss.setdefault("up_ver", 0)            # เปลี่ยนเลขเวอร์ชันของ key = ล้างรูปที่อัปโหลดทิ้งทันที
        files = st.file_uploader("อัปโหลดรูป 5 รูป: ภาพสรุปแมตช์ · 1X2 · Handicap · Over/Under · H2H",
                                 type=["png", "jpg", "jpeg", "webp", "gif"], accept_multiple_files=True,
                                 key=f"uploader_{ss['up_ver']}")
        if ss.pop("cleared_msg", False):
            st.caption("ล้างรูปที่อัปโหลดออกแล้ว (ระบบไม่เก็บรูปไว้)")
        t1, t2 = st.columns(2)
        do_research = t1.toggle("ค้นหาบริบทแมตช์อัตโนมัติ", value=True, key="opt_research",
                                help="ให้ Gemini ค้นหาข้อมูลจริงทาง Google Search (คิดค่าบริการตามจำนวนคำค้น)")
        if IS_ADMIN:
            do_save = t2.toggle("บันทึกสัญญาณลงประวัติ", value=True, key="opt_save")
        else:
            do_save = False                                 # User / Local ไม่บันทึกผลลงระบบ
        quota_left = access.remaining(EMAIL, ROLE, access.load(DATA_DIR)) if AUTH_ON else None
        if quota_left == 0:
            st.markdown(f'<div class="res lose">ใช้สิทธิ์วิเคราะห์ของวันนี้ครบแล้ว · รีเซ็ตในอีก {access.reset_in()} (เที่ยงคืนเวลาไทย)</div>',
                        unsafe_allow_html=True)
        _running = (current_job() or {}).get("status") == "running"
        go = st.button("วิเคราะห์อัตโนมัติ", type="primary", disabled=not files or quota_left == 0 or _running)
        box = st.container()
        opts = get_opts()
        if go:
            if not opts["api_key"]:
                with box:
                    st.error("ยังไม่ได้ตั้งค่า GEMINI_API_KEY (ใส่ที่ Secrets หรือช่องใน “ตั้งค่าขั้นสูง”)")
            elif AUTH_ON and not access.reserve(DATA_DIR, EMAIL, ROLE):
                with box:
                    st.error(f"ใช้สิทธิ์วิเคราะห์ของวันนี้ครบแล้ว · รีเซ็ตในอีก {access.reset_in()}")
            else:
                dismiss_job()                            # งานก่อนหน้า (ถ้ามี) ไม่ต้องกู้คืนอีก
                job = q.job_new(JOB_OWNER)
                if AUTH_ON:
                    job["on_finish"] = lambda j_, e_=EMAIL, r_=ROLE: (access.refund(DATA_DIR, e_, r_) if j_["status"] == "error" else None)
                q.job_start(job, pipeline_job, [(uf.name, uf.getvalue()) for uf in files], opts, do_research, do_save)
                ss["job_id"] = job["id"]
                st.query_params["job"] = job["id"]
                ss.pop("res", None)
                ss.pop("gate", None)
                ss["up_ver"] += 1                 # ส่งรูปให้งานเบื้องหลังแล้ว -> เคลียร์รูปจากหน้าจอทันที
                ss["cleared_msg"] = True
                st.rerun()
        job = current_job()
        if job is not None:
            if job["status"] == "running":
                ss["job_id"] = job["id"]
                with box:
                    job_watch(job["id"])
            elif ss.get("job_seen") != job["id"]:      # โหลดผลครั้งเดียวต่อการเปิดหน้า (เปิดหน้าใหม่/เชื่อมต่อใหม่ = โหลดผลกลับมาให้)
                ss["job_seen"] = job["id"]
                ss["job_id"] = job["id"]
                if job["status"] == "error":
                    ss["job_err"] = job["error"]
                elif job["status"] == "gate":
                    ss["gate"] = job["result"]
                    ss["match_json"] = job["result"].get("match_json") or ss.get("match_json")
                else:
                    ss["res"] = job["result"]
                    ss["match_json"] = job["result"].get("match_json") or ss.get("match_json")
        if ss.get("job_err"):
            with box:
                st.error(ss["job_err"])
                if st.button("ปิดข้อความ", key="job_err_close"):
                    ss.pop("job_err", None)
                    dismiss_job()
                    st.rerun()
        if ss.get("gate"):
            g = ss["gate"]
            with box:
                items = "".join(f"<li>{esc(x)}</li>" for x in g["critical"])
                st.markdown(f'<div class="res lose">พบข้อมูลที่อาจอ่านผิดจากรูป ({len(g["critical"])} จุด) ระบบหยุดไว้ก่อนวิเคราะห์'
                            f'<ul style="margin:8px 0 0;padding-left:18px;font-weight:400">{items}</ul></div>', unsafe_allow_html=True)
                st.caption(("ตรวจตัวเลขในรูปเทียบกับข้อมูลที่อ่านได้ (เปิด “ตั้งค่าขั้นสูง” ด้านล่างเพื่อแก้ แล้วกด “วิเคราะห์ใหม่จากข้อมูลที่แก้ไข”) "
                            if IS_ADMIN else "ตรวจตัวเลขในรูปอีกครั้ง ") + "หรือกดวิเคราะห์ต่อเพื่อดูผล (ไม่เสียสิทธิ์เพิ่ม) · "
                           "ถ้าวิเคราะห์ต่อโดยไม่แก้ตัวเลข ไม้นี้จะถูก “ข้ามอัตโนมัติ” เป็นไม้เงา ไม่ควรลงเงิน"
                           + (" · ระบบยังไม่ได้ค้นบริบท (ประหยัดโควตา API) จะค้นตอนกดวิเคราะห์ต่อ หรือหลังแก้ตัวเลขจนผ่านการตรวจ"
                              if g["m"].get("_need_research") else ""))
                g1, g2 = st.columns(2)
                if g1.button("▶ วิเคราะห์ต่อ (ไม้นี้จะเป็นไม้เงา)", type="primary", key="gate_go"):
                    try:
                        gm, rerr = json.loads(json.dumps(g["m"])), g["research_err"]
                        if gm.get("_need_research"):
                            with st.spinner("กำลังค้นหาข้อมูลบริบทแมตช์ ..."):
                                rerr = run_research(gm, get_opts())
                        ss["res"] = make_result(gm, get_opts(), g["ext_warn"], rerr, g["save"])
                        ss.pop("gate", None)
                        dismiss_job()
                        st.rerun()
                    except ValueError as e:
                        st.error(f"ข้อมูลไม่ครบ/ไม่ถูกต้อง: {e}")
                if g2.button("✕ ยกเลิก", key="gate_cancel"):
                    ss.pop("gate", None)
                    dismiss_job()
                    if AUTH_ON:
                        access.refund(DATA_DIR, EMAIL, ROLE)      # ไม่ได้ผลวิเคราะห์ -> คืนสิทธิ์
                    st.rerun()
        if ss.get("res"):
            with box:
                render_result(ss["res"], key="t1")

        if not IS_ADMIN:
            st.caption("ผลวิเคราะห์เป็นแบบจำลองเชิงสถิติ ไม่รับประกันผล และไม่ใช่คำแนะนำทางการเงิน")
            _boot.done()
            ss["_booted"] = True
            st.stop()                                     # User / Local: จบที่หน้าวิเคราะห์

    if _tab_open(tab1) and IS_ADMIN:
        with st.expander("ตั้งค่าขั้นสูง"):
            mc1, mc2, mc3 = st.columns(3)
            mc1.text_input("โมเดลอ่านรูป", value=_model_saved("opt_model", q.MODEL_IMAGES), key="opt_model",
                           on_change=_model_save, args=("opt_model",))
            mc2.text_input("โมเดลค้นบริบท", value=_model_saved("opt_model_ctx", q.MODEL_CONTEXT), key="opt_model_ctx",
                           on_change=_model_save, args=("opt_model_ctx",))
            mc3.text_input("โมเดลอ่านราคาปิด (CLV)", value=_model_saved("opt_model_clv", q.MODEL_CLV), key="opt_model_clv",
                           on_change=_model_save, args=("opt_model_clv",))
            _model_migrate()
            ma1, ma2 = st.columns(2)
            ma1.text_input("โมเดล AI งานทั่วไป (🤖 ปุ่ม/อัตโนมัติ · ⑩ ⑪ 🏷️ 📰 🔗)", value=_model_saved("opt_model_ai", _askai_model()), key="opt_model_ai",
                           on_change=_model_save, args=("opt_model_ai",))
            ma2.text_input("โมเดลวิเคราะห์สรุปผล (🔬 ตามสั่ง · 🗓️ รายสัปดาห์)", value=_model_saved("opt_model_sum", _sum_model()), key="opt_model_sum",
                           on_change=_model_save, args=("opt_model_sum",))
            _model_sync()
            ai_auto_ui()
            if not q.get_api_key(secret):
                st.text_input("GEMINI_API_KEY", type="password", key="opt_key", help="ใช้อ่านรูปเท่านั้น ไม่ถูกบันทึก")
            else:
                st.caption("✓ พบ API key ใน Secrets แล้ว")
            if not secret("THSCORE_API_KEY"):
                st.text_input("THSCORE_API_KEY (ดึงสกอร์อัตโนมัติ)", type="password", key="opt_ls_key", help="ใช้ดึงสกอร์จบเกม/ครึ่งแรก ไม่ถูกบันทึก")
            isp_probe_ui()
            apifb_probe_ui()
            try:
                afb_ui()
            except Exception as _e:  # noqa
                st.caption(f"แสดง API-Football สำรองไม่ได้: {type(_e).__name__}")
            telegram_ui()
            team_map_ui()
            st.caption("บังคับบริบท (ติ๊กเพื่อบังคับเป็น “ใช่” ทับผลค้นหา)")
            cols = st.columns(2)
            for i, (k, lb) in enumerate(CTX_LABELS):
                cols[i % 2].checkbox(lb, key="opt_" + k)
            c1, c2 = st.columns(2)
            c1.number_input("จำนวนทีมในลีก (0 = ไม่ระบุ)", 0, 40, 0, key="opt_league_size")
            c2.selectbox("ทีมที่หนีตาย/ลุ้นหนัก", ["ไม่มี", "เจ้าบ้าน", "ทีมเยือน"], key="opt_desp")
            st.divider()
            st.caption("แก้ไขข้อมูลแมตช์เอง แล้ววิเคราะห์ใหม่")
            ss.setdefault("match_json", json.dumps(q.TEMPLATE, ensure_ascii=False, indent=2))
            jf = st.file_uploader("หรือโหลดไฟล์ข้อมูลแมตช์", type=["json"], key="jsonfile")
            if jf is not None and st.button("โหลดไฟล์ที่อัปโหลด"):
                ss["match_json"] = jf.getvalue().decode("utf-8")
                st.rerun()
            st.text_area("ข้อมูลแมตช์", key="match_json", height=300, label_visibility="collapsed")
            if st.button("วิเคราะห์ใหม่จากข้อมูลที่แก้ไข"):
                try:
                    m2 = json.loads(ss["match_json"])
                    rerr = None
                    if m2.get("_need_research"):            # ข้ามการค้นบริบทไว้ตอนเจอราคาผิดปกติ -> ค้นตอนนี้ (ถ้าราคาที่แก้ผ่านแล้ว)
                        chk2 = json.loads(json.dumps(m2))
                        chk2.pop("warnings", None)
                        q.validate_match(chk2)
                        if not chk2.get("critical"):
                            with st.spinner("ราคาผ่านการตรวจแล้ว กำลังค้นหาข้อมูลบริบทแมตช์ ..."):
                                rerr = run_research(m2, get_opts())
                    ss["res"] = make_result(m2, get_opts(), research_err=rerr, save=bool(ss.get("opt_save", True)))
                    ss.pop("gate", None)
                    dismiss_job()
                    st.rerun()
                except json.JSONDecodeError as e:
                    st.error(f"รูปแบบข้อมูลไม่ถูกต้อง: {e}")
                except ValueError as e:
                    st.error(f"ข้อมูลไม่ครบ/ไม่ถูกต้อง: {e}")

def _dlg_open(rid):
    """เปิดหน้าต่างใส่ผล · จำคู่ไว้ในลิงก์ (?dlg=) ด้วย ถ้ามือถือโหลดหน้าใหม่ตอนสลับแอป จะเปิดหน้าต่างเดิมให้อีกครั้ง"""
    ss["dlg_rid"] = rid
    if st.query_params.get("dlg") != rid:
        st.query_params["dlg"] = rid


def _dlg_clear():
    ss.pop("dlg_rid", None)
    if "dlg" in st.query_params:
        del st.query_params["dlg"]


def _dlg_close():
    _dlg_clear()


def clv_lean_view(store_, rec, c=None):
    """หลังใส่ราคาปิด: บอกว่าราคาปิดเข้าข้างฝั่งไหน และตรง/สวนกับระบบมิกซ์ ระบบหลัก และตัดสินใจสุดท้าย + ผลจริงของการตามฝั่งนั้น"""
    try:
        ln = q.clv_lean(rec, c)
    except Exception:  # noqa
        ln = None
    if not ln:
        return
    if ln["suspect"]:
        st.caption(f"ยังสรุปฝั่งไม่ได้ เพราะราคาปิดน่าสงสัย ({ln['suspect']})")
        return
    v, vr = ln["clv"] * 100, ln.get("clv_raw", ln["clv"]) * 100
    mv_ = f"ขยับ {v:+.1f}% จากราคาตอนวิเคราะห์ · CLV {vr:+.1f}% รวมค่าต๋ง"
    if ln["market"]:
        head = f"🧭 ราคาปิดเข้าข้าง **{ln['name']}** · {ln['strength']} ({mv_})"
    else:
        head = f"🧭 ราคาปิดแทบไม่ขยับจากตอนวิเคราะห์ ({mv_}) · ไม่เข้าข้างฝั่งไหนชัด"
    rel_ic = {"ตรง": "✅ ตรงกัน", "สวน": "⚠️ สวนทาง"}
    lines = [head]
    mix_rel = fade_rel = None
    try:                                               # ระบบสวนต่อ (หัวการ์ด): ตลาดเดียวกับราคาปิดเสมอ (ฝั่งตรงข้ามไม้ระบบหลัก)
        import fadefav as _FF
        fd_m = _FF.for_record(rec).get("m")
        if not fd_m:
            lines.append("- ระบบสวนต่อ: ข้ามคู่นี้")
        elif ln["market"] and fd_m in (ln["sys"], q._PAIR4.get(ln["sys"])):
            fade_rel = "ตรง" if fd_m == ln["market"] else "สวน"
            lines.append(f"- ระบบสวนต่อ ({q._mk_name(rec['features'], fd_m)}): {rel_ic[fade_rel]}")
    except Exception:  # noqa
        pass
    try:                                               # ระบบมิกซ์ ตรง/สวนกับราคาปิด
        import blend as _BL
        bm = (_BL.for_record(store_.history, rec) or {}).get("m")
        opp_ = q._PAIR4.get(ln["sys"])
        if not bm:
            lines.append("- ระบบมิกซ์: ข้ามคู่นี้")
        elif bm not in (ln["sys"], opp_):
            lines.append(f"- ระบบมิกซ์ ({q._mk_name(rec['features'], bm)}): อยู่คนละตลาดกับราคาปิดที่กรอก จึงเทียบไม่ได้")
        elif ln["market"]:
            mix_rel = "ตรง" if bm == ln["market"] else "สวน"
            lines.append(f"- ระบบมิกซ์ ({q._mk_name(rec['features'], bm)}): {rel_ic[mix_rel]}")
    except Exception:  # noqa
        pass
    if ln["market"]:
        lines.append(f"- ระบบหลัก ({ln['sys_name']}{' · ข้าม' if rec['pick'].get('skip') else ''}): {rel_ic[ln['sys_rel']]}")
    if ln["final"]:
        if ln["final_rel"] == "คนละตลาด":
            lines.append(f"- ตัดสินใจสุดท้าย ({ln['final_name']}): อยู่คนละตลาดกับราคาปิดที่กรอก จึงเทียบไม่ได้")
        elif ln["final_rel"]:
            lines.append(f"- ตัดสินใจสุดท้าย ({ln['final_name']}): {rel_ic[ln['final_rel']]}")
    elif rec["pick"].get("final"):
        lines.append("- ตัดสินใจสุดท้าย: ข้ามคู่นี้")
    rel = fade_rel or mix_rel or (ln["final_rel"] if ln["final_rel"] in rel_ic else ln["sys_rel"])
    (st.success if rel == "ตรง" else st.warning if rel == "สวน" else st.info)("\n".join(lines))
    try:                                               # ราคาปิด vs CLV อัตโนมัติ: ตรง = ผ่าน · เปลี่ยน = กรองคู่ในอดีตด้วยเงื่อนไขใหม่
        import blend as _BL
        import clvgroup as _CG
        _ms = q.sys_markets(rec, (_BL.for_record(store_.history, rec) or {}).get("m"))
        _cc = _CG.close_check(stat_hist(store_), rec, _ms, ln)
        if _cc:
            (st.success if _cc["same"] else st.info)("\n\n".join(_CG.close_lines(_cc)))
            if _cc.get("info"):
                st.markdown(_CG.bar_html(_cc["info"].get("res")), unsafe_allow_html=True)
    except Exception:  # noqa
        pass
    try:                                               # ตารางกฎกรอบ 🧭 อ่านจากราคาปิด (ผู้ใช้สั่ง 21 ธ.ค. 2026 · แสดงเท่านั้น ไม่นับ)
        import blend as _BL
        import greenflow as _GF
        _ms2 = q.sys_markets(rec, (_BL.for_record(store_.history, rec) or {}).get("m"))
        _cb = _GF.close_bets(rec, _ms2, ln)
        _gl = ["🧭 กฎกรอบ CLV อ่านจากราคาปิด (ระบบที่ราคาปิดเข้าข้าง = ✅ · สวน = ⚠️)"]
        if not _cb:
            _gl.append("ไม่เข้ากฎข้อไหน (ระบบเลือกคนละตลาด หรือ ✅/⚠️ ไม่เข้ารูปแบบในตาราง)")
        _cs = _GF.close_stats(stat_hist(store_))
        for _rule, _gm in _cb:
            _v = _GF.clv_of(rec, _gm)
            _o = _cs[_rule]
            _gl.append(f"{_GF.RULES[_rule]['name']} → **{q._mk_name(rec['features'], _gm)}**"
                       + (f" · CLV ราคาดีสุด {_v:+.2%}" if _v is not None else " · CLV ยังวัดไม่ได้") + "  \n"
                       + (f"ย้อนหลัง (กฎเดียวกันอ่านจากราคาปิด) {_o['n']} ไม้ ชนะ {_o['w']} แพ้ {_o['l']} กำไร {_pm(_o['profit'], 1)} หน่วย"
                          + (f" · CLV เฉลี่ย {_o['clv']:+.2%} ({_o['clv_n']} ไม้)" if _o["clv"] is not None else "")
                          if _o["n"] else "ย้อนหลัง: ยังไม่มีคู่"))
        _gl.append("ราคาปิดรู้หลังเตะเท่านั้น จึงใช้ดูย้อนหลัง แทงจริงไม่ได้ · ไม่นับเข้าตัวนับ /60")
        _wc = rec.get("why_close") or {}
        if _wc.get("cat"):
            import aiauto as _AIA
            _gl.append(f"🏷️ เหตุผลที่ราคาปิดขยับ (Gemini ค้นข่าวหลังจบเกม): **{_AIA.WHY_CATS.get(_wc['cat'], _wc['cat'])}**"
                       + (f" · {_wc['summary']}" if _wc.get("summary") else "")
                       + "".join(f"  \n· {x.get('fact', '')} ({x.get('source', '')} {x.get('date', '')})" for x in (_wc.get("facts") or [])[:3]))
        st.info("\n\n".join(_gl))
        with st.expander("📏 ตัวชี้วัด: กฎอ่านจาก CLV Auto หรือราคาปิด แม่นกว่ากัน"):
            _sa = _GF.signal(rec)
            gf_acc_view(stat_hist(store_), {ru for ru, _ in _cb} | {ru for ru in (_GF.rule_of(_sa)[0], _GF.main_rule(_sa)[0]) if ru})
    except Exception:  # noqa
        pass
    try:                                               # แบบจำลองสกอร์ที่ราคาปิด: ทุกคู่ที่มีราคาปิด (ทั้งที่ผ่านและไม่ผ่านเงื่อนไขการ์ด 10 ช่อง) · 13 ธ.ค. 2026
        import clvgroup as _CG
        _ml, _mb = _CG.model_lines(rec, c)
        if _ml:
            (st.success if _mb else st.info)("\n\n".join(_ml))
    except Exception:  # noqa
        pass
    try:
        tr = q.clv_lean_track(stat_hist(store_))
        fo, fa = tr["follow"], tr["fade"]
        if fo["n"]:
            st.caption(f"ผลจริงที่ผ่านมา (แทงที่ราคาปิด · {fo['n']} คู่): ตามฝั่งที่ราคาปิดเข้าข้าง {_pm(fo['profit'], 1)} หน่วย (z {fo['z']:+.2f}) · "
                       f"สวน {_pm(fa['profit'], 1)} หน่วย (z {fa['z']:+.2f}) · "
                       + ("ยังไม่ต่างจากดวง (|z| < 2) ใช้ประกอบความมั่นใจเท่านั้น ไม่ใช่สัญญาณให้ตาม"
                          if abs(fo["z"]) < 2 else "ต่างจากดวงแล้ว แต่ควรดูต่ออีกระยะ"))
    except Exception:  # noqa
        pass


def clv_saved_view(store_, rec, rd_, c_):
    """แสดงผลหลังบันทึกราคาปิดที่อ่านจากรูป"""
    if not c_:
        st.error("คำนวณ CLV ไม่ได้")
        return
    sus_ = q.clv_suspect(rec, c_)
    if sus_:
        st.warning(f"ราคาปิดที่บันทึกน่าสงสัย: {sus_} · ไม่นับในสรุป CLV จนกว่าจะแก้ (ติ๊ก “แก้ตัวเลขเอง” ด้านล่าง)")
    st.success(f"บันทึกแล้ว · CLV {c_['clv_best'] * 100:+.2f}% ที่ราคาที่แทง (ราคากลาง {c_['clv'] * 100:+.2f}%) · "
               f"ราคาปิด {rd_['line']:+.2f} @{rd_['w_mine']:.2f}/{rd_['w_other']:.2f} · {rd_['source']}")
    st.caption("อ่านได้: " + " · ".join(f"{d['book']} {d['line']:+.2f} {d['a']:.2f}/{d['b']:.2f}" for d in rd_["detail"][:8])
               + f" · เก็บราคาปิดรายเจ้าไว้ {len(c_.get('books') or [])} เจ้า")
    clv_lean_view(store_, rec, c_)
    cloud_warn()


def clv_side_preview(rec, L, a, b, L0, a0, b0):
    """ประโยคยืนยันฝั่งก่อนบันทึกราคาปิดเอง: ชื่อทีม/ฝั่ง + ต่อ/รับ + ค่าน้ำ เทียบกับตอนวิเคราะห์ -> HTML"""
    fe, mk = rec["features"], rec["pick"]["market"]

    def hd(t, x):
        return f"{esc(t)} {'ต่อ' if x < 0 else 'รับ' if x > 0 else 'เสมอ'} {q.fmt_line(x) if x else '0'}"

    if mk.startswith("HDP"):
        me, ot = (fe["home"], fe["away"]) if mk == "HDP_HOME" else (fe["away"], fe["home"])
        wh = "เจ้าบ้าน" if mk == "HDP_HOME" else "ทีมเยือน"
        now = f"<b>{hd(me, L)} @{a:.2f}</b> ({wh} · ฝั่งที่แทง) · {hd(ot, -L)} @{b:.2f}"
        then = f"{hd(me, L0)} @{a0:.2f} · {hd(ot, -L0)} @{b0:.2f}"
        warn = "ทีมต่อสลับข้าง" if L * L0 < 0 else (f"เรตขยับ {abs(L - L0):.2f} ลูก" if abs(L - L0) > 0.5 else "")
    else:
        me, ot = ("สูง", "ต่ำ") if mk == "OU_OVER" else ("ต่ำ", "สูง")
        now = f"<b>{me} {L:g} @{a:.2f}</b> (ฝั่งที่แทง) · {ot} @{b:.2f}"
        then = f"{me} {L0:g} @{a0:.2f} · {ot} @{b0:.2f}"
        warn = f"เส้นขยับ {abs(L - L0):.2f} ลูก" if abs(L - L0) > 0.5 else ""
    wsw = (a - b) * (a0 - b0) < 0 and abs(a - b) >= 0.15 and abs(a0 - b0) >= 0.15 and L == L0
    if wsw:
        warn = (warn + " · " if warn else "") + "ค่าน้ำกลับข้างทั้งที่เรตเดิม (น่าจะใส่ค่าน้ำสลับช่อง)"
    tag = f' → <b>⚠️ {warn}</b> ตรวจกับรูปอีกครั้ง' if warn else " ✓ ฝั่งตรงกัน"
    return (f'<div class="res {"lose" if warn else "win"}" style="font-weight:400">จะบันทึก: {now}'
            f'<br>ตอนวิเคราะห์: {then}{tag}</div>')


def clv_panel(store_, rec, kp="", alt_m=None):
    """ราคาปิดก่อนเตะ (CLV): ส่งรูปให้ระบบอ่าน หรือกรอกเอง · kp = คำนำหน้า key (ใช้ทั้งในหน้าและในหน้าต่างใส่ผล)
    alt_m = ไม้ของบทสรุปที่อยู่คนละตลาดกับระบบหลัก -> แผงแยก บันทึกลง clv_alt (16 ธ.ค. 2026)"""
    if alt_m:
        rec, kp = q.alt_view(rec, alt_m), kp + "alt_"
    rid, fe = rec["id"], rec["features"]
    title_ = (f"📌 ราคาปิดของไม้บทสรุป ({rec['pick']['label']})" if alt_m else "ราคาปิดก่อนเตะ (CLV) · ไม่บังคับ")
    with st.expander(title_ + (" · บันทึกแล้ว" if rec.get("clv") else "")):
        pk_ = rec["pick"]
        mk_ = pk_["market"]
        if mk_.startswith("HDP") or mk_.startswith("OU"):
            old_c = rec.get("clv") or {}
            bk_ = (pk_.get("best") or {}).get("book")
            st.caption(f"แคปตาราง{'แฮนดิแคป' if mk_.startswith('HDP') else 'สูง/ต่ำ'}ของคู่นี้ตอนใกล้เตะที่สุด (ราว 5–15 นาทีก่อนเตะ) แล้วส่งรูป "
                       f"ระบบจะอ่านราคาปัจจุบันของ{('เจ้าเดิมที่ให้ราคาดีที่สุดตอนวิเคราะห์ (' + bk_ + ')') if bk_ else 'ทุกเจ้า'} "
                       "แล้วคำนวณและบันทึก CLV ให้ทันที · CLV ไม่เปลี่ยนไม้และไม่เปลี่ยนการเรียนรู้")
            if old_c and q.clv_suspect(rec):
                st.warning(f"ราคาปิดที่บันทึกไว้น่าสงสัย: {q.clv_suspect(rec)} · ไม่นับในสรุป CLV · ส่งรูปใหม่หรือแก้ตัวเลขเอง")
            elif old_c:
                st.success(f"CLV ที่บันทึกไว้: {old_c.get('clv_best', old_c['clv']) * 100:+.2f}% ที่ราคาที่แทง "
                           f"(ราคากลาง {old_c['clv'] * 100:+.2f}%) · ราคาปิด {old_c['line']:+.2f} @{old_c['w_mine']:.2f}/{old_c['w_other']:.2f}"
                           + (f" · {old_c['source']}" if old_c.get("source") else "") + f" · {old_c.get('at', '')}")
                clv_lean_view(store_, rec)
            apb_ = ((rec.get("api_odds") or {}).get("problem") or {}).get(alt_m or "main")
            if apb_ and not old_c:                     # ราคาปิดจาก API ไม่ผ่านการตรวจ -> ให้ผู้ใช้ยืนยันเอง (apiodds.py)
                lf_ = f"{apb_['line']:+.2f}" if mk_.startswith("HDP") else f"{apb_['line']:g}"
                st.info(f"📈 ราคาปิดจาก API: {lf_} @{apb_['w_mine']:.2f}/{apb_['w_other']:.2f} · {apb_['source']} "
                        f"· ระบบยังไม่บันทึกเพราะ: {apb_['why']}")
                if st.button("✔ ใช้ราคาปิดจาก API", key=f"{kp}clv_api_{rid}"):
                    clv_saved_view(store_, rec, apb_, q.set_clv(store_, rid, apb_["line"], apb_["w_mine"], apb_["w_other"],
                                                                source=apb_["source"] + " · ผู้ใช้ยืนยัน", books=apb_.get("detail"),
                                                                consensus=apb_.get("consensus"), confirmed=True, market=alt_m))
            up_ = st.file_uploader("รูปตารางราคาตอนใกล้เตะ", type=["png", "jpg", "jpeg", "webp"], key=f"{kp}clv_img_{rid}")
            if up_ is not None and st.button("อ่านราคาและบันทึก CLV", key=f"{kp}clv_read_{rid}", type="primary"):
                o_ = get_opts()
                if not o_["api_key"]:
                    st.error("ยังไม่ได้ตั้งค่า GEMINI_API_KEY")
                else:
                    try:
                        with st.spinner("กำลังอ่านราคาจากรูป ..."):
                            rd_ = q.read_closing_image(rec, up_.getvalue(), up_.type or "image/png", o_["model_clv"], o_["api_key"])
                        prob_ = q.clv_check(rec, rd_["line"], rd_["w_mine"], rd_["w_other"], rd_.get("consensus"))
                        if prob_ or "ตัดเจ้าที่ค่าน้ำดูสลับฝั่ง" in rd_["source"]:
                            ss[f"{kp}clv_pend_{rid}"] = dict(rd_, problem=prob_)     # หยุดไว้ก่อนบันทึก ให้ตรวจ (เหมือนหน้าวิเคราะห์)
                        else:
                            clv_saved_view(store_, rec, rd_, q.set_clv(store_, rid, rd_["line"], rd_["w_mine"], rd_["w_other"],
                                                                       source=rd_["source"], books=rd_.get("detail"),
                                                                       consensus=rd_.get("consensus"), market=alt_m))
                    except (ValueError, SystemExit) as ex_:
                        st.error(str(ex_))
            pend_ = ss.get(f"{kp}clv_pend_{rid}")
            if pend_:                                  # ราคาปิดที่อ่านได้ดูผิดปกติ -> ยังไม่บันทึก ให้ผู้ใช้ตรวจ/ยืนยัน/กรอกเอง
                why_ = [x for x in (pend_.get("problem"),) if x]
                if "ตัดเจ้าที่ค่าน้ำดูสลับฝั่ง" in pend_["source"]:
                    why_.append("มีเจ้าที่ค่าน้ำดูสลับฝั่ง (หรืออ่านแถวผิด) ระบบไม่ได้สลับให้ แต่ตัดเจ้านั้นออก: " + pend_["source"].split("ตัดเจ้าที่ค่าน้ำดูสลับฝั่ง:")[-1].strip())
                hdp_ = mk_.startswith("HDP")
                fl_ = (lambda v: f"{v:+.2f}") if hdp_ else (lambda v: f"{v:g}")     # สูง/ต่ำ: เส้นไม่มีเครื่องหมาย
                rows_ = "".join(f"<li>{esc(d['book'])} {fl_(d['line'])} · {d['a']:.2f} / {d['b']:.2f}</li>" for d in pend_["detail"][:10])
                st.markdown(f'<div class="res lose">ราคาปิดที่อ่านได้ดูผิดปกติ ระบบหยุดไว้ก่อน ยังไม่บันทึก'
                            f'<ul style="margin:8px 0 0;padding-left:18px;font-weight:400">{"".join(f"<li>{esc(w)}</li>" for w in why_)}</ul>'
                            f'<div style="font-weight:400;margin-top:8px">จะบันทึก: {"เรตฝั่งที่แทง" if hdp_ else "เส้น"} {fl_(pend_["line"])} @{pend_["w_mine"]:.2f} / '
                            f'อีกฝั่ง {pend_["w_other"]:.2f} · {esc(pend_["source"])} · เจ้าในรูปเห็นเรตนี้ {pend_.get("consensus") or 0} เจ้า</div>'
                            f'<div style="font-weight:400;margin-top:6px">ที่อ่านได้ (เรตมุม{"เจ้าบ้าน · เจ้าบ้าน/เยือน" if hdp_ else "เส้น · สูง/ต่ำ"}):</div>'
                            f'<ul style="margin:4px 0 0;padding-left:18px;font-weight:400">{rows_}</ul></div>', unsafe_allow_html=True)
                st.caption("เทียบกับรูปทีละเจ้า: ถ้าถูกต้อง (เช่นทีมต่อสลับข้างจริง/ราคาขยับแรงจริง) กดยืนยัน · ถ้าผิด กดไม่บันทึก แล้วติ๊ก “แก้ตัวเลขเอง”")
                p1_, p2_ = st.columns(2)
                if p1_.button("✔ ถูกต้องตามรูป บันทึก", key=f"{kp}clv_pend_ok_{rid}", type="primary"):
                    ss.pop(f"{kp}clv_pend_{rid}", None)
                    clv_saved_view(store_, rec, pend_, q.set_clv(store_, rid, pend_["line"], pend_["w_mine"], pend_["w_other"],
                                                                 source=pend_["source"] + " · ผู้ใช้ยืนยัน", books=pend_.get("detail"),
                                                                 consensus=pend_.get("consensus"), confirmed=True, market=alt_m))
                if p2_.button("✕ ไม่บันทึก", key=f"{kp}clv_pend_no_{rid}"):
                    ss.pop(f"{kp}clv_pend_{rid}", None)
                    st.rerun()
            if st.checkbox("แก้ตัวเลขเอง (กรณีอ่านรูปผิด)", key=f"{kp}clv_man_{rid}"):
                st.caption("ถ้ามีรูป ส่งรูปดีกว่ากรอกเอง: ระบบเก็บราคาปิดของทุกเจ้าในรูปไว้วิเคราะห์ต่อ (กรอกเองเก็บได้แค่ราคาเดียว)")
                if mk_.startswith("HDP"):
                    tm_ = fe["home"] if mk_ == "HDP_HOME" else fe["away"]
                    l0 = fe["line_c"] if mk_ == "HDP_HOME" else -fe["line_c"]
                    mine0, oth0 = ((fe["fav_water_c"], fe["dog_water_c"]) if mk_ == fe["fav_hdp"] else (fe["dog_water_c"], fe["fav_water_c"]))
                    l_lab = f"เรตของ {tm_} ตอนปิด"
                else:
                    l0 = fe["ou_c"]
                    mine0, oth0 = ((fe["over_water_c"], fe["under_water_c"]) if mk_ == "OU_OVER" else (fe["under_water_c"], fe["over_water_c"]))
                    l_lab = "เส้นสูง/ต่ำตอนปิด"
                k1, k2, k3 = st.columns(3)
                cl_line = k1.number_input(l_lab, -10.0, 10.0, float(old_c.get("line", l0)), 0.25, format="%.2f", key=f"{kp}clv_l_{rid}")
                cl_m = k2.number_input("ค่าน้ำฝั่งที่แทง", 0.3, 2.5, float(old_c.get("w_mine", round(mine0, 2))), 0.01, format="%.2f", key=f"{kp}clv_m_{rid}")
                cl_o = k3.number_input("ค่าน้ำอีกฝั่ง", 0.3, 2.5, float(old_c.get("w_other", round(oth0, 2))), 0.01, format="%.2f", key=f"{kp}clv_o_{rid}")
                st.markdown(clv_side_preview(rec, cl_line, cl_m, cl_o, l0, mine0, oth0), unsafe_allow_html=True)
                prob_m = q.clv_check(rec, cl_line, cl_m, cl_o)      # ตรวจตัวเลขที่กรอกทันที กันกรอกผิดฝั่ง
                ok_m = True
                if prob_m:
                    st.warning(f"ตัวเลขนี้ดูผิดปกติ: {prob_m} · ตรวจกับรูปอีกครั้ง (เรตเป็นของ{('ทีมที่แทง' if mk_.startswith('HDP') else 'เส้นสูง/ต่ำ')} "
                               "· ค่าน้ำฝั่งที่แทงต้องเป็นของฝั่งที่แทงจริง)")
                    ok_m = st.checkbox("ตรวจแล้ว ตัวเลขถูกต้อง (เช่นทีมต่อสลับข้างจริง)", key=f"{kp}clv_mok_{rid}")
                if st.button("บันทึกราคาปิด", key=f"{kp}clv_go_{rid}", disabled=not ok_m):
                    c_ = q.set_clv(store_, rid, cl_line, cl_m, cl_o, source="กรอกเอง", confirmed=True, market=alt_m)
                    if c_:
                        st.success(f"บันทึกแล้ว · CLV {c_['clv_best'] * 100:+.2f}% ที่ราคาที่แทง (ราคากลาง {c_['clv'] * 100:+.2f}%)")
                        clv_lean_view(store_, rec, c_)
                        cloud_warn()
                    else:
                        st.error("คำนวณ CLV ไม่ได้ ตรวจตัวเลขอีกครั้ง")
        else:
            st.caption("ไม้ตลาด 1X2 ยังไม่รองรับ CLV")


def delete_panel(store_, rid, kp=""):
    with st.expander("ลบรายการนี้ (ถ้าไม่ต้องการ)"):
        sure = st.checkbox("ยืนยันลบรายการที่เลือกอยู่", key=f"{kp}del_{rid}")
        if st.button("ลบรายการนี้", disabled=not sure, key=f"{kp}del_go_{rid}"):
            q.delete_records(store_, [rid])
            ss.pop("settle_sel", None)
            _dlg_clear()
            st.rerun()




def ls_panel(store_, rec, rid):
    """หน้าต่างใส่ผลจริง: ดึงสกอร์จบเกม/ครึ่งแรกจาก API (livescore.py) แล้วเติมลงช่อง · ผู้ใช้ยังต้องติ๊กยืนยันก่อนบันทึก"""
    import livescore as LS
    fill = ss.pop(f"dlg_fill_{rid}", None)            # ค่าที่เลือกไว้รอบก่อน -> ใส่ลงช่องก่อนวาดช่อง
    if fill:
        for k_, v_ in fill.items():
            ss[f"dlg_{k_}_{rid}"] = v_
    key = _ls_key()
    with st.container(border=True):
        a_, b_ = st.columns([3, 2])
        a_.markdown("**📡 ดึงสกอร์จาก API** · เติมสกอร์จบเกมและครึ่งแรกให้ (ตรวจก่อนบันทึก)")
        if b_.button("ดึงสกอร์", key=f"dlg_lsgo_{rid}", disabled=not key, use_container_width=True):
            try:
                with st.spinner("กำลังค้นคู่ใน API... (API ให้ดึงได้นาทีละครั้ง · งานเบื้องหลังหลีกให้ก่อน · ถ้าช่วงเวลาเตะหาไม่เจอ จะค้นวันก่อน/หลังด้วย)"), LS.priority():
                    cs, auto = LS.candidates(rec, key, history=store_.history, wide=True)
                ss[f"dlg_lsc_{rid}"] = {"c": [m for _, m in cs], "auto": auto["matchId"] if auto else None}
            except LS.LSError as e:
                ss[f"dlg_lsc_{rid}"] = {"err": str(e)}
        if not key:
            st.caption("ยังไม่ได้ตั้งค่า THSCORE_API_KEY (ใส่ที่ Secrets หรือช่องใน “ตั้งค่าขั้นสูง”)")
        res = ss.get(f"dlg_lsc_{rid}")
        used = ss.get(f"dlg_lsm_{rid}")
        if used:
            st.success("ใช้สกอร์จาก: " + LS.label(used))
        if not res:
            return
        if res.get("err"):
            st.warning(res["err"])
            return
        cs = res["c"]
        if not cs:
            st.warning(f"ไม่พบคู่ใน API ที่เตะใกล้เวลานี้ (±{LS.LS_WIN // 60} ชม.) · กรอกเอง")
            return
        ids = [m["matchId"] for m in cs]
        bym = {m["matchId"]: m for m in cs}
        if res.get("auto") in ids:                    # จับคู่ได้ชัด -> เลือกไว้ให้
            opts, dflt = ids, ids.index(res["auto"])
        else:                                         # ไม่ชัด -> ไม่เลือกให้ (กันกดใช้สกอร์ผิดคู่) · ผู้ใช้ต้องเลือกเอง
            opts, dflt = [None] + ids, 0
            st.caption(f"จับคู่อัตโนมัติไม่ได้ · มี {len(cs)} คู่ที่เตะเวลาใกล้กัน (เรียงจากชื่อคล้ายที่สุด) · เลือกคู่ที่ถูกเอง หรือกรอกสกอร์เอง")
        mid = st.selectbox("คู่ใน API", opts, index=dflt, key=f"dlg_lssel_{rid}",
                           format_func=lambda k: "— เลือกคู่ —" if k is None else
                           ("⏰ " if bym[k].get("_dshift") else "") + LS.label(bym[k]))
        if mid is None:
            return
        m = bym[mid]
        if m.get("_dshift"):
            st.warning(f"⏰ คู่นี้ใน API เตะห่างจากเวลาที่บันทึกไว้ {m['_dshift']:+g} ชม. (เวลาเตะตอนวิเคราะห์น่าจะผิดวัน) "
                       "· ตรวจชื่อทีมและลีกให้แน่ใจก่อนใช้สกอร์")
        if not LS.ht_ready(m):
            st.info(f"คู่นี้ใน API: {LS.STATUS_TH.get(m.get('status'), m.get('status'))} · ยังไม่มีสกอร์ให้ใช้")
            return
        if not LS.finished(m):
            st.info("ยังไม่จบเกม · ใช้ได้เฉพาะสกอร์ครึ่งแรก")
        if st.button("ใช้สกอร์นี้", key=f"dlg_lsuse_{rid}", type="primary"):
            hh, ha = LS.ht(m)
            fv = {"hth": hh, "hta": ha}
            if LS.finished(m):
                fv.update(hg=LS.ft(m)[0], ag=LS.ft(m)[1])
            ss[f"dlg_fill_{rid}"] = fv
            ss[f"dlg_lsm_{rid}"] = m
            st.rerun()


@st.dialog("ใส่ผลจริง", width="large", on_dismiss=_dlg_close)
def settle_dialog(rid):
    """หน้าต่างใส่สกอร์ของคู่ที่แตะ · โชว์ชื่อคู่ชัดๆ กันใส่ผิดคู่"""
    store_ = dlg_store()
    rec = next((r for r in store_.history if r["id"] == rid), None)
    if not rec or rec.get("status") != "pending":
        _dlg_clear()
        st.warning("คู่นี้ไม่ได้รอผลแล้ว (อาจถูกบันทึกหรือลบไปแล้ว)")
        return
    fe, m_ = rec["features"], rec.get("match") or {}
    sub = " · ".join(x for x in (m_.get("league") or m_.get("competition") or "", str(fe.get("kickoff_th") or "")) if x)
    st.markdown(f'<div style="text-align:center;padding:6px 0 10px"><div style="opacity:.7;font-size:.85rem">{esc(sub)}</div>'
                f'<div style="font-size:1.35rem;font-weight:700;margin:4px 0">{esc(fe["home"])} <span style="opacity:.6">vs</span> {esc(fe["away"])}</div>'
                f'<div style="font-size:.95rem">ไม้ที่ระบบเลือก: <b>{esc(rec["pick"]["label"])}</b>'
                + (" (ไม้ข้าม)" if rec["pick"].get("skip") else "") + '</div></div>', unsafe_allow_html=True)
    ls_panel(store_, rec, rid)
    c1, c2 = st.columns(2)
    hg = c1.number_input(f"ประตู {fe['home']} (เจ้าบ้าน)", 0, 30, 0, key=f"dlg_hg_{rid}")
    ag = c2.number_input(f"ประตู {fe['away']} (ทีมเยือน)", 0, 30, 0, key=f"dlg_ag_{rid}")
    st.markdown(f'<div style="text-align:center;font-size:1.1rem;margin:6px 0 4px">จะบันทึก: <b>{esc(fe["home"])} {int(hg)} - {int(ag)} {esc(fe["away"])}</b></div>',
                unsafe_allow_html=True)
    import fhalf as _FH
    h1_, h2_ = st.columns(2)                       # สกอร์ครึ่งแรก (ไม่บังคับ · ตัวนับครึ่งแรกแบบกรอกเองถูกลบแล้ว 23 ธ.ค. 2026)
    hth = h1_.number_input("ครึ่งแรก เจ้าบ้าน (ไม่บังคับ)", 0, 30, None, key=f"dlg_hth_{rid}", placeholder="ไม่ระบุ")
    hta = h2_.number_input("ครึ่งแรก ทีมเยือน (ไม่บังคับ)", 0, 30, None, key=f"dlg_hta_{rid}", placeholder="ไม่ระบุ")
    ht_bad = None
    if (hth is None) != (hta is None):
        ht_bad = "ใส่สกอร์ครึ่งแรกให้ครบทั้งสองทีม หรือเว้นว่างทั้งคู่"
    elif hth is not None:
        ht_bad = _FH.ht_problem(rec, int(hth), int(hta), (int(hg), int(ag)))
    if ht_bad:
        st.warning(ht_bad)
    paper_ = st.checkbox("ไม้กระดาษ (ไม่ได้ลงเงินจริง) · ระบบยังเรียนรู้ตามปกติ แต่ไม่นับในสถิติเงินจริงและเพดานความเสี่ยง",
                         value=bool(rec.get("paper", store_.params.get("risk_paper_default", False))), key=f"dlg_paper_{rid}")
    ok_ = st.checkbox("ตรวจแล้ว ชื่อคู่และสกอร์ถูกต้อง", key=f"dlg_ok_{rid}")
    b1, b2 = st.columns(2)
    if b1.button("✓ บันทึกผลจริง & ให้ระบบเรียนรู้", type="primary", disabled=not ok_ or bool(ht_bad), key=f"dlg_go_{rid}", use_container_width=True):
        store_ = q.Store(DATA_DIR)                      # บันทึกจากข้อมูลล่าสุดในไฟล์
        rec = next((r for r in store_.history if r["id"] == rid), None)
        if not rec or rec.get("status") != "pending":
            _dlg_clear()
            st.warning("คู่นี้ไม่ได้รอผลแล้ว (อาจถูกบันทึกหรือลบไปแล้ว)")
            return
        _PAGE.pop("s", None)
        rec["paper"] = bool(paper_)
        _lsm = ss.get(f"dlg_lsm_{rid}")
        if _lsm:
            import livescore as _LS
            _LS.link(rec, _lsm)
        if hth is not None:
            _FH.apply_ht(rec, int(hth), int(hta), (int(hg), int(ag)))
        with st.spinner("กำลังบันทึกและให้ระบบเรียนรู้..."):
            outcomes, r, pf, changes, new = q.do_settle(store_, rec, int(hg), int(ag))
        try:                                            # ทบทวนนัดนี้: ตัดสินใจดีไหม (ราคาปิด) แยกจากผล (โชค)
            rv_ = SP.review_card(next((x for x in store_.history if x["id"] == rid), rec))
        except Exception:  # noqa
            rv_ = ""
        ss["settle_html"] = SP.settle_result(fe, rec["pick"], int(hg), int(ag), outcomes, r, pf, changes, new, rec.get("life_changes") or [],
                                             review=rv_)
        ss.pop("settle_sel", None)
        _dlg_clear()
        st.rerun()
    if b2.button("ยกเลิก", key=f"dlg_no_{rid}", use_container_width=True):
        _dlg_clear()
        st.rerun()
    # ส่วนเสริม (23 ธ.ค. 2026 เจ้าของบอกหน้าต่างรายละเอียดเยอะและช้า): แสดง/คำนวณเฉพาะส่วนที่เลือก
    # (เดิมแสดงทุกส่วนเสมอ รวมรายงานตอนวิเคราะห์ที่ใช้เวลาสร้างหลายวินาที)
    _secs = _dlg_sections(rec)
    sec = st.segmented_control("ดูเพิ่ม", list(_secs), format_func=lambda k: _secs[k], key=f"dlg_sec_{rid}",
                               label_visibility="collapsed")
    if sec == "clv":
        clv_panel(store_, rec, kp="dlg_")
        try:                                        # ไม้ของบทสรุปอยู่คนละตลาดกับระบบหลัก -> ต้องส่งรูปตลาดนั้นด้วย
            import verdict as _V
            vd_ = _V.decide(rec)
            if vd_["act"] in ("bet", "check") and q.needs_alt_clv(rec, vd_["m"]):
                clv_panel(store_, rec, kp="dlg_", alt_m=vd_["m"])
        except Exception:  # noqa
            pass
    elif sec == "flow":
        try:
            import blend as _BL
            flow_lean_view(rec, (_BL.for_record(store_.history, rec) or {}).get("m"))
        except Exception:  # noqa
            st.caption("แสดงกล่อง CLV อัตโนมัติไม่ได้")
    elif sec == "ai":
        try:
            ai_panel(store_, rec, key=f"dlg_{rid}")
        except Exception:  # noqa
            st.caption("แสดงส่วน AI ไม่ได้")
    elif sec == "del":
        delete_panel(store_, rid, kp="dlg_")
    elif sec == "rep":
        _dlg_report(store_, rec, rid, fe)


def _dlg_sections(rec):
    """ตัวเลือกส่วนเสริมในหน้าต่างใส่ผล (ป้ายบอกสถานะ ไม่ต้องเปิดดู)"""
    clv_ok = bool(rec.get("clv"))
    ai_ = rec.get("ai") or {}
    return {"clv": "📈 ราคาปิด " + ("✅" if clv_ok else "⏳"),
            "flow": "🧭 CLV อัตโนมัติ",
            "ai": "🤖 AI" + (" ✅" if ai_.get("decision") or ai_.get("act") or ai_.get("text") else ""),
            "rep": "📄 รายงานตอนวิเคราะห์",
            "del": "🗑️ ลบ"}


def _dlg_report(store_, rec, rid, fe):
    st.markdown("**ข้อมูลคู่นี้** (รายงานตอนวิเคราะห์)")
    ck = ss.get("dlg_story")
    if not ck or ck[0] != rid or len(ck) < 3:           # สร้างครั้งเดียวต่อคู่ ไม่ต้องคำนวณใหม่ทุกครั้งที่พิมพ์สกอร์
        with st.spinner("กำลังสร้างรายงาน..."):
            try:
                res_ = res_from_record(rec, store_)
                try:
                    import lab as _LAB
                    res_["lab_fwd"] = _LAB.lab_fwd(store_.history)
                except Exception:  # noqa
                    pass
                add_side_live(res_, store_.history, rec.get("id"))
                add_blend(res_, store_.history, rec.get("id"))
                add_fade(res_, store_.history)
                ck = (rid, SP.analysis_story(res_), SP.analysis_document(res_))
            except Exception:  # noqa
                ck = (rid, None, None)
        ss["dlg_story"] = ck
    if ck[1]:
        show(ck[1], key=f"dlg_story_{rid}")
    else:
        st.caption("แสดงรายงานของคู่นี้ไม่ได้")
    if ck[2]:
        st.download_button("ดาวน์โหลดรายงาน (HTML แบบเล่าเรื่อง เปิดได้ทุกเครื่อง)", ck[2],
                           file_name=f"{q.slug(fe['home'] + '-vs-' + fe['away'])}.html", mime="text/html", key=f"dlg_dl_{rid}")


# ================================================================ TAB 2
with tab2:
    if _tab_open(tab2):
        store = page_store()
        if ss.get("settle_html"):
            show(ss.pop("settle_html"), key="settle_res")
            cloud_warn()
        pend_list = [r for r in reversed(store.history) if r["status"] == "pending"]
        pend = {r["id"]: r for r in pend_list}
        if ss.get("settle_sel") not in pend:
            ss["settle_sel"] = pend_list[0]["id"] if pend_list else None
        try:                                               # บันทึกผลอัตโนมัติ (autosettle · 23 ธ.ค. 2026 เจ้าของสั่ง)
            import autosettle as _ASET
            _as_on = _ASET.on(store.state)
            _as_new = st.toggle("🤖 บันทึกผลอัตโนมัติเมื่อเกมจบ", value=_as_on, key="auto_settle_t",
                                help="คู่ที่รู้รหัสคู่ใน API (คู่ที่วิเคราะห์จาก API) และจบแล้ว ระบบใส่สกอร์ + ครึ่งแรกแล้วบันทึกให้เอง "
                                     "ราว 2–3 ชม. หลังเตะ · ต่อเวลา/จุดโทษที่สกอร์ 90 นาทีไม่ชัด หรือคู่ที่ไม่รู้รหัส ต้องบันทึกเอง")
            if _as_new != _as_on:
                store.state["auto_settle"] = _as_new
                store.save()
                st.rerun()
            _as_s = _ASET.STATUS
            if _as_on:
                st.caption("ระบบเบื้องหลังบันทึกผลคู่ที่จบแล้วให้เอง (คู่ที่วิเคราะห์จาก API) · คู่อื่นแตะการ์ดเพื่อบันทึกเอง"
                           + (f" · ล่าสุด {_as_s['last']}" if _as_s.get("last") else "")
                           + (f" · ⚠️ {_as_s['err']}" if _as_s.get("err") else ""))
        except Exception:  # noqa
            pass
        st.caption("แตะที่การ์ดเพื่อเปิดหน้าต่างของคู่นั้น: ใส่สกอร์ · ราคาปิดก่อนเตะ (CLV) · ลบรายการ · รายงานตอนวิเคราะห์")
        cards_html = SP.pending_cards(pend_list, ss["settle_sel"])
        try:                                               # การ์ดแตะได้ (คอมโพเนนต์) -> ไม่ต้องมีส่วนรายละเอียดใต้การ์ด ทุกอย่างอยู่ในหน้าต่าง
            picked, tap_ok = STORY.mount(cards_html, key="pend", on_act=True), True
        except Exception:  # noqa
            st.markdown(cards_html, unsafe_allow_html=True)
            picked, tap_ok = None, False
        if picked and picked in pend:
            ss["settle_sel"] = picked
            _dlg_open(picked)
        if pend and not tap_ok:                            # สำรอง: เบราว์เซอร์/เวอร์ชันที่แตะการ์ดไม่ได้
            f1_, f2_ = st.columns([3, 1])
            sel_ = f1_.selectbox("เลือกคู่", list(pend), index=list(pend).index(ss["settle_sel"]), label_visibility="collapsed",
                                 format_func=lambda k: f'{pend[k]["features"]["home"]} vs {pend[k]["features"]["away"]} · {pend[k]["pick"]["label"]}',
                                 key="pend_sel_fb")
            if f2_.button("เปิด", type="primary", key="pend_open_fb", use_container_width=True):
                ss["settle_sel"] = sel_
                _dlg_open(sel_)
        if ss.get("dlg_rid") in pend:
            settle_dialog(ss["dlg_rid"])                    # เปิดค้างไว้จนกว่าจะบันทึก/ยกเลิก/ปิดเอง
        elif ss.get("dlg_rid"):
            _dlg_clear()

        # ---------------- แก้ไข/ยกเลิกผลที่ใส่ผิด ----------------
        st.markdown('<div class="fq"><div class="fq-sec">แก้ไขผลที่ใส่ผิด <small>แก้สกอร์แล้วระบบคำนวณน้ำหนัก Rule และ Rule ที่เรียนรู้ใหม่จากประวัติทั้งหมด</small></div></div>',
                    unsafe_allow_html=True)
        em = ss.pop("edit_msg", None)
        if em:
            show(SP.edit_message(em), key="edit_msg")
            cloud_warn()
        done_recs = [r for r in reversed(stat_hist(store)) if r["status"] == "settled"]
        if not done_recs:
            st.caption("ยังไม่มีรายการที่บันทึกผลแล้ว")
        else:
            eid = st.selectbox("เลือกรายการที่ต้องการแก้", [r["id"] for r in done_recs], key="edit_sel",
                               format_func=lambda i: next(f"{r['features']['home']} {r['score'][0]}-{r['score'][1]} {r['features']['away']}"
                                                          + (" (เคยแก้ไข)" if r.get("edits") else "") for r in done_recs if r["id"] == i))
            er = next(r for r in done_recs if r["id"] == eid)
            fe = er["features"]
            show(SP.record_card(er), key="rec_card")
            c1, c2 = st.columns(2)
            ehg = c1.number_input(f"ประตู {fe['home']} (ที่ถูกต้อง)", 0, 30, int(er["score"][0]), key=f"ed_hg_{eid}")
            eag = c2.number_input(f"ประตู {fe['away']} (ที่ถูกต้อง)", 0, 30, int(er["score"][1]), key=f"ed_ag_{eid}")
            changed = (int(ehg), int(eag)) != tuple(er["score"])
            sure = st.checkbox("ยืนยัน: ระบบจะคำนวณน้ำหนัก Rule และ Rule ที่เรียนรู้ใหม่จากประวัติทั้งหมด (ผลลัพธ์เท่ากับใส่สกอร์ที่ถูกตั้งแต่แรก)", key=f"ed_ok_{eid}")
            b1, b2 = st.columns(2)
            if b1.button("บันทึกการแก้ไขสกอร์", type="primary", disabled=not (sure and changed)):
                with st.spinner("กำลังคำนวณการเรียนรู้ใหม่จากประวัติทั้งหมด (ประมาณ 10-20 วินาที) ..."):
                    r_ = q.edit_result(store, eid, int(ehg), int(eag))
                ss["edit_msg"] = {"kind": "edit", "title": f"{fe['home']} vs {fe['away']}", **r_}
                st.rerun()
            if b2.button("↩ ยกเลิกผลนี้ (กลับเป็นรอผล)", disabled=not sure):
                with st.spinner("กำลังยกเลิกผลและคำนวณการเรียนรู้ใหม่ (ประมาณ 10-20 วินาที) ..."):
                    r_ = q.revert_result(store, eid)
                ss["edit_msg"] = {"kind": "revert", "title": f"{fe['home']} vs {fe['away']}", **r_}
                st.rerun()
            if not changed:
                st.caption("แก้ตัวเลขสกอร์ให้ต่างจากที่บันทึกไว้ ปุ่มบันทึกจึงจะใช้งานได้")

# ================================================================ TAB 3
def _data_stamp():
    """ลายเซ็นของไฟล์ข้อมูล (เวลาแก้ไข + ขนาด) เปลี่ยนเมื่อมีการบันทึกผล/แก้ไขจากเครื่องใดก็ได้"""
    return _file_stamp()


def stats_live():
    """หน้าสถิติ: คำนวณใหม่เมื่อไฟล์ข้อมูลเปลี่ยน (มีผลใหม่จากเครื่องใดก็ได้) · ตัวตรวจทุก 10 วินาทีอยู่ใน stats_watch"""
    stamp = _data_stamp()
    cache = ss.get("_stats_live")
    if not cache or cache["stamp"] != stamp:
        st_ = q.Store(DATA_DIR)
        h_ = stat_hist(st_)
        n_done = sum(1 for r in h_ if r.get("status") == "settled")
        html_ = SP.stats_story(st_.state, h_, st_.params)
        if cache and n_done != cache["n"]:
            st.toast(f"มีผลใหม่ อัปเดตสถิติแล้ว ({n_done} นัด)")
        cache = {"stamp": stamp, "html": html_, "n": n_done, "at": q.now_th("%H:%M:%S")}
        ss["_stats_live"] = cache
    stats_watch()
    show(cache["html"], key="stats")


@st.fragment(run_every=10)
def stats_watch():
    """ตรวจทุก 10 วินาทีว่ามีผลใหม่ไหม · ส่งแค่บรรทัดเวลา (เดิมส่งหน้าสถิติทั้งหน้า ~1 MB ซ้ำทุก 10 วินาที แม้ไม่มีอะไรเปลี่ยน)"""
    cache = ss.get("_stats_live") or {}
    if cache.get("stamp") != _data_stamp():
        st.rerun()                                 # มีผลใหม่ -> รันหน้าใหม่ (เฉพาะแท็บที่เปิด) เพื่อคำนวณสถิติใหม่
    st.caption(f"อัปเดตอัตโนมัติ · ข้อมูลล่าสุดเมื่อ {cache.get('at', '-')} · ตรวจผลใหม่ทุก 10 วินาที")


with tab3:
    if _tab_open(tab3):
        store = page_store()
        S = store.state
        rk_ = risk_banner(store)
        gate_section(store)
        # v6 คู่ขนาน / ห้องทดลองรวม: ยังเก็บข้อมูลตอนวิเคราะห์ตามเดิม (เอาตารางออกจากหน้าแอป 4 ธ.ค. 2026)
        stats_live()
        with st.expander("คุมความเสี่ยง: ทุน · หน่วย · เพดานขาดทุน · ไม้กระดาษ"):
            P0 = store.params
            r1, r2 = st.columns(2)
            n_bank = r1.number_input("ทุนทั้งหมด (บาท) · 0 = ไม่ระบุ", 0.0, 1e9, float(P0.get("risk_bankroll", 0.0)), 100.0, key="rk_bank")
            n_unit = r2.number_input("1 หน่วย = กี่บาท · 0 = ไม่ระบุ", 0.0, 1e8, float(P0.get("risk_unit", 0.0)), 10.0, key="rk_unit")
            r3, r4 = st.columns(2)
            n_day = r3.number_input("เพดานขาดทุนต่อวัน (หน่วย) · 0 = ปิด", 0.0, 100.0, float(P0.get("risk_day_limit", 5.0)), 0.5, key="rk_day")
            n_dd = r4.number_input("เพดานช่วงดิ่งรวม (หน่วย) · 0 = ปิด", 0.0, 500.0, float(P0.get("risk_dd_limit", 40.0)), 1.0, key="rk_dd")
            n_pp = st.toggle("ติ๊ก “ไม้กระดาษ” ไว้เป็นค่าเริ่มต้นตอนบันทึกผล (สำหรับช่วงพักเงินจริง)", value=bool(P0.get("risk_paper_default", False)), key="rk_pp")
            if n_unit and n_bank:
                st.caption(f"1 หน่วย = {n_unit / n_bank:.2%} ของทุน · ช่วงดิ่ง 60 หน่วย (กรณีแย่ที่จำลองไว้) = {60 * n_unit / n_bank:.0%} ของทุน"
                           + (" · แนะนำไม่เกิน 1% ต่อหน่วย" if n_unit / n_bank > 0.01 else ""))
            if n_bank:
                st.caption(f"แนะนำ 1 หน่วย ไม่เกิน 1-2% ของทุน = {n_bank * 0.01:,.0f}-{n_bank * 0.02:,.0f} บาท "
                           "(ช่วง 3 สัปดาห์แรกของเดือนนี้ขาดทุนต่อเนื่อง ~11 หน่วย ถ้าหน่วยใหญ่เกิน ทุนจะหมดก่อนเห็นผลจริง)")
            if n_unit and n_bank:                        # เพดานที่ตั้งเป็น "หน่วย" ต้องไม่เกินทุน ไม่เช่นนั้นทุนหมดก่อนระบบเตือน
                cf = []
                if n_dd and n_dd * n_unit > n_bank:
                    cf.append(f"เพดานช่วงดิ่ง {n_dd:g} หน่วย = {n_dd * n_unit:,.0f} บาท มากกว่าทุน {n_bank:,.0f} บาท "
                              f"(ควรไม่เกิน {n_bank * 0.3 / n_unit:.0f} หน่วย = 30% ของทุน)")
                if n_day and n_day * n_unit > n_bank * 0.2:
                    cf.append(f"เพดานต่อวัน {n_day:g} หน่วย = {n_day * n_unit:,.0f} บาท = {n_day * n_unit / n_bank:.0%} ของทุนในวันเดียว")
                if cf:
                    st.warning("ค่าที่ตั้งไม่เข้ากับทุน: " + " · ".join(cf) + " — ทุนอาจหมดก่อนระบบจะเตือน")
            st.caption(f"ความเสี่ยงร่วมในคู่เดียวกัน: รอง+ต่ำ และ ต่อ+สูง มักได้/เสียด้วยกัน (แพ้พร้อมกัน {q.CORR_LOSE_BOTH:.0%} "
                       f"เทียบ {q.CORR_LOSE_INDEP:.0%} ถ้าไม่เกี่ยวกัน · วัดจาก 1,794 คู่) · ถ้าการ์ดวิเคราะห์ขึ้นเตือนและจะแทงทั้งสองไม้ "
                       f"ให้ลดเหลือไม้ละ ~{q.CORR_STAKE:g} หน่วย หรือเลือกไม้เดียว")
            if st.button("บันทึกการตั้งค่าความเสี่ยง", key="rk_save"):
                store.state.setdefault("params", {}).update({"risk_bankroll": float(n_bank), "risk_unit": float(n_unit), "risk_day_limit": float(n_day),
                                              "risk_dd_limit": float(n_dd), "risk_paper_default": bool(n_pp)})
                store.save()
                st.success("บันทึกแล้ว")
                cloud_warn()
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("กำไรเงินจริง (หน่วย)", f"{_pm(rk_['cum'], 2)}", f"{rk_['cum_money']:+,.0f} บาท" if "cum_money" in rk_ else None)
            m2.metric("ช่วงดิ่งตอนนี้ (หน่วย)", f"{rk_['dd']:+.2f}", f"{rk_['dd_pct']:+.1%} ของทุน" if "dd_pct" in rk_ else None)
            m3.metric("วันนี้ (หน่วย)", _pm(rk_['day'], 2), f"{rk_['day_n']} ไม้")
            m4.metric("ไม้กระดาษ", f"{rk_['paper_n']}")
            st.caption("นับเฉพาะไม้ที่ลงเงินจริง (ไม่นับไม้ที่ระบบข้ามและไม้กระดาษ) · เพดานไม่เปลี่ยนไม้ที่ระบบเลือก แค่เตือนให้หยุด")
        es_ = q.eval_status(store)                      # ช่วงประเมิน logic: ล็อกค่าที่เปลี่ยนการฟันธงจนกว่าไม้ที่มีราคาปิดจะครบ
        LOCK_ = es_["locked"] and not ss.get("eval_unlock")

        def _lock_hint():
            if LOCK_:
                st.caption("🔒 ปุ่มนี้ถูกล็อกระหว่างช่วงประเมิน logic · ติ๊ก “ปลดล็อกเพื่อแก้ logic” ที่ด้านบนสุดของกล่อง "
                           "“ตั้งค่าระบบ: สถานะ ข้าม และการแช่แข็งน้ำหนัก Rule” ก่อน แล้วปุ่มจะกดได้")
        with st.expander("ตั้งค่าระบบ: สถานะ “ข้าม” และการแช่แข็งน้ำหนัก Rule"):
            if es_["locked"]:
                st.info(f"ช่วงประเมิน logic: มีไม้ที่มีราคาปิดแล้ว {es_['n_clv']}/{es_['target']} ไม้ (เริ่ม {es_['since'][:16]}) · "
                        "ระหว่างนี้ล็อกค่าที่เปลี่ยนการฟันธง (สถานะข้าม, แช่แข็งน้ำหนัก, ตัวกรองช่วงคะแนน, อันดับในบอลถ้วย, กลุ่มบริบท, "
                        "Rule ที่พัก/อนุมัติ/ถอนการอนุมัติ, ล็อกสถานะ Rule, น้ำหนัก, คำนวณสถานะ Rule ใหม่) เพื่อให้ตัดสินด้วย CLV ได้ · ค่าอื่นแก้ได้ตามปกติ · "
                        "ระหว่างนี้ Rule ที่ผ่านเกณฑ์จะรอคุณอนุมัติเสมอ แม้ปิดล็อกสถานะ Rule ไว้")
                st.checkbox("ปลดล็อกเพื่อแก้ logic (การเปลี่ยนจะเริ่มช่วงประเมินใหม่จาก 0 · ผลช่วงนี้ยังดูได้ในหน้าสถิติ)", key="eval_unlock")
            elif es_["status"] in ("better", "worse", "flat"):
                st.success(f"ช่วงประเมิน logic ครบ {es_['target']} ไม้แล้ว · CLV เฉลี่ย {es_['clv']['mean_best'] * 100:+.2f}% (z {es_['clv']['z']:+.2f}) "
                           "· แก้ logic ได้ (จะเริ่มช่วงประเมินใหม่)")
            P0 = store.params
            a1, a2 = st.columns(2)
            n_skip = a1.toggle("เปิดสถานะ “ข้าม” เมื่อสัญญาณอ่อน/ขัดกัน", value=bool(P0["skip_enabled"]), disabled=LOCK_, key="cfg_skip")
            n_frz = a2.toggle("แช่แข็งน้ำหนัก Rule (เรียนรู้เบื้องหลัง)", value=bool(P0["freeze_weights"]), disabled=LOCK_, key="cfg_frz")
            b1, b2 = st.columns(2)
            n_min = b1.number_input("ข้ามเมื่อคะแนนต่ำกว่า", 0.0, 10.0, float(P0["skip_min_strength"]), 0.1, disabled=LOCK_, key="cfg_min")
            n_cf = b2.number_input("ข้ามเมื่อฝั่งตรงข้ามได้คะแนน ≥ (สัดส่วนของฝั่งที่เลือก)", 0.1, 1.0, float(P0["skip_conflict"]), 0.05, disabled=LOCK_, key="cfg_cf")
            c1_, c2_ = st.columns(2)
            n_mv = c1_.checkbox("ข้ามเมื่อสัญญาณมาจากการไหลของราคาล้วน", value=bool(P0["skip_move_only"]), disabled=LOCK_, key="cfg_mv")
            n_vf = c2_.checkbox("ข้ามเมื่อตรวจเหย้า/เยือนไม่ผ่าน", value=bool(P0["skip_verify_fail"]), disabled=LOCK_, key="cfg_vf")
            g1_, g2_ = st.columns([3, 2])
            n_gate = g1_.toggle("ตัวกรองช่วงคะแนน: งดลงทุนเมื่อประเภทไม้ × ช่วงคะแนนนั้นชนะต่ำกว่าจุดคุ้มทุนหรือขาดทุน",
                                value=bool(P0.get("gate_enabled", True)), disabled=LOCK_, key="cfg_gate")
            n_gmin = g2_.number_input("ตัดสินเมื่อช่วงนั้นมีอย่างน้อย (ไม้)", 5, 200, int(P0.get("gate_min_n", 20)), disabled=LOCK_, key="cfg_gmin")
            n_tn = st.toggle("ค้นข่าวทีม (xG/ตัวเจ็บ/วันพัก) ทุกการวิเคราะห์ · ใช้โควตา Gemini เพิ่มราว 1 เท่า และยังไม่มีผลต่อการฟันธง",
                             value=bool(P0.get("team_news_enabled", False)), key="cfg_tn")
            n_cupr = st.toggle("บอลถ้วยรอบแบ่งกลุ่ม: ไม่ใช้อันดับตารางด้วย (ถ้าปิด จะใช้อันดับได้ เพราะสองทีมอยู่กลุ่มเดียวกัน · "
                               "รอบน็อกเอาต์/ถ้วยในประเทศ/กระชับมิตร ไม่ใช้อันดับอยู่แล้ว)",
                               value=bool(P0.get("cup_rank_off_all", False)), disabled=LOCK_, key="cfg_cupr")
            n_lock = st.toggle("ล็อกสถานะ Rule: ไม่เปิดใช้ Rule ใหม่อัตโนมัติ (Rule ที่ผ่านเกณฑ์จะติดป้าย “พร้อมใช้” แต่ยังไม่มีผลต่อการฟันธง)",
                               value=bool(P0.get("lock_unlocks", True)), disabled=LOCK_, key="cfg_lock")
            _modes = {"sum": "รวมทุก Rule (sum)", "grouped": "นับกลุ่มข้อมูลละครั้ง (grouped)"}
            n_sm = st.radio("วิธีรวมคะแนน", list(_modes), index=list(_modes).index(P0.get("score_mode", "sum")) if P0.get("score_mode", "sum") in _modes else 0,
                            format_func=_modes.get, horizontal=True, disabled=LOCK_, key="cfg_sm",
                            help="เทียบสองแบบด้วย CLV ได้ที่ “ห้องทดลอง” ในหน้าสถิติ ก่อนเปลี่ยน")
            if st.button("บันทึกการตั้งค่า", key="cfg_save"):
                store.state.setdefault("params", {}).update({"skip_enabled": n_skip, "freeze_weights": n_frz,
                                                             "skip_min_strength": float(n_min), "skip_conflict": float(n_cf),
                                                             "skip_move_only": n_mv, "skip_verify_fail": n_vf, "lock_unlocks": n_lock,
                                                             "gate_enabled": n_gate, "gate_min_n": int(n_gmin),
                                                             "team_news_enabled": n_tn, "cup_rank_off_all": n_cupr, "score_mode": n_sm})
                if n_frz:
                    q.weight_key(store)                # สร้างน้ำหนักเงาจากน้ำหนักปัจจุบัน
                store.save()
                st.success("บันทึกแล้ว · มีผลกับการวิเคราะห์ครั้งถัดไป (ไม้ที่บันทึกไว้แล้วไม่เปลี่ยน)")
                cloud_warn()
            st.caption("การตั้งค่าเหล่านี้ไม่เปลี่ยนไม้ที่ระบบเลือก แค่ติดป้าย “ข้าม” ให้ไม้ที่ไม่ผ่านเกณฑ์ และนับแยกในสถิติ")
            act_rules = sorted(k for k, v in (store.state.get("lifecycle") or {}).items() if v.get("status") == "active")
            if act_rules:
                st.markdown("**Rule ที่เปิดใช้อยู่ (มีผลต่อการฟันธง)**")
                lc0_ = store.state.setdefault("lifecycle", {})
                apv_ = set(store.params.get("approved_rules") or [])
                rows_ar = []
                for k in act_rules:
                    pw_, pl_ = (lc0_[k].get("post") or [0, 0])
                    cv_ = lc0_[k].get("clv") or {}
                    g_ = next((g for g in store.state.get("guard_rules") or [] if g["id"] == k), None)
                    rows_ar.append([k, q.guard_text(g_) if g_ else q.RULE_NAMES.get(k, ""), "คุณอนุมัติ" if k in apv_ else "ระบบเปิดเอง",
                                    f"{pw_}-{pl_}" + (f" ({pw_ / (pw_ + pl_):.0%})" if pw_ + pl_ else ""),
                                    f"{cv_['mean'] * 100:+.2f}% ({cv_['n']} ไม้, z {cv_['z']:+.2f})" if cv_.get("n") else "ยังไม่มี"])
                st.markdown(html_table(["Rule", "ชื่อ", "ที่มา", "ผลหลังเปิดใช้ (ชนะ %)", "CLV"], rows_ar), unsafe_allow_html=True)
                st.caption(f"จุดคุ้มทุนอัตราชนะราว {float(store.params.get('breakeven_wr', 0.525)):.1%} · CLV ต่ำกว่า 0 = ได้ราคาแย่กว่าราคาปิดโดยเฉลี่ย")
                rv_sel = st.multiselect("ถอนการอนุมัติ / ปิด Rule", act_rules, key="cfg_rev_sel",
                                        format_func=lambda k: f"{k} {q.RULE_NAMES.get(k, '')}")
                rv_ok = st.checkbox("ยืนยัน: Rule ที่เลือกจะหยุดมีผลต่อการฟันธงทันที (ถอดถาวร ไม่เปิดคืนเอง)", key="cfg_rev_ok")
                _lock_hint()
                if st.button("ถอนการอนุมัติ", disabled=LOCK_ or not (rv_sel and rv_ok), key="cfg_rev_go"):
                    for k in rv_sel:
                        q.revoke_rule(store, k, "ผลหลังเปิดใช้ไม่ดีพอ")
                    store.save()
                    st.success("ถอนแล้ว: " + ", ".join(rv_sel) + " · มีผลกับคู่ที่วิเคราะห์ต่อจากนี้ (ช่วงประเมิน logic จะเริ่มใหม่)")
                    cloud_warn()
            g_ready = [g for g in store.state.get("guard_rules") or []
                       if (store.state.get("lifecycle") or {}).get(g["id"], {}).get("status") == "shadow"
                       and (store.state.get("lifecycle") or {}).get(g["id"], {}).get("ready")]
            if g_ready:
                st.markdown("**อนุมัติ Rule ป้องกัน (ระบบเรียนรู้เอง)** · เปิดใช้แล้ว ไม้ที่ตรงรูปแบบจะถูก “ข้าม”")
                lcg_ = store.state.setdefault("lifecycle", {})
                st.markdown(html_table(["Rule", "รูปแบบ", "ในอดีต", "ไม้ใหม่ (ใช้ตัดสิน)", "CLV ไม้ใหม่"],
                                       [[g["id"], q.guard_text(g), f"{g['n']} ไม้ {_pm(g['profit'], 1)} (z {g['z']:+.2f})",
                                         f"{lcg_[g['id']].get('oos', {}).get('n', 0)} ไม้ {lcg_[g['id']].get('oos', {}).get('profit', 0):+.1f} "
                                         f"(z {lcg_[g['id']].get('oos', {}).get('z', 0):+.2f})",
                                         f"{lcg_[g['id']].get('clv', {}).get('mean', 0) * 100:+.2f}% ({lcg_[g['id']].get('clv', {}).get('n', 0)})"]
                                        for g in g_ready]), unsafe_allow_html=True)
                gsel_ = st.multiselect("เลือก Rule ป้องกันที่จะเปิดใช้", [g["id"] for g in g_ready], key="cfg_gappr",
                                       format_func=lambda k: f"{k} {next(q.guard_text(g) for g in g_ready if g['id'] == k)}")
                gok_ = st.checkbox("ยืนยัน: ไม้ที่ตรงรูปแบบจะถูกข้าม (มีผลต่อการฟันธง)", key="cfg_gappr_ok")
                _lock_hint()
                if st.button("เปิดใช้ Rule ป้องกันที่เลือก", disabled=LOCK_ or not (gsel_ and gok_), key="cfg_gappr_go"):
                    for k_ in gsel_:
                        q.approve_rule(store, k_)
                    store.save()
                    st.success("เปิดใช้แล้ว: " + ", ".join(gsel_))
                    cloud_warn()
            ready_ = sorted(k for k, v in (store.state.get("lifecycle") or {}).items()
                            if v.get("status") == "shadow" and v.get("ready") and v.get("kind") != "guard")
            st.markdown("**อนุมัติ Rule ที่ผ่านเกณฑ์**")
            if not ready_:
                st.caption("ยังไม่มี Rule เงาที่ผ่านเกณฑ์ · เมื่อมี จะขึ้นที่นี่ให้อนุมัติทีละข้อ (Rule ที่อนุมัติแล้วจะมีผลต่อการฟันธงนัดถัดไป)")
            else:
                lc_ = store.state.setdefault("lifecycle", {})
                k_tested = sum(1 for k, v in lc_.items() if k in q.EXPERIMENTAL and v.get("status") in ("shadow", "retired", "active"))
                rows_ = []
                for k in ready_:
                    p1, pk_ = q.rule_luck(lc_[k], k_tested, float(store.params.get("breakeven_wr", 0.5263)))
                    cv, cn = q.rule_clv(store.history, k)
                    verdict_ = ("น่าเชื่อ" if pk_ < 0.05 and (cv is None or cv > 0) else
                                "ระวัง: อาจเป็นโชค" if pk_ >= 0.05 else "ระวัง: CLV ติดลบ")
                    rows_.append([k, q.RULE_NAMES.get(k, ""), f"{lc_[k]['w']}-{lc_[k]['l']}", f"{p1:.1%}", f"{pk_:.0%}",
                                  (f"{cv * 100:+.1f}% ({cn} ไม้)" if cv is not None else "ยังไม่มี"), verdict_])
                st.markdown(html_table(["Rule", "ชื่อ", "ผล", "โอกาสเป็นโชค (ข้อเดียว)", f"เมื่อนับว่าทดสอบ {k_tested} ข้อ", "CLV", "สรุป"], rows_),
                            unsafe_allow_html=True)
                st.caption("อนุมัติเฉพาะข้อที่ “โอกาสเป็นโชคเมื่อนับจำนวนที่ทดสอบ” ต่ำกว่า 5% และ CLV ไม่ติดลบ · ยิ่งทดสอบหลายข้อพร้อมกัน ยิ่งมีข้อที่ผ่านเพราะโชคได้")
                sel_ = st.multiselect("เลือก Rule ที่จะอนุมัติ", ready_, key="cfg_appr",
                                      format_func=lambda k: f"{k} {q.RULE_NAMES.get(k, '')} · ชนะ {lc_[k]['w']}-{lc_[k]['l']}")
                ok_ap = st.checkbox("ยืนยัน: Rule ที่เลือกจะเริ่มมีผลต่อการฟันธง", key="cfg_appr_ok")
                _lock_hint()
                if st.button("อนุมัติ Rule ที่เลือก", disabled=LOCK_ or not (sel_ and ok_ap), key="cfg_appr_go"):
                    for k_ in sel_:
                        q.approve_rule(store, k_)
                    store.save()
                    st.success("อนุมัติแล้ว: " + ", ".join(sel_))
                    cloud_warn()
            # ---- เฝ้าดู Rule หลัก: เสนอพักเมื่อครบ 150 ครั้งและ z ≤ −2.5 (ไม่พักเอง ต้องอนุมัติ) ----
            st.markdown("**เฝ้าดู Rule หลัก**")
            bw_ = q.base_rule_watch(store.history, store.params)
            susp_ = list(store.params.get("suspended_base") or [])
            flag_ = [x for x in bw_ if x["propose"] or x["propose_back"] or x["suspended"]]
            show_ = flag_ + [x for x in bw_ if x not in flag_][:max(0, 6 - len(flag_))]
            st.markdown(html_table(["Rule", "ชื่อ", "ครั้ง", "ผล", "กำไรถ้าแทงตาม", "z (เทียบแทงสุ่ม)", "สถานะ"],
                                   [[x["rule"], q.RULE_NAMES.get(x["rule"], ""), x["n"], f"{x['w']}-{x['l']}", f"{_pm(x['profit'], 2)}",
                                     f"{x['z']:+.2f}",
                                     ("พักอยู่" + (" · ผลกลับมาบวก เสนอเปิดคืน" if x["propose_back"] else "")) if x["suspended"] else
                                     "เสนอพัก" if x["propose"] else
                                     (f"เฝ้าดู ({x['n']}/{q.BASE_WATCH_N})" if x["n"] < q.BASE_WATCH_N else "ใช้งานปกติ")] for x in show_]),
                        unsafe_allow_html=True)
            st.caption(f"Rule หลัก {len(show_)} ข้อที่ผลแย่สุด · จะเสนอให้พักเมื่อใช้ครบ {q.BASE_WATCH_N} ครั้งและแย่ชัดๆ (z ≤ {q.BASE_WATCH_Z}) เท่านั้น "
                       "เพราะลองย้อนหลังแล้ว พักเร็วกว่านี้ผลกลับแย่ลง (มี Rule หลายสิบข้อ ย่อมมีบางข้อดวงไม่ดี) · "
                       "Rule ที่พักยังเก็บผลไว้ดูทุกนัด แค่ไม่เอามานับคะแนน")
            og_ = set(store.params.get("off_groups") or [])
            ctx_rules = sorted(r for r, g in q.RULE_GROUPS.items() if g == "context")
            ctx_on = st.toggle(f"ไม่นับคะแนน Rule กลุ่มบริบท ({', '.join(ctx_rules)})", value="context" in og_, disabled=LOCK_, key="cfg_noctx",
                               help="เปิดใช้ตั้งแต่ 1 ธ.ค. 2026 หลังทดลองครบ 210 ไม้ (ดีกว่าระบบเดิม +7.43 หน่วย · ตอนทดลองยังนับ R22) · R22 ย้ายเข้ากลุ่มนี้ 1 ธ.ค. 2026 · "
                                    "Rule กลุ่มนี้ยังคำนวณและเก็บผลไว้ดูทุกนัด แค่ไม่เอามานับคะแนน · ปิดสวิตช์ = กลับไปนับเหมือนเดิม")
            if ctx_on != ("context" in og_):
                store.state.setdefault("params", {})["off_groups"] = sorted((og_ | {"context"}) if ctx_on else (og_ - {"context"}))
                store.save()
                st.success("บันทึกแล้ว: " + ("ไม่นับ Rule กลุ่มบริบท" if ctx_on else "กลับมานับ Rule กลุ่มบริบท") + " · มีผลกับคู่ที่วิเคราะห์ต่อจากนี้")
                cloud_warn()
            cand_ = [x["rule"] for x in bw_ if (x["propose"] or x["suspended"]) and q.RULE_GROUPS.get(x["rule"]) not in og_]
            if cand_:
                sel_b = st.multiselect("Rule หลักที่พักไว้ (เลือก = พัก · เอาออก = เปิดคืน)", sorted(set(cand_)), default=[r for r in susp_ if r in cand_],
                                       key="cfg_susp", format_func=lambda k: f"{k} {q.RULE_NAMES.get(k, '')}")
                ok_b = st.checkbox("ยืนยันการเปลี่ยน Rule หลักที่พัก (มีผลต่อการฟันธงนัดถัดไป)", key="cfg_susp_ok")
                _lock_hint()
                if st.button("บันทึก Rule หลักที่พัก", disabled=LOCK_ or not ok_b, key="cfg_susp_go"):
                    keep_ = set(susp_) - set(cand_)            # Rule ที่พักอยู่แต่ไม่อยู่ในตัวเลือก (เช่น อยู่ในกลุ่มที่ปิด) ต้องไม่หลุด
                    new_susp = sorted(set(sel_b) | keep_)
                    store.state.setdefault("params", {})["suspended_base"] = new_susp
                    store.save()
                    st.success("บันทึกแล้ว: " + (", ".join(new_susp) if new_susp else "ไม่มี Rule หลักที่พัก"))
                    cloud_warn()
            st.caption("เกราะ · ดาบ · ไม้ที่ข้ามเพราะคะแนนต่ำ · ป้ายช่วงคะแนน ย้ายไปรวมไว้ที่ “ห้องทดลอง” ในหน้าสถิติแล้ว")
            sw_ = store.state.get("shadow_weights")
            if sw_:
                live = store.state["weights"]
                diffs = sorted(((k, live.get(k, 1.0), v) for k, v in sw_.items() if k in q.DEFAULT_WEIGHTS),
                               key=lambda x: -abs(x[2] - x[1]))[:10]
                st.markdown(html_table(["Rule", "ชื่อ", "ที่ใช้ฟันธง", "เบื้องหลัง (เงา)"],
                                       [[k, q.RULE_NAMES.get(k, ""), f"{a:.3f}", f"{b:.3f}"] for k, a, b in diffs]),
                            unsafe_allow_html=True)
                st.caption("น้ำหนักเงาคือค่าที่ระบบ “จะใช้” ถ้าไม่แช่แข็ง")
                w1, w2 = st.columns(2)
                ok_w = st.checkbox("ยืนยันการเปลี่ยนน้ำหนักที่ใช้ฟันธง", key="cfg_wok")
                _lock_hint()
                if w1.button("ใช้น้ำหนักเบื้องหลังแทน", disabled=LOCK_ or not ok_w, key="cfg_apply"):
                    store.state["weights"].update({k: v for k, v in sw_.items() if k in q.DEFAULT_WEIGHTS})
                    store.save()
                    st.success("เปลี่ยนน้ำหนักที่ใช้ฟันธงเป็นค่าเบื้องหลังแล้ว")
                if w2.button("รีเซ็ตน้ำหนักที่ใช้ฟันธงเป็นค่าเริ่มต้น", disabled=LOCK_ or not ok_w, key="cfg_reset"):
                    store.state["weights"].update(q.DEFAULT_WEIGHTS)
                    store.save()
                    st.success("รีเซ็ตแล้ว (ค่าเริ่มต้นคือแบบที่ทำผลดีที่สุดใน backtest ของข้อมูลชุดปัจจุบัน)")
        with st.expander("คำนวณสถานะ Rule ใหม่ทั้งหมดจากประวัติ"):
            st.caption("ไล่คำนวณการเรียนรู้ใหม่ตั้งแต่นัดแรกตามลำดับที่บันทึกผล ด้วยเกณฑ์ปัจจุบัน: ตัวนับผลของ Rule ที่กำลังทดลองจะครบตั้งแต่วันที่ Rule ถูกสร้าง "
                       "Rule ที่ผ่านเกณฑ์จะเปลี่ยนเป็น “ใช้งาน” และมีผลต่อการฟันธงนัดถัดไป · ไม้ที่บันทึกไว้แล้วและน้ำหนักที่ใช้ฟันธง (ขณะแช่แข็ง) ไม่เปลี่ยน · "
                       "ระบบจะทำขั้นตอนเดียวกันนี้เองทุกครั้งที่คุณแก้สกอร์หรือยกเลิกผล")
            ok_rb = st.checkbox("ยืนยันการคำนวณใหม่ (ควรดาวน์โหลดไฟล์สำรองที่แท็บ “สำรองข้อมูล” ก่อน)", key="rb_ok")
            _lock_hint()
            if st.button("คำนวณใหม่ทั้งหมด", disabled=LOCK_ or not ok_rb, key="rb_go"):
                before_ = {k: v.get("status") for k, v in (store.state.get("lifecycle") or {}).items()}
                n_rb = q.rebuild_learning(store)
                store.save()
                life_ = store.state.get("lifecycle") or {}
                act_ = sorted(k for k, v in life_.items() if v.get("status") == "active")
                chg_ = sum(1 for k, v in life_.items() if before_.get(k) != v.get("status"))
                st.success(f"คำนวณใหม่จาก {n_rb} นัดแล้ว · Rule ที่เปลี่ยนสถานะ {chg_} ข้อ · ใช้งานอยู่: {', '.join(act_) if act_ else 'ไม่มี'}")
                cloud_warn()
        with st.expander("ลบรายการในประวัติ"):
            opts_h = {r["id"]: f"{r['features']['home']} vs {r['features']['away']} ({'ผลแล้ว' if r['status'] == 'settled' else 'รอผล'})"
                      for r in reversed(store.history)}
            pick_ids = st.multiselect("เลือกรายการที่จะลบ", list(opts_h), format_func=lambda i: opts_h[i])
            st.caption("การลบรายการที่บันทึกผลแล้วจะไม่ย้อนน้ำหนัก Rule ที่เคยปรับไปแล้ว")
            if st.button("ลบที่เลือก", disabled=not (pick_ids and st.checkbox("ยืนยันการลบ", key="confirm_hist_del"))):
                q.delete_records(store, pick_ids)
                st.rerun()

# ================================================================ ห้องทดลอง
with tab_lab:
    if _tab_open(tab_lab):
        store = page_store()
        try:
            import lab as LAB
            show(SP.lab_story(LAB.lab_stats(stat_hist(store)), LAB), key="lab")
        except Exception as _e:  # noqa
            st.error(f"แสดงห้องทดลองไม่ได้: {type(_e).__name__}: {str(_e)[:200]}")

# ================================================================ สถานะราคา
with tab_ps:
    if _tab_open(tab_ps):
        store = page_store()
        try:
            api_compare_section(store)
        except Exception as _e:  # noqa
            st.error(f"แสดงการเทียบราคา API ไม่ได้: {type(_e).__name__}: {str(_e)[:200]}")
        if ss.get("ps_retired"):                   # แผนที่สถานะราคา (ระเบียนโหมดการ์ด) ย้ายมาอยู่ในส่วนที่เลิกใช้ (1 ม.ค. 2027)
            try:
                import pricestate as PS
                show(SP.pstate_story(PS.stats(stat_hist(store)), PS), key="pstate")
            except Exception as _e:  # noqa
                st.error(f"แสดงแผนที่สถานะราคาไม่ได้: {type(_e).__name__}: {str(_e)[:200]}")

# ================================================================ ครึ่งแรก (เริ่มเก็บ 14 ธ.ค. 2026)
def fh_auto_section(store_):
    """⑫ สูงครึ่งแรกอัตโนมัติจาก API (21 ธ.ค. 2026 เจ้าของสั่ง): หาคู่เอง · ราคาปิดและสกอร์ครึ่งแรกเติมเอง"""
    import apiodds as AO
    import fhauto as FA
    import pandas as pd
    r_ = FA.stats(store_.state.get("fh_auto") or [])
    try:
        fa = AO.load(DATA_DIR).get("fhauto") or {}
    except Exception:  # noqa
        fa = {}
    now = AO._now()
    op = FA.open_rows(fa, now)
    ln = lambda x: SP._fh_line(x) if x is not None else "—"
    pr = lambda c: f"{ln(c[0])} · สูง {c[1]:.2f} / ต่ำ {c[2]:.2f} ({c[3]} เจ้า)" if c else "—"
    with st.expander(f"⑫ 🤖 สูงครึ่งแรกอัตโนมัติจาก API · {r_['verdict']}" + (f" · ตอนนี้เข้าเงื่อนไข {len(op)} คู่" if op else ""),
                     expanded=bool(op)):
        st.caption(f"คุณสั่ง 21 ธ.ค. 2026 · กฎ v3 (27 ธ.ค. 2026: ราคาเปิด = ราคาแรกสุดที่แอปเห็นจาก API-Football ราว 12–36 ชม. ก่อนเตะ · เงื่อนไขอื่นเหมือน v2) · ทุกคู่ที่ API มีราคาสูง/ต่ำครึ่งแรก ≥ {FA.FHA_MIN_BOOKS} เจ้า · นับคู่ที่เตะตั้งแต่ {FA.FHA_FROM} "
                   f"(เกณฑ์เขียนไว้ก่อนเริ่มนับ) · เทียบราคาเปิดกับราคาปิด (รอบสุดท้าย ≤ {FA.FHA_CLOSE_MAX} นาทีก่อนเตะ · ดึงเพิ่ม 1 ครั้งถ้ายังไม่มี): "
                   "เรตครึ่งแรกต้องเท่าเดิมหรือไหลขึ้น (ไหลลง = ข้าม) · น้ำสูงตอนปิด < ตอนเปิด และน้ำต่ำตอนปิด > ตอนเปิด "
                   "· แฮนดิแคปครึ่งแรก: น้ำฝั่งต่อตอนปิด < ตอนเปิด และน้ำฝั่งรองตอนปิด > ตอนเปิด (ฝั่งต่อดูจากเรตเปิด · เปิด 0 ดูเรตปิด) "
                   "· แทงสูงครึ่งแรกที่เรตปิด ราคาค่ากลาง · สกอร์ครึ่งแรกเติมจาก API เอง "
                   f"· ตัดสินเมื่อครบ {FA.FHA_NEED} ไม้: กำไร > 0 และ z ≥ {FA.FHA_Z:g} (เทียบคนแทงสุ่ม)")
        refresh_button(store_, "fh")
        st.dataframe(_crit_df(r_["crit"]), hide_index=True, use_container_width=True)
        if r_["n"]:
            st.caption(f'ได้ {r_["w"]} เสีย {r_["l"]} · กำไร {_pm(r_["profit"], 2)} หน่วย (ROI {r_["roi"]:+.1%})'
                       + (f' · รอสกอร์ {r_["wait"]}' if r_["wait"] else "") + (f' · ยกเลิก/ไม่มีผล {r_["void"]}' if r_["void"] else ""))
        if op:
            st.markdown("**ตอนนี้เข้าเงื่อนไข** (ยังไม่ใช่ไม้ · ตัดสินด้วยราคาปิดจริงตอนเตะ)")
            st.dataframe(pd.DataFrame([{"เตะ": c["ko"][5:], "คู่": c["name"], "ลีก": c["league"], "เปิด": pr(c["open"]),
                                        "ล่าสุด": pr(c["close"]), "ดูเมื่อ": c["at"][11:],
                                        "น้ำสูงดีสุด": f'{c["best"][0]:.2f} ({AO.book_label(c["best"][1])})' if c.get("best") else ""}
                                       for c in op]), hide_index=True, use_container_width=True)
        rows = sorted(r_["rows"], key=lambda f: f.get("ko", ""), reverse=True)
        if rows:
            def _res(f):
                b = FA.bet(f)
                if b:
                    return f'{f["res"][0]}-{f["res"][1]} · {_pm(b[1], 2)}'
                return {"void": "ยกเลิก/เลื่อน", "none": "ไม่มีผล"}.get(f.get("res"), "รอสกอร์")
            st.dataframe(pd.DataFrame([{"เตะ": f["ko"][5:], "คู่": f.get("name", ""), "ลีก": f.get("league", ""), "เปิด": pr(f.get("open")),
                                        "ปิด": pr([f["line"], f["w"], f["wu"], f.get("n") or 0]),
                                        "น้ำสูงดีสุด": f'{f["best"][0]:.2f}' if f.get("best") else "",
                                        "ครึ่งแรก · กำไร": _res(f), "แฮนดิแคปครึ่งแรก เปิด → ปิด": _hh_txt(f.get("hh"))}
                                       for f in rows[:300]]),
                         hide_index=True, use_container_width=True)
        for rv_, end_ in ((1, FA.FHA_FROM_RV[2]), (2, FA.FHA_FROM_RV[3])):
            r1 = FA.stats(store_.state.get("fh_auto") or [], rv_)
            if r1["rows"]:
                st.caption(f'กฎ v{rv_} เดิม (ไม่นับแล้ว · ดูเทียบ · เตะ {FA.FHA_FROM_RV[rv_][:10]} ถึงก่อน {end_[:16]}): {r1["n"]} ไม้ · '
                           f'ได้ {r1["w"]} เสีย {r1["l"]} · กำไร {_pm(r1["profit"], 2)} หน่วย' if r1["n"] else f"กฎ v{rv_} เดิม: ยังไม่มีผล")
        sk = dict(store_.state.get("fh_auto_skip") or {})
        for d, v in (fa.get("skip") or {}).items():
            sk.setdefault(d, v)
        if sk:
            st.caption("ข้ามรายวัน: " + " · ".join(f'{d[5:]}: ' + ", ".join(f"{FA.SKIP_TH.get(k, k)} {n}" for k, n in sorted(v.items()))
                                                    for d, v in sorted(sk.items(), reverse=True)[:7]))


def fh_b_section(store_):
    """⑫b สูงครึ่งแรก · ต่อ ≥ 1.5 + สูง ≥ 3.5 (23 ธ.ค. 2026 เจ้าของสั่ง: โหมดแยกจาก ⑫ ไม่ใช้เงื่อนไขเรต/น้ำเดิม)"""
    import apiodds as AO
    import fhauto as FA
    import pandas as pd
    r_ = FA.stats(store_.state.get("fh_auto") or [], "b")
    try:
        fa = AO.load(DATA_DIR).get("fhauto") or {}
    except Exception:  # noqa
        fa = {}
    op = FA.open_rows(fa, AO._now(), "b")
    ln = lambda x: SP._fh_line(x) if x is not None else "—"
    pr = lambda c: f"{ln(c[0])} · สูง {c[1]:.2f} / ต่ำ {c[2]:.2f} ({c[3]} เจ้า)" if c else "—"

    def ft(c):
        h, o = (c.get("hf") or {}).get("c"), (c.get("fo") or {}).get("c")
        if not h or not o:
            return ""
        return f'{"เจ้าบ้าน" if h[0] < 0 else "ทีมเยือน"}ต่อ {abs(h[0]):g} · สูง/ต่ำ {o[0]:g}'
    with st.expander(f"⑫b 🤖 สูงครึ่งแรก · ต่อ ≥ 1.5 + สูง ≥ 3.5 · {r_['verdict']}" + (f" · ตอนนี้เข้าเงื่อนไข {len(op)} คู่" if op else ""),
                     expanded=bool(op)):
        st.caption(f"คุณสั่ง 23 ธ.ค. 2026 · โหมดแยกจาก ⑫ (ไม่ใช้เงื่อนไขเรต/น้ำของ ⑫) · ทุกคู่ที่ API มีราคาสูง/ต่ำครึ่งแรก ≥ {FA.FHA_MIN_BOOKS} เจ้า "
                   f"· ราคาปิดเต็มเวลา (รอบสุดท้าย ≤ {FA.FHA_CLOSE_MAX} นาทีก่อนเตะ · ค่ากลาง ≥ {FA.FHA_MIN_BOOKS} เจ้า): ทีมต่อ ≥ {FA.FHB_HDP:g} "
                   f"(ฝั่งไหนก็ได้) และสูง/ต่ำ ≥ {FA.FHB_OU:g} · แทงสูงครึ่งแรกที่เรตปิด ราคาค่ากลาง · สกอร์ครึ่งแรกเติมจาก API เอง "
                   f"· นับคู่ที่เตะตั้งแต่ {FA.FHB_FROM} · ตัดสินเมื่อครบ {FA.FHA_NEED} ไม้: กำไร > 0 และ z ≥ {FA.FHA_Z:g} (เทียบคนแทงสุ่ม)")
        st.dataframe(_crit_df(r_["crit"]), hide_index=True, use_container_width=True)
        if r_["n"]:
            st.caption(f'ได้ {r_["w"]} เสีย {r_["l"]} · กำไร {_pm(r_["profit"], 2)} หน่วย (ROI {r_["roi"]:+.1%})'
                       + (f' · รอสกอร์ {r_["wait"]}' if r_["wait"] else "") + (f' · ยกเลิก/ไม่มีผล {r_["void"]}' if r_["void"] else ""))
        if op:
            st.markdown("**ตอนนี้เข้าเงื่อนไข** (ยังไม่ใช่ไม้ · ตัดสินด้วยราคาปิดจริงตอนเตะ)")
            st.dataframe(pd.DataFrame([{"เตะ": c["ko"][5:], "คู่": c["name"], "ลีก": c["league"], "เต็มเวลา": ft(c),
                                        "สูง/ต่ำครึ่งแรก ล่าสุด": pr(c["close"]), "ดูเมื่อ": c["at"][11:]} for c in op]),
                         hide_index=True, use_container_width=True)
        rows = sorted(r_["rows"], key=lambda f: f.get("ko", ""), reverse=True)
        if rows:
            def _res(f):
                b = FA.bet(f)
                if b:
                    return f'{f["res"][0]}-{f["res"][1]} · {_pm(b[1], 2)}'
                return {"void": "ยกเลิก/เลื่อน", "none": "ไม่มีผล"}.get(f.get("res"), "รอสกอร์")
            st.dataframe(pd.DataFrame([{"เตะ": f["ko"][5:], "คู่": f.get("name", ""), "ลีก": f.get("league", ""), "เต็มเวลา (ปิด)": ft(f),
                                        "ครึ่งแรก ปิด": pr([f["line"], f["w"], f["wu"], f.get("n") or 0]),
                                        "ครึ่งแรก · กำไร": _res(f), "อยู่ใน ⑫ ด้วย": "✓" if FA.counted(f) else ""}
                                       for f in rows[:300]]), hide_index=True, use_container_width=True)
        sk = dict(store_.state.get("fh_auto_skip_b") or {})
        for d, v in (fa.get("skip_b") or {}).items():
            sk.setdefault(d, v)
        if sk:
            st.caption("ข้ามรายวัน: " + " · ".join(f'{d[5:]}: ' + ", ".join(f"{FA.SKIP_TH.get(k, k)} {n}" for k, n in sorted(v.items()))
                                                    for d, v in sorted(sk.items(), reverse=True)[:7]))


def fh05_section(store_, side="o"):
    """⑭ สูงครึ่งแรก 0.5 ราคาดีกว่ายุติธรรม (25 ธ.ค. 2026 · เจ้าของสั่งหลังวิเคราะห์คลังย้อนหลัง 17,688 นัด · เลือก 3% และ 150 ไม้)"""
    import apiodds as AO
    import fh05 as F5
    import pandas as pd
    sd = F5.SIDES[side]
    r_ = F5.stats(store_.state.get(sd["st"]) or [])
    try:
        f5 = AO.load(DATA_DIR).get(sd["db"]) or {}
    except Exception:  # noqa
        f5 = {}
    op = F5.open_rows(f5, AO._now())
    with st.expander(f"⏱️ {sd['name']} · {r_['verdict']}" + (f" · ตอนนี้เข้าเงื่อนไข {len(op)} คู่" if op else ""),
                     expanded=bool(op)):
        ou_ = "สูง" if F5.is_over(side) else "ต่ำ"
        pin_ = bool(sd.get("pin"))
        if side in ("u", "pu"):                        # ⑭u2 ⑭up2 ตัวนับคู่ขนาน (1 ม.ค. 2027)
            try:
                import subsets as SS
                st.info(SS.caption_f14(store_.state, side))
            except Exception:  # noqa
                pass
        if pin_:
            st.caption(f"คุณสั่ง 26 ธ.ค. 2026 · ตัวนับคู่ขนานของ ⑭/⑭u · ราคายุติธรรม = ราคา Pinnacle ครึ่งแรก 0.5 ตอนปิด ตัดค่าต๋ง (ไม่ใช้ตารางจาก iSports) "
                       f"· ไม่มีราคา Pinnacle = ข้าม · ราคาปิด = รอบสุดท้าย ≤ {F5.F5_CLOSE_MAX} นาทีก่อนเตะ · แทง{ou_}ครึ่งแรก 0.5 ที่ราคาดีสุด "
                       f"เมื่อดีกว่ายุติธรรม ≥ {F5.F5_EV:.0%} · นับคู่ที่เตะตั้งแต่ {F5.FP_FROM} "
                       f"· ตัดสินเมื่อครบ {F5.F5_NEED} ไม้: กำไร > 0 และ z ≥ {F5.F5_Z:g} · คอลัมน์ \"ตามตาราง ⑭\" ไว้ดูเทียบเท่านั้น")
        else:
            st.caption(f"คุณสั่ง 25 ธ.ค. 2026 · ราคายุติธรรมจากคลังย้อนหลัง 17,688 นัด: โอกาส{'มี' if side == 'o' else 'ไม่มี'}ประตูครึ่งแรกตามเรตสูง/ต่ำเต็มเวลาตอนปิด "
                     f"(ค่ากลาง ≥ {F5.F5_MIN_BOOKS} เจ้า) · ราคาปิด = รอบสุดท้าย ≤ {F5.F5_CLOSE_MAX} นาทีก่อนเตะ · แทง{ou_}ครึ่งแรก 0.5 ที่ราคาดีสุด "
                     f"เมื่อดีกว่ายุติธรรม ≥ {F5.F5_EV:.0%} · สกอร์ครึ่งแรกเติมจาก API เอง · นับคู่ที่เตะตั้งแต่ {F5.F5_FROM} "
                     f"· ตัดสินเมื่อครบ {F5.F5_NEED} ไม้: กำไร > 0 และ z ≥ {F5.F5_Z:g} (เทียบคนแทงสุ่ม)")
            st.caption("ตารางยุติธรรม (ห้ามแก้หลังเริ่มนับ · เรตเต็มเวลา → โอกาส (ราคายุโรป)): "
                     + " · ".join(f"{k:g} → {pv:.1%} ({1 / pv:.2f})" for k, v in sorted(F5.FAIR.items()) for pv in [v if F5.is_over(side) else 1 - v]))
        st.dataframe(_crit_df(r_["crit"]), hide_index=True, use_container_width=True)
        if r_["n"]:
            st.caption(f'ได้ {r_["w"]} เสีย {r_["l"]} · กำไร {_pm(r_["profit"], 2)} หน่วย (ROI {r_["roi"]:+.1%})'
                       + (f' · รอสกอร์ {r_["wait"]}' if r_["wait"] else "") + (f' · ยกเลิก/ไม่มีผล {r_["void"]}' if r_["void"] else ""))
        row = lambda c: {"เตะ": c["ko"][5:], "คู่": c.get("name", ""), "ลีก": c.get("league", ""), "เรตเต็มเวลา": c.get("ftl"),
                         "ยุติธรรม": f'{1 / c["p"]:.2f}' if c.get("p") else "—",
                         "ราคาดีสุด": f'{1 + c["w"]:.2f} ({c.get("book")})' if c.get("w") is not None else "—",
                         "ดีกว่า": f'{c["ev"]:+.1%}' if c.get("ev") is not None else "—",
                         **({"ตามตาราง ⑭": f'{c["evt"]:+.1%}' if c.get("evt") is not None else "—"} if pin_ else {})}
        if op:
            st.markdown("**ตอนนี้เข้าเงื่อนไข** (ยังไม่ใช่ไม้ · ตัดสินด้วยราคาปิดจริงตอนเตะ)")
            st.dataframe(pd.DataFrame([dict(row(c), **{"ดูเมื่อ": c["at"][11:]}) for c in op]), hide_index=True, use_container_width=True)
        rows = sorted(r_["rows"], key=lambda f: f.get("ko", ""), reverse=True)
        if rows:
            def _res(f):
                b = F5.bet(f)
                if b:
                    return f'{f["res"][0]}-{f["res"][1]} · {_pm(b[1], 2)}'
                return {"void": "ยกเลิก/เลื่อน", "none": "ไม่มีผล"}.get(f.get("res"), "รอสกอร์")
            st.dataframe(pd.DataFrame([dict(row(f), **{"ครึ่งแรก · กำไร": _res(f)}) for f in rows[:300]]),
                         hide_index=True, use_container_width=True)
        sk = dict(store_.state.get(sd["sk"]) or {})
        for d, v in (f5.get("skip") or {}).items():
            sk.setdefault(d, v)
        if sk:
            st.caption("ข้ามรายวัน: " + " · ".join(f'{d[5:]}: ' + ", ".join(f"{F5.SKIP_TH.get(k, k)} {n}" for k, n in sorted(v.items()))
                                                    for d, v in sorted(sk.items(), reverse=True)[:7]))


def _hh_txt(h):
    """แฮนดิแคปครึ่งแรก {"o","c"} -> 'เรต น้ำเหย้า/น้ำเยือน → ...' (เรตมุมเจ้าบ้าน)"""
    if not h or not h.get("o") or not h.get("c"):
        return ""
    f_ = lambda x: f'{_hdp_txt(x[0])} {x[1]:.2f}/{x[2]:.2f}'
    return f_(h["o"]) + " → " + f_(h["c"])


def fh_tab(store_):
    """แท็บครึ่งแรก: ⑫ และ ⑫b อัตโนมัติจาก API (ตัวนับสูงครึ่งแรกแบบกรอกเอง ①②③ ถูกลบ 23 ธ.ค. 2026 เจ้าของสั่ง · ข้อมูลเก่ายังอยู่ในประวัติ)"""
    try:
        fh_auto_section(store_)
    except Exception as _e:  # noqa
        st.error(f"แสดง ⑫ ไม่ได้: {type(_e).__name__}: {str(_e)[:200]}")
    try:
        fh_b_section(store_)
    except Exception as _e:  # noqa
        st.error(f"แสดง ⑫b ไม่ได้: {type(_e).__name__}: {str(_e)[:200]}")
    import fh05 as _F5
    for _sd in _F5.SIDES:                                  # ⑭ สูง · ⑭u ต่ำ · ⑭p ⑭up ยุติธรรมจาก Pinnacle
        try:
            fh05_section(store_, _sd)
        except Exception as _e:  # noqa
            st.error(f"แสดง {_F5.SIDES[_sd]['name'][:3]} ไม่ได้: {type(_e).__name__}: {str(_e)[:200]}")
    try:
        af_arch_section()
    except Exception as _e:  # noqa
        st.error(f"แสดงคลัง API-Football ไม่ได้: {type(_e).__name__}: {str(_e)[:200]}")


def af_arch_section():
    """📦 คลังย้อนหลัง API-Football (afarch · 26 ธ.ค. 2026 เจ้าของสั่ง) · ตรวจตาราง ⑭ ด้วยข้อมูลแหล่งเดียวกับที่แทง · ดูอย่างเดียว"""
    import afarch as ARC
    import pandas as pd
    sm = ARC.summary(DATA_DIR)
    with st.expander(f"📦 คลังย้อนหลัง API-Football · {sm['ht']:,} นัดมีสกอร์ครึ่งแรก ({sm['days']} วัน)"):
        st.caption("คุณสั่ง 26 ธ.ค. 2026 · ทุกวันเก็บราคาสุดท้ายก่อนเตะของทุกเจ้า (odds?date=) + สกอร์ครึ่งแรก/เต็มเวลา ของวันที่จบแล้ว "
                   "(วันที่ UTC · ย้อนได้ราว 7–8 วันเท่าที่ API ยังมี) · ใช้ตรวจ/สร้างตาราง ⑭ จากแหล่งเดียวกับที่แทง · ดูอย่างเดียว ไม่เปลี่ยนเกณฑ์ระบบใด")
        st.caption(f'ช่วง {sm["first"] or "—"} ถึง {sm["last"] or "—"} · คู่ที่มีราคา {sm["n"]:,} · จบแล้วมีสกอร์ครึ่งแรก {sm["ht"]:,} '
                   f'· มีราคา Pinnacle ครึ่งแรก 0.5 {sm["pin"]:,}'
                   + (f' · ล่าสุด {ARC.STATUS["at"]} UTC' if ARC.STATUS.get("at") else "")
                   + (f' · ⚠️ {ARC.STATUS["err"]}' if ARC.STATUS.get("err") else ""))
        import afpath as APH                           # 🛤️ คลังเส้นทางราคา (30 ธ.ค. 2026)
        ps_ = APH.summary(DATA_DIR)
        st.caption("🛤️ คลังเส้นทางราคา (เริ่ม 30 ธ.ค. 2026 · ทุกราคาที่แอปดึงก่อนเตะ เก็บเมื่อราคาเปลี่ยน · ไว้ทดสอบ ⑤ ⑦ ⑧ ⑬ ⑫ ⑮ ย้อนหลัง): "
                   + (f"{len(ps_)} วัน · {sum(x[1] for x in ps_):,} คู่ · จบแล้วมีผล {sum(x[2] for x in ps_):,} · "
                      f"ดึงรวม {sum(x[3] for x in ps_):,} ครั้ง · {sum(x[4] for x in ps_) / 1024:.1f} MB" if ps_ else "ยังไม่มีข้อมูล")
                   + (f' · ล่าสุด {APH.STATUS["at"]}' if APH.STATUS.get("at") else "")
                   + (f' · ⚠️ {APH.STATUS["err"]}' if APH.STATUS.get("err") else ""))
        cb = ARC.calib(DATA_DIR)
        if cb:
            st.markdown("**ตรวจตาราง ⑭: โอกาสมีประตูครึ่งแรก ตามเรตสูง/ต่ำเต็มเวลา (ค่ากลาง ≥ 4 เจ้า)**")
            st.dataframe(pd.DataFrame([{"เรตเต็มเวลา": c["line"], "นัด": c["n"], "จริง (API-Football)": f'{c["real"]:.1%}',
                                        "ตาราง ⑭ (iSports)": f'{c["table"]:.1%}' if c["table"] else "—",
                                        "Pinnacle (ตัดค่าต๋ง)": f'{c["pin"]:.1%} ({c["n_pin"]})' if c["pin"] is not None else "—"}
                                       for c in cb]), hide_index=True, use_container_width=True)
            st.caption("นัดน้อย = ยังสรุปไม่ได้ (คลังเดิม iSports ใช้เรตที่มี ≥ 150 นัด) · ตาราง ⑭ ล็อกไว้ ไม่แก้ตามตารางนี้")
        rs = ARC.rows(DATA_DIR)
        if rs:
            st.download_button("⬇️ CSV คลัง API-Football", pd.DataFrame(rs).to_csv(index=False).encode("utf-8-sig"),
                               file_name="af_archive.csv", mime="text/csv", key="af_arch_csv")


with tab_fh:
    if _tab_open(tab_fh):
        try:
            fh_tab(page_store())
        except Exception as _e:  # noqa
            st.error(f"แสดงแท็บครึ่งแรกไม่ได้: {type(_e).__name__}: {str(_e)[:200]}")

with tab_step:
    if _tab_open(tab_step):
        try:
            step_section(page_store())
        except Exception as _e:  # noqa
            st.error(f"แสดงแท็บสเตปไม่ได้: {type(_e).__name__}: {str(_e)[:200]}")

# แท็บทดสอบย้อนหลัง (backtest.py) เอาออกจากหน้าแอป 4 ธ.ค. 2026 · โค้ดยังอยู่ เรียกใช้ได้ถ้าต้องการ

# ================================================================ TAB 4
with tab5:
    if _tab_open(tab5):
        store = page_store()
        rs = q.REMOTE_STATE
        be = q.remote_backend()
        cfg_ok = be is not None
        be_name = {"sheets": "Google Sheets", "gist": "GitHub Gist"}.get(be, "")
        show(SP.sync_story(be_name if cfg_ok else None, rs.get("ok"), rs.get("error"), rs.get("last"), len(store.history),
                           sum(1 for r in store.history if r["status"] == "settled"), len(store.state.get("learned_rules", [])), be == "sheets"),
             key="sync")
        if cfg_ok:
            c1, c2 = st.columns(2)
            if c1.button("ซิงก์ขึ้นคลาวด์ตอนนี้"):
                store.save()
                if rs.get("ok"):
                    st.success("ซิงก์สำเร็จ")
                else:
                    st.error(rs.get("error"))
            if c2.button("ดึงข้อมูลจากคลาวด์"):
                if store.pull_remote():
                    st.success("ดึงข้อมูลสำเร็จ")
                    st.rerun()
                else:
                    st.error(rs.get("error") or "ดึงข้อมูลไม่สำเร็จ")
        with st.expander("วิธีตั้งค่าด้วย Google Sheets (แนะนำ · ทำครั้งเดียว)"):
            st.markdown(
                "1. เปิดไฟล์ Google Sheets ของคุณ → เมนู **Extensions → Apps Script**  \n"
                "2. ลบโค้ดเดิม แล้ววางโค้ดด้านล่าง จากนั้นแก้ค่า `TOKEN` เป็นรหัสลับที่คุณตั้งเอง (ยาว ๆ เดายาก) แล้วกด Save  \n"
                "3. กด **Deploy → New deployment** → ประเภท **Web app** → Execute as: **Me** · Who has access: **Anyone** → Deploy "
                "→ กดอนุญาตสิทธิ์ (ถ้าขึ้นว่า Google ยังไม่ได้ตรวจสอบแอป ให้เลือก Advanced → Go to ... เพราะเป็นสคริปต์ของคุณเอง)  \n"
                "4. คัดลอก **Web app URL** (ลงท้ายด้วย `/exec`) แล้วใส่ใน Streamlit Secrets:")
            st.code('SHEETS_URL = "https://script.google.com/macros/s/.../exec"\nSHEETS_TOKEN = "รหัสลับเดียวกับ TOKEN ในสคริปต์"', language="toml")
            try:
                with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "apps_script", "Code.gs"), encoding="utf-8") as fh:
                    st.code(fh.read(), language="javascript")
            except Exception:  # noqa
                st.caption("ไม่พบไฟล์ apps_script/Code.gs ใน repo")
            st.caption("แก้โค้ดสคริปต์ภายหลัง ต้อง Deploy → Manage deployments → แก้ไข → New version อีกครั้ง · "
                       "แนะนำให้ตั้งการแชร์ชีตเป็น “Restricted” (เฉพาะคุณ) เพราะสคริปต์ทำงานในนามเจ้าของไฟล์ ไม่ต้องเปิดลิงก์สาธารณะ")
        with st.expander("ทางเลือก: GitHub Gist"):
            st.markdown(
                "สร้าง Secret Gist ที่ gist.github.com (ไฟล์ `state.json` เนื้อหา `{}`) แล้วสร้าง Fine-grained token สิทธิ์ **Gists: Read and write**")
            st.code('GITHUB_TOKEN = "github_pat_..."\nGIST_ID = "รหัส gist ของคุณ"', language="toml")
            st.caption("ถ้าตั้งทั้ง Google Sheets และ Gist ระบบจะใช้ Google Sheets")
        card("ไฟล์สำรอง (ทางเลือก)", '<div class="muted">ดาวน์โหลดเก็บไว้เองอีกชั้นหนึ่ง หรือใช้กู้คืนข้อมูลจากเครื่องอื่น</div>')
        def _backup_blob():                               # สร้างไฟล์เฉพาะตอนกดดาวน์โหลด (เดิมสร้างทุกครั้งที่รันหน้า ~20 MB ต่อเซสชัน -> หน่วยความจำเกินโควตา)
            s_ = q.Store(DATA_DIR)
            return json.dumps({"state": s_.state, "history": s_.history}, ensure_ascii=False, separators=(",", ":"))
        try:
            st.download_button("ดาวน์โหลดไฟล์สำรอง", _backup_blob, file_name=f"quant_backup_{q.now_th('%Y%m%d')}.json",
                               mime="application/json", on_click="ignore")
        except Exception:  # noqa                          # Streamlit รุ่นที่ยังไม่รองรับการสร้างไฟล์ตอนกด
            if st.button("เตรียมไฟล์สำรอง", key="bk_prep"):
                st.download_button("ดาวน์โหลดไฟล์สำรอง", _backup_blob(), file_name=f"quant_backup_{q.now_th('%Y%m%d')}.json",
                                   mime="application/json")
        up = st.file_uploader("กู้คืนจากไฟล์สำรอง (เขียนทับข้อมูลปัจจุบัน)", type=["json"], key="restore")
        if up is not None and st.button("กู้คืน", type="primary"):
            try:
                d = json.loads(up.getvalue().decode("utf-8"))
                assert "state" in d and "history" in d
                store.state, store.history = d["state"], d["history"]
                for k, v in q.DEFAULT_WEIGHTS.items():
                    store.state["weights"].setdefault(k, v)
                q.REMOTE_STATE["blocked"] = False          # ผู้ใช้ตั้งใจกู้คืนเอง -> อนุญาตให้ซิงก์ทับคลาวด์
                store.save()
                st.success("กู้คืนสำเร็จ")
                cloud_warn()
            except Exception:  # noqa
                st.error("ไฟล์สำรองไม่ถูกต้อง")


# ================================================================ TAB 6 (จัดการผู้ใช้ · Admin)
if tab6 is not None:
    with tab6:
        if _tab_open(tab6):
            st.divider()
            st.markdown("#### จัดการผู้ใช้")
            acc = access.load(DATA_DIR)
            if access.blocked(DATA_DIR):
                st.error("ดึงรายชื่อผู้ใช้จากที่เก็บถาวรไม่สำเร็จ · รายชื่อด้านล่างอาจไม่ครบ และระบบจะยังไม่บันทึกการเปลี่ยนแปลงใด ๆ "
                         f"(กันรายชื่อเดิมถูกเขียนทับ) · ระบบจะลองดึงใหม่เองทุก 1 นาที: {access.ACCESS_REMOTE.get('error') or ''}")
            elif access.ACCESS_REMOTE.get("ok") is False:
                st.warning(f"บันทึกรายชื่อ/โควตาขึ้นที่เก็บถาวรไม่สำเร็จ: {access.ACCESS_REMOTE['error']}")
            show(SP.users_story(acc, ADMINS, lambda e_: access.used_today(e_, acc), lambda r_: access.limit_of(r_, acc), access.ROLE_TH), key="users")
            st.caption("Admin = อีเมลใน Secrets ADMIN_EMAILS · User / Local ต้องได้รับเชิญ เห็นเฉพาะหน้าวิเคราะห์ และไม่บันทึกผล · "
                       "โควตารีเซ็ตเที่ยงคืนเวลาไทย · นับเฉพาะการวิเคราะห์ที่สำเร็จ")
            st.markdown('<div class="fq"><div class="fq-sec">เชิญผู้ใช้</div></div>', unsafe_allow_html=True)
            i1, i2, i3 = st.columns([3, 1.3, 1])
            new_email = i1.text_input("อีเมล Google", key="inv_email", placeholder="name@gmail.com", label_visibility="collapsed")
            new_role = i2.selectbox("ระดับ", ["user", "local"], key="inv_role", label_visibility="collapsed",
                                    format_func=lambda r: f"{access.ROLE_TH[r]} ({acc['limits'][r]} ครั้ง/วัน)")
            if i3.button("เชิญ", type="primary", key="inv_go"):
                try:
                    if access.norm(new_email) in ADMINS:
                        st.info("อีเมลนี้เป็น Admin อยู่แล้ว")
                    else:
                        access.invite(DATA_DIR, new_email, new_role, EMAIL)
                        st.success(f"เชิญ {access.norm(new_email)} เป็น {access.ROLE_TH[new_role]} แล้ว")
                        st.rerun()
                except ValueError as e_:
                    st.error(str(e_))
            st.caption("ถ้าแอปใน Google Cloud ยังอยู่สถานะ Testing ต้องเพิ่มอีเมลนี้ใน Test users ด้วย ไม่เช่นนั้น Google จะไม่ให้ล็อกอิน")
            st.markdown('<div class="fq"><div class="fq-sec">จัดการผู้ใช้</div></div>', unsafe_allow_html=True)
            if acc["users"]:
                m1, m2 = st.columns([3, 2])
                sel = m1.selectbox("เลือกผู้ใช้", sorted(acc["users"]), key="usr_sel")
                act = m2.selectbox("การกระทำ", ["เปลี่ยนเป็น User", "เปลี่ยนเป็น Local", "รีเซ็ตโควตาวันนี้", "ลบผู้ใช้"], key="usr_act")
                if st.checkbox("ยืนยัน", key="usr_ok") and st.button("ทำเลย", key="usr_go"):
                    try:
                        if act == "ลบผู้ใช้":
                            access.remove(DATA_DIR, sel, EMAIL)
                        elif act == "รีเซ็ตโควตาวันนี้":
                            access.reset_usage(DATA_DIR, sel, EMAIL)
                        else:
                            access.invite(DATA_DIR, sel, "user" if "User" in act else "local", EMAIL)
                        st.success("เรียบร้อย")
                        st.rerun()
                    except ValueError as e_:
                        st.error(str(e_))
            st.markdown('<div class="fq"><div class="fq-sec">โควตาต่อวัน</div></div>', unsafe_allow_html=True)
            l1, l2, l3 = st.columns([1, 1, 1])
            nu = l1.number_input("User (ครั้ง/วัน)", 0, 100, int(acc["limits"]["user"]), key="lim_u")
            nl = l2.number_input("Local (ครั้ง/วัน)", 0, 100, int(acc["limits"]["local"]), key="lim_l")
            if l3.button("บันทึกโควตา", key="lim_go"):
                try:
                    access.set_limits(DATA_DIR, nu, nl, EMAIL)
                    st.success("บันทึกแล้ว")
                    st.rerun()
                except ValueError as e_:
                    st.error(str(e_))

_boot.done()
ss["_booted"] = True

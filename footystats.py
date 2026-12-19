"""ตรวจ key ของ FootyStats API (api.football-data-api.com) ว่าครอบคลุมอะไร ก่อนตัดสินใจซื้อ/ต่อเข้าระบบ

key อยู่ใน Streamlit Secrets / ตัวแปร environment ชื่อ FOOTYSTATS_API_KEY (ห้าม commit)
API รับ key ทาง URL (?key=...) · โควตารีเซ็ตทุกชั่วโมง (ไม่ใช่โควตาของ iSports จึงไม่ผ่าน livescore._get_paced)
ใช้ดูอย่างเดียว ไม่เปลี่ยนการวิเคราะห์ใดๆ
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

FS_KEY_NAME = "FOOTYSTATS_API_KEY"
FS_BASE = "https://api.football-data-api.com/"
_LOADED_AT = time.time()

# คำในชื่อช่องที่บอกว่ามีราคาแบบที่ระบบเราใช้ (แฮนดิแคปเอเชีย / เส้นควอเตอร์ / แยกเจ้า / เปิด-ปิด)
AH_WORDS = ("asia", "handicap", "_ah", "ah_")
BOOK_WORDS = ("book", "bookmaker", "opening", "closing", "_open", "_close")


class FSError(Exception):
    pass


def _get(path, key, **params):
    url = FS_BASE + path + "?" + urllib.parse.urlencode(dict(params, key=key))
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r_:
            d = json.loads(r_.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise FSError(f"{path}: HTTP {e.code}")
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
        raise FSError(f"{path}: {type(e).__name__}")
    if not isinstance(d, dict):
        raise FSError(f"{path}: รูปแบบไม่ถูกต้อง")
    return d


def _odds_keys(rows):
    ks = set()
    for m in rows:
        if isinstance(m, dict):
            ks |= {k for k in m if "odds" in k.lower() or any(w in k.lower() for w in AH_WORDS + BOOK_WORDS)}
    return sorted(ks)


def probe(key):
    """เรียก 2 ครั้ง (league-list, todays-matches) -> dict สรุป · ไม่เก็บ key"""
    if not key:
        raise FSError(f"ยังไม่ได้ตั้งค่า {FS_KEY_NAME}")
    out = {"at": (datetime.utcnow() + timedelta(hours=7)).strftime("%Y-%m-%d %H:%M")}
    d = _get("league-list", key, chosen_leagues_only="true")
    out["ok"] = bool(d.get("success"))
    out["msg"] = str(d.get("message") or "")[:200]
    out["meta"] = d.get("metadata") or {}
    lg = d.get("data") if isinstance(d.get("data"), list) else []
    leagues = []
    for x in lg:
        if not isinstance(x, dict):
            continue
        seasons = x.get("season") or []
        last = seasons[-1] if isinstance(seasons, list) and seasons else {}
        leagues.append({"ลีก": x.get("name") or x.get("league_name"), "ประเทศ": x.get("country"),
                        "ฤดูกาลล่าสุด": (last or {}).get("year"), "id": (last or {}).get("id")})
    out["leagues"] = leagues
    d2 = _get("todays-matches", key)
    rows = d2.get("data") if isinstance(d2.get("data"), list) else []
    out["meta"] = d2.get("metadata") or out["meta"]
    out["today_n"] = len(rows)
    oks = _odds_keys(rows)
    out["odds_keys"] = oks
    out["has_ah"] = any(any(w in k.lower() for w in AH_WORDS) for k in oks)
    out["has_book"] = any(any(w in k.lower() for w in BOOK_WORDS) for k in oks)
    out["quarter_ou"] = any(k.lower().endswith(("225", "275", "325", "175")) for k in oks)
    filled = [m for m in rows if isinstance(m, dict) and m.get("odds_ft_1")]
    out["today_with_odds"] = len(filled)
    out["sample"] = [{"คู่": f'{m.get("home_name")} v {m.get("away_name")}',
                      "1X2": f'{m.get("odds_ft_1")} / {m.get("odds_ft_x")} / {m.get("odds_ft_2")}',
                      "สูง/ต่ำ 2.5": f'{m.get("odds_ft_over25")} / {m.get("odds_ft_under25")}'} for m in filled[:5]]
    return out

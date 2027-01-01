"""✅ ❌ หน้าตัวเลขกำไร/ขาดทุน (เจ้าของสั่ง 1 ม.ค. 2027: "กำไร ขาดทุน ในทุกตาราง ให้ใส่ ✅ ❌ ด้วย เพราะดูง่าย")"""


def pm(x, d=2, pct=False):
    """กำไร -> "✅ +1.23" · ขาดทุน -> "❌ -1.23" · เท่าทุน -> "➖ +0.00" · None -> "—" """
    if x is None:
        return "—"
    try:
        v = float(x)
    except (TypeError, ValueError):
        return str(x)
    s = f"{v:+.{d}%}" if pct else f"{v:+.{d}f}"
    r = round(v * (100 if pct else 1), d)
    return ("✅ " if r > 0 else "❌ " if r < 0 else "➖ ") + s

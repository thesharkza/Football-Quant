"""เปิดหน้าแอปด้วยเบราว์เซอร์อัตโนมัติ (GitHub Actions · keepalive.yml · 24 ธ.ค. 2026 เจ้าของขอ)

แอปบน Streamlit Community Cloud หลับเมื่อไม่มีคนเข้า เธรดเบื้องหลัง (ราคา บันทึกผล Telegram วิเคราะห์อัตโนมัติ) หยุดตาม
สคริปต์นี้เปิดหน้าแรก (หน้าล็อกอินก็พอ: app.py เริ่มเธรดทั้งหมดก่อนล็อกอิน) ถ้าเจอหน้าแอปหลับจะกดปลุก แล้วรอให้หน้าแอปขึ้น
URL มาจาก GitHub Secret APP_URL (ไม่อยู่ในโค้ด) · ไม่ล็อกอิน ไม่กรอกอะไร · ล้มเหลว = exit 1 (GitHub ส่งอีเมลแจ้ง)
"""
import os
import sys
import time

from playwright.sync_api import sync_playwright

WAKE = ("get this app back up", "Yes, get this app back up")
WAIT_APP = 300          # วินาที: รอหน้าแอปขึ้น (ปลุกจากหลับอาจใช้ 1-3 นาที)
STAY = 75               # วินาที: เปิดค้างไว้ให้สคริปต์แอปรันจบ (เริ่มเธรด/ดึงข้อมูลจากชีตหลังรีบูต)


def app_up(page):
    for fr in page.frames:
        try:
            if fr.locator('[data-testid="stApp"]').count() and fr.locator('[data-testid="stMarkdownContainer"], input').count():
                return True
        except Exception:  # noqa
            pass
    return False


def wake(page):
    for fr in page.frames:
        for t in WAKE:
            try:
                b = fr.get_by_role("button", name=t)
                if b.count():
                    b.first.click()
                    return True
            except Exception:  # noqa
                pass
    return False


def main():
    url = (os.environ.get("APP_URL") or "").strip()
    if not url:
        print("ยังไม่ได้ตั้ง GitHub Secret APP_URL")
        return 1
    with sync_playwright() as p:
        ch, exe = os.environ.get("PW_CHANNEL") or None, os.environ.get("PW_EXE") or None
        b = p.chromium.launch(channel=None if exe else ch, executable_path=exe, headless=True, args=["--no-sandbox"])
        page = b.new_page()
        page.goto(url, timeout=120000, wait_until="domcontentloaded")
        t0, woke, up = time.time(), False, False
        while time.time() - t0 < WAIT_APP:
            if wake(page):
                woke = True
                print("แอปหลับอยู่ -> กดปลุกแล้ว")
                time.sleep(10)
            if app_up(page):
                up = True
                break
            time.sleep(5)
        print(("หน้าแอปขึ้นแล้ว" if up else "หน้าแอปไม่ขึ้นภายในเวลา") + f" · {int(time.time() - t0)} วินาที" + (" · ปลุกจากหลับ" if woke else ""))
        if up:
            time.sleep(STAY)
        try:
            page.screenshot(path="keepalive.png", full_page=True)
        except Exception:  # noqa
            pass
        b.close()
    return 0 if up else 1


if __name__ == "__main__":
    sys.exit(main())

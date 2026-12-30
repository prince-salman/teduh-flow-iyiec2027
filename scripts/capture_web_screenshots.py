import sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://teduh-flow-iyiec2027.vercel.app"
OUT_DIR = r"C:\Users\Salman\.gemini\antigravity\scratch\iyiec2027-teduh-flow\figures"

with sync_playwright() as p:
    browser = p.chromium.launch()
    # Tight 900px viewport at 2x scale so text is crisp & readable at A4 100% zoom without zooming!
    page = browser.new_page(viewport={"width": 900, "height": 640}, device_scale_factor=2)
    page.goto(URL, wait_until="networkidle", timeout=30000)
    page.wait_for_timeout(800)

    # Screenshot 1: Clean Landing Page + Live Metrics Bar
    p1 = f"{OUT_DIR}\\web_screenshot_1_landing.png"
    page.screenshot(path=p1, full_page=False)
    print("Saved:", p1)

    # Click "Optimasi Anggaran" tab
    page.get_by_role("button", name="Optimasi Anggaran").first.click()
    page.wait_for_timeout(600)
    p2 = f"{OUT_DIR}\\web_screenshot_2_optimizer.png"
    page.screenshot(path=p2, full_page=False)
    print("Saved:", p2)

    browser.close()

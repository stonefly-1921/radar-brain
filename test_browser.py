#!/usr/bin/env python3
"""浏览器级测试：用 Playwright 控制 Chromium 测雷达页面"""
import asyncio
from playwright.async_api import async_playwright

URL = "http://u29dc5a6.natappfree.cc/unified"

async def test():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-setuid-sandbox"]
        )
        page = await browser.new_page(viewport={"width": 390, "height": 844})

        print(f"打开: {URL}")
        await page.goto(URL, timeout=20000)
        await page.wait_for_timeout(3000)
        await page.screenshot(path="/tmp/radar_init.png", full_page=False)
        print("✓ 截图: /tmp/radar_init.png")

        # 读状态栏
        status = await page.inner_text(".status-bar")
        print(f"初始状态栏: {status[:100]}")

        tests = [
            ("开机", "开机"),
            ("全方位搜索", "全方位搜索"),
            ("雷达状态", "雷达状态"),
            ("你用的什么模型", "模型"),
        ]

        for cmd, label in tests:
            print(f"\n--- 测试: {label} ---")
            await page.evaluate(f"""() => {{
                const input = document.getElementById('chat-input');
                if (input) {{ input.value = '{cmd}'; input.dispatchEvent(new Event('input')); }}
            }}""")
            await page.wait_for_timeout(500)
            try:
                await page.click("#chat-send", timeout=5000, no_wait_after=True)
            except:
                await page.evaluate("sendMessage()")
            await page.wait_for_timeout(12000)  # 等待AI回复

            bubbles = await page.locator(".chat-bubble").all_inner_texts()
            print(f"  对话({len(bubbles)}条):")
            for b in bubbles[-3:]:
                print(f"    {b[:120]}")

            try:
                status_now = await page.inner_text(".status-bar")
                print(f"  状态栏: {status_now[:80]}")
            except:
                pass

        await page.screenshot(path="/tmp/radar_final.png", full_page=False)
        print("\n✓ 最终截图: /tmp/radar_final.png")
        await browser.close()
        print("完成!")

if __name__ == "__main__":
    asyncio.run(test())

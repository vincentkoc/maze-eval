"""Optional offline browser checks. Requires the same Playwright setup as render.py."""

import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright


class Player(unittest.TestCase):
    def test_player(self):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(reduced_motion="reduce")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(Path("index.html").resolve().as_uri())
            self.assertEqual(page.locator("#toggle").inner_text(), "Play")
            self.assertEqual(
                page.evaluate("reference.map(x => x.ms)"), [166.1, 63.6, 59.4]
            )
            self.assertEqual(
                page.evaluate("reference.map(x => x.finish)"), [504, 193, 180]
            )
            page.keyboard.press("ArrowRight")
            self.assertEqual(page.locator("#time").input_value(), "1")
            page.locator("#time").press("End")
            self.assertEqual(page.locator("#toggle").inner_text(), "Replay")
            page.locator("#toggle").click()
            page.wait_for_function("frame > 0 && frame < FRAMES - 1")
            page.locator("canvas").click()
            self.assertFalse(page.evaluate("playing"))
            page.locator("#reference").click()
            self.assertEqual(page.evaluate("mode"), "reference")
            page.locator("#local").click()
            self.assertEqual(page.evaluate("mode"), "local")
            self.assertEqual(
                page.evaluate("local.map(l => l.key)"),
                ["rust", "forge", "rattle", "zig", "wave"],
            )
            self.assertEqual(
                page.evaluate("Math.max(...local.map(l => l.finish))"), 504
            )
            self.assertEqual(page.evaluate("FRAMES/FPS"), 12.5)
            self.assertEqual(page.locator("#time").input_value(), "0")
            self.assertEqual(page.evaluate("backward.slice(-2).map(x => x.u)"), [5, 27])
            page.locator("summary").click()
            self.assertIn("Zig Wave", page.locator("#scores").inner_text())
            self.assertEqual(len(page.locator("#path").inner_text().split(" → ")), 31)
            page.set_viewport_size({"width": 375, "height": 800})
            self.assertTrue(page.evaluate("document.body.scrollWidth <= innerWidth"))
            self.assertEqual(errors, [])
            browser.close()


if __name__ == "__main__":
    unittest.main()

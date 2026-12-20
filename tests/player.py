"""Optional offline browser checks. Requires the same Playwright setup as render.py."""

import statistics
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
            groups = {
                "Rust": ["rust", "forge"],
                "Zig": [
                    "zig",
                    "wave",
                    "bidir",
                    "zig_fast",
                    "wave_fast",
                    "bidir_fast",
                    "zig_vec",
                    "zig_vec_fast",
                ],
                "Rattle": ["rattle"],
                "C++": ["cpp", "cpp_pgo", "cpp_bits"],
                "ASM": ["asm", "asm_simd"],
            }
            samples = page.evaluate("race.samples_ns")
            self.assertCountEqual(
                samples, [k for keys in groups.values() for k in keys]
            )
            self.assertEqual(page.evaluate("[buildCount, rounds]"), [16, 16])
            medians = {key: statistics.median(ns) / 1e6 for key, ns in samples.items()}
            winners = {
                name: min(keys, key=medians.get) for name, keys in groups.items()
            }
            slowest = max(medians[key] for key in winners.values())
            actual = page.evaluate("local.map(l => [l.name, l.key, l.ms, l.finish])")
            self.assertCountEqual([row[0] for row in actual], groups)
            self.assertEqual(
                [row[2] for row in actual],
                sorted((medians[k] for k in winners.values()), reverse=True),
            )
            for name, key, ms, finish in actual:
                self.assertEqual(key, winners[name])
                self.assertEqual(ms, medians[key])
                self.assertAlmostEqual(finish, 504 * ms / slowest, delta=0.5)

            # A different winner must change both the animation and lane order.
            backward = {
                "wave",
                "wave_fast",
                "zig_vec",
                "zig_vec_fast",
                "asm_simd",
                "cpp_bits",
            }
            for key in samples:
                result = page.evaluate(
                    """key => {
                    const samples = {...race.samples_ns, [key]: Array(rounds).fill(10000000)};
                    const lane = finalists(samples).at(-1);
                    board(lane, lane.finish / 2, false);
                    board(lane, lane.finish, true);
                    return [lane.key, lane.reverse, lane.bidir];
                }""",
                    key,
                )
                self.assertEqual(
                    result, [key, key in backward, key.startswith("bidir")]
                )
            self.assertEqual(page.evaluate("twoWay.meet"), 52)
            self.assertEqual(page.evaluate("twoWay.trace.length"), 54)
            self.assertEqual(page.evaluate("FRAMES/FPS"), 12.5)
            self.assertEqual(page.locator("#time").input_value(), "0")
            self.assertEqual(page.evaluate("backward.slice(-2).map(x => x.u)"), [5, 27])
            page.locator("summary").click()
            scores = page.locator("#scores").inner_text()
            for name in groups:
                self.assertIn(name, scores)
            self.assertIn("Slowest on the left", page.locator("#caption").inner_text())
            self.assertEqual(len(page.locator("#path").inner_text().split(" → ")), 31)
            page.set_viewport_size({"width": 375, "height": 800})
            self.assertTrue(page.evaluate("document.body.scrollWidth <= innerWidth"))
            self.assertEqual(errors, [])
            browser.close()


if __name__ == "__main__":
    unittest.main()

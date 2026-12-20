import contextlib
import io
import json
import unittest
from pathlib import Path

from eval import (
    LANES,
    NATIVE,
    ROUNDS,
    WARMUPS,
    check_routes,
    fixture,
    measure,
    parse_sample,
    race_source,
    stress_board,
)


class SideBySide(unittest.TestCase):
    def test_input(self):
        paths, check, timed = fixture()
        saved = json.loads(
            Path("results.js")
            .read_text()
            .removeprefix("const race = ")
            .strip()
            .removesuffix(";")
        )
        self.assertEqual(len(paths), 9801)
        self.assertEqual(paths[5 * 99 + 93], saved["path"])
        self.assertEqual(check.split()[1:], timed.split()[1:397])
        self.assertEqual(timed.split()[397:400], ["5", "93", "31"])
        self.assertEqual(len({race_source(n) for n in ("rust", "forge", "rattle")}), 1)
        self.assertEqual(len({race_source(n) for n in NATIVE}), 1)
        self.assertIn(b'link_name = "asm_fifo"', race_source("asm"))

    def test_second_board(self):
        paths, _ = stress_board()
        self.assertEqual(paths[98], [])
        self.assertEqual(paths[12], [0, 1, 12])
        self.assertEqual(paths[63 * 99 + 64], [63, 64])
        self.assertEqual(len(paths[43 * 99 + 98]), 66)
        self.assertEqual(paths[98 * 99 + 98], [98])

    def test_bad_results(self):
        for stdout in ["7750001 0 123", "7750000 0 1000000000", "7750000 0 0", ""]:
            with self.assertRaises(ValueError):
                parse_sample(stdout)
        for trace in ["", "[5, 93]"]:
            with self.assertRaises(ValueError):
                check_routes("rust", trace, [[5, 6]])

    def test_rotation_and_warmups(self):
        order = []
        paths, check, timed = fixture()
        reference = "\n".join(map(json.dumps, paths))
        other, encoded = stress_board()
        second = "\n".join(map(json.dumps, other))

        def simulate(name, stdin):
            if stdin == check:
                return reference
            if stdin == f"0 {encoded}\n":
                return second
            self.assertEqual(stdin, timed)
            order.append(name)
            return f"7750000 0 {len(order)}"

        with contextlib.redirect_stdout(io.StringIO()):
            times = measure(simulate)
        self.assertEqual(
            set(times),
            {
                "rust",
                "forge",
                "rattle",
                "zig",
                "wave",
                "bidir",
                "zig_fast",
                "wave_fast",
                "bidir_fast",
                "asm",
                "cpp",
                "cpp_pgo",
                "asm_simd",
                "cpp_bits",
                "zig_vec",
                "zig_vec_fast",
            },
        )
        for lane in LANES:
            self.assertEqual(len(times[lane]), ROUNDS)
            self.assertGreater(min(times[lane]), WARMUPS * len(LANES))
            positions = [(i - 1) % len(LANES) for i in times[lane]]
            self.assertCountEqual(positions, range(len(LANES)))
        pairs = [
            (order[i - 1], order[i])
            for i in range(WARMUPS * len(LANES), len(order))
            if i % len(LANES)
        ]
        self.assertCountEqual(pairs, [(a, b) for a in LANES for b in LANES if a != b])

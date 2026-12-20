import json
import unittest
from pathlib import Path

from eval import parse_compiler


class OriginalOutput(unittest.TestCase):
    def setUp(self):
        self.expected = json.loads(
            Path("results.js")
            .read_text()
            .removeprefix("const race = ")
            .strip()
            .removesuffix(";")
        )
        self.rows = [f"{u} {p}" for u, p in self.expected["trace"]]
        self.rows += [
            "path " + json.dumps(self.expected["path"]),
            "7750000 0 123456789",
        ]

    def test_measurement(self):
        self.assertEqual(parse_compiler("\n".join(self.rows), self.expected), 123456789)

    def test_rejects_divergence(self):
        for pos, wrong in [
            (1, "6 6"),
            (-2, "path [5, 93]"),
            (-1, "7750001 0 123"),
            (-1, "7750000 0 1000000000"),
        ]:
            with self.subTest(value=wrong):
                rows = self.rows.copy()
                rows[pos] = wrong
                with self.assertRaises(ValueError):
                    parse_compiler("\n".join(rows), self.expected)

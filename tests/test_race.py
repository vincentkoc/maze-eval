import copy
import hashlib
import json
import unittest
from pathlib import Path

from bench import publish
from eval import LANES, ROUNDS


class Race(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_data = json.loads(
            Path("results.js")
            .read_text()
            .removeprefix("const race = ")
            .strip()
            .removesuffix(";")
        )
        cls.cells = Path("maze.txt").read_text().split()
        offsets = {"N": -11, "E": 1, "S": 11, "W": -1}
        cls.grid = [[u + offsets[d] for d in row] for u, row in enumerate(cls.cells)]

    def test_source_graph_and_order(self):
        # SHA-256 of the upstream MAZE block with no trailing newline.
        rows = ["99 5 93 250000"]
        rows += [" ".join(map(str, [len(row), *row])) for row in self.grid]
        digest = hashlib.sha256("\n".join(rows).encode()).hexdigest()
        self.assertEqual(
            digest, "64f046755daf23c2fd2af6c999ff257ad83fd324bce70b0419e44e8219e6ae30"
        )
        self.assertEqual(self.run_data["maze"], self.cells)

    def test_full_route_and_discovery(self):
        for start, goal, key in [(5, 93, "trace"), (93, 5, "reverse")]:
            parents = {start: start}
            layer = [start]
            trace = [[start, start]]
            while goal not in parents:
                following = []
                for u in layer:
                    for v in self.grid[u]:
                        if v not in parents:
                            parents[v] = u
                            following.append(v)
                            trace.append([v, u])
                self.assertTrue(following)
                layer = following
            if key == "trace":
                trace = trace[: trace.index([goal, parents[goal]]) + 1]
                route = [goal]
                while route[-1] != start:
                    route.append(parents[route[-1]])
                self.assertEqual(self.run_data["path"], route[::-1])
                self.assertEqual((len(route) - 1, len(trace)), (30, 98))
            else:
                self.assertEqual(layer, [5, 27])
            self.assertEqual(self.run_data[key], trace)

    def test_samples(self):
        samples = self.run_data["samples_ns"]
        self.assertEqual(set(samples), set(LANES))
        for times in samples.values():
            self.assertEqual(len(times), ROUNDS)
            self.assertTrue(all(type(t) is int and t > 0 for t in times))

    def test_incomplete_race_cannot_replace_the_board(self):
        for missing in LANES:
            record = copy.deepcopy(self.run_data)
            del record["samples_ns"][missing]
            with self.assertRaises(ValueError):
                publish(record)

    def test_stale_sources(self):
        for key in ("asm_source_sha256", "fifo_source_sha256", "source_sha256"):
            self.assertRegex(self.run_data["machine"][key], r"^[0-9a-f]{64}$")
            record = copy.deepcopy(self.run_data)
            record["machine"][key] = "stale"
            with self.assertRaises(ValueError):
                publish(record)

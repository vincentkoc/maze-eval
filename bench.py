"""Run the native race and publish the raw samples and replay data together."""

import argparse
import hashlib
import json
import platform
import statistics
import subprocess
import sys
from pathlib import Path


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def cpu_model():
    if platform.system() == "Darwin":
        return output("sysctl", "-n", "machdep.cpu.brand_string")
    if platform.system() == "Linux":
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.machine()


def publish(record):
    from eval import ASM, BATCH, LANES, ROUNDS, WARMUPS, race_source, source_digest

    samples = record["samples_ns"]
    if (
        set(samples) != set(LANES)
        or record["solves_per_batch"] != BATCH
        or record["warmups"] != WARMUPS
        or record["machine"].get("source_sha256") != source_digest()
        or record["machine"].get("asm_source_sha256")
        != hashlib.sha256(ASM.read_bytes()).hexdigest()
        or record["machine"]["fifo_source_sha256"]
        != hashlib.sha256(race_source("rust")).hexdigest()
    ):
        raise ValueError("result does not match the complete race")
    for lane in LANES:
        values = samples[lane]
        if len(values) != ROUNDS or not all(type(v) is int and v > 0 for v in values):
            raise ValueError(f"invalid sample set for {lane}")
        print(f"{lane:8} {statistics.median(values) / 1e6:8.3f} ms")

    # The player's drawing comes from the verified board and search traces.
    # Replace all metadata and samples as one unit so no older score survives.
    target = Path("results.js")
    previous = json.loads(
        target.read_text().removeprefix("const race = ").strip().removesuffix(";")
    )
    if previous["maze"] != Path("maze.txt").read_text().split():
        raise ValueError("board has changed")
    data = {key: previous[key] for key in ("maze", "trace", "reverse", "path")}
    for key in (
        "machine",
        "samples_ns",
        "solves_per_batch",
        "warmups",
        "run",
        "commit",
    ):
        if key in record:
            data[key] = record[key]
    Path("build").mkdir(exist_ok=True)
    temp = Path("build/results.js")
    temp.write_text("const race = " + json.dumps(data, separators=(",", ":")) + ";\n")
    temp.replace(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--record", type=Path, help="Import a complete MAZE_RESULT JSON object"
    )
    args = parser.parse_args()
    if args.record:
        publish(json.loads(args.record.read_text()))
    else:
        result = output(sys.executable, "eval.py")
        rows = [
            line.removeprefix("MAZE_RESULT=")
            for line in result.splitlines()
            if line.startswith("MAZE_RESULT=")
        ]
        if len(rows) != 1:
            raise ValueError("expected one complete native measurement")
        publish(json.loads(rows[0]))

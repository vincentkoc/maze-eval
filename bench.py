"""Run the native race and publish the raw samples and replay data together."""

import json
import os
import platform
import statistics
import subprocess
from pathlib import Path

LANES = ("rust", "zig", "wave")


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


def main():
    platform_info = {
        "cpu": cpu_model(),
        "os": platform.system(),
        "arch": platform.machine(),
        "rust": output(os.environ.get("RUSTC", "rustc"), "--version"),
        "zig": output(os.environ.get("ZIG", "zig"), "version"),
    }
    first, *raw = output("./build/race").splitlines()
    data = json.loads(first)
    data["maze"] = Path("maze.txt").read_text().split()
    data["machine"] = platform_info
    samples = {name: [] for name in LANES}
    for line in raw:
        name, value = line.split()
        samples[name].append(int(value))
    for name, timings in samples.items():
        if len(timings) != 12 or min(timings) <= 0:
            raise ValueError(f"invalid sample set for {name}")
        print(f"{name:5} {statistics.median(timings) / 1e6:8.3f} ms")
    data["samples_ns"] = samples
    js = "const race = " + json.dumps(data, separators=(",", ":")) + ";\n"
    Path("build/results.js").write_text(js)
    Path("build/results.js").replace("results.js")


if __name__ == "__main__":
    main()

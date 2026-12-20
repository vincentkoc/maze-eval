"""Native Linux comparison. Run on a disposable x86-64 host with Docker."""

import hashlib
import json
import os
import platform
import statistics
import subprocess
import tempfile
from pathlib import Path

from bench import cpu_model, output

FORGE = "0.2.3"
RATTLE = "3237c14-1"
TOOLCHAIN = "1.100.1"
TARGET = "x86_64-unknown-linux-musl"
LANES = ("rust", "forge", "rattle", "zig", "wave", "asm")
ASM = Path("src/fifo_x86_64.S")
BATCH = 250_000
ROUNDS = 12
WARMUPS = 2


def race_source(name):
    kernel = "native_entry" if name in ("zig", "wave", "asm") else "fifo"
    return (
        Path("src/race.rs").read_bytes() + b"\n" + Path(f"src/{kernel}.rs").read_bytes()
    )


def fixture():
    offsets = {"N": -11, "E": 1, "S": 11, "W": -1}
    grid = [
        [u + offsets[c] for c in row]
        for u, row in enumerate(Path("maze.txt").read_text().split())
    ]
    if len(grid) != 99:
        raise ValueError("expected 99 cells")
    padded = []
    for u, row in enumerate(grid):
        if len(row) > 4 or any(v < 0 or v >= 99 or u not in grid[v] for v in row):
            raise ValueError(f"invalid adjacency at cell {u}")
        padded.extend(row + [255] * (4 - len(row)))
    # Independent BFS with the input's neighbor order. Build all paths once.
    paths = []
    for start in range(99):
        routes = [[] for _ in grid]
        routes[start] = [start]
        queue = [start]
        for u in queue:
            for v in grid[u]:
                if not routes[v]:
                    routes[v] = routes[u] + [v]
                    queue.append(v)
        paths.extend(routes)
    path = paths[5 * 99 + 93]
    if len(path) != 31:
        raise ValueError("expected the original 30-move route")
    board = " ".join(map(str, padded))
    check = f"0 {board}\n"
    timed = f"{BATCH} {board} 5 93 {len(path)} " + " ".join(map(str, path)) + "\n"
    return paths, check, timed


def run(*args, **kwargs):
    subprocess.run(args, check=True, timeout=120, **kwargs)


def verify_digest(file, digest):
    with file.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != digest:
        raise ValueError(f"unexpected digest for {file.name}")


def fetch(url, file, digest):
    run(
        "curl",
        "--proto",
        "=https",
        "--proto-redir",
        "=https",
        "-fsSL",
        "--max-time",
        "100",
        url,
        "-o",
        file,
    )
    verify_digest(file, digest)


def sandbox(cpu, mounts, *args, stdin=""):
    cmd = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit=64",
        "--user",
        f"{os.getuid()}:{os.getgid()}",
        "--cpuset-cpus",
        str(cpu),
        "--tmpfs",
        "/tmp:size=128m",
        "--workdir",
        "/",
    ]
    for spec in mounts:
        cmd.extend(["--volume", spec])
    return subprocess.check_output(
        [*cmd, "ubuntu:24.04", *args], input=stdin, text=True, timeout=120
    )


def build(d, cpu):
    src = d / "race.rt"
    src.write_bytes(race_source("rust"))
    native_src = d / "native.rs"
    native_src.write_bytes(race_source("zig"))
    forge = d / "forge"
    forge.mkdir()
    fetch(
        f"https://github.com/0xtlt/forge/releases/download/v{FORGE}/forge-v{FORGE}-x86_64-unknown-linux-gnu.tar.gz",
        d / "forge.tar.gz",
        "6939a0acb84feeb51ce298de09a2f07b8b926da27bd9021d62ca0ac027f6b432",
    )
    run("tar", "-xzf", d / "forge.tar.gz", "-C", forge, "--no-same-owner")
    plugin = forge / "backend/librustc_codegen_forge.so"
    rustc = [
        "rustc",
        "+" + TOOLCHAIN,
        "--target",
        TARGET,
        "-C",
        "linker=rust-lld",
        "-C",
        "opt-level=3",
    ]
    run(*rustc, src, "-o", d / "rust")
    # Selecting the plugin directly avoids any silent Cargo fallback to LLVM.
    run(
        *rustc,
        f"-Zcodegen-backend={plugin}",
        src,
        "-o",
        d / "forge-bin",
        env={**os.environ, "RUSTC_BOOTSTRAP": "1", "FORGE_NO_LLVM_FALLBACK": "1"},
    )

    fetch(
        f"https://github.com/oh-meh/rattle-unofficial-build/releases/download/{RATTLE}/rattle-3237c14-x86_64-linux.tar.gz",
        d / "rattle.tar.gz",
        "4d1c2af7b9edb14b70ed5a2db8db6e2b75b8c9723425e0686201b0b14277f7ad",
    )
    run(
        "tar",
        "-xzf",
        d / "rattle.tar.gz",
        "-C",
        d,
        "--no-same-owner",
        "rattle/bin",
        "rattle/lib",
    )
    verify_digest(
        d / "rattle/bin/rattle",
        "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0",
    )
    crates = "core,os,access,heap,global,alloc,std"
    out = d / "out"
    out.mkdir()
    sandbox(
        cpu,
        [f"{d}/rattle:/rattle:ro", f"{src}:/main.rt:ro", f"{out}:/out:rw"],
        "/rattle/bin/rattle",
        "build",
        "--unproved",
        "-O3",
        "--crate-name",
        "race",
        "--output",
        "/out/rattle",
        "--library-crates",
        crates,
        *(f"{c}=/rattle/lib/{c}.rti" for c in crates.split(",")),
        "race=/main.rt,core,std",
    )
    if (out / "rattle").is_symlink() or not (out / "rattle").is_file():
        raise ValueError("expected a regular Rattle executable")
    run(
        "python-zig",
        "build-obj",
        "src/solvers.zig",
        "-O",
        "ReleaseSafe",
        "-target",
        "x86_64-linux-musl",
        "-mcpu=baseline",
        "-fPIC",
        "-fcompiler-rt",
        f"-femit-bin={d}/solvers.o",
    )
    run(
        "python-zig",
        "cc",
        "-target",
        "x86_64-linux-musl",
        "-c",
        "-fPIC",
        ASM,
        "-o",
        d / "asm.o",
    )
    for lane, obj, cfg in (
        ("zig", "solvers.o", []),
        ("wave", "solvers.o", ["--cfg", "wave"]),
        ("asm", "asm.o", ["--cfg", "asm_fifo"]),
    ):
        run(*rustc, native_src, *cfg, "-C", f"link-arg={d / obj}", "-o", d / lane)
    return {
        "rust": d / "rust",
        "forge": d / "forge-bin",
        "rattle": out / "rattle",
        "zig": d / "zig",
        "wave": d / "wave",
        "asm": d / "asm",
    }


def check_routes(name, stdout, expected):
    lines = stdout.splitlines()
    if len(lines) != len(expected):
        raise ValueError(f"{name} returned {len(lines)} routes")
    for i, (line, route) in enumerate(zip(lines, expected)):
        if json.loads(line) != route:
            raise ValueError(
                f"{name} returned the wrong route for {i // 99} -> {i % 99}"
            )


def parse_sample(stdout):
    total, seconds, nanos = map(int, stdout.split())
    ns = seconds * 10**9 + nanos
    if total != BATCH * 31 or seconds < 0 or not 0 <= nanos < 10**9 or ns <= 0:
        raise ValueError("invalid route total or elapsed time")
    return ns


def measure(execute):
    expected, check, timed = fixture()
    for name in LANES:
        check_routes(name, execute(name, check), expected)
        print(f"{name} passed all {len(expected)} routes", flush=True)
    samples = {name: [] for name in LANES}
    # Pair each rotation with its reverse. Every solver runs twice in each slot.
    for step in range(-WARMUPS, ROUNDS):
        shift = (step // 2) % len(LANES)
        order = LANES[shift:] + LANES[:shift]
        if step % 2:
            order = order[::-1]
        for name in order:
            ns = parse_sample(execute(name, timed))
            if step >= 0:
                samples[name].append(ns)
        print(f"Round {step + WARMUPS + 1}/{ROUNDS + WARMUPS} passed", flush=True)
    return samples


def main():
    if (
        platform.system() != "Linux"
        or platform.machine() != "x86_64"
        or "avx2" not in Path("/proc/cpuinfo").read_text().split()
    ):
        raise SystemExit("Requires native Linux x86-64 with AVX2")
    cpu = min(os.sched_getaffinity(0))
    details = {
        "cpu": cpu_model(),
        "core": cpu,
        "target": TARGET,
        "rustc": output("rustc", "+" + TOOLCHAIN, "--version"),
        "forge": FORGE,
        "rattle": RATTLE,
        "rattle_proofs": False,
        "zig": output("python-zig", "version"),
        "asm_source_sha256": hashlib.sha256(ASM.read_bytes()).hexdigest(),
        "fifo_source_sha256": hashlib.sha256(race_source("rust")).hexdigest(),
    }
    if details["zig"] != "0.15.2":
        raise ValueError("expected Zig 0.15.2")
    print(details, flush=True)
    with tempfile.TemporaryDirectory() as work:
        d = Path(work)
        binaries = build(d, cpu)

        def execute(name, stdin):
            return sandbox(cpu, [f"{binaries[name]}:/race:ro"], "/race", stdin=stdin)

        samples = measure(execute)
    for name, values in samples.items():
        print(f"{name} median {statistics.median(values) / 1e6:.3f} ms")
    print(
        "MAZE_RESULT="
        + json.dumps(
            {
                "machine": details,
                "solves_per_batch": BATCH,
                "warmups": WARMUPS,
                "samples_ns": samples,
            },
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    main()

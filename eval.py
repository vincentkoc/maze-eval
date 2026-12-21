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
CLANG = "clang++-18"
PROFDATA = "llvm-profdata-18"
# The object file controls the build mode, and the symbol selects the search.
NATIVE = {
    "zig": ("safe.o", "zig_fifo"),
    "wave": ("safe.o", "zig_wave"),
    "bidir": ("safe.o", "zig_bidir"),
    "zig_fast": ("fast.o", "zig_fifo"),
    "wave_fast": ("fast.o", "zig_wave"),
    "bidir_fast": ("fast.o", "zig_bidir"),
    "asm": ("asm.o", "asm_fifo"),
    "cpp": ("cpp.o", "cpp_fifo"),
    "cpp_pgo": ("pgo.o", "cpp_fifo"),
    "asm_simd": ("simd.o", "asm_simd"),
    "cpp_bits": ("branchless.o", "cpp_branchless"),
    "zig_vec": ("vec_safe.o", "zig_vector"),
    "zig_vec_fast": ("vec_fast.o", "zig_vector"),
}
LANES = ("rust", "rust_unchecked", "forge", "rattle", "rattle_checked", *NATIVE)
ASM = Path("src/fifo_x86_64.S")
BATCH = 250_000
ROUNDS = len(LANES)
WARMUPS = 2


def race_source(name):
    kernel = "native_entry" if name in NATIVE else "fifo"
    if name == "rust_unchecked":
        kernel = "fifo_unchecked"
    return (
        Path("src/race.rs").read_bytes() + b"\n" + Path(f"src/{kernel}.rs").read_bytes()
    )


def board(grid):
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
    return paths, " ".join(map(str, padded))


def stress_board():
    # Two components. Long corridors cross bit 63/64 in both directions.
    # An open section exercises all four neighbors and shortest-path ties.
    grid = [[] for _ in range(99)]
    for u in range(99):
        row, col = divmod(u, 11)
        if col < 10:
            grid[u].append(u + 1)
            grid[u + 1].append(u)
        if row < 8 and row != 2 and (row < 2 or col == (10 if row % 2 == 0 else 0)):
            grid[u].append(u + 11)
            grid[u + 11].append(u)
    return board(grid)


def fixture():
    offsets = {"N": -11, "E": 1, "S": 11, "W": -1}
    grid = [
        [u + offsets[c] for c in row]
        for u, row in enumerate(Path("maze.txt").read_text().split())
    ]
    paths, encoded = board(grid)
    path = paths[5 * 99 + 93]
    if len(path) != 31:
        raise ValueError("expected the original 30-move route")
    check = f"0 {encoded}\n"
    timed = f"{BATCH} {encoded} 5 93 {len(path)} " + " ".join(map(str, path)) + "\n"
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


def build_cpp(d):
    flags = [
        CLANG,
        "-std=c++20",
        "-O3",
        "-fPIC",
        "-fno-exceptions",
        "-fno-rtti",
    ]
    run(*flags, "src/branchless.cpp", "-c", "-o", d / "branchless.o")
    flags.append("src/fifo.cpp")
    run(*flags, "-c", "-o", d / "cpp.o")
    run(*flags, "-fprofile-instr-generate", "src/train.cpp", "-o", d / "train")

    # Use every pair once, including identity paths. Keep the
    # instrumented executable and its profile out of the timed processes.
    expected, check, _ = fixture()
    raw, profile = d / "train.profraw", d / "train.profdata"
    routes = subprocess.check_output(
        [d / "train"],
        input=bytes(map(int, check.split()[1:])),
        env={**os.environ, "LLVM_PROFILE_FILE": str(raw)},
        timeout=30,
    )
    if routes != b"".join(bytes([len(path), *path]) for path in expected):
        raise ValueError("C++ training routes do not match the oracle")
    run(PROFDATA, "merge", raw, "-o", profile)
    run(
        *flags,
        f"-fprofile-instr-use={profile}",
        "-Werror=profile-instr-out-of-date",
        "-Werror=profile-instr-unprofiled",
        "-c",
        "-o",
        d / "pgo.o",
    )


def source_digest():
    files = (
        "eval.py",
        "src/race.rs",
        "src/fifo.rs",
        "src/fifo_unchecked.rs",
        "src/native_entry.rs",
        "src/fifo_x86_64.S",
        "src/simd_x86_64.S",
        "src/branchless.cpp",
        "src/vector.zig",
        "src/solvers.zig",
        "src/fifo.cpp",
        "src/train.cpp",
        "maze.txt",
    )
    return hashlib.sha256(b"\0".join(Path(f).read_bytes() for f in files)).hexdigest()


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
    unchecked = d / "unchecked.rs"
    unchecked.write_bytes(race_source("rust_unchecked"))
    binaries = {
        "rust": d / "rust",
        "rust_unchecked": d / "rust_unchecked",
        "forge": d / "forge-bin",
    }
    run(*rustc, src, "-o", binaries["rust"])
    run(*rustc, unchecked, "-o", binaries["rust_unchecked"])
    # Selecting the plugin directly avoids any silent Cargo fallback to LLVM.
    run(
        *rustc,
        f"-Zcodegen-backend={plugin}",
        src,
        "-o",
        binaries["forge"],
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
    # Rattle selects the dialect by filename. Feed both identical source
    # bytes and leave proofs off in both, changing only indexing semantics.
    for name, ext in (("rattle", "rt"), ("rattle_checked", "rs")):
        sandbox(
            cpu,
            [f"{d}/rattle:/rattle:ro", f"{src}:/main.{ext}:ro", f"{out}:/out:rw"],
            "/rattle/bin/rattle",
            "build",
            "--unproved",
            "-O3",
            "--crate-name",
            "race",
            "--output",
            f"/out/{name}",
            "--library-crates",
            crates,
            *(f"{c}=/rattle/lib/{c}.rti" for c in crates.split(",")),
            f"race=/main.{ext},core,std",
        )
        if (out / name).is_symlink() or not (out / name).is_file():
            raise ValueError("expected a regular Rattle executable")
        binaries[name] = out / name
    build_cpp(d)
    for mode, obj, source, cpu_features in (
        ("ReleaseSafe", "safe.o", "solvers.zig", "baseline"),
        ("ReleaseFast", "fast.o", "solvers.zig", "baseline"),
        ("ReleaseSafe", "vec_safe.o", "vector.zig", "baseline+avx2"),
        ("ReleaseFast", "vec_fast.o", "vector.zig", "baseline+avx2"),
    ):
        run(
            "python-zig",
            "build-obj",
            f"src/{source}",
            "-O",
            mode,
            "-target",
            "x86_64-linux-musl",
            f"-mcpu={cpu_features}",
            "-fPIC",
            "-fcompiler-rt",
            f"-femit-bin={d / obj}",
        )
    for source, obj in ((ASM, "asm.o"), ("src/simd_x86_64.S", "simd.o")):
        run(
            "python-zig",
            "cc",
            "-target",
            "x86_64-linux-musl",
            "-c",
            "-fPIC",
            source,
            "-o",
            d / obj,
        )
    for lane, (obj, symbol) in NATIVE.items():
        run(
            *rustc,
            native_src,
            "--cfg",
            symbol,
            "-C",
            f"link-arg={d / obj}",
            "-o",
            d / lane,
        )
        binaries[lane] = d / lane
    return binaries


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
    other, encoded = stress_board()
    for name in LANES:
        check_routes(name, execute(name, check), expected)
        check_routes(name, execute(name, f"0 {encoded}\n"), other)
        print(
            f"{name} passed all {len(expected)} routes on each of two boards",
            flush=True,
        )
    samples = {name: [] for name in LANES}
    # Balanced Latin square. Every entry occupies each slot once and
    # immediately follows each other entry once across the measured rounds.
    offsets = [i // 2 if i % 2 == 0 else -(i + 1) // 2 for i in range(len(LANES))]
    for step in range(-WARMUPS, ROUNDS):
        order = [LANES[(step + offset) % len(LANES)] for offset in offsets]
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
        "clang": output(CLANG, "--version").splitlines()[0],
        "source_sha256": source_digest(),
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

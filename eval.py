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

SOURCE_REF = "7fef319f7d9d82693632bd0fcb27a8f12253281c"
SOURCE_DIGEST = "9145076f7a8d98137e8a554e821a25d9154a850b2292728da104ae4caae7ea94"
FORGE = "0.2.3"
RATTLE = "3237c14-1"
TOOLCHAIN = "1.100.1"
TARGET = "x86_64-unknown-linux-musl"
COMPILERS = ("rustc", "forge", "rattle")
FIXED = ("rust", "zig", "wave")
LANES = COMPILERS + FIXED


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


def extract(script):
    # Read the pinned upstream fixture as data. Never run its shell commands.
    source = (
        script.split("<<'RATTLE_SOURCE'\n", 1)[1].split("\nRATTLE_SOURCE\n", 1)[0]
        + "\n"
    )
    graph = script.split("<<'MAZE'\n", 1)[1].split("\nMAZE\n", 1)[0] + "\n"
    offsets = {"N": -11, "E": 1, "S": 11, "W": -1}
    rows = ["99 5 93 250000"]
    for cell, dirs in enumerate(Path("maze.txt").read_text().split()):
        rows.append(" ".join(map(str, [len(dirs), *(cell + offsets[d] for d in dirs)])))
    if graph != "\n".join(rows) + "\n":
        raise ValueError("maze or neighbor order differs from the source")
    return source, graph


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
    script = d / "race.sh"
    fetch(
        f"https://raw.githubusercontent.com/bebuu-998/rust-vs-rattle-bfs/{SOURCE_REF}/race.sh",
        script,
        SOURCE_DIGEST,
    )
    source, graph = extract(script.read_text())
    src = d / "race.rt"
    src.write_text(source)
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
    run(*rustc, src, "-o", d / "rustc")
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
        "-mcpu=native",
        "-fno-compiler-rt",
        f"-femit-bin={d}/solvers.o",
    )
    run(
        *rustc,
        "--edition=2024",
        "-C",
        "target-cpu=native",
        "src/main.rs",
        "-C",
        f"link-arg={d}/solvers.o",
        "-o",
        d / "fixed",
    )
    return graph


def parse_compiler(stdout, expected):
    rows = stdout.strip().splitlines()
    trace = [list(map(int, line.split())) for line in rows[:-2]]
    path = json.loads(rows[-2].removeprefix("path "))
    total, seconds, nanos = map(int, rows[-1].split())
    if trace != expected["trace"] or path != expected["path"] or total != 7_750_000:
        raise ValueError("solver disagrees on traversal, route or aggregate length")
    if seconds < 0 or not 0 <= nanos < 10**9:
        raise ValueError("invalid elapsed time")
    return seconds * 10**9 + nanos


def measure(d, cpu, graph):
    expected = json.loads(
        Path("results.js")
        .read_text()
        .removeprefix("const race = ")
        .strip()
        .removesuffix(";")
    )
    binaries = {
        "rustc": d / "rustc",
        "forge": d / "forge-bin",
        "rattle": d / "out/rattle",
    }
    fixed = [f"{d}/fixed:/race:ro", f"{Path('maze.txt').resolve()}:/maze.txt:ro"]
    sandbox(cpu, fixed, "/race", "--check")
    samples = {name: [] for name in LANES}
    # Two warmups, then each solver occupies every position twice.
    for step in range(-2, 12):
        shift = step % len(LANES)
        order = LANES[shift:] + LANES[:shift]
        for name in order:
            if name in COMPILERS:
                stdout = sandbox(
                    cpu, [f"{binaries[name]}:/race:ro"], "/race", stdin=graph
                )
                ns = parse_compiler(stdout, expected)
            else:
                trace, row = sandbox(cpu, fixed, "/race", "--sample", name).splitlines()
                observed, ns = row.split()
                ns = int(ns)
                data = json.loads(trace)
                if observed != name or any(
                    data[k] != expected[k] for k in ("path", "trace", "reverse")
                ):
                    raise ValueError(f"{name} traversal mismatch")
            if ns <= 0:
                raise ValueError(f"{name} returned an invalid timing")
            if step >= 0:
                samples[name].append(ns)
        print(f"Round {step + 3}/14 passed", flush=True)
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
        "source": SOURCE_REF,
    }
    if details["zig"] != "0.15.2":
        raise ValueError("expected Zig 0.15.2")
    print(details, flush=True)
    with tempfile.TemporaryDirectory() as work:
        d = Path(work)
        graph = build(d, cpu)
        samples = measure(d, cpu, graph)
    for name, values in samples.items():
        print(f"{name} median {statistics.median(values) / 1e6:.3f} ms")
    print(
        "MAZE_RESULT="
        + json.dumps({"machine": details, "samples_ns": samples}, separators=(",", ":"))
    )


if __name__ == "__main__":
    main()

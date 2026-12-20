# maze-eval

**Rust, Forge, Rattle, Zig and hand-written x86-64 assembly** race through the same 99 cells on one Linux CPU. Five solvers use a FIFO queue. A sixth, Zig Wave, searches backward with a 128-bit set.

[![Six BFS solvers on the same maze, with a shared clock](media/replay.gif)](media/local.mp4)

[Watch the race in 1080p60](media/local.mp4) · [Repository](https://github.com/vincentkoc/maze-eval) · [Benchmark source](https://github.com/bebuu-998/rust-vs-rattle-bfs/blob/7fef319f7d9d82693632bd0fcb27a8f12253281c/race.sh) · [Original X post](https://x.com/zeroxtlt/status/2134586321960153351)

## Who won?

**Rattle won in 67.9 ms per 250,000 solves** on an AMD EPYC 7763. Assembly finished fifth at 82.7 ms. Its range overlapped both Rust and Forge. All six solvers returned the expected path for every one of the 9,801 start and exit combinations.

| Entry | Version or target | Search | Median per batch | Range across 12 batches |
| --- | --- | --- | ---: | ---: |
| Rattle | 3237c14-1 | FIFO | **67.9 ms** | 67.4–70.9 ms |
| Zig Wave | 0.15.2 | Reverse bitset | 76.9 ms | 75.9–78.9 ms |
| Forge | 0.2.3 | FIFO | 81.3 ms | 79.9–84.3 ms |
| Rust | 1.100.1 | FIFO | 82.0 ms | 81.2–85.6 ms |
| [Assembly](src/fifo_x86_64.S) | x86-64 | FIFO | 82.7 ms | 77.4–92.3 ms |
| Zig | 0.15.2 | FIFO | 88.3 ms | 84.3–90.7 ms |

All 72 [raw samples](results.js) come from [one native Linux run](https://github.com/vincentkoc/maze-eval/actions/runs/50636088571) at [2a8fa5e](https://github.com/vincentkoc/maze-eval/tree/2a8fa5e002fb0823b080b11a96e97ffc784d07c6). This measures one repeated route on a hosted runner. Close finishes can change across runs.

## What the clock measures

Each program reads the same maze and neighbor order. The runner pins all six programs to one logical CPU and runs them one at a time. After two warmups per solver, it rotates and reverses the order across twelve measured batches. Each solver runs twice in every position. The movie shows the six medians on a common timeline.

- **Rust, Forge and Rattle** compile identical bytes from the [timer](src/race.rs) and [FIFO solver](src/fifo.rs). Forge is a Rust compiler backend. We select it directly. The [unofficial Rattle build](https://github.com/oh-meh/rattle-unofficial-build/releases/tag/3237c14-1) runs with proofs off. All three use optimization level 3.
- **Zig** implements the same fixed queue in [ReleaseSafe](src/solvers.zig). Both Zig entries and assembly use the Rust timer through [the same C ABI](src/native_entry.rs). The clock includes that call.
- **[Assembly](src/fifo_x86_64.S)** uses a stack queue and visits each cell’s neighbors in input order. The caller validates the graph and endpoints. The x86-64 loop has no array bounds checks. We assemble the instructions with `zig cc`.
- **Zig Wave** starts at the exit and expands a bitset one layer at a time. It then walks forward, choosing the first neighbor one step closer to the exit. That preserves FIFO tie order. Its result includes an algorithm change.

The timer includes clearing the output, searching, rebuilding the path and checking all 31 cells on every solve. Parsing, building direction masks, container startup, compilation and drawing happen outside the timer.

## Watch or reproduce it

Open `index.html` from a local copy. The race starts with all six entries visible. Scrub the timeline, click to pause, or use Space and the arrow keys. Expand **Scores and route** for the 30 moves from cell 5 to cell 93. The animation illustrates the BFS layers at the measured speed ratios.

The [X replay](media/reference.mp4) reconstructs [@zeroxtlt’s clip](https://x.com/zeroxtlt/status/2134586321960153351) with its own on-screen scores and labels, including the upcoming Forge 0.3.0. The maze comes from [bebuu-998’s original race](https://github.com/bebuu-998/rust-vs-rattle-bfs). The original uses dynamic allocation. Our version uses fixed buffers.

To measure all six, use a disposable native x86-64 Linux machine with AVX2, Docker, Python 3.11+, rustup, Make, curl and tar. The [workflow](.github/workflows/eval.yml) pins the tools and [the runner](eval.py) checks the Forge and Rattle downloads. Run inside a Python virtual environment.

```sh
rustup toolchain install 1.100.1 --profile minimal --target x86_64-unknown-linux-musl
python3 -m pip install ziglang==0.15.2
docker pull ubuntu:24.04
make bench
```

Reload the player to see your run. The scoreboard updates only after all six programs pass. For a local correctness check with Rust and Zig, run `make check ZIG=python-zig`.

To export both 12.5-second videos, install FFmpeg with libx264 and ffprobe, then run the following.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 tests/player.py
make video
```

[@vincent_koc](https://x.com/vincent_koc)

# maze-eval

**Rust, Forge, Rattle and Zig, side by side.** Five solvers race through the same 99 cells on one Linux CPU. The fifth entry, Zig Wave, trades the queue for a 128-bit set.

[![Five BFS solvers on the same maze, with a shared clock](media/replay.gif)](media/local.mp4)

[Watch the race in 1080p60](media/local.mp4) · [Repository](https://github.com/vincentkoc/maze-eval) · [Benchmark source](https://github.com/bebuu-998/rust-vs-rattle-bfs/blob/7fef319f7d9d82693632bd0fcb27a8f12253281c/race.sh) · [Original X post](https://x.com/zeroxtlt/status/2134586321960153351)

## Who won?

**Rattle took 68.9 ms for 250,000 solves** on an AMD EPYC 7763. Zig Wave came second. All five entries passed every one of the 9,801 start and exit combinations.

| Entry | Version | Search | Median per batch | Range across 12 batches |
| --- | --- | --- | ---: | ---: |
| Rattle | 3237c14-1 | FIFO | **68.9 ms** | 67.7–73.2 ms |
| Zig Wave | 0.15.2 | Reverse bitset | 77.5 ms | 76.3–82.5 ms |
| Forge | 0.2.3 | FIFO | 82.4 ms | 80.9–88.5 ms |
| Rust | 1.100.1 | FIFO | 87.5 ms | 85.4–125.2 ms |
| Zig | 0.15.2 | FIFO | 88.6 ms | 85.8–90.2 ms |

All 60 samples come from [one native x86-64 Linux run](https://github.com/vincentkoc/maze-eval/actions/runs/50629637374) at [`3cd9257`](https://github.com/vincentkoc/maze-eval/tree/3cd9257acd7d5f9225604874467aefdfbe0f36c5). [Raw samples and route](results.js) include the slowest Rust batch. This is one small, repeated input on a hosted runner. Treat close finishes accordingly.

## What the clock measures

Each program reads the same maze and neighbor order. The runner pins all five to one logical CPU and runs one at a time, rotating and reversing the order. Each gets two warmups and twelve measured batches. The movie shows the five medians on a common timeline.

- **Rust, Forge and Rattle** compile identical bytes from the [timer](src/race.rs) and [FIFO solver](src/fifo.rs). Forge is a Rust compiler backend. We select it directly. The [unofficial Rattle build](https://github.com/oh-meh/rattle-unofficial-build/releases/tag/3237c14-1) runs with proofs off. All three use optimization level 3.
- **Zig** implements the same fixed queue in [ReleaseSafe](src/solvers.zig). Both Zig entries use the Rust timer and [a small C ABI bridge](src/zig_entry.rs). That call is included in the timing.
- **Zig Wave** starts at the exit and expands a bitset one layer at a time. It then walks forward, choosing the first neighbor one step closer to the exit. That preserves FIFO tie order. Its result includes an algorithm change.

The timer includes clearing the output, searching, rebuilding the path and checking all 31 cells on every solve. Parsing, building direction masks, container startup, compilation and drawing happen outside the timer.

## Watch or reproduce it

Open `index.html` from a local copy. The race starts with all five entries visible. Scrub the timeline, click to pause, or use Space and the arrow keys. Expand **Scores and route** for the 30 moves from cell 5 to cell 93. The animation illustrates the BFS layers at the measured speed ratios.

The [X replay](media/reference.mp4) reconstructs [@zeroxtlt’s clip](https://x.com/zeroxtlt/status/2134586321960153351) with its own on-screen scores and labels, including the upcoming Forge 0.3.0. The maze comes from [bebuu-998’s original race](https://github.com/bebuu-998/rust-vs-rattle-bfs). The original uses dynamic allocation. Our version uses fixed buffers.

To measure all five, use a disposable native x86-64 Linux machine with AVX2, Docker, Python 3.11+, rustup, Make, curl and tar. The [workflow](.github/workflows/eval.yml) pins the tools and [the runner](eval.py) checks the Forge and Rattle downloads. Run inside a Python virtual environment.

```sh
rustup toolchain install 1.100.1 --profile minimal --target x86_64-unknown-linux-musl
python3 -m pip install ziglang==0.15.2
docker pull ubuntu:24.04
make bench
```

Reload the player to see your run. The scoreboard updates only after all five programs pass. For a local correctness check with Rust and Zig, run `make check ZIG=python-zig`.

To export both 12.5-second videos, install FFmpeg with libx264 and ffprobe, then run the following.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 tests/player.py
make video
```

[@vincent_koc](https://x.com/vincent_koc)

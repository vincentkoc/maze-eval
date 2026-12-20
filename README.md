# maze-eval

**Five languages, sixteen builds, one 99-cell maze.** Each language gets one spot in the race. The slowest finalist is on the left and the fastest on the right.

[![Five language winners solving the same maze, slowest to fastest](media/replay.gif)](media/local.mp4)

[Watch the race in 1080p60](media/local.mp4) · [Results image](media/results.png) · [Repository](https://github.com/vincentkoc/maze-eval) · [Benchmark source](https://github.com/bebuu-998/rust-vs-rattle-bfs/blob/7fef319f7d9d82693632bd0fcb27a8f12253281c/race.sh) · [Original X post](https://x.com/zeroxtlt/status/2134586321960153351)

## Who won?

**Rattle led at 32.03 ms per 250,000 solves.** Bidirectional Zig finished 0.71 ms behind, with overlapping batch times. Rattle was faster in 14 of the 16 rounds.

Among the three new searches, SIMD assembly took 42.41 ms, vectorized Zig took 48.37 ms in ReleaseFast and branchless C++ took 56.28 ms. Each language already had a faster build on this machine.

| Language | Winning build | Search | Median | Range over 16 batches |
| --- | --- | --- | ---: | ---: |
| Rust | rustc 1.100.1 | FIFO | 44.6 ms | 43.7–47.7 ms |
| C++ | Clang 18 + PGO | FIFO | 39.5 ms | 39.1–41.4 ms |
| ASM | x86-64 | FIFO | 34.2 ms | 33.5–36.3 ms |
| Zig | 0.15.2 ReleaseFast | Bidirectional BFS | 32.7 ms | 32.1–44.8 ms |
| Rattle | 3237c14-1 | FIFO | 32.0 ms | 31.6–33.2 ms |

All [256 raw timings](results.js) come from [one Linux run](https://github.com/vincentkoc/maze-eval/actions/runs/50642575597) on a single logical CPU of an AMD EPYC 9V45 at [revision 7619eff](https://github.com/vincentkoc/maze-eval/tree/7619eff5383c6bf17d0c3734cd484d006f15ebab). The [player](src/replay.js) takes each build’s median over sixteen batches, picks the lowest median per language and sorts the five winners before rounding. These results describe one repeated route. The algorithms, safety checks and number of builds per language vary.

## What competed?

- **C++** ran the [same FIFO solver](src/fifo.cpp) in two Clang 18.1.3 builds at `-O3`, one with [profile-guided optimization](https://clang.llvm.org/docs/UsersManual.html#profile-guided-optimization) and one without. [Training](src/train.cpp) used every endpoint pair once, outside the timed run. A third build uses [branchless bitset BFS](src/branchless.cpp). It expands all four directions with shifts and masks. A four-bit mask selects the first valid neighbor during reconstruction. The loops still test when to stop.
- **Rust** ran [one FIFO solver](src/fifo.rs) with rustc 1.100.1 using LLVM and [Forge 0.2.3](https://github.com/0xtlt/forge). They competed for the Rust spot.
- **Assembly** compared a [stack queue](src/fifo_x86_64.S) with a [128-bit SIMD search](src/simd_x86_64.S). The latter fits all 99 cells in an XMM register. Each step moves bits across the two 64-bit halves and masks out walls. The caller validates the input for both.
- **Zig 0.15.2** ran four searches in both ReleaseSafe and ReleaseFast. [FIFO](src/solvers.zig) expands from the entrance. The reverse search uses a 128-bit set and expands from the exit. Bidirectional BFS expands the smaller frontier and resolves ties in the original neighbor order. The [AVX2 search](src/vector.zig) expands horizontal and vertical moves in parallel using four 64-bit lanes.
- **[Rattle](https://github.com/anthropics/rattle)** compiled the same FIFO and timer source as Rust. The [community build](https://github.com/oh-meh/rattle-unofficial-build/releases/tag/3237c14-1) ran at `-O3` with proofs off.

## What the clock measures

Every solve starts a fresh search. The input includes a neighbor list and four direction masks. No solver saves a route or distance map between calls. The bitset searches expand from the exit, then trace the path forward in the original neighbor order.

Before timing, the [runner](eval.py) checks every build against an independent BFS for all 9,801 endpoint pairs on each of two boards. The second board adds unreachable exits, four-way junctions and a long corridor crossing the boundary between bits 63 and 64. Only the original maze is timed.

The runner pins every build to one logical CPU and runs them one at a time with two warmups each. Over sixteen measured rounds, each build occupies every position once and follows each other build once.

The [timer](src/race.rs) includes clearing the output, searching, rebuilding the route and checking all 31 cells on every solve. C++, Zig and assembly use the same [C ABI](src/native_entry.rs), including the cost of that call. Compilation, training, parsing, building direction masks, process startup and drawing happen outside the timer.

## Watch or reproduce it

Open `index.html` locally. Click to pause, scrub the timeline or use Space and the arrow keys. Expand **Scores and route** for the winning builds and all 30 moves from cell 5 to cell 93. The animation illustrates BFS layers at the measured speed ratios.

The [X replay](media/reference.mp4) reconstructs [@zeroxtlt’s clip](https://x.com/zeroxtlt/status/2134586321960153351) with its own on-screen scores and labels, including the upcoming Forge 0.3.0. The maze comes from [bebuu-998’s original race](https://github.com/bebuu-998/rust-vs-rattle-bfs). The original uses dynamic allocation. Our version uses fixed buffers.

To measure all sixteen builds, use a disposable x86-64 Linux host with AVX2, Docker, Python 3.11+, rustup, Make, curl, tar, Clang 18, LLVM 18 and the Clang profiling runtime. See the [workflow](.github/workflows/eval.yml) for the Ubuntu 24.04 packages. Run inside a Python virtual environment.

```sh
rustup toolchain install 1.100.1 --profile minimal --target x86_64-unknown-linux-musl
python3 -m pip install ziglang==0.15.2
docker pull ubuntu:24.04
make bench
```

Reload the player to see your run. The scoreboard updates only after all sixteen builds pass. For a local correctness check with Rust and Zig, run `make check ZIG=python-zig`.

To export both 12.5-second videos, the GIF and the results image, install FFmpeg with libx264 and ffprobe, then run the following.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 tests/player.py
make video
```

[@vincent_koc](https://x.com/vincent_koc)

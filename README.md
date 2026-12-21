# maze-eval

**Five languages, eighteen builds, one 99-cell maze.** Each language gets one spot in the race. The slowest finalist is on the left and the fastest on the right.

[![Five language winners solving the same maze, slowest to fastest](media/replay.gif)](media/local.mp4)

[Watch the race in 1080p60](media/local.mp4) · [Results image](media/results.png) · [Repository](https://github.com/vincentkoc/maze-eval) · [Benchmark source](https://github.com/bebuu-998/rust-vs-rattle-bfs/blob/7fef319f7d9d82693632bd0fcb27a8f12253281c/race.sh) · [Original X post](https://x.com/zeroxtlt/status/2134586321960153351)

## Who won?

**SIMD assembly won all 18 rounds.** At 51.65 ms per 250,000 solves, it took 21.7% less time than the fastest Zig build and 23.5% less than Rattle. Unchecked Rust won the Rust spot, just ahead of C++ on median time. Their batch times overlap.

| Language | Winning build | Search | Median | Range over 18 batches |
| --- | --- | --- | ---: | ---: |
| C++ | Clang 18 + PGO | FIFO | 77.76 ms | 77.02–79.81 ms |
| Rust | rustc 1.100.1 · unchecked | FIFO | 77.18 ms | 76.20–78.09 ms |
| Rattle | 3237c14-1 · unchecked | FIFO | 67.52 ms | 67.05–69.25 ms |
| Zig | 0.15.2 ReleaseFast | Reverse bitset BFS | 65.96 ms | 65.58–66.90 ms |
| ASM | x86-64 SIMD | Reverse bitset BFS | 51.65 ms | 51.21–52.81 ms |

All [324 raw timings](results.js) come from [one Linux run](https://github.com/vincentkoc/maze-eval/actions/runs/50702780457) on a single logical CPU of an AMD EPYC 7763 at [revision 332f6c0](https://github.com/vincentkoc/maze-eval/tree/332f6c014d1d551d37d8db5d21408b9e5b1bf972). The [player](src/replay.js) takes each build’s median over eighteen batches, picks the lowest median per language and sorts the five winners before rounding. The algorithms, safety checks and number of builds per language vary. The [previous race](https://github.com/vincentkoc/maze-eval/tree/6830acb2c43864ca2725f79c81aff6ff11b3ab77) ran on an EPYC 9V45 and had a different winner.

## How much did unchecked indexing help?

Both compilers ran the same FIFO search. Each solve starts with empty buffers, visits neighbors in the same order and checks the entire route against the expected answer.

| Compiler | Checked indexing | Unchecked indexing | Reduction in median time |
| --- | ---: | ---: | ---: |
| rustc 1.100.1 | 82.08 ms | 77.18 ms | 6.0% |
| Rattle 3237c14-1 | 73.49 ms | 67.52 ms | 8.1% |

**Rattle still beat unchecked Rust in all 18 rounds.** Even the checked Rattle build finished ahead of unchecked Rust on median time. Bounds checks alone don’t explain the gap.

Rust’s unchecked solver relies on the input parser to validate cell IDs. Marking cells before enqueueing limits the queue to 99 entries. Each parent points to an earlier discovery until the start, so the route also fits in 99 entries. The [capacity test](tests/test_eval.py) exercises a path through every cell with debug assertions enabled.

Rattle’s [Rust dialect](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/GUIDE.md#starting-without-proofs) checks indexing and overflow. Its [default dialect](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/GUIDE.md#operators-need-proofs) expects proofs for both. We disabled proofs in both builds. The Rattle comparison therefore changes more than indexing, and neither executable was formally verified.

## What competed?

- **C++** ran the [same FIFO solver](src/fifo.cpp) in two Clang 18.1.3 builds at `-O3`, one with [profile-guided optimization](https://clang.llvm.org/docs/UsersManual.html#profile-guided-optimization) and one without. [Training](src/train.cpp) used every endpoint pair once, outside the timed run. A third build uses [branchless bitset BFS](src/branchless.cpp). It expands all four directions with shifts and masks. A four-bit mask selects the first valid neighbor during reconstruction. The loops still test when to stop.
- **Rust** ran the [checked FIFO](src/fifo.rs) with rustc 1.100.1 using LLVM and [Forge 0.2.3](https://github.com/0xtlt/forge). The third build uses [unchecked indexing](src/fifo_unchecked.rs) with the same rustc and LLVM settings. All three compete for the Rust spot.
- **Assembly** compared a [stack queue](src/fifo_x86_64.S) with a [128-bit SIMD search](src/simd_x86_64.S). The latter fits all 99 cells in an XMM register. Each step moves bits across the two 64-bit halves and masks out walls. The caller validates the input for both.
- **Zig 0.15.2** ran four searches in both ReleaseSafe and ReleaseFast. [FIFO](src/solvers.zig) expands from the entrance. The reverse search uses a 128-bit set and expands from the exit. Bidirectional BFS expands the smaller frontier and resolves ties in the original neighbor order. The [AVX2 search](src/vector.zig) expands horizontal and vertical moves in parallel using four 64-bit lanes.
- **[Rattle](https://github.com/anthropics/rattle)** compiled the checked Rust source in two dialects. The [community build](https://github.com/oh-meh/rattle-unofficial-build/releases/tag/3237c14-1) took the source as a `.rt` file for the default dialect and a `.rs` file for the Rust dialect. Both ran at `-O3` with proofs off.

## What the clock measures

Every solve starts a fresh search. The input includes a neighbor list and four direction masks. No solver saves a route or distance map between calls. The bitset searches expand from the exit, then trace the path forward in the original neighbor order.

Before timing, the [runner](eval.py) checks every build against an independent BFS for all 9,801 endpoint pairs on each of two boards. The second board adds unreachable exits, four-way junctions and a long corridor crossing the boundary between bits 63 and 64. Only the original maze is timed.

The runner pins every build to one logical CPU and runs them one at a time with two warmups each. Over eighteen measured rounds, each build occupies every position once and follows each other build once.

The [timer](src/race.rs) includes clearing the output, searching, rebuilding the route and checking all 31 cells on every solve. C++, Zig and assembly use the same [C ABI](src/native_entry.rs), including the cost of that call. Compilation, training, parsing, building direction masks, process startup and drawing happen outside the timer.

## Watch or reproduce it

Open `index.html` locally. Click to pause, scrub the timeline or use Space and the arrow keys. Expand **Scores and route** for the winning builds, the checked and unchecked FIFO results and all 30 moves from cell 5 to cell 93. The animation illustrates BFS layers at the measured speed ratios.

The [X replay](media/reference.mp4) reconstructs [@zeroxtlt’s clip](https://x.com/zeroxtlt/status/2134586321960153351) with its own on-screen scores and labels, including the upcoming Forge 0.3.0. The maze comes from [bebuu-998’s original race](https://github.com/bebuu-998/rust-vs-rattle-bfs). The original uses dynamic allocation. Our version uses fixed buffers.

To measure all eighteen builds, use a disposable x86-64 Linux host with AVX2, Docker, Python 3.11+, rustup, Make, curl, tar, Clang 18, LLVM 18 and the Clang profiling runtime. See the [workflow](.github/workflows/eval.yml) for the Ubuntu 24.04 packages. Run inside a Python virtual environment.

```sh
rustup toolchain install 1.100.1 --profile minimal --target x86_64-unknown-linux-musl
python3 -m pip install ziglang==0.15.2
docker pull ubuntu:24.04
make bench
```

Reload the player to see your run. The scoreboard updates only after all eighteen builds pass. For a local correctness check with Rust and Zig, run `make check ZIG=python-zig`.

To export both 12.5-second videos, the GIF and the results image, install FFmpeg with libx264 and ffprobe, then run the following.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 tests/player.py
make video
```

[@vincent_koc](https://x.com/vincent_koc)

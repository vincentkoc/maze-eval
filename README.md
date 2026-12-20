# maze-eval

**Five languages, twelve builds, one 99-cell maze.** Each language gets one spot in the race. The slowest finalist is on the left and the fastest on the right.

[![C++, Rust, assembly, Zig and Rattle solving the same maze, slowest to fastest](media/replay.gif)](media/local.mp4)

[Watch the race in 1080p60](media/local.mp4) · [Results image](media/results.png) · [Repository](https://github.com/vincentkoc/maze-eval) · [Benchmark source](https://github.com/bebuu-998/rust-vs-rattle-bfs/blob/7fef319f7d9d82693632bd0fcb27a8f12253281c/race.sh) · [Original X post](https://x.com/zeroxtlt/status/2134586321960153351)

## Who won?

**Rattle took 56.6 ms for 250,000 solves.** Zig’s reverse bitset search came second at 58.9 ms. Their batch times overlapped. All twelve builds returned the expected path for each of the 9,801 start and exit pairs.

| Language | Winning build | Search | Median | Range over 12 batches |
| --- | --- | --- | ---: | ---: |
| C++ | Clang 18 | FIFO | 108.8 ms | 93.7–116.3 ms |
| Rust | rustc 1.100.1 | FIFO | 88.0 ms | 85.1–91.0 ms |
| ASM | x86-64 | FIFO | 61.8 ms | 59.1–66.3 ms |
| Zig | 0.15.2 ReleaseFast | Reverse bitset | 58.9 ms | 57.5–59.9 ms |
| Rattle | 3237c14-1 | FIFO | 56.6 ms | 55.8–63.5 ms |

All [144 raw timings](results.js) come from [one Linux run](https://github.com/vincentkoc/maze-eval/actions/runs/50640286209) on an Intel Xeon Platinum 8573C at [revision 7d9bd4e](https://github.com/vincentkoc/maze-eval/tree/7d9bd4eb4dac104f68933201e7e3730177795dbd). The [player](src/replay.js) takes each build’s median over twelve batches, picks the lowest median per language and sorts the five winners before rounding. The results describe these implementations on one repeated route. The algorithms, safety checks and number of builds per language vary.

## What competed?

- **C++** ran the [same FIFO solver](src/fifo.cpp) in two Clang 18.1.3 builds at `-O3`, one with [profile-guided optimization](https://clang.llvm.org/docs/UsersManual.html#profile-guided-optimization) and one without. [Training](src/train.cpp) used every endpoint pair once, outside the timed run.
- **Rust** ran [one FIFO solver](src/fifo.rs) with rustc 1.100.1 using LLVM and [Forge 0.2.3](https://github.com/0xtlt/forge). They competed for the Rust spot.
- **Assembly** used a [hand-written x86-64 FIFO](src/fifo_x86_64.S) with a stack queue. The caller checks endpoints and neighbors. The assembly loop skips bounds checks.
- **Zig 0.15.2** ran [three searches](src/solvers.zig) in both ReleaseSafe and ReleaseFast. FIFO expands from the entrance. The reverse search uses a 128-bit set and expands from the exit. Bidirectional BFS expands the smaller frontier and resolves ties in the original neighbor order.
- **[Rattle](https://github.com/anthropics/rattle)** compiled the same FIFO and timer source as Rust. The [community build](https://github.com/oh-meh/rattle-unofficial-build/releases/tag/3237c14-1) ran at `-O3` with proofs off.

## What the clock measures

The [runner](eval.py) pins every build to one logical CPU. It runs them one at a time with two warmups each. Over twelve measured rounds, each build occupies every position once and follows each other build once.

The [timer](src/race.rs) includes clearing the output, searching, rebuilding the route and checking all 31 cells on every solve. C++, Zig and assembly use the same [C ABI](src/native_entry.rs), including the cost of that call. Compilation, training, parsing, building direction masks, process startup and drawing happen outside the timer.

## Watch or reproduce it

Open `index.html` locally. Click to pause, scrub the timeline or use Space and the arrow keys. Expand **Scores and route** for the winning builds and all 30 moves from cell 5 to cell 93. The animation illustrates BFS layers at the measured speed ratios.

The [X replay](media/reference.mp4) reconstructs [@zeroxtlt’s clip](https://x.com/zeroxtlt/status/2134586321960153351) with its own on-screen scores and labels, including the upcoming Forge 0.3.0. The maze comes from [bebuu-998’s original race](https://github.com/bebuu-998/rust-vs-rattle-bfs). The original uses dynamic allocation. Our version uses fixed buffers.

To measure all twelve builds, use a disposable x86-64 Linux host with AVX2, Docker, Python 3.11+, rustup, Make, curl, tar, Clang 18, LLVM 18 and the Clang profiling runtime. See the [workflow](.github/workflows/eval.yml) for the Ubuntu 24.04 packages. Run inside a Python virtual environment.

```sh
rustup toolchain install 1.100.1 --profile minimal --target x86_64-unknown-linux-musl
python3 -m pip install ziglang==0.15.2
docker pull ubuntu:24.04
make bench
```

Reload the player to see your run. The scoreboard updates only after all twelve builds pass. For a local correctness check with Rust and Zig, run `make check ZIG=python-zig`.

To export both 12.5-second videos, the GIF and the results image, install FFmpeg with libx264 and ffprobe, then run the following.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 tests/player.py
make video
```

[@vincent_koc](https://x.com/vincent_koc)

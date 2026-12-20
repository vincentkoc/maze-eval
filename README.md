# maze-eval

One 11 × 9 maze, 250,000 solves per batch. Can a single 128-bit integer beat a queue?

[![Reconstruction of the Rust, Forge and Rattle race](media/replay.gif)](media/reference.mp4)

**[Original replay](media/reference.mp4) · [Local Rust vs Zig race](media/local.mp4) · [Source clip](https://x.com/zeroxtlt/status/2134586321960153351)**

Open `index.html` from a local copy of this repo. Switch races, scrub the timeline or click the board to pause. With the page focused, use Space to play and the arrow keys to step through frames. Expand **Scores and route** for every cell on the winning path. The player works offline.

## What the clip shows

The first replay reconstructs [@zeroxtlt’s video](https://x.com/zeroxtlt/status/2134586321960153351). It uses the displayed scores and bounds-check labels, the observed finish frames and a new drawing of the board. The scores belong to that video. We did not run Forge or Rattle here.

| Lane | Time shown | Finish frame at 60 fps |
| --- | ---: | ---: |
| Rust | 166.1 ms | 584 |
| Forge 0.3.0 | 63.6 ms | 224 |
| Rattle | 59.4 ms | 209 |

The maze and neighbor order come from [bebuu-998’s benchmark](https://github.com/bebuu-998/rust-vs-rattle-bfs/blob/7fef319f7d9d82693632bd0fcb27a8f12253281c/race.sh). Its comments report a separate run. Each token in [maze.txt](maze.txt) gives a cell’s open corridors in traversal order. Cell 0 is the top left. The queue pops 98 of 99 cells before the race ends, including the exit. The route takes 30 moves.

```text
 5 →  6 →  7 → 18 → 19 → 20 → 31 → 30 → 29 → 28 → 39
   → 40 → 41 → 52 → 63 → 74 → 73 → 84 → 95 → 94 → 83
   → 82 → 81 → 70 → 69 → 80 → 79 → 90 → 91 → 92 → 93
```

## What we measured

On one Apple M5 Max, using Rust 1.96.0 and Zig 0.15.2, **Zig Wave took 38.4 ms** for a batch, about 154 ns per solve. Rust won the direct queue comparison. Changing how the search represents the maze made the bigger difference on this run.

| Solver | Work per solve | Median of 12 batches |
| --- | --- | ---: |
| Rust FIFO | Fixed queue and parent array | 46.2 ms |
| Zig FIFO | Same queue layout and traversal order | 48.8 ms |
| Zig Wave | Reverse bitset search and forward path reconstruction | **38.4 ms** |

These timings compare the three local implementations. The clip’s hardware is unverified and our harness differs. Its original solver allocates a queue, parents and a path during the run. Our solvers use fixed buffers. The local numbers cannot establish a compiler win over Forge or Rattle.

Zig Wave starts at the exit. Four direction masks let one shift per direction expand the set of reachable cells without crossing walls. The solver saves each layer, then walks forward from the entrance, taking the first neighbor one move closer to the exit. This preserves the FIFO tie break. In the video, the dot moving upward is intentional.

## Run it

Use Rust with edition 2024 support, Zig 0.15.2, Python 3.10+ and Make. The recorded build ran on macOS arm64. No Rust crates or Zig packages are required.

```sh
make check
make bench
```

`make check` compares every solver with an independent queue traversal for all 9,801 ordered start and exit pairs. It also checks the saved graph against the original input digest and replays both search orders.

`make bench` builds for the host CPU, checks correctness, then runs all lanes for at least three seconds before two warmup rounds. Each of the six lane orders occurs twice in the measured rounds. The same single-threaded Rust timer calls each solver. Every timed iteration clears the output, solves the maze, reconstructs the route and compares all 31 cells. Graph parsing, building the direction masks and rendering are outside the timer. Rust uses optimization level 3. Zig uses ReleaseSafe.

The command replaces [results.js](results.js) with the new raw nanosecond samples, machine and compiler details, path and search traces. Reload the player to see your run. Animation advances one layer at a time at a speed scaled to the batch median. It illustrates the search and does not measure individual cell timestamps.

## Export the races

Install FFmpeg with libx264 and ffprobe, then run the following in a Python virtual environment.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 tests/player.py
make video
```

The renderer draws 870 frames per race and verifies both 1920 × 1080 MP4 files at 60 fps. Fonts depend on the rendering host. The source video is not needed.

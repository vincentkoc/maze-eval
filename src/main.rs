use std::{collections::VecDeque, hint::black_box, time::Instant};

const N: usize = 99;
const WIDTH: usize = 11;
const START: u8 = 5;
const EXIT: u8 = 93;
const EMPTY: u8 = 255;
type Graph = [[u8; 4]; N];
type Path = [u8; N];
type Masks = [[u64; 2]; 4];

type Solver = unsafe extern "C" fn(&Graph, &Masks, u8, u8, &mut Path) -> usize;
unsafe extern "C" {
    fn zig_fifo(g: &Graph, m: &Masks, s: u8, t: u8, out: &mut Path) -> usize;
    fn zig_wave(g: &Graph, m: &Masks, s: u8, t: u8, out: &mut Path) -> usize;
}

fn parse(text: &str) -> (Graph, Masks) {
    let mut graph = [[EMPTY; 4]; N];
    let mut masks = [[0; 2]; 4];
    let cells: Vec<_> = text.split_whitespace().collect();
    assert_eq!(cells.len(), N);
    for (u, cell) in cells.iter().enumerate() {
        for (i, dir) in cell.bytes().enumerate() {
            let (d, v) = match dir {
                b'N' if u >= WIDTH => (0, u - WIDTH),
                b'E' if u % WIDTH < WIDTH - 1 => (1, u + 1),
                b'S' if u + WIDTH < N => (2, u + WIDTH),
                b'W' if u % WIDTH > 0 => (3, u - 1),
                _ => panic!("invalid exit at cell {u}"),
            };
            assert!(!graph[u].contains(&(v as u8)));
            graph[u][i] = v as u8;
            masks[d][u / 64] |= 1u64 << (u % 64);
        }
    }
    for (u, row) in graph.iter().enumerate() {
        for &v in row.iter().filter(|&&v| v != EMPTY) {
            assert!(graph[v as usize].contains(&(u as u8)), "one-way corridor");
        }
    }
    (graph, masks)
}

// A separate, untimed oracle records each pop and parent for the renderer.
fn oracle(g: &Graph, s: u8, t: u8, finish_layer: bool) -> (Vec<[u8; 2]>, Vec<u8>) {
    let mut trace = Vec::new();
    let mut depth = [0; N];
    let mut parent = [EMPTY; N];
    parent[s as usize] = s;
    let mut pending = VecDeque::from([s]);
    while let Some(u) = pending.pop_front() {
        trace.push([u, parent[u as usize]]);
        if u == t {
            // A bitset expansion includes the whole final layer. A FIFO
            // traversal stops immediately on popping the goal.
            if finish_layer {
                for v in pending {
                    if depth[v as usize] != depth[t as usize] {
                        break;
                    }
                    trace.push([v, parent[v as usize]]);
                }
            }
            let mut route = vec![t];
            while *route.last().unwrap() != s {
                route.push(parent[*route.last().unwrap() as usize]);
            }
            route.reverse();
            return (trace, route);
        }
        for &v in &g[u as usize] {
            if v != EMPTY && parent[v as usize] == EMPTY {
                parent[v as usize] = u;
                depth[v as usize] = depth[u as usize] + 1;
                pending.push_back(v);
            }
        }
    }
    (trace, vec![])
}

extern "C" fn rust_fifo(g: &Graph, _: &Masks, s: u8, t: u8, out: &mut Path) -> usize {
    let mut parent = [EMPTY; N];
    let mut queue = [0; N];
    queue[0] = s;
    parent[s as usize] = s;
    let (mut head, mut tail) = (0, 1);
    while head < tail {
        let mut u = queue[head];
        head += 1;
        if u == t {
            let mut len = 0;
            loop {
                out[len] = u;
                len += 1;
                if u == s {
                    break;
                }
                u = parent[u as usize];
            }
            out[..len].reverse();
            return len;
        }
        for &v in &g[u as usize] {
            if v == EMPTY {
                break;
            }
            if parent[v as usize] == EMPTY {
                parent[v as usize] = u;
                queue[tail] = v;
                tail += 1;
            }
        }
    }
    0
}

const SOLVERS: [(&str, Solver); 3] = [("rust", rust_fifo), ("zig", zig_fifo), ("wave", zig_wave)];

fn solve(f: Solver, graph: &Graph, masks: &Masks, s: u8, t: u8, out: &mut Path) -> usize {
    assert!((s as usize) < N && (t as usize) < N);
    // The only foreign calls use fixed-size buffers, valid endpoints and
    // checked adjacency. No pointers survive the call.
    unsafe { f(graph, masks, s, t, out) }
}

fn verify(g: &Graph, m: &Masks) {
    for s in 0..N as u8 {
        for t in 0..N as u8 {
            let (_, expected) = oracle(g, s, t, false);
            for (name, f) in SOLVERS {
                let mut out = [EMPTY; N];
                let len = solve(f, g, m, s, t, &mut out);
                assert_eq!(&out[..len], expected, "{name} {s} -> {t}");
            }
        }
    }
}

fn batch(solver: Solver, g: &Graph, m: &Masks, path: &[u8]) -> u128 {
    let mut out = [EMPTY; N];
    let f = black_box(solver);
    let mut total = 0;
    let begin = Instant::now();
    for _ in 0..250_000 {
        out.fill(EMPTY);
        let n = solve(f, black_box(g), m, START, EXIT, &mut out);
        // A solver must write the entire route, even on a repeated input.
        assert_eq!(black_box(&out[..n]), path);
        total += n;
    }
    let ns = begin.elapsed().as_nanos();
    assert_eq!(total, 7_750_000);
    ns
}

fn main() {
    let grid = std::fs::read_to_string("maze.txt").unwrap();
    let (g, m) = parse(&grid);
    let (trace, path) = oracle(&g, START, EXIT, false);
    let (reverse, _) = oracle(&g, EXIT, START, true);
    assert_eq!((trace.len(), path.len()), (98, 31));
    let mut args = std::env::args().skip(1);
    let mode = args.next();
    // The cross-compiler runner checks all pairs once before it interleaves
    // individual timed batches with the three independently compiled programs.
    if mode.as_deref() != Some("--sample") {
        verify(&g, &m);
        if mode.as_deref() == Some("--check") {
            return;
        }
        assert!(mode.is_none(), "expected --check or --sample <solver>");
    }
    println!("{{\"trace\":{trace:?},\"reverse\":{reverse:?},\"path\":{path:?}}}");
    if let Some(name) = args.next() {
        let (_, solver) = SOLVERS
            .into_iter()
            .find(|(key, _)| *key == name)
            .expect("unknown solver");
        println!("{name} {}", batch(solver, &g, &m, &path));
        return;
    }
    assert!(mode.is_none(), "--sample requires a solver");

    // On a cold host the clock can ramp through several batches. Condition
    // every lane together for a fixed minimum before the two warmup rounds.
    let conditioning = Instant::now();
    while conditioning.elapsed().as_secs() < 3 {
        for (_, solver) in SOLVERS {
            black_box(batch(solver, &g, &m, &path));
        }
    }
    // All six orders occur twice over the measured rounds.
    let orders = [
        [0, 1, 2],
        [2, 1, 0],
        [1, 2, 0],
        [0, 2, 1],
        [2, 0, 1],
        [1, 0, 2],
    ];
    for round in 0..14 {
        for i in orders[round % orders.len()] {
            let (name, solver) = SOLVERS[i];
            let ns = batch(solver, &g, &m, &path);
            if round >= 2 {
                println!("{name} {ns}");
            }
        }
    }
}

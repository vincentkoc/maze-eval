// eval.py appends the FIFO implementation before handing the complete
// source to the compilers. All four programs use this input and timer.
use std::hint::black_box;
use std::io::{self, Read};
use std::time::Instant;

const N: usize = 99;
const EMPTY: u8 = 255;
type Graph = [[u8; 4]; N];
type Path = [u8; N];
type Masks = [[u64; 2]; 4];

fn main() {
    let mut text = String::new();
    io::stdin().read_to_string(&mut text).unwrap();
    let mut values = text.split_whitespace().map(|v| v.parse::<usize>().unwrap());
    let repeats = values.next().unwrap();
    // Both representations are input data. Prepare the four legal shift
    // masks once, before timing, just like the fixed adjacency rows.
    let mut masks: Masks = [[0; 2]; 4];
    let mut graph = [[EMPTY; 4]; N];
    for i in 0..N {
        for j in 0..4 {
            let v = values.next().unwrap();
            assert!(v < N || v == 255);
            graph[i][j] = v as u8;
            if v != 255 {
                let d = if v + 11 == i {
                    0
                } else if v == i + 1 {
                    1
                } else if v == i + 11 {
                    2
                } else {
                    3
                };
                masks[d][i / 64] |= 1u64 << (i % 64);
            }
        }
    }
    let mut out = [EMPTY; N];
    if repeats == 0 {
        // Compare actual routes for every pair outside the timed process.
        for s in 0..N {
            for t in 0..N {
                out.fill(EMPTY);
                let len = solve(&graph, &masks, s as u8, t as u8, &mut out);
                println!("{:?}", &out[..len]);
            }
        }
        return;
    }
    let start = values.next().unwrap();
    let goal = values.next().unwrap();
    let size = values.next().unwrap();
    assert!(start < N && goal < N && size <= N);
    let mut expected = [EMPTY; N];
    for i in 0..size {
        expected[i] = values.next().unwrap() as u8;
    }
    let mut total: usize = 0;
    let begin = Instant::now();
    for _ in 0..repeats {
        out.fill(EMPTY);
        let n = solve(
            black_box(&graph),
            black_box(&masks),
            start as u8,
            goal as u8,
            &mut out,
        );
        assert_eq!(n, size);
        assert_eq!(black_box(&out[..n]), &expected[..size]);
        total += n;
    }
    let elapsed = begin.elapsed();
    println!("{} {} {}", total, elapsed.as_secs(), elapsed.subsec_nanos());
}

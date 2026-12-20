// eval.py appends the FIFO implementation before handing the complete
// source to the compilers. All four programs use this input and timer.
use std::hint::black_box;
use std::io::{self, Read};
use std::time::Instant;

const N: usize = 99;
const EMPTY: u8 = 255;
type Graph = [[u8; 4]; N];
type Path = [u8; N];

fn main() {
    let mut text = String::new();
    io::stdin().read_to_string(&mut text).unwrap();
    let mut values = text.split_whitespace().map(|v| v.parse::<usize>().unwrap());
    let repeats = values.next().unwrap();
    let mut graph = [[EMPTY; 4]; N];
    for i in 0..N {
        for j in 0..4 {
            let v = values.next().unwrap();
            assert!(v < N || v == 255);
            graph[i][j] = v as u8;
        }
    }
    let mut out = [EMPTY; N];
    if repeats == 0 {
        // Compare actual routes for every pair outside the timed process.
        for s in 0..N {
            for t in 0..N {
                out.fill(EMPTY);
                let len = fifo(&graph, s as u8, t as u8, &mut out);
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
        let n = fifo(black_box(&graph), start as u8, goal as u8, &mut out);
        assert_eq!(n, size);
        assert_eq!(black_box(&out[..n]), &expected[..size]);
        total += n;
    }
    let elapsed = begin.elapsed();
    println!("{} {} {}", total, elapsed.as_secs(), elapsed.subsec_nanos());
}

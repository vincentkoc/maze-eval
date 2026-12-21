// Same FIFO and initialization as fifo.rs. Only the indexing changes.
fn solve(g: &Graph, _: &Masks, s: u8, t: u8, out: &mut Path) -> usize {
    debug_assert!((s as usize) < N && (t as usize) < N);
    debug_assert!(g.iter().flatten().all(|&v| v == EMPTY || (v as usize) < N));
    let mut parent = [EMPTY; N];
    let mut queue = [0; N];
    queue[0] = s;

    // SAFETY: race.rs validates endpoints and every neighbor before timing.
    // We skip EMPTY and mark before enqueue, so each cell enters at most
    // once. Thus head < tail <= N and each new cell has a free queue slot.
    unsafe {
        *parent.get_unchecked_mut(s as usize) = s;
        let (mut head, mut tail) = (0, 1);
        while head < tail {
            let mut u = *queue.get_unchecked(head);
            head += 1;
            if u == t {
                // Each parent was discovered earlier, so this chain reaches
                // s in at most N cells, including both endpoints.
                let mut len = 0;
                loop {
                    *out.get_unchecked_mut(len) = u;
                    len += 1;
                    if u == s {
                        break;
                    }
                    u = *parent.get_unchecked(u as usize);
                }
                out.get_unchecked_mut(..len).reverse();
                return len;
            }
            for &v in g.get_unchecked(u as usize) {
                if v == EMPTY {
                    break;
                }
                if *parent.get_unchecked(v as usize) == EMPTY {
                    *parent.get_unchecked_mut(v as usize) = u;
                    *queue.get_unchecked_mut(tail) = v;
                    tail += 1;
                }
            }
        }
    }
    0
}

fn solve(g: &Graph, _: &Masks, s: u8, t: u8, out: &mut Path) -> usize {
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

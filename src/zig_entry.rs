// Same Rust timer as the other lanes. Only the FIFO kernel crosses the ABI.
// zig_fifo shares its signature with zig_wave and ignores the direction masks.
unsafe extern "C" {
    fn zig_fifo(g: &Graph, masks: &[[u64; 2]; 4], s: u8, t: u8, out: &mut Path) -> usize;
}

fn fifo(g: &Graph, s: u8, t: u8, out: &mut Path) -> usize {
    static UNUSED: [[u64; 2]; 4] = [[0; 2]; 4];
    // The input parser checks endpoints and neighbors. Both buffers are
    // fixed-sized and the solver retains no pointers across calls.
    unsafe { zig_fifo(g, &UNUSED, s, t, out) }
}

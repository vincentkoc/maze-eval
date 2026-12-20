// Select one Zig solver at link time. Both share the same Rust timer,
// graph, output buffer and ABI as the other contestants.
unsafe extern "C" {
    #[cfg_attr(wave, link_name = "zig_wave")]
    #[cfg_attr(not(wave), link_name = "zig_fifo")]
    fn zig_solve(g: &Graph, masks: &Masks, s: u8, t: u8, out: &mut Path) -> usize;
}

fn solve(g: &Graph, masks: &Masks, s: u8, t: u8, out: &mut Path) -> usize {
    // The input parser checks endpoints and neighbors. Both buffers are
    // fixed-sized and the solver retains no pointers across calls.
    unsafe { zig_solve(g, masks, s, t, out) }
}

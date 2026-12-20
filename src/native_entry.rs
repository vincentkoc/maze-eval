// Select the native solver at link time. All three share a C ABI.
unsafe extern "C" {
    #[cfg_attr(asm_fifo, link_name = "asm_fifo")]
    #[cfg_attr(wave, link_name = "zig_wave")]
    #[cfg_attr(not(any(wave, asm_fifo)), link_name = "zig_fifo")]
    fn native_solve(g: &Graph, masks: &Masks, s: u8, t: u8, out: &mut Path) -> usize;
}

fn solve(g: &Graph, masks: &Masks, s: u8, t: u8, out: &mut Path) -> usize {
    // The input parser checks endpoints and neighbors. Both buffers are
    // fixed-sized and the solver retains no pointers across calls.
    unsafe { native_solve(g, masks, s, t, out) }
}

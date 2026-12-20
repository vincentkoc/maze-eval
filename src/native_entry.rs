// Select one native solver at link time. Every implementation shares this ABI.
unsafe extern "C" {
    #[cfg_attr(asm_simd, link_name = "asm_simd")]
    #[cfg_attr(cpp_branchless, link_name = "cpp_branchless")]
    #[cfg_attr(zig_vector, link_name = "zig_vector")]
    #[cfg_attr(asm_fifo, link_name = "asm_fifo")]
    #[cfg_attr(cpp_fifo, link_name = "cpp_fifo")]
    #[cfg_attr(zig_bidir, link_name = "zig_bidir")]
    #[cfg_attr(zig_wave, link_name = "zig_wave")]
    #[cfg_attr(zig_fifo, link_name = "zig_fifo")]
    fn native_solve(g: &Graph, masks: &Masks, s: u8, t: u8, out: &mut Path) -> usize;
}

fn solve(g: &Graph, masks: &Masks, s: u8, t: u8, out: &mut Path) -> usize {
    // The input parser checks endpoints and neighbors. Both buffers are
    // fixed-sized and the solver retains no pointers across calls.
    unsafe { native_solve(g, masks, s, t, out) }
}

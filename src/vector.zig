const Pair = @Vector(2, u64);
const Quad = @Vector(4, u64);

inline fn pairMask(m: [2]u64) Pair {
    return .{ m[0], m[1] };
}

inline fn join(a: Pair, b: Pair) Quad {
    return @shuffle(u64, a, b, @Vector(4, i32){ 0, 1, -1, -2 });
}

inline fn bit(cell: u8) u128 {
    return @as(u128, 1) << @intCast(cell);
}

export fn zig_vector(graph: *const [99][4]u8, masks: *const [4][2]u64, start: u8, goal: u8, path: *[99]u8) usize {
    // Duplicate the 99-bit board across the two halves of a 256-bit vector.
    // The first pair moves horizontally, the second pair vertically.
    const shifts = @Vector(4, u6){ 1, 1, 11, 11 };
    const carries = @Vector(4, u6){ 63, 63, 53, 53 };
    const positive = join(pairMask(masks[3]), pairMask(masks[0]));
    const negative = join(pairMask(masks[1]), pairMask(masks[2]));
    var layers: [99]u128 = undefined;
    var seen: Pair = @bitCast(bit(goal));
    var depth: usize = 0;
    while (@as(u128, @bitCast(seen)) & bit(start) == 0) {
        layers[depth] = @bitCast(seen);
        const cells = join(seen, seen);
        const swap = @shuffle(u64, cells, undefined, @Vector(4, i32){ 1, 0, 3, 2 });
        // In this undirected grid a move is valid iff the destination has
        // the opposite exit. That test also discards wrapped carry bits.
        const plus = ((cells << shifts) | (swap >> carries)) & positive;
        const minus = ((cells >> shifts) | (swap << carries)) & negative;
        const steps = plus | minus;
        const horizontal = @shuffle(u64, steps, undefined, @Vector(2, i32){ 0, 1 });
        const vertical = @shuffle(u64, steps, undefined, @Vector(2, i32){ 2, 3 });
        const next = seen | horizontal | vertical;
        if (@reduce(.And, next == seen)) return 0;
        seen = next;
        depth += 1;
    }

    const size = depth + 1;
    var u = start;
    path[0] = start;
    while (depth > 0) {
        depth -= 1;
        for (graph[u]) |v| {
            if (v == 255) break;
            if (layers[depth] & bit(v) != 0) {
                u = v;
                break;
            }
        }
        path[size - depth - 1] = u;
    }
    return size;
}

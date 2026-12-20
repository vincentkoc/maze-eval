// Rows hold four destinations, padded with 255. The caller validates the grid
// and supplies a separate output buffer with room for every cell.
const N = 99;
const Graph = *const [N][4]u8;
const Path = *[N]u8;
const Masks = *const [4][2]u64;

export fn zig_fifo(graph: Graph, _: Masks, start: u8, goal: u8, path: Path) usize {
    var parent = [_]u8{255} ** N;
    var queue: [N]u8 = undefined;
    parent[start] = start;
    queue[0] = start;
    var head: usize = 0;
    var tail: usize = 1;
    while (head < tail) : (head += 1) {
        var u = queue[head];
        if (u == goal) {
            var len: usize = 0;
            while (true) {
                path[len] = u;
                len += 1;
                if (u == start) break;
                u = parent[u];
            }
            @import("std").mem.reverse(u8, path[0..len]);
            return len;
        }
        for (graph[u]) |v| {
            if (v == 255) break;
            if (parent[v] != 255) continue;
            parent[v] = u;
            queue[tail] = v;
            tail += 1;
        }
    }
    return 0;
}

inline fn bit(cell: u8) u128 {
    return @as(u128, 1) << @intCast(cell);
}

export fn zig_wave(graph: Graph, masks: Masks, start: u8, goal: u8, path: Path) usize {
    var directions: [4]u128 = undefined;
    inline for (0..4) |i| {
        directions[i] = masks[i][0] | (@as(u128, masks[i][1]) << 64);
    }

    // Flood from the goal on this undirected grid. Each bit in layer d says
    // the exit is at most d moves away. Masks exclude walls and row wraps.
    var layers: [N]u128 = undefined;
    var seen = bit(goal);
    var distance: usize = 0;
    while (seen & bit(start) == 0) {
        layers[distance] = seen;
        const next = seen | ((seen & directions[0]) >> 11) |
            ((seen & directions[1]) << 1) | ((seen & directions[2]) << 11) |
            ((seen & directions[3]) >> 1);
        if (next == seen) return 0;
        seen = next;
        distance += 1;
    }

    // The first neighbor that cuts the distance wins, matching forward FIFO
    // discovery order even where multiple shortest paths exist.
    var u = start;
    path[0] = u;
    const len = distance + 1;
    while (distance > 0) {
        distance -= 1;
        for (graph[u]) |v| {
            if (v == 255) break;
            if (layers[distance] & bit(v) != 0) {
                u = v;
                break;
            }
        }
        path[len - 1 - distance] = u;
    }
    return len;
}

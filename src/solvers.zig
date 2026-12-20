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

const Side = struct {
    queue: [N]u8 = undefined,
    // The start side stores parents. The goal side stores distances so
    // reconstruction can choose ties in the original forward neighbor order.
    label: [N]u8 = [_]u8{255} ** N,
    head: usize = 0,
    tail: usize = 1,
    depth: u8 = 0,

    fn init(cell: u8, value: u8) Side {
        var side = Side{};
        side.queue[0] = cell;
        side.label[cell] = value;
        return side;
    }

    fn size(self: *const Side) usize {
        return self.tail - self.head;
    }

    fn expand(self: *Side, graph: Graph, comptime from_start: bool) void {
        self.depth += 1;
        const end = self.tail;
        while (self.head < end) : (self.head += 1) {
            const u = self.queue[self.head];
            for (graph[u]) |v| {
                if (v == 255) break;
                if (self.label[v] != 255) continue;
                self.label[v] = if (from_start) u else self.depth;
                self.queue[self.tail] = v;
                self.tail += 1;
            }
        }
    }
};

export fn zig_bidir(graph: Graph, _: Masks, start: u8, goal: u8, path: Path) usize {
    var front = Side.init(start, start);
    var back = Side.init(goal, 0);
    while (front.size() != 0 and back.size() != 0) {
        // The first intersection in forward FIFO order has the earliest
        // shortest prefix, even when the last expansion was from the goal.
        for (front.queue[front.head..front.tail]) |meet| {
            if (back.label[meet] == 255) continue;
            var u = meet;
            var i: usize = front.depth;
            path[i] = u;
            while (i != 0) {
                u = front.label[u];
                i -= 1;
                path[i] = u;
            }
            u = meet;
            i = front.depth;
            while (u != goal) {
                const next = back.label[u] - 1;
                for (graph[u]) |v| {
                    if (v == 255) break;
                    if (back.label[v] == next) {
                        i += 1;
                        path[i] = v;
                        u = v;
                        break;
                    }
                }
            }
            return i + 1;
        }
        if (front.size() <= back.size()) {
            front.expand(graph, true);
        } else {
            back.expand(graph, false);
        }
    }
    return 0;
}

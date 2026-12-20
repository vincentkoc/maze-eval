#include <cstddef>
#include <cstring>

using Cell = unsigned char;
constexpr Cell empty = 255;
constexpr std::size_t cells = 99;

extern "C" std::size_t cpp_fifo(const Cell graph[][4], const void *, Cell start,
                                Cell goal, Cell *path) {
    Cell parent[cells], queue[cells];
    std::memset(parent, empty, sizeof(parent));
    parent[start] = start;
    queue[0] = start;
    std::size_t tail = 1;
    for (std::size_t head = 0; head < tail; ++head) {
        Cell u = queue[head];
        if (u == goal) {
            // No more queue reads. Collect the route from the end backwards.
            std::size_t first = cells;
            for (;;) {
                queue[--first] = u;
                if (u == start)
                    break;
                u = parent[u];
            }
            std::memcpy(path, queue + first, cells - first);
            return cells - first;
        }
        for (Cell v : graph[u]) {
            if (v == empty)
                break;
            if (parent[v] == empty) {
                parent[v] = u;
                queue[tail++] = v;
            }
        }
    }
    return 0;
}

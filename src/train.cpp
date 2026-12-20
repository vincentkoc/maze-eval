// Only linked into the profile generator. Train equally on all endpoint pairs.
#include <cstddef>
#include <cstdio>

using Cell = unsigned char;
extern "C" std::size_t cpp_fifo(const Cell[][4], const void *, Cell, Cell,
                                Cell *);

int main() {
    Cell graph[99][4], path[99];
    if (std::fread(graph, 1, sizeof(graph), stdin) != sizeof(graph))
        return 1;
    for (const auto &row : graph) {
        for (Cell v : row) {
            if (v >= 99 && v != 255)
                return 1;
        }
    }
    for (Cell s = 0; s < 99; ++s) {
        for (Cell t = 0; t < 99; ++t) {
            const auto n = cpp_fifo(graph, nullptr, s, t, path);
            std::putchar(static_cast<int>(n));
            std::fwrite(path, 1, n, stdout);
        }
    }
    return std::ferror(stdout);
}

#include <cstddef>
#include <cstdint>

using Cell = unsigned char;
using Bits = unsigned __int128;

extern "C" std::size_t cpp_branchless(const Cell graph[][4],
                                      const std::uint64_t masks[][2],
                                      Cell start, Cell goal, Cell *path) {
    const auto mask = [masks](int d) {
        return Bits{masks[d][0]} | (Bits{masks[d][1]} << 64);
    };
    const Bits north = mask(0), east = mask(1), south = mask(2), west = mask(3);
    Bits layers[99];
    Bits seen = Bits{1} << goal;
    std::size_t depth = 0;
    // Only loop termination depends on the frontier. All four directions
    // advance together with no per-cell or per-edge branches.
    while (!(seen & (Bits{1} << start))) {
        layers[depth++] = seen;
        const Bits next = seen | ((seen & north) >> 11) | ((seen & east) << 1) |
                          ((seen & south) << 11) | ((seen & west) >> 1);
        if (next == seen)
            return 0;
        seen = next;
    }

    path[0] = start;
    const auto size = depth + 1;
    Cell u = start;
    while (depth != 0) {
        const Bits closer = layers[--depth];
        const auto &row = graph[u];
        // Pack four membership bits in neighbor order. Padding maps to
        // unused bit 127. A reachable cell always has at least one choice.
        unsigned choices = 0;
        for (unsigned i = 0; i < 4; ++i)
            choices |= static_cast<unsigned>((closer >> (row[i] & 127)) & 1)
                       << i;
        u = row[__builtin_ctz(choices)];
        path[size - depth - 1] = u;
    }
    return size;
}

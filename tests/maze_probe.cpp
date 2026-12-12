// maze_probe —— 供 Python 校验脚本调用的最小 C++ 探针。
//
// 它只做两件事：调用 core 里的真实实现生成迷宫、调用 A* 求解，
// 然后把结果以 JSON（每行一条）打印到 stdout，供 tests/test_maze.py 解析。
// 探针本身不做任何正确性断言——连通性、最短路、路径合法性一律由 Python 侧
// 独立实现（BFS）判定，避免"用被测程序证明被测程序"。

#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include <utility>
#include <algorithm>

#include "core/DFSGenerator.h"
#include "core/AStarSolver.h"
#include "core/MazeMap.h"
#include "core/Step.h"

namespace {

char cellChar(CellType type) {
    switch (type) {
        case CellType::Wall:    return '#';
        case CellType::Passage: return '.';
        case CellType::Start:   return 'S';
        case CellType::Goal:    return 'G';
    }
    return '?';
}

std::string escape(const std::string &s) {
    std::string out;
    out.reserve(s.size() + 8);
    for (char c : s) {
        if (c == '"' || c == '\\') out.push_back('\\');
        out.push_back(c);
    }
    return out;
}

void printResult(int rows, int cols, unsigned int seed, bool dumpOnly) {
    DFSGenerator generator(seed);
    const GenerationResult generated = generator.generateWithSteps(rows, cols);
    const MazeMap &maze = generated.maze;

    int passageCells = 0;
    std::vector<std::string> grid;
    grid.reserve(static_cast<std::size_t>(rows));
    for (int r = 0; r < rows; ++r) {
        std::string line;
        line.reserve(static_cast<std::size_t>(cols));
        for (int c = 0; c < cols; ++c) {
            const CellType t = maze.at(r, c);
            if (t != CellType::Wall) ++passageCells;
            line.push_back(cellChar(t));
        }
        grid.push_back(line);
    }

    std::printf("{\"rows\":%d,\"cols\":%d,\"seed\":%u,", rows, cols, seed);
    std::printf("\"start\":[%d,%d],\"goal\":[%d,%d],",
                maze.startRow(), maze.startCol(), maze.goalRow(), maze.goalCol());
    std::printf("\"steps\":%zu,\"passageCells\":%d,", generated.steps.size(), passageCells);

    std::printf("\"grid\":[");
    for (std::size_t i = 0; i < grid.size(); ++i) {
        if (i) std::printf(",");
        std::printf("\"%s\"", escape(grid[i]).c_str());
    }
    std::printf("]");

    if (dumpOnly) {
        std::printf("}\n");
        return;
    }

    AStarSolver solver;
    const PathfindingResult found = solver.solve(maze);

    int expanded = 0;
    for (const SearchStep &step : found.steps) {
        if (step.state == SearchState::Closed) ++expanded;
    }

    bool pathValid = true;
    if (found.success) {
        for (std::size_t i = 0; i < found.path.size(); ++i) {
            const auto [r, c] = found.path[i];
            if (maze.at(r, c) == CellType::Wall) { pathValid = false; break; }
            if (i == 0) continue;
            const auto [pr, pc] = found.path[i - 1];
            if (std::abs(r - pr) + std::abs(c - pc) != 1) { pathValid = false; break; }
        }
    }

    const int pathLen = found.success
                            ? static_cast<int>(found.path.size()) - 1
                            : -1;

    std::printf(",\"astar\":{\"success\":%s,\"pathLen\":%d,\"expanded\":%d,\"pathValid\":%s}}\n",
                found.success ? "true" : "false",
                pathLen,
                expanded,
                pathValid ? "true" : "false");
}

}  // namespace

int main(int argc, char **argv) {
    if (argc == 4) {
        const int rows = std::atoi(argv[1]);
        const int cols = std::atoi(argv[2]);
        const unsigned int seed = static_cast<unsigned int>(std::strtoul(argv[3], nullptr, 10));
        printResult(rows, cols, seed, false);
        return 0;
    }

    if (argc == 6 && std::string(argv[1]) == "--batch") {
        const int rows = std::atoi(argv[2]);
        const int cols = std::atoi(argv[3]);
        const unsigned int first = static_cast<unsigned int>(std::strtoul(argv[4], nullptr, 10));
        const int count = std::atoi(argv[5]);
        for (int i = 0; i < count; ++i) {
            printResult(rows, cols, first + static_cast<unsigned int>(i), false);
        }
        return 0;
    }

    if (argc == 5 && std::string(argv[1]) == "--dump") {
        const int rows = std::atoi(argv[2]);
        const int cols = std::atoi(argv[3]);
        const unsigned int seed = static_cast<unsigned int>(std::strtoul(argv[4], nullptr, 10));
        printResult(rows, cols, seed, true);
        return 0;
    }

    std::fprintf(stderr,
                 "usage:\n"
                 "  maze_probe <rows> <cols> <seed>\n"
                 "  maze_probe --batch <rows> <cols> <firstSeed> <count>\n"
                 "  maze_probe --dump <rows> <cols> <seed>\n");
    return 2;
}

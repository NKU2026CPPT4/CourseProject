#!/usr/bin/env python3
"""独立校验脚本：对 C++ 核心实现做黑盒验证。

设计原则（对应论文 5.2 节）：

1. 生成与求解都调用仓库里真实的 C++ 实现（由 maze_probe 探针驱动），
   Python 不重写 DFS / A*，避免"用被测程序证明被测程序"时出现的实现漂移；
2. 连通性与最短路由本文件**独立的 BFS** 计算，与被测的 A* 无关；
3. 只断言论文里承诺过的性质：连通性、路径最优、路径合法、步数闭式、
   同种子可复现、偶数尺寸下终点不可达。

用法：
    python3 tests/test_maze.py --bin build-tests/maze_probe
    python3 tests/test_maze.py --bin ... --quick      # 只跑 100 个种子

依赖：标准库 + 已构建的 maze_probe（见 tests/run_tests.sh）。
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import unittest
from collections import deque

PROBE = os.environ.get("MAZE_PROBE", "")

# 论文 5.2 节的两个规模：主验证 21×21 跑 1000 个种子，规模实验跑 40 个种子。
MAIN_SEEDS = 1000
SCALE_SEEDS = 40
SCALE_SIZES = (11, 21, 31, 51)

WALL = "#"


def run_probe(rows: int, cols: int, first_seed: int, count: int) -> list[dict]:
    """批量调用探针，返回每行一个 dict。"""
    if not PROBE:
        raise RuntimeError("未设置探针路径：请用 --bin 指定 maze_probe，或设置 MAZE_PROBE")
    proc = subprocess.run(
        [PROBE, "--batch", str(rows), str(cols), str(first_seed), str(count)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"maze_probe 退出码 {proc.returncode}: {proc.stderr.strip()}")
    cases = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line:
            cases.append(json.loads(line))
    if len(cases) != count:
        raise RuntimeError(f"期望 {count} 条结果，实际 {len(cases)} 条")
    return cases


def bfs(grid: list[str], start: tuple[int, int]) -> dict[tuple[int, int], int]:
    """在网格上做标准 BFS，返回每个可达非墙格的步数。"""
    rows, cols = len(grid), len(grid[0])
    dist = {start: 0}
    queue = deque([start])
    while queue:
        r, c = queue.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if not (0 <= nr < rows and 0 <= nc < cols):
                continue
            if grid[nr][nc] == WALL or (nr, nc) in dist:
                continue
            dist[(nr, nc)] = dist[(r, c)] + 1
            queue.append((nr, nc))
    return dist


def non_wall_cells(grid: list[str]) -> int:
    return sum(1 for row in grid for ch in row if ch != WALL)


class MazeVerification(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.main_cases = run_probe(21, 21, 1, MAIN_SEEDS)

    def test_connectivity_21x21_1000_seeds(self) -> None:
        """所有通道格都能从起点到达（论文 5.2 连通性验证）。"""
        bad = []
        for case in self.main_cases:
            grid = case["grid"]
            start = tuple(case["start"])
            reached = len(bfs(grid, start))
            if reached != non_wall_cells(grid):
                bad.append((case["seed"], reached, non_wall_cells(grid)))
        self.assertEqual(bad, [], f"存在不连通用例（seed, 可达, 非墙）：{bad[:5]}")

    def test_astar_equals_bfs_1000_seeds(self) -> None:
        """A* 返回的路径长度必须等于独立 BFS 的最短距离（论文 5.2 最优性验证）。"""
        for case in self.main_cases:
            astar = case["astar"]
            self.assertTrue(astar["success"], f"seed={case['seed']} A* 未找到路径")
            dist = bfs(case["grid"], tuple(case["start"]))
            goal = tuple(case["goal"])
            self.assertIn(goal, dist, f"seed={case['seed']} BFS 到不了终点")
            self.assertEqual(
                astar["pathLen"],
                dist[goal],
                f"seed={case['seed']} A* 路径长度 {astar['pathLen']} != BFS {dist[goal]}",
            )

    def test_path_is_legal(self) -> None:
        """路径每一步都落在相邻的无墙格上，且首尾分别是起点与终点。"""
        for case in self.main_cases[:200]:
            self.assertTrue(case["astar"]["pathValid"], f"seed={case['seed']} 路径不合法")

    def test_step_count_formula(self) -> None:
        """步骤序列长度 = 通道格数 + 2（等价于论文的 2×(G−1)+3）。"""
        for case in self.main_cases[:200]:
            self.assertEqual(
                case["steps"],
                case["passageCells"] + 2,
                f"seed={case['seed']} 步数 {case['steps']} 与通道格 {case['passageCells']} 不符",
            )

    def test_same_seed_reproduces(self) -> None:
        """同一 seed 生成两次，网格逐格相同（论文 5.2 可复现性验证）。"""
        again = run_probe(21, 21, 1, MAIN_SEEDS)
        for a, b in zip(self.main_cases, again):
            self.assertEqual(a["seed"], b["seed"])
            self.assertEqual(a["grid"], b["grid"], f"seed={a['seed']} 两次生成不一致")

    def test_scale_table(self) -> None:
        """不同规模下：连通率 100%、步数符合闭式、扩展节点数小于通道格数。"""
        print("\n规模      生成步数(均值)  扩展节点(均值)  路径长度(均值)  连通率", file=sys.stderr)
        for size in SCALE_SIZES:
            cases = run_probe(size, size, 1, SCALE_SEEDS)
            steps, expanded, lengths = [], [], []
            connected = 0
            for case in cases:
                grid = case["grid"]
                start = tuple(case["start"])
                goal = tuple(case["goal"])
                dist = bfs(grid, start)
                if len(dist) == non_wall_cells(grid):
                    connected += 1
                self.assertTrue(case["astar"]["success"], f"{size}x{size} seed={case['seed']} 求解失败")
                self.assertEqual(
                    case["astar"]["pathLen"], dist[goal],
                    f"{size}x{size} seed={case['seed']} 路径非最优",
                )
                self.assertEqual(case["steps"], case["passageCells"] + 2)
                steps.append(case["steps"])
                expanded.append(case["astar"]["expanded"])
                lengths.append(case["astar"]["pathLen"])
            rate = 100.0 * connected / len(cases)
            self.assertEqual(rate, 100.0, f"{size}x{size} 连通率 {rate}%")
            self.assertLess(
                sum(expanded) / len(expanded),
                sum(c["passageCells"] for c in cases) / len(cases),
                f"{size}x{size} 扩展节点数不应超过通道格数",
            )
            print(
                f"{size}x{size:<3} {sum(steps)/len(steps):>12.2f} "
                f"{sum(expanded)/len(expanded):>14.2f} "
                f"{sum(lengths)/len(lengths):>14.2f} {rate:>9.1f}%",
                file=sys.stderr,
            )

    def test_even_size_goal_unreachable(self) -> None:
        """偶数尺寸：终点落在墙线上，A* 必须返回失败（论文 5.2 的边界用例）。"""
        case = run_probe(20, 20, 7, 1)[0]
        self.assertEqual(case["goal"], [18, 18])
        self.assertFalse(case["astar"]["success"], "20×20 时 A* 不应找到路径")
        self.assertEqual(case["astar"]["pathLen"], -1)
        reached = len(bfs(case["grid"], tuple(case["start"])))
        self.assertLess(reached, non_wall_cells(case["grid"]), "偶数尺寸下应出现不可达格")


def main() -> int:
    global PROBE
    parser = argparse.ArgumentParser(description="迷宫核心实现的独立校验")
    parser.add_argument("--bin", default=os.environ.get("MAZE_PROBE", "build-tests/maze_probe"),
                        help="maze_probe 可执行文件路径")
    parser.add_argument("--quick", action="store_true", help="只跑 100 个种子，便于本地快速迭代")
    args, rest = parser.parse_known_args()

    PROBE = os.path.abspath(args.bin)
    os.environ["MAZE_PROBE"] = PROBE
    if not os.path.isfile(PROBE):
        print(f"找不到探针：{PROBE}\n先运行 tests/run_tests.sh，或手动 cmake 构建 tests/。", file=sys.stderr)
        return 2

    if args.quick:
        global MAIN_SEEDS
        MAIN_SEEDS = 100

    unittest.main(argv=[sys.argv[0], *rest], verbosity=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())

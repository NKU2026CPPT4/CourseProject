# 人工智能与创新 (C++) 大作业

<div align="center"><img src="assets/icons/icon.svg" width="60px"></div>

### 基于深度优先搜索的随机迷宫生成与A*寻路算法的可视化实现——基于Qt的交互式平台

## 项目简介

本项目是一个基于 **Qt6 Widgets** 与 **C++20** 的迷宫可视化桌面程序。程序先使用**随机化深度优先搜索（DFS 回溯）**生成一张完美迷宫（perfect maze），再使用 **A\*** 算法搜索起点到终点的最短路径，并通过 `QTimer` 驱动的动画，把迷宫的"雕刻"过程和寻路算法的搜索过程逐步呈现出来。

## 功能特性

- 🧱 **随机迷宫生成**：随机化 DFS 回溯生成 21×21 迷宫（生成器要求奇数尺寸，界面固定 21×21），保证迷宫完全连通且任意两点之间有唯一路径（无环路）
- 🎬 **生成动画**：记录生成算法的每一步落子，在画布上逐格回放
- 🧭 **A\* 寻路**：以曼哈顿距离为启发函数，最小堆（`std::priority_queue`）维护 Open 表
- 🔍 **搜索过程可视化**：逐步展示节点进入 Open、被标记为 Closed，最后高亮最短路径
- 🖱️ **交互**：工具栏按钮、状态栏消息反馈、鼠标点击显示格子坐标

## 算法原理

### 随机迷宫生成（DFS 回溯）

1. 将整张地图初始化为墙，从内点 `(1, 1)` 开始 carving；
2. 每次从当前格出发，将四个方向**随机打乱**后依次尝试：若距离为 2 的邻格仍在内部边界内且未被访问（仍是墙），则打通中间墙与该邻格，并将其压栈；
3. 四个方向都无法前进时回溯（弹栈），直到栈空；
4. 最终以 `(1, 1)` 为起点、`(rows-2, cols-2)` 为终点。

由于每次只打通一堵墙、每个格只被访问一次，生成的迷宫是一棵**生成树**：任意两点连通、路径唯一。

### A\* 寻路

- 评估函数 `f(n) = g(n) + h(n)`，其中 `g` 为起点到 `n` 的实际步数，`h` 为到终点的**曼哈顿距离**（在四方向、单位代价网格上是可采纳的，保证最优）；
- Open 表用小顶堆实现，每次取出 `f` 最小的节点扩展；
- 使用 `gScore` 表做惰性删除：弹出节点若 `g` 已过期则直接跳过；
- 用 `parent` 表回溯还原路径，并把 Open / Closed / Path 三类状态记录为步骤序列供动画播放。

## 项目结构

```text
CourseProject/
├── CMakeLists.txt            # CMake 构建脚本（Qt6、C++20、AUTOMOC）
├── README.md
├── .gitignore
├── assets/
│   └── icons/icon.svg        # 项目图标
├── docs/
│   ├── paper.pdf             # 课程论文（PDF 存档）
│   └── slides.pdf            # 答辩演示（PDF 导出）
├── tests/                    # 核心实现的独立校验（不依赖 Qt）
│   ├── maze_probe.cpp        # 调用真实 core 的 JSON 探针
│   ├── test_maze.py          # Python 独立 BFS 校验
│   ├── CMakeLists.txt        # 独立构建探针
│   └── run_tests.sh          # 一键构建 + 运行
└── src/
    ├── main.cpp              # 程序入口，创建 QApplication 并启动 MainWindow
    │
    ├── core/                 # 核心算法层（与 Qt 界面解耦，纯 C++）
    │   ├── MazeMap.h/.cpp    # 数据模型：二维网格、起终点坐标、边界判断
    │   ├── Generator.h       # 生成算法抽象基类（持有 std::mt19937 随机源）
    │   ├── DFSGenerator.h/.cpp # 随机化 DFS 回溯迷宫生成
    │   ├── PathFinder.h      # 寻路算法抽象基类
    │   ├── AStarSolver.h/.cpp  # A* 寻路实现
    │   └── Step.h            # 步骤与结果结构体（MazeStep / SearchStep 等）
    │
    └── ui/                   # 界面层（只负责显示与交互）
        ├── MainWindow.h/.cpp # 主窗口：工具栏、画布、状态栏，串联"生成 → 寻路"
        └── MazeWidget.h/.cpp # 画布控件：绘制迷宫与动画，处理鼠标点击
```

## 架构设计

项目采用**算法与界面分离**的分层设计，依赖方向只有 `ui → core`，`core` 完全不知道 `ui` 的存在：

| 层级 | 主要类型 | 技术栈 | 职责 |
| --- | --- | --- | --- |
| **ui 层** | `MainWindow`、`MazeWidget` | Qt Widgets、`QPainter`、`QTimer` | 窗口、工具栏与状态栏；按帧重绘迷宫；回放生成与寻路动画；接收鼠标点击 |
| **core 层** | `MazeMap`、`Step`、`Generator`、`PathFinder`、`DFSGenerator`、`AStarSolver` | 纯 C++20 标准库，不链接 Qt | 迷宫数据模型；随机化 DFS 生成；A\* 求解；用步骤序列描述过程，可脱离界面单独编译与校验（`tests/`） |

一次完整流程的数据流：

1. `MainWindow` 点击「生成迷宫」→ 构造 `DFSGenerator`（以 `std::random_device` 播种）→ `generateWithSteps()` 返回 `GenerationResult`（最终地图 + 步骤序列）；
2. 结果交给 `MazeWidget`，由 `QTimer` 按固定间隔（生成 50ms/步）逐步回放；
3. 点击「寻找路径」→ `AStarSolver::solve()` 返回 `PathfindingResult`（搜索步骤 + 最终路径）→ `MazeWidget` 以 60ms/步回放搜索过程，最后绘制蓝色最短路径；
4. `MazeWidget` 的 `cellClicked` 信号把鼠标点击的格子坐标上报给状态栏。

## 构建与运行

### 环境要求

- CMake ≥ 3.21
- Qt6（Widgets 模块）
- 支持 C++20 的编译器（MSVC 已自动添加 `/utf-8` 编译选项）

### 构建步骤

```bash
# 1. 配置（CMAKE_PREFIX_PATH 指向本机 Qt 6 安装目录，可按需省略）
#    Windows：cmake -B build -DCMAKE_PREFIX_PATH="C:/Qt/6.11.2/msvc2019_64"
#    macOS  ：cmake -B build -DCMAKE_PREFIX_PATH="$HOME/Qt/6.11.2/macos"
cmake -B build

# 2. 编译（Ninja 单配置生成器不需要 --config；MSVC 多配置生成器才需要）
cmake --build build

# 3. 运行（产物在 build/bin 下）
./build/bin/CourseProject          # Windows 为 CourseProject.exe
```

## 测试

`tests/` 提供一套与主程序解耦的独立校验：C++ 探针调用真实实现，Python 用**自己实现的 BFS** 判定连通性与最短路，避免"用被测程序证明被测程序"。

```bash
tests/run_tests.sh          # 1000 个种子 + 4 种规模 × 40 个种子
tests/run_tests.sh --quick  # 100 个种子
```

覆盖：连通性、A* 路径长度等于 BFS 最短路、路径合法性、步数闭式 `2×(G−1)+3`、同种子可复现、偶数尺寸下终点不可达。

## 使用说明

1. 启动程序后，点击工具栏的 **「生成迷宫」**，观看迷宫生成动画；
2. 动画结束后，点击 **「寻找路径」**，观看 A\* 的搜索过程；
3. 搜索完成后，最终路径以蓝色高亮显示，状态栏给出路径长度；
4. 迷宫画布支持鼠标点击，点击的格子坐标会显示在状态栏。

## 颜色图例

| 颜色 | 含义 |
| --- | --- |
| ⬛ 深灰 (`#222222`) | 墙 |
| ⬜ 白色 | 通道 |
| 🟩 绿色 (`#2ea043`) | 起点 |
| 🟥 红色 (`#d93f3f`) | 终点 |
| 🟫 棕色 (`#a52a2a`) | A\* Open 表中的节点 |
| ⬛ 灰色 (`#808080`) | A\* Closed（已扩展）节点 |
| 🟦 蓝色 (`#3585e5`) | A\* 找到的最短路径 |

## 团队成员

- 苗晧宇
- 黄子锟
- 张浩然
- 马一丁
- 施雨轩

仓库协作账号：[@Adam-Miao](https://github.com/Adam-Miao)、[@krishuang08](https://github.com/krishuang08)、[@MartinMYD](https://github.com/MartinMYD)、[@katmian](https://github.com/katmian)

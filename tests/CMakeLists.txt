cmake_minimum_required(VERSION 3.21)
project(MazeProbe LANGUAGES CXX)

# 独立于主工程构建：只编译 core（不链接 Qt），产出一个供 Python 调用的探针。
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if (NOT DEFINED MAZE_CORE_DIR)
    set(MAZE_CORE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../src")
endif ()

add_executable(maze_probe
        maze_probe.cpp
        ${MAZE_CORE_DIR}/core/MazeMap.cpp
        ${MAZE_CORE_DIR}/core/DFSGenerator.cpp
        ${MAZE_CORE_DIR}/core/AStarSolver.cpp
)

target_include_directories(maze_probe PRIVATE ${MAZE_CORE_DIR})

if (MSVC)
    target_compile_options(maze_probe PRIVATE /utf-8)
endif ()

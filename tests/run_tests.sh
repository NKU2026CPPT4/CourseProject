#!/usr/bin/env bash
# 构建探针并运行独立校验。用法：tests/run_tests.sh [--quick]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD="${ROOT}/build-tests"

cmake -S "${ROOT}/tests" -B "${BUILD}" -DCMAKE_BUILD_TYPE=Release
cmake --build "${BUILD}" --parallel

exec python3 "${ROOT}/tests/test_maze.py" --bin "${BUILD}/maze_probe" "$@"

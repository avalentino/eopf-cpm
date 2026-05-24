#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UV_BIN="${ROOT_DIR}/.venv/bin/uv"
TEST_PATHS="${EOPF_TEST_PATHS:-tests/ut}"
PYTEST_WORKERS="${PYTEST_WORKERS:-auto}"

export UV_CACHE_DIR="${UV_CACHE_DIR:-${ROOT_DIR}/.uv_cache}"

cd "${ROOT_DIR}"

if [[ ! -x "${UV_BIN}" ]]; then
    echo "Missing project uv executable: ${UV_BIN}" >&2
    exit 1
fi

if "${UV_BIN}" run pytest --help | grep -q -- "-n"; then
    PARALLEL_ARGS=(-n "${PYTEST_WORKERS}")
else
    echo "pytest-xdist is not available; running the parallel-safe subset serially." >&2
    PARALLEL_ARGS=()
fi

echo "Running parallel-safe unit tests from: ${TEST_PATHS}"
"${UV_BIN}" run pytest "${TEST_PATHS}" -m "unit and not dask_only and not gateway" "${PARALLEL_ARGS[@]}" "$@"

echo "Running Dask/gateway unit tests serially from: ${TEST_PATHS}"
"${UV_BIN}" run pytest "${TEST_PATHS}" -m "unit and (dask_only or gateway)" "$@"

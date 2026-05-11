#!/bin/bash

# Exit immediately if a command exits with a non-zero status.
set -e

if [ "$#" -gt 0 ]; then
  python_files=()
  for path in "$@"; do
    if [[ "$path" == *.py ]]; then
      python_files+=("$path")
    fi
  done
  if [ "${#python_files[@]}" -eq 0 ]; then
    exit 0
  fi
  set -- "${python_files[@]}"
else
  set -- eopf/
fi

uv run --extra typing --frozen --link-mode=copy python -m mypy "$@"

# If no print() statements were found, exit successfully
exit 0

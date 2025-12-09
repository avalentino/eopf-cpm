#!/bin/bash

# Exit immediately if a command exits with a non-zero status.
set -e

pip install uv
uv run --extra typing --frozen --link-mode=copy python -m mypy eopf/

# If no print() statements were found, exit successfully
exit 0

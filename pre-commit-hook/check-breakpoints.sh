#!/bin/bash

# Exit immediately if a command exits with a non-zero status.
set -e

# Iterate over all Python files passed as arguments
for file in "$@"; do
    # Don't test files in tests folder
    if echo "$file" | grep -v 'tests' | grep -q -v 'breakpoint_parser.py';then

      # Check if the file contains the word 'breakpoint('
      if grep -q 'breakpoint()' "$file" ; then
          echo "Error: breakpoint() statement found in $file"
          exit 1
      fi
    fi
done

# If no print() statements were found, exit successfully
exit 0

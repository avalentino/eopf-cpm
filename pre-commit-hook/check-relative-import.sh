#!/bin/bash

# Exit immediately if a command exits with a non-zero status.
set -e

# Iterate over all Python files passed as arguments
for file in "$@"; do
    if [[ "$(basename "$file")" == "__init__.py" ]]; then
        continue
    fi
    if echo "$file" | grep -v 'tests' | grep -v -q 'scripts/' ;then

      # Check if the file contains the word 'import ..'
      if grep 'import' "$file" | grep -q '\.\.' ; then
          echo "Error: relative import found in $file"
          exit 1
      fi
    fi
done

# If no print() statements were found, exit successfully
exit 0

#!/bin/bash

# Exit immediately if a command exits with a non-zero status.
set -e

# Iterate over all Python files passed as arguments
for file in "$@"; do
    if echo "$file" | grep -v 'tests' | grep -v -q 'scripts/' ;then

      # Check if the file contains the word 'print('
      if grep 'print(' "$file" | grep -v '{indent}' | grep -vq '>>>' ; then
          echo "Error: print() statement found in $file"
          exit 1
      fi
    fi
done

# If no print() statements were found, exit successfully
exit 0

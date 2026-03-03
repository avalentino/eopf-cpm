#!/usr/bin/env bash
set -u  # keep it simple; no -e so we can count failures

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <folder>"; exit 1
fi
root="$1"
[[ -d "$root" ]] || { echo "Error: '$root' is not a directory."; exit 2; }

success=0
fail=0
failed_list=()


# Collect matches (NUL-delimited) to handle spaces/newlines safely
mapfile -d '' -t MATCHES < <(
  find "$root" -maxdepth 1 -regextype posix-extended -type d \( \
       -name '*.zarr' -o \
       -name '*.SAFE' -o \
       -name '*.SEN3' -o \
       -regex '.*N[0-9]{2}\.[0-9]{2}$' \
  \) -print0
)

for subfolder in "${MATCHES[@]}"; do
  echo "Processing: $subfolder"
  if eopf model validate "$subfolder"; then
      ((success++))
  else
      echo "  ❌ Failed: $subfolder"
      failed_list+=("$subfolder")
      ((fail++))
  fi
done

echo
echo "==================== Summary ===================="
echo "✅ Successfully validated : $success"
echo "❌ Failed to validate      : $fail"
if (( fail > 0 )); then
    echo
    echo "List of unvalid products:"
    for f in "${failed_list[@]}"; do
        echo "   $f"
    done
fi
echo "================================================="

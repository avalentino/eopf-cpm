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
  if eopf model create "$subfolder"; then
      ((success++))
  else
      echo "  ❌ Failed: $subfolder"
      failed_list+=("$subfolder")
      ((fail++))
  fi
done

echo
echo "==================== Summary ===================="
echo "✅ Successfully processed : $success"
echo "❌ Failed to process      : $fail"
if (( fail > 0 )); then
    echo
    echo "List of failed folders:"
    for f in "${failed_list[@]}"; do
        echo "   $f"
    done
fi
echo "================================================="

# --------------------------------------------------
# Step 3: Copy all JSON files relative to the parameter folder
# --------------------------------------------------

# Determine destination relative to the parameter folder, not script location
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &>/dev/null && pwd)"
target_dir="$script_dir/../eopf/product/models"

mkdir -p "$target_dir"

echo
echo "Copying all JSON files from '$root' to '$target_dir' ..."
find "$root" -type f -name '*.json' -print0 | xargs -0 -I{} cp -v {} "$target_dir"

echo "✅ JSON files copied to $target_dir"


echo "==================== Reminder ===================="
echo " JSON model files generated from a product might"
echo " need to be modified to match general cases"
echo " for example on containers subproduct migh"
echo " need to be set using a regex instead of"
echo " fixed name"

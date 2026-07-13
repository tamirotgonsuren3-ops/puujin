#!/bin/bash

# This script is called with two arguments: source directory and output directory
src_dir=$1
out_dir=$2

# The run_id is the timestamp, which will become our kim filename
run_id=$(basename "$src_dir")

# 1. Create a temporary directory for processing inside the output folder
temp_proc_dir="$out_dir/$run_id-temp"
mkdir -p "$temp_proc_dir"

echo "Processing individual KIM files in $src_dir..."
# 2. Loop through all GRIB2 files and process them into the temporary directory
for src_file in "$src_dir"/*.grb2; do
  if [ -f "$src_file" ]; then
    wgrib2 "$src_file" -set_grib_type same -new_grid_winds grid -new_grid latlon 120:241:0.25 20:121:0.25 "$temp_proc_dir/$(basename "$src_file")_proc.grb2"
  fi
done

echo "Consolidating processed files..."
# 3. Combine all the processed files into one single GRIB2 file inside the temp directory
cat "$temp_proc_dir"/*_proc.grb2 > "$temp_proc_dir/consolidated.grb2"

# 4. Move and rename the final file to the parent directory
mv "$temp_proc_dir/consolidated.grb2" "$out_dir/$run_id"

# 5. Clean up the temporary directory
rm -rf "$temp_proc_dir"

echo "KIM data processed and saved to $out_dir/$run_id"
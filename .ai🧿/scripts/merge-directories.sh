#!/bin/bash

# Merge Directories Script
# This script helps consolidate duplicate directories by creating merge directories
# for manual review and merging.

# Check if .ai directory exists
if [ ! -d ".ai" ]; then
  echo "Error: .ai directory not found. Please run this script from your project root."
  exit 1
fi

# Display usage information
show_help() {
  echo "DotAI Directory Merge Utility"
  echo ""
  echo "Usage: ./.ai/scripts/merge-directories.sh [directory]"
  echo ""
  echo "Arguments:"
  echo "  directory     The directory to merge (e.g., session, status, codex)"
  echo ""
  echo "This script will:"
  echo "  1. Create temporary merge directories"
  echo "  2. Copy files from both root and .ai directories"
  echo "  3. Identify differences for manual review"
  echo ""
  echo "Examples:"
  echo "  ./.ai/scripts/merge-directories.sh session"
  echo ""
}

# Process a directory
process_directory() {
  local dir=$1
  
  # Validate directory
  if [ -z "$dir" ]; then
    echo "Error: Directory name is required"
    show_help
    exit 1
  fi
  
  # Check if both directories exist
  if [ ! -d "$dir" ]; then
    echo "Error: Root directory '$dir' not found"
    exit 1
  fi
  
  if [ ! -d ".ai/$dir" ]; then
    echo "Error: .ai directory '.ai/$dir' not found"
    exit 1
  fi
  
  echo "Processing directory: $dir"
  
  # Create temporary merge directories
  mkdir -p "temp_merge/${dir}_root"
  mkdir -p "temp_merge/${dir}_ai"
  mkdir -p "temp_merge/${dir}_merged"
  
  echo "Created temporary directories in temp_merge/"
  
  # Copy content to the merge directories
  cp -R "$dir"/ "temp_merge/${dir}_root/"
  cp -R ".ai/$dir"/ "temp_merge/${dir}_ai/"
  
  echo "Copied files to temporary directories"
  
  # Process files only in root directory
  echo "Processing files only in root directory..."
  for file in $(find "temp_merge/${dir}_root" -type f); do
    rel_path=$(echo "$file" | sed "s|temp_merge/${dir}_root/||")
    ai_file="temp_merge/${dir}_ai/$rel_path"
    
    if [ ! -f "$ai_file" ]; then
      # File only in root - copy to merged directory
      mkdir -p "$(dirname "temp_merge/${dir}_merged/$rel_path")"
      cp "$file" "temp_merge/${dir}_merged/$rel_path"
      echo "  Copied (root only): $rel_path"
    fi
  done
  
  # Process files only in .ai directory
  echo "Processing files only in .ai directory..."
  for file in $(find "temp_merge/${dir}_ai" -type f); do
    rel_path=$(echo "$file" | sed "s|temp_merge/${dir}_ai/||")
    root_file="temp_merge/${dir}_root/$rel_path"
    
    if [ ! -f "$root_file" ]; then
      # File only in .ai - copy to merged directory
      mkdir -p "$(dirname "temp_merge/${dir}_merged/$rel_path")"
      cp "$file" "temp_merge/${dir}_merged/$rel_path"
      echo "  Copied (.ai only): $rel_path"
    fi
  done
  
  # Find files that exist in both but differ
  echo "Finding files that exist in both directories but differ..."
  for file in $(find "temp_merge/${dir}_root" -type f); do
    rel_path=$(echo "$file" | sed "s|temp_merge/${dir}_root/||")
    ai_file="temp_merge/${dir}_ai/$rel_path"
    
    if [ -f "$ai_file" ]; then
      # File exists in both - check if identical
      if ! diff -q "$file" "$ai_file" > /dev/null; then
        # Files differ - note for manual merge
        echo "  DIFFERENCE FOUND: $rel_path"
        echo "    Root: $file"
        echo "    .ai:  $ai_file"
        echo "    Please manually merge these files"
        
        # Create a diff file for reference
        mkdir -p "$(dirname "temp_merge/${dir}_diffs/$rel_path")"
        diff -u "$file" "$ai_file" > "temp_merge/${dir}_diffs/$rel_path.diff"
      else
        # Files are identical - copy to merged directory
        mkdir -p "$(dirname "temp_merge/${dir}_merged/$rel_path")"
        cp "$file" "temp_merge/${dir}_merged/$rel_path"
        echo "  Copied (identical): $rel_path"
      fi
    fi
  done
  
  echo ""
  echo "Directory processing complete."
  echo "Next steps:"
  echo "1. Review the differences in temp_merge/${dir}_diffs/"
  echo "2. Manually merge files that differ"
  echo "3. Copy the merged files to .ai/$dir/"
  echo "4. Verify the merged content"
  echo ""
}

# Main script logic
if [ "$1" == "help" ] || [ "$1" == "--help" ] || [ "$1" == "-h" ]; then
  show_help
  exit 0
fi

process_directory "$1" 
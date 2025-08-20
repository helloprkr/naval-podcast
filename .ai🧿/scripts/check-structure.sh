#!/bin/bash

# DotAI Structure Checker
# This script checks for and prevents duplication of the .ai structure at the root level

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}DotAI Structure Checker${NC}"
echo "Ensuring proper .ai directory structure..."
echo

# Check if we're in the right directory (should have .ai folder)
if [ ! -d ".ai" ]; then
  echo -e "${RED}Error: .ai directory not found.${NC}"
  echo "Please run this script from the root of your project."
  exit 1
fi

# List of directories that should only exist inside .ai
AI_DIRS=(
  "actions"
  "blueprints"
  "codex"
  "components"
  "lib"
  "plugins"
  "rules"
  "scripts"
  "session"
  "snippets"
  "status"
  "templates"
)

# Check for duplicate directories at root
DUPLICATES_FOUND=false

for dir in "${AI_DIRS[@]}"; do
  if [ -d "$dir" ]; then
    DUPLICATES_FOUND=true
    echo -e "${YELLOW}Warning: Found duplicate directory at root: $dir${NC}"
    echo "This directory should only exist in .ai/"
    
    # Count files in both locations
    ROOT_FILES=$(find "$dir" -type f | wc -l)
    AI_FILES=$(find ".ai/$dir" -type f 2>/dev/null | wc -l || echo "0")
    
    echo "- Files in $dir: $ROOT_FILES"
    echo "- Files in .ai/$dir: $AI_FILES"
    
    # Check for unique files in root directory
    if [ "$ROOT_FILES" -gt 0 ]; then
      echo -e "${YELLOW}Checking for unique files in root/$dir that don't exist in .ai/$dir...${NC}"
      UNIQUE_FILES=0
      
      while IFS= read -r file; do
        rel_path="${file#$dir/}"
        if [ ! -f ".ai/$dir/$rel_path" ]; then
          UNIQUE_FILES=$((UNIQUE_FILES + 1))
          echo "  - Unique file: $file"
        fi
      done < <(find "$dir" -type f)
      
      echo "  Found $UNIQUE_FILES unique files."
      
      if [ "$UNIQUE_FILES" -gt 0 ]; then
        echo -e "${YELLOW}Would you like to copy these unique files to .ai/$dir? (y/n)${NC}"
        read -r response
        if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
          while IFS= read -r file; do
            rel_path="${file#$dir/}"
            if [ ! -f ".ai/$dir/$rel_path" ]; then
              mkdir -p "$(dirname ".ai/$dir/$rel_path")"
              cp "$file" ".ai/$dir/$rel_path"
              echo "  Copied: $file -> .ai/$dir/$rel_path"
            fi
          done < <(find "$dir" -type f)
        fi
      fi
      
      echo -e "${YELLOW}Would you like to remove the duplicate directory $dir? (y/n)${NC}"
      read -r response
      if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
        echo "Backing up $dir to backup/$(date +%Y%m%d_%H%M%S)_$dir..."
        mkdir -p "backup/$(date +%Y%m%d_%H%M%S)_$dir"
        cp -r "$dir"/* "backup/$(date +%Y%m%d_%H%M%S)_$dir/" 2>/dev/null || true
        rm -rf "$dir"
        echo "  Removed: $dir"
      fi
    fi
    
    echo
  fi
done

# Check for any timestamp-template.md at root
if [ -f "timestamp-template.md" ]; then
  DUPLICATES_FOUND=true
  echo -e "${YELLOW}Warning: Found timestamp-template.md at root${NC}"
  echo "This file should be in .ai/session/"
  
  if [ ! -f ".ai/session/timestamp-template.md" ]; then
    echo "Would you like to move this file to .ai/session/? (y/n)"
    read -r response
    if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
      cp "timestamp-template.md" ".ai/session/timestamp-template.md"
      rm "timestamp-template.md"
      echo "  Moved: timestamp-template.md -> .ai/session/timestamp-template.md"
    fi
  else
    echo "Would you like to remove this duplicate file? (y/n)"
    read -r response
    if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
      rm "timestamp-template.md"
      echo "  Removed: timestamp-template.md"
    fi
  fi
  
  echo
fi

# Check for .ai README.md
if [ ! -f ".ai/README.md" ]; then
  echo -e "${YELLOW}Warning: No README.md found in .ai directory${NC}"
  echo "Would you like to copy the main README.md to .ai/? (y/n)"
  read -r response
  if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
    cp "README.md" ".ai/README.md"
    echo "  Copied: README.md -> .ai/README.md"
  fi
  
  echo
fi

# Add this check to git pre-commit hook
echo -e "${BLUE}Would you like to add this check to your git pre-commit hook? (y/n)${NC}"
read -r response
if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
  HOOKS_DIR=".git/hooks"
  PRE_COMMIT="$HOOKS_DIR/pre-commit"
  
  mkdir -p "$HOOKS_DIR"
  
  # Create or append to pre-commit hook
  if [ -f "$PRE_COMMIT" ]; then
    # Check if our check is already in there
    if grep -q "DotAI Structure Checker" "$PRE_COMMIT"; then
      echo "Check already exists in pre-commit hook."
    else
      # Append our check
      echo >> "$PRE_COMMIT"
      echo "# DotAI Structure Checker" >> "$PRE_COMMIT"
      echo "bash .ai/scripts/check-structure.sh --quiet || exit 1" >> "$PRE_COMMIT"
      echo "Added check to existing pre-commit hook."
    fi
  else
    # Create new pre-commit hook
    cat > "$PRE_COMMIT" << 'EOF'
#!/bin/bash

# DotAI Structure Checker
bash .ai/scripts/check-structure.sh --quiet || exit 1
EOF
    chmod +x "$PRE_COMMIT"
    echo "Created new pre-commit hook with DotAI structure check."
  fi
fi

# Final status
if [ "$DUPLICATES_FOUND" = false ]; then
  echo -e "${GREEN}✓ All good! No duplicate directories found.${NC}"
  echo "Your project structure follows the DotAI Boiler guidelines."
else
  echo -e "${YELLOW}! Structure issues found.${NC}"
  echo "Please address the warnings above to ensure proper DotAI structure."
fi

echo
echo -e "${BLUE}DotAI Structure Checker Complete${NC}" 
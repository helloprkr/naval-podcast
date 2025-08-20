# Comprehensive Viewer Testing Suite Documentation

## Overview

The comprehensive testing suite (`test_viewers_complete.py` and `test_viewers_complete_safe.py`) validates both the D3.js and Streamlit viewers for the Atomic Ideas Graph project. It performs extensive checks on system requirements, file integrity, data consistency, and viewer functionality.

## Test Scripts

### 1. `test_viewers_complete.py`
- Full-featured test script with all dependency checks
- Requires pandas and requests modules
- Provides the most comprehensive validation

### 2. `test_viewers_complete_safe.py`
- Safe version that handles missing dependencies gracefully
- Can run even if pandas/requests are not installed
- Provides warnings for skipped tests due to missing modules

## Test Categories

### 1. System Requirements Check
- **Python Version**: Validates Python 3.7+
- **System Commands**: Checks for git, python3, pip3, lsof
- **Python Packages**: Tests for required modules:
  - streamlit
  - pandas
  - networkx
  - plotly
  - numpy
  - openai
  - sentence_transformers

### 2. Project Structure Validation
- **Core Directories**: Verifies essential directories exist
  - src/aig (source code)
  - docs (documentation)
  - data (datasets)
  - tests (test files)
- **Essential Files**: Checks for critical files
  - docs/viewer.html (D3.js viewer)
  - src/aig/viewer_app.py (Streamlit viewer)
  - requirements.txt
  - Makefile
  - data_presets.json

### 3. Data Integrity Validation
Tests three datasets:
- **Demo Dataset** (atomic_graph_demo/)
- **Naval Dataset** (atomic_graph_naval/)
- **Current Build** (atomic_graph/)

For each dataset, validates:
- Directory existence
- Required files (graph.json, ideas.csv, clips.csv, episodes.csv, edges.csv)
- JSON syntax validity
- CSV format validity

### 4. D3.js Viewer Tests
- **HTML Content**: Validates viewer.html contains required elements
  - D3.js library import
  - Graph container
  - Data loader function
  - Force simulation
- **HTTP Server**: Tests Python HTTP server functionality
- **Endpoint Accessibility**: Verifies URLs are accessible
  - /docs/viewer.html
  - /atomic_graph_demo/graph.json
  - /atomic_graph_naval/graph.json
  - /atomic_graph/graph.json

### 5. Streamlit Viewer Tests
- **App Content**: Validates viewer_app.py contains required components
  - Streamlit import
  - NetworkX import
  - Graph loading functionality
  - Layout options
  - Data presets support
- **Configuration**: Validates data_presets.json

### 6. Run Scripts Validation
Tests launch scripts:
- run_d3_viewer.sh
- run_naval_viewer.sh
- run_viewer.sh

For each script:
- Checks existence
- Validates executable permissions
- Verifies shebang line

### 7. URL and Path Accessibility
Tests data directory structure:
- data/naval/episodes.csv
- data/naval/transcripts/
- data/naval_50/episodes.csv
- data/naval_all/transcripts/
- data/naval_full/episodes.csv

## Output Format

### Test Results
Each test shows:
```
[✓ PASS] Test name
    ↳ Success details
    
[✗ FAIL] Test name
    ✗ Failure details
    ➜ FIX: Actionable fix command
```

### Summary Report
- **Test Results**: Total, passed, failed, pass rate
- **Coverage Statistics**: Files checked, URLs tested, data records
- **Failed Tests**: List of all failures
- **Warnings**: Non-critical issues
- **Actionable Fixes**: Grouped by category
  - Missing Files
  - Installation
  - Permissions
  - Data Issues
  - Configuration

### Quick Setup Guide
Provides step-by-step commands to fix common issues:
1. Install Python dependencies
2. Build graph data
3. Set script permissions
4. Test viewers

## Usage

### Basic Usage
```bash
# Run the safe version (works without all dependencies)
python3 test_viewers_complete_safe.py

# Run the full version (requires all dependencies)
python3 test_viewers_complete.py
```

### Exit Codes
- **0**: All tests passed
- **1**: One or more tests failed

### Color Coding
- 🟢 Green: Passed tests
- 🔴 Red: Failed tests
- 🟡 Yellow: Warnings
- 🔵 Blue: Section headers
- 🟦 Cyan: Fix commands

## Common Issues and Fixes

### Missing Python Packages
```bash
pip3 install -r requirements.txt
```

### Missing Data Files
```bash
make clean && make build
```

### Script Permission Issues
```bash
chmod +x run_*.sh
```

### Port Already in Use
```bash
# Kill process on port 8000
lsof -ti :8000 | xargs kill -9
```

### Empty or Invalid JSON Files
```bash
# Rebuild all data
make clean
make build
```

## Features

### Comprehensive Coverage
- Tests 65+ individual items
- Validates file integrity
- Checks network accessibility
- Verifies data consistency

### Smart Diagnostics
- Provides specific fix commands for each failure
- Groups fixes by category
- Offers quick setup guide

### Safe Execution
- Handles missing dependencies gracefully
- Cleans up resources (kills servers after testing)
- Provides fallback tests when modules are missing

### Clear Reporting
- Color-coded output for easy scanning
- Detailed statistics
- Actionable recommendations

## Best Practices

1. **Run Before Deployment**: Always run tests before deploying or sharing
2. **Fix Failures First**: Address failed tests before warnings
3. **Use Safe Version**: Start with safe version if unsure about dependencies
4. **Follow Quick Setup**: Use the provided setup guide for fastest resolution
5. **Check Regularly**: Run tests after major changes or updates

## Integration with CI/CD

The test script can be integrated into continuous integration:

```yaml
# Example GitHub Actions workflow
- name: Run viewer tests
  run: |
    python3 test_viewers_complete_safe.py
    if [ $? -ne 0 ]; then
      echo "Tests failed"
      exit 1
    fi
```

## Troubleshooting

### Tests Pass But Viewers Don't Work
- Check browser console for JavaScript errors
- Verify data files contain valid content (not just valid format)
- Ensure correct working directory when launching

### HTTP Server Tests Fail
- Check if port 8000 is already in use
- Verify Python has network permissions
- Try a different port in the test script

### Streamlit Tests Pass But App Fails
- Check Streamlit version compatibility
- Verify all data paths in data_presets.json are correct
- Look for runtime errors in streamlit.log

## Future Enhancements

Potential improvements to the test suite:
- Performance benchmarks
- Data quality metrics
- Browser automation tests
- API endpoint testing
- Load testing for viewers
- Cross-platform compatibility checks
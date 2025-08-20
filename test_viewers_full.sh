#!/bin/bash
# Comprehensive Testing Script for Atomic Ideas Graph Viewers
# Tests all components with detailed diagnostics

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m' # No Color

# Test counters
TOTAL_TESTS=0
PASSED_TESTS=0
FAILED_TESTS=0

# Arrays to store results
declare -a FAILURES
declare -a WARNINGS

# Print functions
print_header() {
    echo -e "\n${BLUE}${BOLD}================================================================================${NC}"
    echo -e "${BLUE}${BOLD}                              $1${NC}"
    echo -e "${BLUE}${BOLD}================================================================================${NC}\n"
}

print_section() {
    echo -e "\n${BLUE}${BOLD}$1${NC}"
    echo -e "${BLUE}$(printf '─%.0s' {1..${#1}})${NC}"
}

test_result() {
    local test_name="$1"
    local result="$2"
    local details="$3"
    
    ((TOTAL_TESTS++))
    
    if [ "$result" = "pass" ]; then
        ((PASSED_TESTS++))
        echo -e "  [${GREEN}PASS${NC}] $test_name"
        [ -n "$details" ] && echo -e "        ✓ $details"
    else
        ((FAILED_TESTS++))
        echo -e "  [${RED}FAIL${NC}] $test_name"
        [ -n "$details" ] && echo -e "        ✗ $details"
        FAILURES+=("$test_name: $details")
    fi
}

# Test if file exists
test_file() {
    local filepath="$1"
    local description="$2"
    
    if [ -f "$filepath" ]; then
        test_result "File exists: $description" "pass" "$filepath"
        return 0
    else
        test_result "File exists: $description" "fail" "Missing: $filepath"
        return 1
    fi
}

# Test if directory exists
test_dir() {
    local dirpath="$1"
    local description="$2"
    
    if [ -d "$dirpath" ]; then
        test_result "Directory exists: $description" "pass" "$dirpath"
        return 0
    else
        test_result "Directory exists: $description" "fail" "Missing: $dirpath"
        return 1
    fi
}

# Test JSON validity
test_json() {
    local filepath="$1"
    local description="$2"
    
    if [ ! -f "$filepath" ]; then
        test_result "JSON valid: $description" "fail" "File not found"
        return 1
    fi
    
    if python3 -m json.tool "$filepath" > /dev/null 2>&1; then
        local count=$(python3 -c "import json; print(len(json.load(open('$filepath'))))" 2>/dev/null)
        test_result "JSON valid: $description" "pass" "$count top-level keys"
        return 0
    else
        test_result "JSON valid: $description" "fail" "Invalid JSON format"
        return 1
    fi
}

# Test CSV file
test_csv() {
    local filepath="$1"
    local description="$2"
    
    if [ ! -f "$filepath" ]; then
        test_result "CSV valid: $description" "fail" "File not found"
        return 1
    fi
    
    local lines=$(wc -l < "$filepath" | tr -d ' ')
    local headers=$(head -n1 "$filepath" | tr ',' '\n' | wc -l | tr -d ' ')
    test_result "CSV valid: $description" "pass" "$lines lines, $headers columns"
    return 0
}

# Test graph structure
test_graph_structure() {
    local graph_file="$1"
    local dataset_name="$2"
    
    if [ ! -f "$graph_file" ]; then
        return 1
    fi
    
    # Check for required keys
    local has_nodes=$(python3 -c "import json; g=json.load(open('$graph_file')); print('nodes' in g)" 2>/dev/null)
    local has_links=$(python3 -c "import json; g=json.load(open('$graph_file')); print('links' in g)" 2>/dev/null)
    
    if [ "$has_nodes" = "True" ] && [ "$has_links" = "True" ]; then
        local node_count=$(python3 -c "import json; print(len(json.load(open('$graph_file'))['nodes']))" 2>/dev/null)
        local link_count=$(python3 -c "import json; print(len(json.load(open('$graph_file'))['links']))" 2>/dev/null)
        test_result "Graph structure: $dataset_name" "pass" "Nodes: $node_count, Links: $link_count"
        return 0
    else
        test_result "Graph structure: $dataset_name" "fail" "Missing nodes or links"
        return 1
    fi
}

# Test Python module availability
test_python_module() {
    local module="$1"
    
    if python3 -c "import $module" 2>/dev/null; then
        test_result "Python module: $module" "pass" "Available"
        return 0
    else
        test_result "Python module: $module" "fail" "Not installed"
        return 1
    fi
}

# Test port availability
test_port() {
    local port="$1"
    
    if lsof -i :$port > /dev/null 2>&1; then
        test_result "Port $port availability" "fail" "Port in use"
        return 1
    else
        test_result "Port $port availability" "pass" "Port available"
        return 0
    fi
}

# Test HTTP server
test_http_server() {
    local port=8000
    
    # Kill any existing server
    lsof -ti :$port | xargs kill -9 2>/dev/null
    sleep 1
    
    # Start server
    python3 -m http.server $port > /dev/null 2>&1 &
    local server_pid=$!
    sleep 2
    
    # Test if server is running
    if curl -s -o /dev/null -w "%{http_code}" "http://localhost:$port/docs/viewer.html" | grep -q "200"; then
        test_result "HTTP server test" "pass" "Server running on port $port"
        
        # Test graph file accessibility
        for graph in "atomic_graph_demo/graph.json" "atomic_graph_naval/graph.json" "atomic_graph/graph.json"; do
            if curl -s -o /dev/null -w "%{http_code}" "http://localhost:$port/$graph" | grep -q "200"; then
                test_result "HTTP access: $graph" "pass" "Accessible via HTTP"
            else
                test_result "HTTP access: $graph" "fail" "Not accessible"
            fi
        done
        
        kill $server_pid 2>/dev/null
        return 0
    else
        test_result "HTTP server test" "fail" "Server failed to start"
        kill $server_pid 2>/dev/null
        return 1
    fi
}

# Main testing function
main() {
    print_header "ATOMIC IDEAS GRAPH VIEWER TEST SUITE"
    echo "Testing from: $(pwd)"
    echo "Date: $(date)"
    
    # Test 1: Core Files
    print_section "Testing Core Files"
    test_file "docs/viewer.html" "D3.js viewer"
    test_file "src/aig/viewer_app.py" "Streamlit viewer"
    test_file "run_d3_viewer.sh" "D3 run script"
    test_file "run_naval_viewer.sh" "Streamlit run script"
    test_file "requirements.txt" "Python requirements"
    test_file "data_presets.json" "Data presets config"
    
    # Test 2: Datasets
    print_section "Testing Datasets"
    
    echo -e "\n  ${BOLD}Demo Dataset:${NC}"
    test_file "atomic_graph_demo/graph.json" "Demo graph"
    test_file "atomic_graph_demo/ideas.csv" "Demo ideas"
    test_file "atomic_graph_demo/clips.csv" "Demo clips"
    if [ -f "atomic_graph_demo/graph.json" ]; then
        test_json "atomic_graph_demo/graph.json" "Demo graph JSON"
        test_graph_structure "atomic_graph_demo/graph.json" "Demo"
    fi
    test_csv "atomic_graph_demo/ideas.csv" "Demo ideas"
    test_csv "atomic_graph_demo/clips.csv" "Demo clips"
    
    echo -e "\n  ${BOLD}Naval Full Dataset:${NC}"
    test_file "atomic_graph_naval/graph.json" "Naval graph"
    test_file "atomic_graph_naval/ideas.csv" "Naval ideas"
    test_file "atomic_graph_naval/clips.csv" "Naval clips"
    if [ -f "atomic_graph_naval/graph.json" ]; then
        test_json "atomic_graph_naval/graph.json" "Naval graph JSON"
        test_graph_structure "atomic_graph_naval/graph.json" "Naval"
    fi
    test_csv "atomic_graph_naval/ideas.csv" "Naval ideas"
    test_csv "atomic_graph_naval/clips.csv" "Naval clips"
    
    echo -e "\n  ${BOLD}Current Build:${NC}"
    test_file "atomic_graph/graph.json" "Current graph"
    test_file "atomic_graph/ideas.csv" "Current ideas"
    test_file "atomic_graph/clips.csv" "Current clips"
    if [ -f "atomic_graph/graph.json" ]; then
        test_json "atomic_graph/graph.json" "Current graph JSON"
        test_graph_structure "atomic_graph/graph.json" "Current"
    fi
    test_csv "atomic_graph/ideas.csv" "Current ideas"
    test_csv "atomic_graph/clips.csv" "Current clips"
    
    # Test 3: Python Dependencies
    print_section "Testing Python Dependencies"
    test_python_module "streamlit"
    test_python_module "networkx"
    test_python_module "pandas"
    test_python_module "numpy"
    
    # Test 4: Network and Servers
    print_section "Testing Network Requirements"
    test_port 8000
    test_port 8501
    
    # Test 5: D3.js Viewer
    print_section "Testing D3.js Viewer"
    if [ -f "docs/viewer.html" ]; then
        test_http_server
    fi
    
    # Test 6: Scripts are executable
    print_section "Testing Script Permissions"
    for script in "run_d3_viewer.sh" "run_naval_viewer.sh" "switch_data.sh"; do
        if [ -f "$script" ]; then
            if [ -x "$script" ]; then
                test_result "Executable: $script" "pass" "Has execute permission"
            else
                test_result "Executable: $script" "fail" "Missing execute permission"
                chmod +x "$script"
                WARNINGS+=("Fixed: Added execute permission to $script")
            fi
        fi
    done
    
    # Summary
    print_header "TEST RESULTS SUMMARY"
    echo -e "Total Tests: ${BOLD}$TOTAL_TESTS${NC}"
    echo -e "Passed: ${GREEN}${BOLD}$PASSED_TESTS${NC}"
    echo -e "Failed: ${RED}${BOLD}$FAILED_TESTS${NC}"
    
    if [ ${#FAILURES[@]} -gt 0 ]; then
        echo -e "\n${RED}${BOLD}FAILURES:${NC}"
        for failure in "${FAILURES[@]}"; do
            echo -e "  • $failure"
        done
    fi
    
    if [ ${#WARNINGS[@]} -gt 0 ]; then
        echo -e "\n${YELLOW}${BOLD}WARNINGS:${NC}"
        for warning in "${WARNINGS[@]}"; do
            echo -e "  • $warning"
        done
    fi
    
    # Recommendations
    if [ $FAILED_TESTS -gt 0 ]; then
        print_header "RECOMMENDED FIXES"
        
        # Check for missing dependencies
        if [[ " ${FAILURES[@]} " =~ "Python module" ]]; then
            echo -e "${BOLD}1. Install missing Python packages:${NC}"
            echo -e "   ${GREEN}pip install -r requirements.txt${NC}"
            echo ""
        fi
        
        # Check for missing data files
        if [[ " ${FAILURES[@]} " =~ "atomic_graph" ]] && [[ " ${FAILURES[@]} " =~ "Missing:" ]]; then
            echo -e "${BOLD}2. Generate missing graph data:${NC}"
            echo -e "   ${GREEN}make build${NC}"
            echo -e "   Or: ${GREEN}python -m aig.cli build data/naval${NC}"
            echo ""
        fi
        
        # Check for port issues
        if [[ " ${FAILURES[@]} " =~ "Port in use" ]]; then
            echo -e "${BOLD}3. Free up blocked ports:${NC}"
            echo -e "   ${GREEN}lsof -ti :8000 | xargs kill -9${NC}"
            echo -e "   ${GREEN}lsof -ti :8501 | xargs kill -9${NC}"
            echo ""
        fi
    else
        echo -e "\n${GREEN}${BOLD}✓ All tests passed! Both viewers are ready to use.${NC}"
    fi
    
    # Quick start
    echo -e "\n${BOLD}Quick Start Commands:${NC}"
    echo -e "  • D3.js viewer:      ${BLUE}./run_d3_viewer.sh${NC}"
    echo -e "  • Streamlit viewer:  ${BLUE}./run_naval_viewer.sh${NC}"
    echo -e "  • Switch datasets:   ${BLUE}./switch_data.sh${NC}"
    echo -e "  • Run tests again:   ${BLUE}./test_viewers_full.sh${NC}"
    
    # Return appropriate exit code
    [ $FAILED_TESTS -eq 0 ] && exit 0 || exit 1
}

# Run main function
main
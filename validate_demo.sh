#!/bin/bash
# Naval-Project Demo Validation Script

echo "🔍 Naval-Project Demo Validation"
echo "================================"

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if we're in the right directory
if [ ! -f "atomic_graph_naval/ideas.csv" ]; then
    echo -e "${RED}❌ Error: Not in Naval-Project directory${NC}"
    echo "Please run from: /Users/maximvs/Desktop/__2025_Jordan Jobs/Naval-Project"
    exit 1
fi

echo -e "\n1. Checking Data Files..."
echo "-------------------------"

# Check Naval dataset files
if [ -f "atomic_graph_naval/graph.json" ]; then
    size=$(ls -lh atomic_graph_naval/graph.json | awk '{print $5}')
    echo -e "${GREEN}✅ graph.json exists (${size})${NC}"
else
    echo -e "${RED}❌ graph.json missing${NC}"
fi

if [ -f "atomic_graph_naval/ideas.csv" ]; then
    count=$(($(wc -l < atomic_graph_naval/ideas.csv) - 1))
    echo -e "${GREEN}✅ ideas.csv exists (${count} ideas)${NC}"
    if [ $count -eq 3126 ]; then
        echo -e "${GREEN}   ✓ Correct idea count!${NC}"
    else
        echo -e "${YELLOW}   ⚠ Expected 3126 ideas, found ${count}${NC}"
    fi
else
    echo -e "${RED}❌ ideas.csv missing${NC}"
fi

echo -e "\n2. Checking Servers..."
echo "----------------------"

# Check HTTP server
if curl -s -f http://localhost:8000/docs/viewer.html > /dev/null 2>&1; then
    echo -e "${GREEN}✅ D3.js viewer accessible at http://localhost:8000/docs/viewer.html${NC}"
else
    echo -e "${RED}❌ D3.js viewer not accessible${NC}"
    echo "   Run: python3 -m http.server 8000"
fi

# Check Streamlit
if curl -s -f http://localhost:8501 > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Streamlit viewer accessible at http://localhost:8501${NC}"
else
    echo -e "${RED}❌ Streamlit viewer not accessible${NC}"
    echo "   Run: streamlit run src/aig/viewer_app.py"
fi

echo -e "\n3. Testing D3.js Viewer..."
echo "--------------------------"

# Test if D3.js can load Naval data
if curl -s "http://localhost:8000/atomic_graph_naval/graph.json" | head -c 50 | grep -q "nodes"; then
    echo -e "${GREEN}✅ Naval graph.json loadable via HTTP${NC}"
else
    echo -e "${YELLOW}⚠ Cannot load Naval graph.json via HTTP${NC}"
fi

echo -e "\n4. Quick URLs for Testing:"
echo "--------------------------"
echo "D3.js Viewer: http://localhost:8000/docs/viewer.html?data=atomic_graph_naval/graph.json"
echo "Streamlit:    http://localhost:8501"

echo -e "\n5. Server Status:"
echo "-----------------"
ps aux | grep -E "python.*http.server|streamlit" | grep -v grep | while read line; do
    if echo "$line" | grep -q "http.server"; then
        echo -e "${GREEN}✅ HTTP server running (PID: $(echo $line | awk '{print $2}'))${NC}"
    elif echo "$line" | grep -q "streamlit"; then
        echo -e "${GREEN}✅ Streamlit running (PID: $(echo $line | awk '{print $2}'))${NC}"
    fi
done

echo -e "\n✨ Validation Complete!"
echo "======================"
echo -e "\nTo start the demo:"
echo -e "1. ${YELLOW}python3 -m http.server 8000${NC} (in terminal 1)"
echo -e "2. ${YELLOW}streamlit run src/aig/viewer_app.py${NC} (in terminal 2)"
echo -e "3. Open the URLs shown above in your browser"
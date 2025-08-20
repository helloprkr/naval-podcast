#!/bin/bash

echo "Testing D3.js Viewer URLs..."
echo "=============================="
echo

# Test if server is running
echo "1. Checking if HTTP server is running on port 8000..."
if curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/ | grep -q "200"; then
    echo "✓ Server is running"
else
    echo "✗ Server is NOT running"
    echo "  Run: python3 -m http.server 8000"
    exit 1
fi
echo

# Test viewer HTML
echo "2. Testing viewer HTML..."
VIEWER_STATUS=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/docs/viewer.html)
if [ "$VIEWER_STATUS" = "200" ]; then
    echo "✓ Viewer accessible at: http://localhost:8000/docs/viewer.html"
else
    echo "✗ Viewer NOT accessible (Status: $VIEWER_STATUS)"
fi
echo

# Test demo data
echo "3. Testing demo graph data..."
DEMO_STATUS=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/atomic_graph_demo/graph.json)
if [ "$DEMO_STATUS" = "200" ]; then
    DEMO_SIZE=$(curl -s http://localhost:8000/atomic_graph_demo/graph.json | wc -c)
    echo "✓ Demo data accessible (size: $DEMO_SIZE bytes)"
    echo "  Path: atomic_graph_demo/graph.json"
else
    echo "✗ Demo data NOT accessible (Status: $DEMO_STATUS)"
fi
echo

# Test naval data
echo "4. Testing naval graph data..."
NAVAL_STATUS=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/atomic_graph_naval/graph.json)
if [ "$NAVAL_STATUS" = "200" ]; then
    NAVAL_SIZE=$(curl -s http://localhost:8000/atomic_graph_naval/graph.json | wc -c)
    echo "✓ Naval data accessible (size: $NAVAL_SIZE bytes)"
    echo "  Path: atomic_graph_naval/graph.json"
else
    echo "✗ Naval data NOT accessible (Status: $NAVAL_STATUS)"
fi
echo

echo "=============================="
echo "WORKING URLs:"
echo
echo "1. Open viewer:"
echo "   http://localhost:8000/docs/viewer.html"
echo
echo "2. Viewer with demo data:"
echo "   http://localhost:8000/docs/viewer.html?data=../atomic_graph_demo/graph.json"
echo
echo "3. Viewer with naval data:"
echo "   http://localhost:8000/docs/viewer.html?data=../atomic_graph_naval/graph.json"
echo
echo "OR use the input field in the viewer to load:"
echo "   - ../atomic_graph_demo/graph.json"
echo "   - ../atomic_graph_naval/graph.json"
echo
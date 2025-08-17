#!/bin/bash
# Script to run the D3.js graph viewer

# Navigate to the project root directory
cd "$(dirname "$0")"

# Kill any existing server on port 8000
lsof -ti :8000 | xargs kill -9 2>/dev/null

echo "Starting HTTP server on port 8000..."
echo "Server running from: $(pwd)"
echo ""

# Start the HTTP server from project root
python3 -m http.server 8000 &
SERVER_PID=$!

# Wait a moment for server to start
sleep 2

# Open the viewer in default browser
echo "Opening viewer at http://localhost:8000/docs/viewer.html"
open http://localhost:8000/docs/viewer.html 2>/dev/null || xdg-open http://localhost:8000/docs/viewer.html 2>/dev/null || echo "Please open http://localhost:8000/docs/viewer.html in your browser"

echo ""
echo "Server is running with PID: $SERVER_PID"
echo "Press Ctrl+C to stop the server"
echo ""
echo "Available graph files:"
echo "  - atomic_graph_demo/graph.json (default)"
echo "  - atomic_graph_naval/graph.json" 
echo "  - atomic_graph/graph.json"
echo ""
echo "To load a different graph, enter the path in the input field and click 'Load'"

# Wait for user to stop the server
wait $SERVER_PID
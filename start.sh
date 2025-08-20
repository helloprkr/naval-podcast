#!/bin/bash

# Quick start script for Naval Atomic Ideas Graph

echo "╔════════════════════════════════════════╗"
echo "║  Naval Atomic Ideas Graph - Launcher  ║"
echo "╚════════════════════════════════════════╝"
echo ""

# Function to open URL in browser
open_browser() {
    if [[ "$OSTYPE" == "darwin"* ]]; then
        open "$1"
    elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
        xdg-open "$1"
    else
        echo "Please open $1 in your browser"
    fi
}

# Start server in background
echo "🚀 Starting server..."
./run_server.sh &
SERVER_PID=$!

# Wait for server to be ready
echo "⏳ Waiting for server to be ready..."
for i in {1..30}; do
    if curl -s http://localhost:8001/api/status > /dev/null 2>&1; then
        echo "✅ Server is ready!"
        break
    fi
    sleep 1
done

# Open browser
echo "🌐 Opening browser..."
sleep 1
open_browser "http://localhost:8001/ui/app.html"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "Server is running at http://localhost:8001"
echo "UI is available at http://localhost:8001/ui/app.html"
echo ""
echo "Press Ctrl+C to stop the server"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Keep script running
wait $SERVER_PID
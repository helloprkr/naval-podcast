#!/bin/bash

# Naval Atomic Ideas Graph - Server Startup Script

echo "🚀 Starting Naval Atomic Ideas Graph Server..."

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate virtual environment
source .venv/bin/activate

# Check if dependencies are installed
if ! python -c "import fastapi" 2>/dev/null; then
    echo "📥 Installing dependencies..."
    pip install -q --upgrade pip
    pip install -q -r backend/requirements.txt
fi

# Create necessary directories
mkdir -p data/naval/transcripts atomic_graph assets docs

# Start the server
echo "✨ Server starting at http://localhost:8001"
echo "📊 Open UI at http://localhost:8001/ui/app.html"
echo ""
echo "Press Ctrl+C to stop the server"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Run uvicorn with reload for development
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8001 --reload
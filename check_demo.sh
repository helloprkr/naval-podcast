#!/bin/bash

echo "🔍 Checking Naval Atomic Ideas Graph Demo Status..."
echo "================================================"
echo ""

# Check Streamlit
if curl -s http://localhost:8501 > /dev/null; then
    echo "✅ Streamlit viewer is running at: http://localhost:8501"
    echo "   Instructions: Update file paths in sidebar to:"
    echo "   - Graph: atomic_graph_demo/graph.json"
    echo "   - Ideas: atomic_graph_demo/ideas.csv"
    echo "   - Clips: atomic_graph_demo/clips.csv"
else
    echo "❌ Streamlit viewer is NOT running"
fi

echo ""

# Check D3.js viewer
if curl -s http://localhost:8000 > /dev/null; then
    echo "✅ D3.js viewer is running at: http://localhost:8000/viewer.html?data=../atomic_graph_demo/graph.json"
    echo "   Direct link to demo graph: http://localhost:8000/viewer.html?data=../atomic_graph_demo/graph.json"
else
    echo "❌ HTTP server for D3.js viewer is NOT running"
fi

echo ""
echo "📊 Demo Data Available:"
ls -lh atomic_graph_demo/ 2>/dev/null | grep -E "(ideas|edges|graph)" | awk '{print "   - " $9 " (" $5 ")"}'

echo ""
echo "🎯 Quick Actions:"
echo "1. Open Streamlit: open http://localhost:8501"
echo "2. Open D3.js viewer: open 'http://localhost:8000/viewer.html?data=../atomic_graph_demo/graph.json'"
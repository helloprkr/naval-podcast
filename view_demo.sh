#!/bin/bash
# Script to view the demo results

echo "🚀 Naval Atomic Ideas Graph Demo Viewer"
echo "======================================"
echo ""
echo "📊 Demo Statistics:"
echo "- Ideas extracted: $(wc -l < atomic_graph_demo/ideas.csv) ideas"
echo "- Connections: $(wc -l < atomic_graph_demo/edges.csv) edges"
echo "- Clips: $(wc -l < atomic_graph_demo/clips.csv) clips"
echo ""
echo "📄 Index Card Preview:"
echo "----------------------"
head -n 14 atomic_graph_demo/leverage_card.md
echo ""
echo "🌐 Viewer Options:"
echo "1. Streamlit viewer is running at: http://localhost:8501"
echo "2. For static D3.js viewer, run: python3 -m http.server 8000 -d docs"
echo "   Then open: http://localhost:8000/viewer.html?data=../atomic_graph_demo/graph.json"
echo ""
echo "Press Ctrl+C to stop the viewer."
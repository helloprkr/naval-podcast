# 🎉 Naval Atomic Ideas Graph Demo is Running!

Both viewers are now active and ready to explore the atomic ideas extracted from Naval's podcast.

## 🌐 Interactive Viewers

### 1. Streamlit App (Recommended)
**URL:** http://localhost:8501

**How to use:**
1. Open http://localhost:8501 in your browser
2. In the sidebar, you'll see three file path inputs
3. Update them to use the demo data:
   - Graph JSON path: `atomic_graph_demo/graph.json`
   - Ideas CSV path: `atomic_graph_demo/ideas.csv`
   - Clips CSV path: `atomic_graph_demo/clips.csv`
4. Click the "Load Data" button
5. Explore the graph, search ideas, and view quotes!

**Features:**
- Interactive graph visualization
- Search ideas by label
- Filter by centrality score
- View all quotes for each idea
- See PMI connections between ideas

### 2. D3.js Static Viewer
**URL:** http://localhost:8000/viewer.html?data=../atomic_graph_demo/graph.json

**Features:**
- Force-directed graph layout
- Hover to see idea labels
- Drag nodes to reorganize
- Visual representation of idea connections

## 📊 Demo Data Summary
- **44 atomic ideas** extracted including:
  - "Code and media are permissionless leverage"
  - "They're the leverage of the new rich"
  - "Specific knowledge"
  - "Judgment"
  - "Compound interest"
- **211 semantic connections** with PMI scores
- **Sample editorial output** at `atomic_graph_demo/leverage_card.md`

## 🛑 To Stop the Demo
Run these commands:
```bash
# Kill the Streamlit server
pkill -f streamlit

# Kill the HTTP server
pkill -f "python3 -m http.server"
```

## 🚀 To Process More Data
To run on Naval's real podcast catalog:
```bash
# Bootstrap real episodes
PYTHONPATH=src python -m aig.cli bootstrap --out data/naval_all

# Build the full graph
PYTHONPATH=src python -m aig.cli build \
  --episodes data/naval_all/episodes.csv \
  --transcripts data/naval_all/transcripts \
  --out atomic_graph_full
```

Enjoy exploring Naval's ideas network!
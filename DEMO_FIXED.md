# 🎉 Naval Atomic Ideas Graph Demo - FIXED AND RUNNING!

Both viewers have been fixed and are now fully operational.

## ✅ Issue Fixes Applied

1. **Streamlit Import Error**: Fixed relative imports in viewer_app.py
2. **D3.js Path Error**: Server now runs from project root for proper file access

## 🌐 Working Demo URLs

### 1. Streamlit Interactive Viewer
**URL:** http://localhost:8501

**Instructions:**
1. Open http://localhost:8501 in your browser
2. In the left sidebar, enter these exact paths:
   - Graph JSON path: `atomic_graph_demo/graph.json`
   - Ideas CSV path: `atomic_graph_demo/ideas.csv`
   - Clips CSV path: `atomic_graph_demo/clips.csv`
3. Click the "Load Data" button
4. Explore the interactive features!

**Features Available:**
- 📊 Interactive graph visualization
- 🔍 Search ideas by label
- 📈 Filter by centrality scores (0.09-0.29)
- 💬 View all quotes for each idea
- 🔗 Explore PMI connections between concepts

### 2. D3.js Force-Directed Graph
**URL:** http://localhost:8000/docs/viewer.html

**Instructions:**
1. Open http://localhost:8000/docs/viewer.html
2. The input field should show: `atomic_graph_demo/graph.json`
3. Click "Load" button
4. Interact with the graph:
   - Drag nodes to reorganize
   - Hover to see idea labels
   - Watch the force simulation settle

## 📊 Demo Data Overview

From the sample Naval podcast transcript, we extracted:

- **44 Atomic Ideas** including:
  - "leverage force" - Leverage is a force multiplier for your efforts
  - "code media" - Code and media are permissionless leverage  
  - "specific knowledge" - Knowledge that cannot be trained for
  - "judgment underrated" - Judgment is more important than hard work
  - "compound marvelous" - Compound interest is a marvelous force

- **211 Semantic Connections** with PMI scores ranging from 2.05 to 2.86

- **Key Concept Clusters**:
  - Leverage & wealth creation
  - Specific knowledge & accountability
  - Judgment & decision-making
  - Long-term games & compound returns

## 🚀 Quick Commands

```bash
# Check demo status
./check_demo.sh

# View sample editorial output
cat atomic_graph_demo/leverage_card.md

# Process more episodes (if you want to expand the demo)
PYTHONPATH=src python -m aig.cli bootstrap --out data/naval_more --limit 10
PYTHONPATH=src python -m aig.cli build \
  --episodes data/naval_more/episodes.csv \
  --transcripts data/naval_more/transcripts \
  --out atomic_graph_expanded
```

## 🛠 Technical Details

- **Embedding Model**: all-MiniLM-L6-v2 (384 dimensions)
- **Clustering Threshold**: 0.65 cosine similarity
- **Co-occurrence Window**: 5 sentences
- **PMI Calculation**: log2((P(A,B) * N) / (P(A) * P(B)))

The demo showcases the complete pipeline from transcript → embeddings → ideas → graph → editorial tools!
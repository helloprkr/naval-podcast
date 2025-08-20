# Naval-Project Final Demo Guide

## Quick Start (2 minutes)

### 1. Start the Servers
Open Terminal and navigate to the project directory:
```bash
cd "/Users/maximvs/Desktop/__2025_Jordan Jobs/Naval-Project"
```

Start both viewers:
```bash
# In Terminal window 1 - Start HTTP server for D3.js viewer
python3 -m http.server 8000

# In Terminal window 2 - Start Streamlit viewer
streamlit run src/aig/viewer_app.py
```

### 2. Access the Viewers

#### D3.js Interactive Graph Viewer
- Open your browser to: http://localhost:8000/docs/viewer.html
- The Naval dataset (3,126 ideas) will load automatically
- You can also append `?data=atomic_graph_naval/graph.json` to the URL

#### Streamlit Idea Explorer
- Open your browser to: http://localhost:8501
- Select "Naval Full Dataset (3,126 ideas)" from the dropdown (should be default)
- Explore ideas by browsing, searching, or filtering

## Features Overview

### D3.js Viewer (http://localhost:8000/docs/viewer.html)
```
┌─────────────────────────────────────────────────────────┐
│ Atomic Ideas Graph    [graph.json path] [Load]         │
├─────────────────────────────────────────────────────────┤
│                                                         │
│                    ○ ─ ─ ─ ○                          │
│                   ╱         ╲                          │
│                  ○     ●     ○                         │
│                   ╲   ╱ ╲   ╱                          │
│                    ○ ─ ─ ─ ○                          │
│                                                         │
│  • Interactive force-directed graph                     │
│  • Drag nodes to rearrange                            │
│  • Hover to see idea labels                           │
│  • Node size = importance                             │
│  • Edge thickness = connection strength                │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

**Controls:**
- **Drag nodes**: Click and drag to reposition
- **Zoom**: Mouse wheel or trackpad pinch
- **Pan**: Click and drag on empty space
- **Hover**: See idea details in tooltip

### Streamlit Viewer (http://localhost:8501)
```
┌─────────────────────────────────────────────────────────┐
│ 🔮 Atomic Ideas Explorer                               │
├─────────────────────────────────────────────────────────┤
│ Dataset: [Naval Full Dataset (3,126 ideas) ▼]          │
│                                                         │
│ Search: [_________________________] 🔍                 │
│                                                         │
│ ┌─────────────────────────────────────┐                │
│ │ Idea #1234                          │                │
│ │ "Knowledge creates wealth..."       │                │
│ │ Episodes: infinity-2, vitalik       │                │
│ │ Centrality: 0.85                    │                │
│ └─────────────────────────────────────┘                │
│                                                         │
│ [Previous] Page 1 of 313 [Next]                        │
└─────────────────────────────────────────────────────────┘
```

**Features:**
- **Dataset Selection**: Choose between Demo (43), Naval (3,126), or Current
- **Search**: Full-text search across all idea quotes
- **Pagination**: Browse all ideas 10 at a time
- **Metrics**: See centrality scores and episode sources

## Validation Checklist

### ✅ D3.js Viewer Validation
1. Navigate to http://localhost:8000/docs/viewer.html
2. Confirm the graph loads (should see nodes and edges)
3. Try dragging a node - it should move and edges should follow
4. Hover over nodes - tooltips should appear
5. Check browser console (F12) - no errors should appear

### ✅ Streamlit Viewer Validation
1. Navigate to http://localhost:8501
2. Check the dataset dropdown shows "Naval Full Dataset (3,126 ideas)"
3. Verify the idea count shows 3,126 total ideas
4. Try searching for "knowledge" - results should appear
5. Navigate through pages - should have 313 pages total

## Troubleshooting

### Issue: "Connection refused" or "Can't reach page"
**Solution:** Make sure both servers are running:
```bash
# Check if servers are running
ps aux | grep -E "python.*http.server|streamlit" | grep -v grep

# If not running, restart them:
# Terminal 1:
cd "/Users/maximvs/Desktop/__2025_Jordan Jobs/Naval-Project"
python3 -m http.server 8000

# Terminal 2:
cd "/Users/maximvs/Desktop/__2025_Jordan Jobs/Naval-Project"
streamlit run src/aig/viewer_app.py
```

### Issue: D3.js viewer shows "Failed to fetch"
**Solution:** 
1. Ensure you're accessing via http://localhost:8000, not file://
2. Check that atomic_graph_naval/graph.json exists:
   ```bash
   ls -la atomic_graph_naval/graph.json
   ```
3. Try manually loading with full path:
   - Enter `atomic_graph_naval/graph.json` in the input field
   - Click "Load"

### Issue: Streamlit shows wrong number of ideas
**Solution:**
1. Refresh the page (Cmd+R or Ctrl+R)
2. Make sure "Naval Full Dataset" is selected
3. Check the CSV file:
   ```bash
   wc -l atomic_graph_naval/ideas.csv
   # Should show 3127 (3126 + header)
   ```

### Issue: Port already in use
**Solution:**
```bash
# Find and kill existing processes
lsof -i :8000  # Find process using port 8000
lsof -i :8501  # Find process using port 8501

# Kill the process (replace PID with actual number)
kill -9 PID

# Or use the helper script:
./server_status.sh
```

### Issue: Module not found errors
**Solution:**
```bash
# Activate virtual environment
source .venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt
```

## Advanced Usage

### Switching Datasets
Use the switch_data.sh script to change the current dataset:
```bash
./switch_data.sh naval_full  # Use Naval dataset
./switch_data.sh demo        # Use demo dataset
```

### Custom Data URLs
For D3.js viewer, you can load different datasets:
- Demo: http://localhost:8000/docs/viewer.html?data=atomic_graph_demo/graph.json
- Naval: http://localhost:8000/docs/viewer.html?data=atomic_graph_naval/graph.json
- Current: http://localhost:8000/docs/viewer.html?data=atomic_graph/graph.json

### Building New Datasets
To process new transcripts:
```bash
# Add transcripts to data/your_dataset/transcripts/
# Create episodes.csv in data/your_dataset/
# Run the build process:
python -m aig.cli build --data-dir data/your_dataset --output-dir atomic_graph_new
```

## Project Structure
```
Naval-Project/
├── atomic_graph_naval/     # Naval dataset (3,126 ideas)
│   ├── graph.json         # D3.js graph data
│   ├── ideas.csv          # All extracted ideas
│   └── clips.csv          # Source clips
├── docs/
│   └── viewer.html        # D3.js viewer
├── src/aig/
│   └── viewer_app.py      # Streamlit viewer
└── data_presets.json      # Dataset configurations
```

## Success Indicators

You'll know everything is working when:
1. ✅ D3.js viewer shows an interactive graph at http://localhost:8000/docs/viewer.html
2. ✅ Streamlit shows "3,126 total ideas" at http://localhost:8501
3. ✅ You can search, browse, and interact with both viewers
4. ✅ No errors appear in browser console or terminal

## Need Help?

1. Check the terminal windows for error messages
2. Look at the browser console (F12) for JavaScript errors
3. Verify file permissions: `ls -la atomic_graph_naval/`
4. Ensure you're in the correct directory
5. Try the automated test script: `./test_viewers_simple.py`

---

**Quick Test Commands:**
```bash
# Test everything is set up correctly
cd "/Users/maximvs/Desktop/__2025_Jordan Jobs/Naval-Project"
curl -s http://localhost:8000/docs/viewer.html | grep -q "Atomic Ideas Graph" && echo "✅ D3 server OK" || echo "❌ D3 server not running"
curl -s http://localhost:8501 | grep -q "Atomic Ideas Explorer" && echo "✅ Streamlit OK" || echo "❌ Streamlit not running"
```

Enjoy exploring Naval's 3,126 atomic ideas!
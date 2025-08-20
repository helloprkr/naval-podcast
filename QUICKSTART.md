# Naval Atomic Ideas Graph - Quick Start Guide

## 🚀 One-Command Start

```bash
./start.sh
```

This will:
1. Create virtual environment (if needed)
2. Install dependencies
3. Start the server
4. Open the UI in your browser

## 📊 Manual Access

If the browser doesn't open automatically:
- **UI**: http://localhost:8001/ui/app.html
- **API**: http://localhost:8001/api/status

## 🎯 Pipeline Workflow

Once the UI is open, follow these steps in order:

### 1. Bootstrap Catalog
- Click **"1) Bootstrap Catalog"**
- Set limit (0 = all episodes, or specify a number for testing)
- Fetches episodes and transcripts from nav.al

### 2. Build Graph
- Click **"2) Build Graph"**
- Adjust threshold (τ) and window (W) if needed
- Default: τ=0.78, W=5
- Creates the atomic ideas graph

### 3. Curate Clips
- Enter a seed idea (e.g., "leverage", "wealth", "happiness")
- Set k (number of clips to select)
- Click **"3) Curate Clips"**
- Selects best quotes based on multiple quality factors

### 4. Generate Copy Kit
- Click **"4) Generate Copy Kit"**
- Creates titles, hooks, descriptions, threads, and captions
- All content is optimized for different platforms

### 5. (Optional) Render Video
- Click **"5) Render Cross-cut Video"**
- Requires ffmpeg and yt-dlp installed on your system
- Creates a compilation video from selected clips

### 6. Weekly Report
- Click **"Weekly Report"**
- Generates editorial insights and graph analysis

## 🔍 Graph Interaction

- **Click nodes** to set them as seed ideas
- **Drag nodes** to reposition
- **Scroll** to zoom in/out
- Node size = centrality
- Edge thickness = PMI strength

## 📁 Output Files

All outputs are saved to:
- `atomic_graph/` - Main outputs (CSVs, JSON, picks)
- `atomic_graph/copykit/` - Generated copy
- `data/naval/` - Downloaded episodes and transcripts
- `assets/` - Media files (if video rendering is used)

## 🛠 Troubleshooting

### Server won't start
```bash
# Kill any existing processes
pkill -f uvicorn

# Try a different port
python -m uvicorn backend.main:app --port 8002
```

### Missing dependencies
```bash
source .venv/bin/activate
pip install -r backend/requirements.txt
```

### Graph not loading
1. Ensure you've run Bootstrap first
2. Then run Build Graph
3. Check browser console for errors

## 🎨 Customization

### Adjust Curation Weights
Edit weights in the curation API call to prioritize different factors:
- `readability`: How easy to understand
- `specificity`: How unique/specific
- `proximity`: How related to seed idea
- `centrality`: How important in graph
- `length`: Clip duration suitability

### Change Graph Parameters
- **Threshold (τ)**: Higher = fewer, stronger connections
- **Window (W)**: Larger = consider more distant co-occurrences

## 📊 API Endpoints

- `GET /api/status` - System status
- `POST /api/bootstrap` - Fetch episodes
- `POST /api/build` - Build graph
- `POST /api/curate` - Score and select clips
- `POST /api/copykit` - Generate copy
- `POST /api/cut-video` - Create video
- `POST /api/weekly-report` - Generate report
- `GET /api/graph` - Get graph data
- `GET /api/ideas` - Get ideas list
- `GET /api/edges` - Get edges list
- `GET /api/clips` - Get clips list
- `GET /api/picks` - Get selected picks

## 🚪 Stopping the Server

Press `Ctrl+C` in the terminal where the server is running.

---

For more details, see the main README.md
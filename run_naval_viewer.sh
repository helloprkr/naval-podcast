#!/bin/bash
# Script to run the Streamlit viewer with Naval's full dataset

# Navigate to the directory containing this script
cd "$(dirname "$0")"

echo "🚀 Launching Naval Podcast Atomic Ideas Graph Viewer..."
echo "📊 Loading full Naval dataset (3,126 ideas)"
echo ""
echo "The viewer will automatically load the Naval dataset on startup."
echo "You can switch between datasets using the preset selector in the sidebar."
echo ""

# Run the viewer app
streamlit run src/aig/viewer_app.py
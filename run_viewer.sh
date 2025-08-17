#!/bin/bash
# Script to run the Streamlit viewer app

# Navigate to the directory containing this script
cd "$(dirname "$0")"

# Run the viewer app
streamlit run src/aig/viewer_app.py
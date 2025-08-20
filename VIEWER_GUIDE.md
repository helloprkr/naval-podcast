# Streamlit Viewer Guide

## Quick Start

To view the full Naval podcast dataset (3,126 ideas):

```bash
./run_naval_viewer.sh
```

The viewer will automatically load the Naval dataset on startup.

## Available Datasets

1. **Naval Full Dataset** (3,126 ideas) - Complete Naval podcast dataset
   - Path: `atomic_graph_naval/`
   - Default dataset, loads automatically

2. **Demo Dataset** (43 ideas) - Small test dataset
   - Path: `atomic_graph_demo/`
   - Good for testing and understanding the system

3. **Current Build** - Most recent build output
   - Path: `atomic_graph/`
   - Contains whatever was last built with the CLI

## Switching Datasets

1. Use the **preset selector** in the sidebar
2. Choose your dataset from the dropdown
3. Click "Load Preset" to switch

## Manual Loading

If you have custom data paths:
1. Enter the paths in the text fields
2. Click "Load Data"

## Troubleshooting

If the viewer shows only 43 ideas instead of 3,126:
- You're viewing the demo dataset
- Use the preset selector to switch to "Naval Full Dataset"
- Or restart with `./run_naval_viewer.sh`

## Features

- **Search**: Find ideas by label
- **Explore**: Click on ideas to see connections
- **Quotes**: View best quotes for each idea
- **Statistics**: See graph metrics in the sidebar
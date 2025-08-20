1#!/usr/bin/env bash
set -euo pipefail

echo "🚀 Setting up Atomic Ideas Graph for Naval's Podcast"
echo "=================================================="

# Check Python version
python_version=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
echo "✓ Python version: $python_version"

# Create virtual environment
echo "📦 Creating virtual environment..."
python3 -m venv .venv
source .venv/bin/activate

# Upgrade pip
echo "📦 Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo "📦 Installing dependencies..."
pip install -r requirements.txt

# Run tests
echo "🧪 Running tests..."
python -m pytest -q || echo "⚠️  Some tests failed, but continuing..."

# Create output directories
echo "📁 Creating output directories..."
mkdir -p data/naval/transcripts
mkdir -p atomic_graph

echo ""
echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "1. Activate the virtual environment: source .venv/bin/activate"
echo "2. Bootstrap Naval's catalog: python -m aig.cli bootstrap --out data/naval"
echo "3. Build the graph: python -m aig.cli build --episodes data/naval/episodes.csv --transcripts data/naval/transcripts --out atomic_graph"
echo "4. Explore with Streamlit: streamlit run src/aig/viewer_app.py"
echo ""
echo "Or use the Makefile shortcuts:"
echo "  make bootstrap  # Download Naval's content"
echo "  make build      # Build the graph"
echo "  make streamlit  # Launch interactive viewer"
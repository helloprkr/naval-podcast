# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is the Naval Podcast Atomic Ideas Graph project - a Python application that processes Naval Ravikant's podcast transcripts to extract atomic ideas and build a network graph showing relationships between concepts.

## Architecture

The project follows a pipeline architecture:
1. **Bootstrap** → Fetch episodes from official sources
2. **Segment** → Parse transcripts into sentences with timing
3. **Embed** → Generate semantic embeddings (all-MiniLM-L6-v2)
4. **Induce Ideas** → Cluster similar sentences into atomic concepts
5. **Build Graph** → Create edges based on co-occurrence and PMI
6. **Export** → Generate CSVs and graph.json
7. **Editorial** → Create index cards and cross-cut EDLs

## Key Technologies

- **Python 3.9+** with type hints
- **sentence-transformers** for embeddings
- **NetworkX** for graph operations
- **Pandas** for data processing
- **scikit-learn** for TF-IDF
- **Typer** for CLI
- **Rich** for terminal UI

## Development Commands

```bash
# Set up development environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -e .

# Run the full pipeline
aig build

# Bootstrap episode data
aig bootstrap

# Generate editorial content
aig editorial-index-card <idea_label>
aig editorial-crosscut <idea_label>

# Run tests
pytest tests/ -v

# Type checking
mypy src/aig --strict

# Code formatting
black src/ tests/
isort src/ tests/
```

## Project Structure

```
src/aig/
├── segment.py       # Transcript parsing
├── embed.py         # Embedding generation with cache
├── ideas.py         # Greedy clustering algorithm
├── graph.py         # Co-occurrence graph building
├── export.py        # CSV and JSON export
├── editorial.py     # Index cards and EDL generation
├── bootstrap.py     # Fetch episodes from sources
└── cli.py          # Command-line interface

data/naval/          # Bootstrapped podcast data
atomic_graph/        # Pipeline outputs
sample_data/         # Test transcripts
```

## Important Implementation Notes

1. **Embedding Cache**: The embed module uses pickle caching in `data/embeddings/` to avoid recomputing embeddings. Clear this directory if you modify the embedding model.

2. **Window Size**: Co-occurrence uses a 5-sentence sliding window by default. This is configurable but affects graph density.

3. **PMI Calculation**: Uses log2((P(A,B) * N) / (P(A) * P(B))) with smoothing to handle zero probabilities.

4. **Seed Ideas**: The system has predefined important concepts (leverage, compounding, specific knowledge, etc.) used for editorial content generation.

5. **Current State**: The project specification exists in `Idea.md` but needs to be extracted into individual Python files for implementation.

## Data Flow

1. **Input**: SRT/TXT transcripts in `data/naval/episodes/`
2. **Intermediate**: Embeddings cached in `data/embeddings/`
3. **Output**: CSVs and graph.json in `atomic_graph/`
4. **Editorial**: Markdown and CSV files for content creation

## Testing Approach

- Unit tests for each module in `tests/`
- Integration test for full pipeline
- Sample data in `sample_data/` for consistent testing
- Mock external API calls (YouTube, embeddings)
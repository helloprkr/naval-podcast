# Atomic Ideas Graph (AIG) — Naval

This repo bootstraps Naval's podcast catalog (episodes + transcripts), induces **atomic ideas**, builds a **PMI graph**, and emits **editorial assets** for weekly cross‑cuts.

## Quickstart
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1) Bootstrap catalog (episodes.csv + transcripts/)
aig bootstrap --out data/naval

# 2) Build graph + CSVs
aig build --episodes data/naval/episodes.csv --transcripts data/naval/transcripts --out atomic_graph

# 3) Editorial assets
aig editorial-index-card --graph atomic_graph/graph.json --ideas atomic_graph/ideas.csv --clips atomic_graph/clips.csv --seed "leverage" --out atomic_graph/index_card.md --neighbors 3 --quotes 5
aig editorial-crosscut  --graph atomic_graph/graph.json --ideas atomic_graph/ideas.csv --clips atomic_graph/clips.csv --seed "leverage" --out atomic_graph/crosscut_edl.csv --neighbors 3 --quotes 5

# 4) View graph (simple D3 viewer)
python -m http.server -d docs 9876
# open http://localhost:9876/viewer.html?data=../atomic_graph/graph.json

Inputs & Outputs

Input: auto‑bootstrapped from official sources (see NAVAL_RESOURCES.md).

Outputs (in atomic_graph/):

ideas.csv, edges.csv, clips.csv, episodes.csv, graph.json

Editorial:

index_card.md (seed + 3 neighbors + 5 quotes)

crosscut_edl.csv (for Descript/Premiere/Resolve import)

Key defaults

Embeddings: all-MiniLM-L6-v2

Greedy idea induction (centroid cosine ≥ 0.78)

Edges: sliding window W=5 (PMI computed over windowed co-occurrences)

Representative quotes ≤ 240 chars

Stable idea_id: slug(label) + first sentence sid hex

See NAVAL_RESOURCES.md for links to official feeds, channel, and canonical posts.
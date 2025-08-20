# Architectural Decisions

## Edge Schema Standardization

### Decision
Standardize on `source_id` and `target_id` column names for all edge DataFrames.

### Rationale
- The codebase had inconsistent usage: some modules expected `source/target`, others `source_id/target_id`
- This mismatch was causing cascade failures in Curate, CopyKit, and Weekly Report features
- `*_id` suffix is more explicit and consistent with other ID columns (`idea_id`, `clip_id`, etc.)

### Implementation
- Added `normalize_edges()` function in utils.py to handle legacy data
- All new code uses `source_id/target_id` exclusively
- Backward compatibility maintained through automatic conversion

## Concept Cards Architecture

### Decision
Implement Concept Cards as a deterministic, non-LLM feature that provides rich context for each idea.

### Rationale
- Users need more than 1-2 word labels to understand concepts
- LLM dependency would add latency and cost
- Deterministic approach ensures reproducibility
- Leverages existing TF-IDF and graph data

### Components
1. **Summary**: Top TF-IDF sentences from cluster (≤400 chars)
2. **Quotes**: Best representative clips with timestamps
3. **Neighbors**: Related concepts with relationship explanations
4. **Aliases**: Similar/duplicate concepts
5. **Timeline**: First/last occurrence and frequency
6. **Stance**: Sentiment and certainty metrics

## Sentiment Analysis Approach

### Decision
Use optional VADER with rule-based fallback for stance analysis.

### Rationale
- VADER is lightweight and domain-appropriate for podcast content
- Rule-based fallback ensures functionality without external dependencies
- Stance metrics (polarity, certainty) add editorial value
- No heavy ML dependencies required

### Implementation
- Try importing VADER; if unavailable, use lexicon-based approach
- Certainty scoring from hedging/intensifier word lists
- Aggregate at idea level for meaningful insights

## Error Handling Strategy

### Decision
Implement explicit validation with detailed error messages at API boundaries.

### Rationale
- Previous `[object Object]` errors were unhelpful for debugging
- Users need clear guidance on what went wrong
- Validation at API layer prevents cascade failures
- Better UX through actionable error messages

### Implementation
- File existence checks before processing
- Column validation for required fields
- HTTPException with detailed messages
- Frontend displays actual error text

## Clustering Improvements

### Decision
Add post-processing merge pass for highly similar clusters (cosine ≥ 0.90).

### Rationale
- Original clustering creates too many micro-ideas
- Similar concepts get split unnecessarily
- Merging improves coherence without losing granularity
- Threshold of 0.90 is conservative to avoid over-merging

### Implementation
- Compute centroid embeddings per cluster
- Merge pairs above threshold
- Re-assign clip memberships
- Regenerate labels after merging

## Quote Context Windows

### Decision
Include ±5 seconds of context with quotes but keep as text-only.

### Rationale
- Context helps understand quotes better
- 5 seconds balances context vs. brevity
- Text-only avoids video editing complexity
- Can be extended to video cuts later if needed

## Testing Philosophy

### Decision
Combination of unit tests for critical functions and E2E manual testing for workflows.

### Rationale
- Unit tests catch regressions in core logic
- E2E testing validates user workflows
- Manual testing important for UI/UX aspects
- Automated where possible, manual where necessary

### Test Data
- Use `atomic_graph_demo/` for consistent test fixtures
- Sample data in `sample_data/` for unit tests
- Real Naval data for integration testing

## Module Dependencies

### Decision
Minimize circular dependencies through careful module structure.

### Rationale
- Circular imports cause maintenance headaches
- Clear dependency graph improves testability
- Each module should have single responsibility

### Dependency Flow
```
utils.py (base utilities)
    ↓
editorial.py (core functions)
    ↓
cards.py + sentiment.py (new features)
    ↓
curation.py + report.py (business logic)
    ↓
backend/main.py (API layer)
    ↓
docs/app.html (UI)
```

## File Organization

### Decision
Keep generated artifacts in `atomic_graph/` with subdirectories for different outputs.

### Rationale
- Single location for all outputs
- Easy to clean/reset
- Subdirectories prevent clutter
- Clear separation from source data

### Structure
```
atomic_graph/
├── ideas.csv
├── edges.csv
├── clips.csv
├── graph.json
├── picks.csv
├── copykit/
│   ├── titles.json
│   ├── hooks.json
│   └── ...
└── weekly.md
```
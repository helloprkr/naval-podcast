# Session: Naval AIG Schema Fixes and Concept Enhancement

## Purpose
Restore full functionality to the Naval Atomic Ideas Graph application by fixing schema mismatches and implementing enhanced concept cards for better content creation value.

## Context
The Naval AIG system is experiencing critical failures in the Curate → CopyKit → Weekly Report pipeline due to schema mismatches between data export and consumption modules. Additionally, the current concept labeling system produces 1-2 word TF-IDF n-grams instead of nuanced, contextual understanding needed for valuable content creation.

### Current Error State
- Curate step fails with "Internal Server Error" due to edge column mismatch
- CopyKit fails because no picks.csv is generated
- Weekly Report fails on same schema issues
- Auto-cut shows as unavailable (ffmpeg/yt-dlp missing but non-blocking)

### Technical Root Cause
- `src/aig/export.py` exports edges with `source_id`/`target_id` columns
- `src/aig/curation.py` expects `source`/`target` columns
- `src/aig/report.py` has same column expectation mismatch

## Files and Components

### Core Pipeline Modules
- `src/aig/export.py` - Data export with schema definition
- `src/aig/curation.py` - Clip scoring and selection (failing)
- `src/aig/ideas.py` - Concept induction and labeling
- `src/aig/graph.py` - Edge computation with PMI scoring
- `src/aig/report.py` - Weekly report generation (failing)

### API Layer
- `backend/main.py` - FastAPI endpoints for 1-5 pipeline
- `docs/app.html` - Frontend interface and error display

### Enhancement Targets
- New: `src/aig/utils.py` - Schema normalization utilities
- New: `src/aig/cards.py` - Concept card generation
- New: `src/aig/sentiment.py` - Stance/sentiment analysis

## Requirements

### Immediate Schema Fixes
1. Unify edge column naming across all consumers
2. Add defensive schema validation with clear error messages
3. Ensure backward compatibility with existing data

### Concept Enhancement Goals
1. Replace 1-2 word labels with multi-sentence concept summaries
2. Add stance/sentiment modeling (polarity, certainty)
3. Include neighbor relationship explanations
4. Enhance quote selection with context windows
5. Provide temporal/episode context for citations

### Success Criteria
1. Complete 1→5 pipeline functions without errors
2. Concept cards show rich, contextual information
3. CopyKit generates meaningful content from enhanced concepts
4. Weekly reports include nuanced concept analysis
5. UI displays enhanced concept information clearly

## Notes

### Design Principles
- Maintain deterministic, non-LLM approach for reliability
- Use TF-IDF and statistical methods for concept enhancement
- Keep computational requirements reasonable for real-time use
- Preserve existing data formats where possible

### Implementation Strategy
1. **Phase 1**: Schema fixes for immediate functionality restoration
2. **Phase 2**: Concept card system implementation
3. **Phase 3**: UI integration and testing
4. **Phase 4**: Advanced features (stance analysis, context windows)

## Timeline
- **Session 1**: Schema fixes and pipeline restoration (2-3 hours)
- **Session 2**: Concept card implementation (3-4 hours)
- **Session 3**: UI integration and testing (2-3 hours)
- **Total Estimated**: 7-10 hours across multiple sessions

## Resources
- [Naval Podcast Episodes](./atomic_graph_naval/) - Real data for testing
- [Demo Data](./atomic_graph_demo/) - Smaller dataset for development
- [Project Logs](./user_logs.txt) - User-reported error details
- [Codebase Analysis](../analysis/) - Understanding current architecture

## Questions
1. Should we maintain both old and new column schemas for compatibility?
2. What level of concept detail balances automation with quality?
3. How should stance analysis integrate with existing PMI scoring?
4. Should concept cards be cached or generated on-demand?

---

**Session Initialized**: 2025-08-20 18:51:50 UTC
**Related Status**: [2025-08-20.md](../status/2025-08-20.md)

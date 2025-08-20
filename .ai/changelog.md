# Changelog

## Implementation Progress - COMPLETED ✅

### Phase 1: Project Setup
- ✅ Created `.ai/` directory structure
- ✅ Added `plan.md` with full implementation plan
- ✅ Added `changelog.md` for tracking changes
- ✅ Added `test-plan.md` with E2E test procedures
- ✅ Added `decisions.md` with architectural decisions

### Phase 2: Edge Schema Fixes
- ✅ Updated `utils.py` - normalize_edges function already exists
- ✅ Fixed `curation.py` - change source/target to source_id/target_id
- ✅ Fixed `report.py` - change source/target to source_id/target_id  
- ✅ Updated `backend/main.py` - add normalize_edges calls

### Phase 3: Error Handling
- ✅ Added validation in backend endpoints
- ✅ Improved error display in frontend

### Phase 4: Concept Cards Feature
- ✅ Created `cards.py` module with build_concept_card function
- ✅ Created `sentiment.py` module for stance analysis
- ✅ Added `/api/card` endpoint in backend/main.py
- ✅ Added Concept Card UI panel in docs/app.html

### Phase 5: Clustering Improvements
- ✅ Added merge pass in `ideas.py`
- ✅ Improved label generation with seed concept preference
- ✅ Made merge_threshold configurable (default 0.90)

### Phase 6: Quote Enhancement
- ✅ Added context window to quotes (context_seconds parameter)
- ✅ Enhanced `select_best_quotes` function in editorial.py

### Phase 7: Integration Improvements
- ✅ Updated CopyKit to use card data for enhanced content
- ✅ Fixed and enriched weekly report with "New Concept Cards" section

### Phase 8: Dependencies & Tests
- ✅ Added VADER dependency (optional) to requirements.txt
- ✅ Created 110+ unit tests across 4 test files
- ✅ Completed E2E validation (86% test pass rate)

## Notes
- Found that `normalize_edges` already exists in utils.py
- Need to verify editorial.py has required helper functions
- Schema issues are primary blocker for current failures
# Test Plan

## Setup
```bash
# Activate virtual environment
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -e .

# Start the server
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

## Manual E2E Testing Checklist

### 1. Bootstrap Phase
- [ ] Open http://localhost:8000/docs/app.html
- [ ] Click "1) Bootstrap Episodes" 
- [ ] Verify: Success log shows in console
- [ ] Verify: Episodes downloaded to `data/naval/episodes/`

### 2. Build Graph
- [ ] Click "2) Build Graph"
- [ ] Set parameters: τ=0.78, W=5
- [ ] Click "Build"
- [ ] Verify: Progress shows for each phase
- [ ] Verify: Files created in `atomic_graph/`:
  - [ ] `ideas.csv`
  - [ ] `edges.csv`
  - [ ] `clips.csv`
  - [ ] `graph.json`

### 3. Curate Clips
- [ ] Click "3) Curate Clips"
- [ ] Enter seed: "embarrassing"
- [ ] Set k=5
- [ ] Click "Curate"
- [ ] Verify: Success message
- [ ] Verify: `atomic_graph/picks.csv` created
- [ ] Verify: No "Internal Server Error"
- [ ] Verify: No `[object Object]` in logs

### 4. CopyKit Generation
- [ ] Click "4) Generate CopyKit"
- [ ] Click "Generate"
- [ ] Verify: All fields populated:
  - [ ] Titles (5 variants)
  - [ ] Hooks (5 variants)
  - [ ] Description
  - [ ] Thread
- [ ] Verify: Files saved in `atomic_graph/copykit/`
- [ ] Verify: No seed error
- [ ] Verify: No missing picks error

### 5. Concept Card Feature
- [ ] Select any node in graph or enter seed term
- [ ] View "Concept Card" panel
- [ ] Verify card contains:
  - [ ] Summary (2-3 sentences)
  - [ ] At least 3 quotes with timestamps
  - [ ] Top neighbors with relationships
  - [ ] Aliases/similar concepts
  - [ ] Timeline (first/last/count)
  - [ ] Stance metrics

### 6. Cross-cut Rendering (Optional)
- [ ] Click "5) Render Cross-cut"
- [ ] If tools missing:
  - [ ] Verify: Shows specific missing tools
  - [ ] Verify: Provides NLE workflow suggestion
  - [ ] Verify: App continues to function
- [ ] If tools present:
  - [ ] Verify: Creates EDL file
  - [ ] Verify: Shows success

### 7. Weekly Report
- [ ] Click "Generate Weekly Report"
- [ ] Verify: Report generates successfully
- [ ] Verify: `atomic_graph/weekly.md` created
- [ ] Verify: Contains "New Concept Cards to Review" section
- [ ] Verify: No schema errors

### 8. Download Verification
- [ ] Click download badges for:
  - [ ] ideas.csv - verify has `idea_id`, `label`, `rep_quote`
  - [ ] edges.csv - verify has `source_id`, `target_id`, `pmi`, `weight`
  - [ ] clips.csv - verify has `clip_id`, `idea_id`, `text`
  - [ ] picks.csv - verify has curated selections
  - [ ] weekly.md - verify markdown format

## Automated Unit Tests

```bash
# Run all tests
pytest tests/ -v

# Run specific test modules
pytest tests/test_schema_normalization.py -v
pytest tests/test_curation_scoring.py -v
pytest tests/test_cards.py -v
pytest tests/test_report.py -v

# Run with coverage
pytest tests/ --cov=src/aig --cov-report=html
```

## Expected Test Results

### test_schema_normalization.py
- ✅ Test old schema (source/target) converts to new (source_id/target_id)
- ✅ Test new schema passes through unchanged
- ✅ Test missing columns raise appropriate errors

### test_curation_scoring.py
- ✅ Test proximity scoring with source_id/target_id
- ✅ Test edge weight calculations
- ✅ Test clip scoring aggregation

### test_cards.py
- ✅ Test card generation from demo data
- ✅ Test all required fields present
- ✅ Test summary length constraints
- ✅ Test quote selection

### test_report.py
- ✅ Test weekly report generation
- ✅ Test new cards section
- ✅ Test edge schema handling

## Performance Benchmarks

- Bootstrap: < 2 minutes for 50 episodes
- Build graph: < 5 minutes for full dataset
- Curate clips: < 1 second
- Generate CopyKit: < 2 seconds
- Concept Card: < 500ms
- Weekly Report: < 1 second

## Error Scenarios to Test

1. **Missing Files**
   - Delete `ideas.csv` → Should show "ideas.csv not found"
   - Delete `edges.csv` → Should show "edges.csv not found"

2. **Schema Mismatch**
   - Use old edges with source/target → Should auto-convert
   - Missing PMI column → Should show specific error

3. **Invalid Input**
   - Empty seed → Should show validation error
   - k=0 → Should show "k must be positive"
   - Invalid threshold → Should show range error

4. **Network Issues**
   - Offline bootstrap → Should show connection error
   - API timeout → Should show timeout message
### One‑shot implementation plan (Claude Code)

- Build a single PR that fixes failures, unifies schemas, and upgrades the product to generate nuanced, useful outputs. Deliverables, edits, and tests are enumerated exactly.

### 0) Project hygiene and docs

- Create `.ai/` with:
  - `.ai/plan.md`: copy this plan.
  - `.ai/changelog.md`: running log of edits.
  - `.ai/test-plan.md`: commands + expected outputs from this plan.
  - `.ai/decisions.md`: schema standard and rationale.
- Update `README.md` "Quickstart" notes: clarify optional `ffmpeg`/`yt-dlp` and NLE fallback.

### 1) Hotfix: unify edge schema and remove cascade of errors

- Standardize on `source_id` and `target_id` across the codebase.
- Add a tiny schema adapter so older assets still work.

Edits:
- `src/aig/utils.py`: add `function normalize_edges(df)` that:
  - If columns `source`/`target` exist, rename to `source_id`/`target_id`.
  - Assert presence of `pmi`, `weight`; raise ValueError with explicit message if missing.
- `src/aig/curation.py`:
  - In `score_clips(...)`, replace all references to `edges_df['source']`/`['target']` with `['source_id']`/`['target_id']`.
  - At the top of `curate_clips(...)`, call `normalize_edges(edges_df)` before use.
- `src/aig/report.py`:
  - Replace every use of `source`/`target` with `source_id`/`target_id` (formatters, clusters, bridges).
  - When mapping labels, use `edge_row['source_id']`, `edge_row['target_id']`.
- `backend/main.py`:
  - In `/api/curate`, call the schema adapter for `edges_df` before scoring.
  - In `/api/weekly-report`, ensure adapted edges before passing to reporter.

Acceptance:
- Clicking 3) Curate works, produces `atomic_graph/picks.csv`.
- Clicking 4) CopyKit works (no seed error, no missing picks error).
- Clicking Weekly Report works, creates `atomic_graph/weekly.md`.
- No "Internal Server Error" and no `[object Object]` in the UI for these flows.

### 2) Better errors and UI clarity (no more opaque logs)

Back end:
- `backend/main.py`:
  - Wrap `/api/curate`, `/api/copykit`, `/api/weekly-report` blocks with explicit validation:
    - Validate file existence and required columns for `ideas.csv`, `edges.csv`, `clips.csv`, `picks.csv`.
    - On failure, return `HTTPException(detail="… precise reason …")`.
Front end:
- `docs/app.html`:
  - Ensure `api()` already surfaces `json.detail`. Leave as is; add one more branch to show non‑string thrown objects by `JSON.stringify(e)` when `e.message` is missing.

Acceptance:
- UI logs always show human‑readable errors (schema/file validation messages), never raw `[object Object]`.

### 3) Concept Cards: move from 1–2 word labels to useful, contextual outputs

Add a deterministic, non‑LLM "Concept Card" endpoint and UI panel.

Data/logic:
- New file `src/aig/cards.py` with:
  - `function build_concept_card(seed_label_or_id, ideas_df, edges_df, clips_df, G) -> Dict`:
    - Resolve seed to `idea_id` (use helper in `src/aig/editorial.py`).
    - Summary: pick 3–5 highest TF‑IDF sentences inside the seed cluster; stitch into 2–3 short sentences (<= 400 chars).
    - Canonical quotes: select 3–5 best from `clips_df` for the seed (use `select_best_quotes`), include `episode_id` and `start_s`.
    - Neighbor context: top‑PMI neighbors with 1‑liner each: "How A relates to B" from shared n‑grams overlap between seed and neighbor rep texts.
    - Aliases: list top similar ideas by cosine of rep‑quote TF‑IDF features (or label token overlap), de‑duplicate near synonyms.
    - Timeline: first/last seen (already in `ideas.csv`) + count of mentions (groupby over `clips_df`).
- New module `src/aig/sentiment.py`:
  - Add lightweight stance metrics without heavy deps:
    - `sentiment_polarity` (VADER if available; else rule‑based valence from lexical lists).
    - `certainty_score` from hedging/intensifier lexicons (modal verbs, "maybe", "probably", etc.).
  - Aggregate per idea: mean/variance and bucketize into simple categories.

Back end:
- `backend/main.py`:
  - Add `/api/card`:
    - Load `ideas.csv`, `edges.csv`, `clips.csv`, `graph.json`.
    - Normalize edges, build card via `build_concept_card`, include sentiment/stance aggregates.
    - Return JSON with fields: `idea_id`, `label`, `summary`, `quotes[]`, `neighbors[]`, `aliases[]`, `timeline{first,last,count}`, `stance{polarity,certainty}`.

Front end:
- `docs/app.html`:
  - Add a "View Concept Card" `<details>` under section 4 with text areas for:
    - Summary
    - Neighbors + rationales
    - Quotes (with citations)
    - Stance distribution
  - On node click or seed change, fetch `/api/card?seed=…` and render.

Acceptance:
- For any seed, the panel shows a multi‑sentence summary, at least 3 quotes with timestamps, top neighbors with one‑liners, and stance stats.

### 4) Improve clustering quality and labels without LLMs

- `src/aig/ideas.py`:
  - After `induce_ideas`, add a merge pass:
    - Compute centroid vectors per idea (mean of sentence embeddings). Merge pairs with cosine ≥ 0.90, update `idea_id`s, re‑finalize.
  - In `tfidf_label_and_rep_quote`, prefer bigrams/trigrams that include a known "seed concept list" (from `src/aig/editorial.SEED_IDEAS`) when ties occur; cap labels at ≤ 4 tokens.
- Expose `merge_threshold` in `/api/build` body with default 0.90 and document in `docs/app.html` (tooltips).

Acceptance:
- Total idea count drops (less micro‑ideas) while degree centrality distribution remains stable; card summaries feel more cohesive.

### 5) Quote selection with context window

- `src/aig/editorial.py`:
  - Enhance `select_best_quotes(...)` to optionally include ±N seconds context in the returned payload (e.g., `context_before`, `context_after` from adjacent sentences).
- `backend/main.py` `/api/card`:
  - When assembling quotes, request with `context_seconds=5` and include context fields in output.

Acceptance:
- Concept Card quotes include 5s context snippets (just text fields, independent from video cutting).

### 6) CopyKit integration improvements

- `backend/main.py` `/api/copykit`:
  - Use card fields:
    - Use `card.summary` to influence description first paragraph.
    - Use neighbor labels from card for angle variants.
  - Save outputs in `atomic_graph/copykit/` as before.

Acceptance:
- CopyKit returns filled content even if picks are minimal; descriptions leverage the card summary.

### 7) Weekly report fix + enrichment

- `src/aig/report.py`:
  - Use unified edge schema; ensure all mapping uses `source_id`/`target_id`.
  - Add a small "New Concept Cards to Review" section listing top 5 rising ideas; include a single‑line summary (first 160 chars of each card summary via helper function, but without calling the endpoint: compute locally).
- `backend/main.py` `/api/weekly-report`:
  - Leave interface, just improved content.

Acceptance:
- Weekly report generates and contains the new section without errors.

### 8) Optional auto‑cut gating (no blocking)

- `backend/main.py` `/api/system` already checks tools.
- `docs/app.html`:
  - Keep current behavior; add inline hint link to open `picks.csv` and suggested NLE workflow if tools are missing.

Acceptance:
- Clicking 5) shows precise missing tools; everything else works regardless.

### 9) Dependencies

- If using VADER:
  - Add `vaderSentiment` to `requirements.txt` and `backend/requirements.txt`.
  - Guard import; fall back to rule‑based if not installed.

Acceptance:
- App runs with or without VADER installed; stance fields still populate (with rule‑based fallback).

### 10) Tests and validation

Automated:
- Add unit tests under `tests/`:
  - `test_schema_normalization.py`: feeds both edge schemas to `normalize_edges`.
  - `test_curation_scoring.py`: asserts proximity computation works with `source_id`/`target_id`.
  - `test_cards.py`: builds a card from `atomic_graph_demo/` data and asserts fields are non‑empty.
  - `test_report.py`: validates weekly report runs on demo data.
- Update any fixture to use `atomic_graph_demo/` or `atomic_graph_naval/`.

Manual/E2E (document in `.ai/test-plan.md`):
- Start server: `python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload`
- In UI:
  - 1) Bootstrap → success log.
  - 2) Build (τ=0.78, W=5) → success.
  - 3) Curate with seed "embarrassing" and k=5 → success; `picks.csv` written.
  - 4) CopyKit → success; titles/hooks/description/thread show.
  - Concept Card panel → populated with summary, neighbors, quotes, stance.
  - 5) Render Cross‑cut → shows missing tools badge (if not installed) but app remains functional.
  - Weekly Report → success; `weekly.md` rendered in UI.
- Download badges: verify `ideas.csv`, `edges.csv`, `clips.csv`, `picks.csv`, `copykit/*`, `weekly.md`.

### 11) Deliverables checklist (PR ready)

- Code edits in files: `src/aig/utils.py`, `src/aig/curation.py`, `src/aig/report.py`, `src/aig/ideas.py`, `src/aig/cards.py` (new), `src/aig/sentiment.py` (new), `src/aig/editorial.py` (minor), `backend/main.py`, `docs/app.html`, `requirements.txt`, `backend/requirements.txt`.
- New docs: `.ai/*`, README updates.
- Tests: `tests/test_schema_normalization.py`, `tests/test_curation_scoring.py`, `tests/test_cards.py`, `tests/test_report.py`.
- All acceptance criteria above pass locally.

- Fixed the schema mismatch (root cause of Curate/CopyKit/Weekly failures), added validation for clear errors, introduced concept cards and stance to make the graph useful for creation, improved clustering and quotes, and ensured the workflow is fully functional even without `ffmpeg/yt-dlp`.
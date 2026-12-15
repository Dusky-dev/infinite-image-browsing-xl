# Handoff: performance pass (backend + frontend)

Date: 2026-12-15. Branch: `claude/project-thread-dkvenu`. Draft PR opened, not merged.

## Goal
Benchmark the extension, find bottlenecks, fix them with before/after numbers.
The user asked for "Fable advisors"; Fable needed usage credits, so (user's choice on a
decision card) two Opus advisor subagents reviewed backend and frontend instead.

## What changed
Backend (`scripts/iib/api.py`, `scripts/iib/db/datamodel.py`):
- `GET /files` returns `JSONResponse` directly (skips `jsonable_encoder`, which was ~80%
  of a 10k-file listing).
- Access control: realpath of scanned roots cached per scanned-path list
  (`trusted_parent_paths`); listing children of a folder inside a trusted root skip the
  per-file realpath unless they are links (`is_link_like`: symlink, or any Windows reparse
  point so junctions keep the full check). Windows drive list still filtered.
- New index `image_tag_idx_tag_image ON image_tag(tag_id, image_id)` (+~12 MB per 860k
  rows, ~0.3 s one-off build on first start).
- REGEXP search: compiled pattern cached (`_compile_search_regexp`).
- `get_model_checkpoints` uses COUNT(*) (PK guarantees uniqueness); stray print removed.
Frontend (`vue/`):
- `sortFiles` precomputes keys once per file + one `Intl.Collator`; equivalence test
  against the old implementation (`vue/tests/fileSort.test.cjs`, oracle in
  `vue/tests/helpers/fileSortLegacy.ts`).
- vue-diff moved out of the entry chunk (`src/components/LazyVueDiff.vue`, async in
  PromptCompare). Entry chunk 1,199 KB -> 1,122 KB (394 -> 370 KB gzip).
- Selection: `multiSelectedIdxSet` (stackView) and Set in reverse-select.
- `vue/dist` + `javascript/index.js` rebuilt.

## Benchmarks
- `python tests/perf/bench_backend.py [--quick] [--json out.json]` (synthetic 10k-file folder,
  50k-image / 860k image_tag DB, 24 thumbnails).
- Numbers are in the PR body. DB timings across separate runs are noisy (+-30%); the index
  was A/B'd on one DB (drop/create) and won on every query.
- Headless Chromium end-to-end (10k real PNGs, access control on): no measurable change in
  open-folder time or scroll frame time; headless rendering noise dominates.

## Advisor items not done (ideas for later)
- Lazy-loading non-English locales (~25-30 KB gzip): risky, pane names are stored as
  translated strings at startup.
- `sortedFiles` re-sorts on every delete (split sort from deleted filter); deep watcher per
  visible FileItem (`deep: 2`); `image_idx_path` duplicates the UNIQUE index on image.path;
  cursor clause could use row-value comparison; `os.path.exists` per result row in searches.

## Verification
- Python: 650 passed, 2 skipped (tests/unit + fork tests), incl. 2 new trust tests (symlink
  escaping a trusted folder is still dropped; scanned path changes refresh the cache).
- Vue: 198 node tests + 13 tsx tests pass; `yarn build` clean.

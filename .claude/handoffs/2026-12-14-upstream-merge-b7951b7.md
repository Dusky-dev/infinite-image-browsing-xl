# Handoff: merge upstream b7951b7 (Vue 3.5 / Vite 8) into the fork

Date: 2026-12-14. Branch: `claude/project-thread-jxht64`. Draft PR opened, not merged.

## Goal
Merge zanllp/infinite-image-browsing `main` (25 commits, b7ea2a8..b7951b7, desktop v1.13.0)
into Dusky-dev/infinite-image-browsing-xl, keeping every fork change.

## What was done
- Merge commit of `upstream/main` into fork `main` (1cdec24).
- Conflicts:
  - `README.md`: kept the fork header, took upstream's new top (icon, one-line links, the
    i18n advisory is gone upstream). Fork header now says it tracks v1.13.0 + main @ b7951b7, and
    links upstream under its new name `zanllp/infinite-image-browsing`.
  - `vue/dist/*`, `javascript/index.js`: deleted and regenerated with `yarn build` on the new
    toolchain (vue 3.5.47, vite 8.4.2, vue-tsc 2.2.12, TS 5.9.3; vue-virtual-scroller still 3.0.5).
- Auto-merged overlaps reviewed: `api.py` (upstream path-trust fixes present: `safe_commonpath`,
  `check_path_trust` in image_geninfo/image_exif, `is_path_trusted` in geninfo_batch; fork's
  `require_regular_file` and `/db/model_checkpoints` intact), `datamodel.py` (upstream only changed
  `GlobalSetting.get_all_settings`), `stackView.vue` (fork's `:key="currLocation"` kept), i18n,
  `db.ts`, `randomImage.vue`, CI workflows (upstream moved to Node 22), `yarn.lock`.
- Small fork fix: `sync_frontend.yml` guard now names `zanllp/infinite-image-browsing`.

## Verification
- `node --test tests/*.test.cjs`: 195/195 pass (incl. tabReturn, useLocation, useFilesDisplay,
  which run against the real Vue 3.5 reactivity).
- tsx tests: 13/13. `yarn build` (vue-tsc + vite) clean.
- Python: `tests/unit` 643 OK (2 skipped); fork tests `test_file_validation` and
  `test_random_checkpoint` 9 OK. Local run used Python 3.11 and the newest `av` wheel because
  `av>=14,<15` has no wheel here and needs system ffmpeg to build.
- Chromium smoke against `app.py`: one-click folder open, nested folder, breadcrumb back,
  hide/show + resize, sibling folder: grid renders each time, no console errors.

## Not done / next
- Real Forge Neo test (Gradio tab switching in an actual WebUI) was not possible here.
- Forge Neo extension repo (Dusky-dev/sd-forge_neo-infinite-image-browsing-xl) sits at the same
  commit as the old fork main (1cdec24), so it needs the same update once this PR merges.

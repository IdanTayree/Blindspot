# Changes

## 2026-11-23 — Multi-Source Blindspot Harvester, Pre-Harvest Browser Login & Phase 3 Build Plan

- Upgraded **`Blindspot Harvester` (`scripts/blindspot_harvester.py`)** with user-selectable multi-source discovery (`github`, `huggingface`, `arxiv`, `hn`, `reddit`, `web`, `x`), pre-flight auth checks (`--auth-check`), reusable local browser login sessions (`--login`, saved to `~/.blindspot/sessions/<source>.json` with `chmod 600`), and arbitrary webpage deep-reads (`--url`).
- Upgraded **`scripts/build_dashboard.py`** and **`assets/dashboard_template.html`** to render per-component **Field signals** (Reddit, X, Hacker News, arXiv, Web), non-repo `consult` references (such as arXiv papers), and `sources_used` metadata with strict `http(s)` URL validation.
- Added **opt-in Phase 3 (`references/plan.md`)** in `SKILL.md` and `README.md`: after reviewing `<slug>-harvest.html`, Blindspot offers to lock chosen stack picks, route unresolved questions to Phase 0 spikes, and split the build into dependency-ordered phases and atomic, gateable tasks (`<slug>-plan.md` + optional `<slug>-tasks.json`).
- Expanded offline unit tests in `tests/test_helpers.py` covering multi-source parsing, auth session checks, safe URL sanitization, and Field Signals rendering.

## 2026-10-20 — Blindspot Harvester & Universal Agent Support

- Added **`Blindspot Harvester` (`scripts/blindspot_harvester.py`)** for Phase 2 live candidate discovery (`--discover`) and deep-read `README.md` / model-card technical-fit digestion (`install_commands`, `hardware_and_vram_notes`, `benchmark_and_perf_notes`, `platform_and_license_caveats`).
- Updated `README.md`, `SKILL.md`, and `references/harvest.md` to make `Blindspot` provider-universal across any AI coding agent or assistant and to document the three-part Phase 2 pipeline (`blindspot_harvester.py` + `verify_repos.py` + `build_dashboard.py`).
- Added offline unit tests for `blindspot_harvester.py` in `tests/test_helpers.py` (`10/10` passing).

## 2026-09-23 — Strict verification flags and HTML escaping tests

- Added `--strict` exit codes (`1` on unverified lookup, `2` on invalid/empty input) to `scripts/verify_repos.py`.
- Added offline unit test suite (`tests/test_helpers.py`) covering slug validation, strict mode, license labels, and safe HTML rendering.

# AGENTS.md — Agent instructions for this repository

Purpose: provide concise, actionable guidance for AI coding agents (including Claude) to work productively in this repo.

- **Primary entrypoint & how to run**: The project is a Flask web app runnable via Docker Compose. See the main run instructions in the README: [README.md](README.md).
  - Quick dev run (recommended): `docker-compose up --build` (see README).

- **Key files to inspect before editing**:
  - Application entry: [app/main.py](app/main.py#L1)
  - Data logic: [app/data_processor.py](app/data_processor.py#L1)
  - Config: [app/config.py](app/config.py#L1)
  - Database wrapper: [app/database.py](app/database.py#L1)
  - Linky integration: [app/linky_api.py](app/linky_api.py#L1)
  - Frontend templates: [app/templates/analysis.html](app/templates/analysis.html#L1) and [app/templates/configuration.html](app/templates/configuration.html#L1)

- **Tests & quick checks**:
  - There is a simple test file: [test_config.py](test_config.py#L1). Run `pytest -q` from the repo root when available.

- **Project conventions & constraints**:
  - Language: code and UI strings commonly use French — preserve user-facing French when editing templates or messages.
  - Prefer small, targeted diffs. Ask for approval before large refactors.
  - Use Docker Compose to reproduce the full environment; rely on it for dependency/version fidelity.
  - Preserve data migration and upload behaviors: uploads are saved under `app/uploads/` and processed asynchronously (see `app/main.py`).

- **When making changes (recommended workflow for agents)**:
  1. Read linked files above to understand the change surface.
 2. Run or suggest running `docker-compose up --build` to validate end-to-end behavior.
 3. Run unit tests `pytest -q` and lint/format if requested.
 4. Keep changes minimal; include a short rationale in the PR description.

- **Claude-specific guidance** (how to interact when the user asked for help with Claude):
  - Be explicit about deterministic choices (versions, exact commands).
  - When proposing code edits, show only the minimal patch and explain why.
  - Ask clarifying questions if requirements are underspecified (e.g., target Python version, deployment constraints).
  - Prefer concise French responses for user-facing text or UI changes, unless user asks otherwise.

- **Links to documentation & context**:
  - Project README (run & troubleshooting): [README.md](README.md#L1)

If you'd like, I can also create a `.github/copilot-instructions.md` or a narrower skill file that focuses on tests, CI, or frontend conventions. Which should I add next?

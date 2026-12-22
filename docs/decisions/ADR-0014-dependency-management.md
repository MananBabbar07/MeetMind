# ADR-0014: Dependency Management with uv

- **Status:** Accepted
- **Context:** Python 3.12 backend needs fast, reproducible dependency installation in local Docker images and GitHub Actions CI.
- **Options considered:**
  - *`uv` with standard `pyproject.toml`* — Pros: orders-of-magnitude faster resolution/installs than pip/Poetry, standards-compliant PEP 621 metadata, first-class official Docker binary and GitHub Action (`astral-sh/setup-uv`). Cons: newer tool than pip (already widely adopted).
  - *Poetry* — Pros: mature. Cons: slower installs and custom metadata conventions.
  - *`pip` + `requirements.txt`* — Pros: universal. Cons: manual lock/dev separation and slow container builds.
- **Decision:** Manage Python 3.12 dependencies with `uv` (`uv==0.5.21` in `backend/Dockerfile`, `astral-sh/setup-uv@v5` in CI) and PEP 621 `pyproject.toml` with optional `dev` group.
- **Why:** Meets the project constraint, speeds up container/CI builds dramatically, and keeps `pyproject.toml` clean and portable.
- **Consequences:** Docker uses a named volume (`backend_venv:/app/.venv`) so bind-mounting `./backend:/app` does not shadow container dependencies. Commit `backend/uv.lock` once reviewed for strict hash pinning.
- **Revisit-when:** Heavy ML dependencies in Phases 2-4 (`torch`, `pyannote.audio`) require separate worker Docker targets or wheel caching strategies.

# Trusted Operational AI — workshop demonstrator.
#
# Two stages: uv resolves and installs the locked dependency set into a virtualenv,
# the runtime stage carries only that venv and the source. No uv, no compiler, and no
# build cache in the shipped image.
#
# Bases are pinned by digest so the demo a buyer runs in six months is the demo the
# write-up describes. Refresh deliberately:
#   docker buildx imagetools inspect ghcr.io/astral-sh/uv:python3.13-bookworm-slim
#   docker buildx imagetools inspect python:3.13-slim-bookworm

# ---------- build ----------
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim@sha256:531f855bda2c73cd6ef67d56b733b357cea384185b3022bd09f05e002cd144ca AS build

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Dependency layer: only the manifests, so a source edit does not re-resolve or
# re-download ~500 MB of scientific wheels.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

# Project layer. src/ops_pred is a hatchling package, so it must be installed, not
# merely copied, for `import ops_pred` to resolve.
COPY src ./src
COPY README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

# ---------- runtime ----------
FROM python:3.13-slim-bookworm@sha256:67a1e1f215ccda113cfc024e8639049257e88f273898f595b61476d128d387e8 AS runtime

# libgomp is the one system library the wheels do not vendor: xgboost and parts of
# scikit-learn link against OpenMP at import time. Without it the app fails on the
# first `import xgboost`, not at build.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgomp1 \
 && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 10001 ops
USER ops
WORKDIR /app

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501

COPY --from=build --chown=ops:ops /app/.venv /app/.venv
COPY --chown=ops:ops src ./src
COPY --chown=ops:ops apps ./apps
COPY --chown=ops:ops pages ./pages
COPY --chown=ops:ops app.py README.md ./

# data/ is deliberately absent. The loaders fall back to a deterministic synthetic
# fixture when it is missing, so the image is demoable with nothing mounted. Mount a
# real 3W or EDP drop at /app/data to switch to `Data source: real`.

EXPOSE 8501

# Streamlit's own health endpoint — reports ready only once the server can serve.
HEALTHCHECK --interval=15s --timeout=5s --start-period=45s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=4).status==200 else 1)"

CMD ["streamlit", "run", "app.py"]

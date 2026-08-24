# ops-pred — Trusted Operational AI & Predictive Maintenance

Two case applications for the **"Trusted Operational AI & Predictive Maintenance"** workshop.
The theme is *trustworthy* operational AI: every prediction is calibrated, explained, drift-monitored,
gated by a staged human-oversight ladder, and written to a tamper-evident audit trail — mapped to
EU AI Act / NIS2 / IEC 62443 requirements.

- **Case A — Predictive Failure Agent (O&G wells)** on the Petrobras **3W** dataset. *(complete)*
- **Case B — Offshore-wind energy system** (Hywind Tampen scenario): PdM (per-component
  pre-failure classifier + conformal RUL), a gated failure-handling agent, and a
  higher-fidelity battery + grid co-simulation under a gated energy-management controller. *(complete)*

## The gate

```
make check      # ruff format --check + pytest — what CI runs
make lint       # ruff check      (83 findings, not yet gating)
make typecheck  # pyright         (131 errors, not yet gating)
make fix        # apply the formatting the gate only checks for
```

CI runs `make check` and so does the `guard.py ci` pre-push hook, so what fails
on a runner is what fails locally. `lint` and `typecheck` are named exclusions
with counted baselines rather than silent omissions — see the Makefile for why
the import cleanup is staged separately.

## Architecture principle

UI-agnostic core. All analytics, models, the agentic loop, and the trust instrumentation live in
`src/ops_pred/**` as plain Python that returns data structures and **Plotly figures**. The UI
(Streamlit now, Plotly Dash later) is a thin view over that core — swapping it is a re-skin, not a rewrite.

```
src/ops_pred/
  trust/          # shared trust layer (both cases)
    autonomy.py     staged autonomy ladder: Observe→Recommend→Approve→Auto-bounded→Auto
    audit.py        append-only, hash-chained audit trail (tamper-evident)
    uncertainty.py  temperature calibration + reliability/ECE + prediction intervals
    drift.py        PSI input-drift monitoring
    governance.py   EU AI Act / NIS2 / IEC 62443 conformance mapping
    explain.py      SHAP explanation wrappers
  case_a_wells/   # Case A core: schema, synthetic, data, features, model, agent, figures, roi, pipeline
  case_b_wind/    # Case B core: + battery, grid, system co-sim, ems (energy management)
  common/         # shared trust-instrumented predictor (both cases)
app.py            # multipage home (workshop landing)
pages/            # Case A / Case B as navigable Streamlit pages
apps/             # thin Streamlit views: case_a.render() / case_b.render() (Dash-swappable)
tests/            # pytest, TDD-first
```

## Run it in 5 minutes

Docker is the only prerequisite. Nothing to configure, no credentials, no dataset to download —
the app ships with a deterministic synthetic fixture and runs offline.

```bash
git clone https://github.com/just-results/operations-predictive-mntnce.git
cd operations-predictive-mntnce
docker compose up
```

Then open **http://localhost:8501** and pick a case in the left sidebar. `docker compose down`
removes everything; the container writes nothing outside itself.

To run against the real datasets instead, drop them under `data/` and uncomment the volume in
`compose.yaml` — the sidebar then reports `Data source: real`. See [Data](#data).

## Prerequisites — running from source

- Python ≥ 3.13
- [uv](https://docs.astral.sh/uv/) for environment & dependency management (this project is **uv-only**)

## Quickstart

```bash
uv sync --frozen                # install pinned deps from uv.lock
uv run streamlit run app.py     # launch the workshop — both cases in the sidebar (Pages)
uv run pytest -q                # run the test suite
```

`app.py` is the home page; **Case A** and **Case B** appear as pages in the left sidebar.
(A single case can also be run on its own, e.g. `uv run streamlit run apps/case_a.py`.)

The Case A app opens with three audience tabs — **Engineer**, **Domain expert**, **Decision-maker** —
and a sidebar to drive the autonomy level, guardrails, fault threshold, and ROI assumptions live.

## Data

Case A runs **with or without** the real dataset:

- **No data present →** the app generates a deterministic **synthetic** 3W-shaped fixture so everything
  is demoable immediately. The sidebar shows `Data source: synthetic`.
- **Real data →** drop 3W parquet instances under `data/raw/` in the dataset's
  `data/raw/<class>/<instance>.parquet` layout. The loader normalises them to the schema
  (timestamp, the 8 instrumented sensors, integer `class`) and tolerates a datetime index,
  missing sensor columns, and NaN sensor/label values. No code change needed — the sidebar then
  shows `Data source: real`.

The real 3W dataset (Petrobras) is large and **not** committed; `data/raw/` is gitignored.
Refs: [petrobras/3W](https://github.com/petrobras/3W), [3W Dataset 2.0.0 (arXiv:2507.01048)](https://arxiv.org/abs/2507.01048).

Case B runs the same way:

- **No data present →** a deterministic **synthetic** wind farm (4 turbines, injected
  component degradation + a failure logbook) so the demo runs immediately (`Data source: synthetic`).
- **Real data →** drop canonical-column parquet under `data/raw_wind/` as `scada*.parquet`
  (10-min SCADA) plus a `logbook*.parquet` (failure-start timestamps per component). EDP's
  native column names **must be aliased first** to the canonical schema — `timestamp`,
  `turbine_id`, and the curated signals (`wind_speed`, `power`, `rotor_rpm`,
  `gearbox_oil_temp`, … see `ops_pred.case_b_wind.schema.REQUIRED_COLUMNS`). Loading an
  un-aliased file raises a clear error naming the missing columns. For honest held-out PdM
  metrics, include turbines whose logbook actually contains failures.

The EDP Open Data is **not** committed; `data/raw_wind/` is gitignored.
Refs: [EDP Open Data](https://www.edp.com/en/innovation/open-data), OpenWindSCADA.

## Notes & limitations

- The synthetic fixture is intentionally separable, so demo metrics (AUC ≈ 1.0) are optimistic and
  in-sample; treat them as illustrative, not benchmark numbers.
- The audit trail is an unkeyed hash chain: **tamper-evident given a trusted writer** (detects
  mutation, reordering, mid-chain deletion, and trailing truncation against an external anchor).
  It does **not** provide cryptographic non-repudiation — that would require signed entries.
- ROI figures are a transparent what-if driven by the sidebar assumptions, not measured savings.

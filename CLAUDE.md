@~/.claude/house/python.md        uv-only, ruff/pyright/pytest, style, the silent-success bug class
@~/.claude/house/git.md           commit format, never mention AI, README sync
@~/.claude/house/verification.md  evidence before assertions
@~/.claude/house/sdd.md           sprint specs
@~/.claude/house/enforcement.md   the hooks behind .claude/guard.toml
@~/.claude/house/ci.md            the gate contract

# ops-pred

## 1. What this repo is

Two case applications for the "Trusted Operational AI & Predictive Maintenance" workshop: Case A, a
predictive failure agent on the Petrobras 3W wells dataset, and Case B, an offshore-wind energy
system (Hywind Tampen scenario). Every prediction is calibrated, explained, drift-monitored, gated by
a human-oversight ladder and written to a tamper-evident audit trail. `README.md` is the full
account. The GitHub repository is `ops-pred`; this checkout's directory name is older.

## 2. Layout and commands

`src/ops_pred/` the library · `apps/` and `pages/` the Streamlit surfaces, entered through `app.py` ·
`tests/` by case (`case_a_wells`, `case_b_wind`, `trust`).

```bash
make check      # THE gate: ruff format --check + pytest; CI and the pre-push hook run this
make fix        # apply the formatting the gate checks for
```

## 3. Deviations from the house rules

> overrides `house/python.md`: `ruff check` and `pyright` are not in the gate. Counted baselines,
> recorded in `README.md` and the `Makefile`: 83 ruff findings, 131 pyright errors. They join `check`
> when they reach zero; a new one is yours.

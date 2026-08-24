# Gate targets — ops-pred.
#
# `check` is THE gate: ci.yml runs it, and so does the `guard.py ci` pre-push
# hook via [ci] gate in .claude/guard.toml. One list, two callers.
#
# --frozen everywhere, matching CI's `uv sync --frozen`. Without it `uv run`
# resolves afresh and the same command can answer differently on two machines --
# measured on aios 2026-08-24, where an unsynced dev group meant ruff 0.16.1
# locally against 0.15.8 in the lock, and five files were "unformatted" here and
# clean there.
.PHONY: check fmt test lint typecheck fix

check: fmt test

# --- the gate's parts ------------------------------------------------------

fmt:
	uv run --frozen ruff format --check .

test:
	uv run --frozen pytest

# --- named exclusions, not silence -----------------------------------------
#
# `lint` and `typecheck` are NOT in `check` yet, and the reason is a number
# rather than a shrug. Measured 2026-08-24, immediately after the formatting
# pass that made this repo gateable:
#
#   ruff check    83 findings — 22 I001, 19 F401, 27 C408, and a tail
#   pyright      131 errors across src/ and tests/
#
# The F401s are why this is staged rather than fixed in the same breath: a
# `ruff check --fix` pass removed 19 "unused" imports, and the test suite
# immediately failed to collect, because `RoiMetrics` in case_a_wells/figures.py
# was a re-export the tests import. An auto-fix that breaks the build is exactly
# the kind of change that must not ride in on a CI commit.
#
# So: format and tests gate now, and these two are one command away with a
# counted baseline. When they go green they join `check` — and the numbers above
# are what "went green" has to beat.
lint:
	uv run --frozen ruff check .

typecheck:
	uv run --frozen pyright src tests

# `fmt` above CHECKS rather than rewrites: the gate must be a question, not an
# action, or CI and the pre-push hook disagree about what they tested.
fix:
	uv run --frozen ruff format .
	uv run --frozen ruff check --fix .

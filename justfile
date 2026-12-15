# Verification entry point; run `uv run just` locally and `uv run just ci` in CI.

SOURCES := "ogviz examples conftest.py"

# `figures` stays in the default gate so committed gallery plates cannot drift from the code.
# `strict` runs instead of `test` so matplotlib deprecations fail locally before reaching CI.
default: lint format typecheck strict figures

# Read-only CI recipe (no --fix, no in-place formatting).
ci: lint-check format-check typecheck strict

lint:
    uv run ruff check --fix {{ SOURCES }}

lint-check:
    uv run ruff check {{ SOURCES }}

format:
    uv run ruff format {{ SOURCES }}

format-check:
    uv run ruff format --check {{ SOURCES }}

# Typecheck `ogviz` only; `examples` is verified by running `figures` in the default gate,
# and tests poke matplotlib internals where stubs lag runtime behaviour.
typecheck:
    uv run basedpyright ogviz

test:
    uv run pytest ogviz -q

# Promote DeprecationWarning to error so matplotlib API renames surface in this package first.
strict:
    uv run pytest ogviz -q -W error::DeprecationWarning

# Regenerate every example image and examples/README.md.
figures:
    uv run python -m examples

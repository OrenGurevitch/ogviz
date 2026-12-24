# Code Review Contract (`ogviz`)

This file defines review tiers, high-signal failure modes, and convergence rules for `ogviz`. Authoring and scrub rules live in [`CLAUDE.md`](CLAUDE.md); goals and threat model live in [`PRINCIPLES.md`](PRINCIPLES.md).

## 1. Risk Tiers

| Tier | Changes covered | Required gate | Review depth |
|---|---|---|---|
| **Tier 0** | Docs, README edits, gallery caption wording, non-functional formatting | `uv run ruff check` + `ruff format --check` + `basedpyright ogviz` | Automated hook only. |
| **Tier 1** | New marks/panels, layout helpers, QC rule refinements, example updates | `uv run just` (lint, format, typecheck, strict tests, gallery rebuild) | One focused pass checking contract, `pinned_font` parity, and scrub compliance. |
| **Tier 2** | Public API breaks, QC threshold/waiver changes, packaging/wheel excludes, release tags | `uv run just` + `uv run just ci` + wheel inspection | Full review + maintainer approval before release/push. |

## 2. Failure Modes to Hunt First

1. **Private consumer leakage (scrub before commit, not before push).**
   - This repository is public. Reject any diff or commit message containing a private downstream project name, a figure measurement copied from a private study, or quoted user feedback.
2. **Linux/CI font and matplotlib-version drift.**
   - Any test asserting text geometry or missing-glyph behavior must opt into `pytestmark = pytest.mark.usefixtures("pinned_font")` (DejaVu Sans) and measure the width exhibiting the defect rather than pinning a macOS Arial pixel literal.
3. **Vacuous QC tests masked by autouse `house_style`.**
   - Assert the failing premise first (confirm the broken figure fails the gate on its own) before testing a repair or waiver.
4. **Tag-vocabulary leaks and gallery side effects.**
   - Every literal `ogviz_`-prefixed artist metadata key belongs strictly in `ogviz/tags.py` (`ogviz/test_tags.py`).
   - Tests invoking `examples/` must redirect `OUT` to a temporary directory so `examples/out/` stays clean.
5. **Wheel packaging drift.**
   - Test naming conventions in `[tool.pytest.ini_options] python_files` must stay mirrored in `[tool.hatch.build.targets.wheel] exclude` (`ogviz/test_packaging.py`).
6. **Unmeasured threshold edits.**
   - Every QC threshold carries a measured justification in its docstring; changes require accompanying measurements.

## 3. Convergence Rules

- Tag review findings strictly as `[BLOCKER]` (cite `path:line` + failing test or command output), `[NIT]` (author decides, no follow-up round), or `[PRE-EXISTING]` (log once, do not block).
- Cap review exchanges at two rounds; escalate unresolved `[BLOCKER]` items to the maintainer in three lines per side.

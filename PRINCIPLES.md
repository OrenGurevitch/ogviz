# Design Principles and Threat Model (`ogviz`)

## 1. Core Goals

1. **Refuse defective figures before they reach disk.** Every figure saved through `ogviz` passes rendered-pixel and artist-geometry checks (`ogviz.qc`) so collisions, clipped labels, hidden reference lines, and colour-vision confusions fail loudly at build time.
2. **Reproducible, publication-grade defaults.** Consistent typography, colourblind-safe palettes, range-framed axes, deterministic SVG output (`svg.hashsalt` and scrubbed timestamps), and explicit print-size scales work out of the box across Python >= 3.12 and matplotlib >= 3.10.
3. **Composable primitives over opaque mega-wrappers.** Marks (`ogviz/marks/`), panels (`ogviz/panels/`), and layout settlers (`ogviz/layout/`) stay small, typed, and inspectable; any raw `matplotlib` figure can opt into the QC gate via `OGVIZ_GUARD=1` or `ogviz.guard()`.

## 2. Explicit Non-Goals

- **No interactive web/JavaScript charting or GUI figure editor.** `ogviz` produces static vector/raster scientific graphics via `matplotlib`.
- **No domain-specific 3D surface meshes or interactive medical slice viewers.** `ogviz` provides clean 2D quantitative slice plates and overlays, not volumetric 3D viewers.
- **No private project conventions hardcoded into the public package.** Consumer-specific names, dataset labels, and private measurements stay strictly outside this repository.

## 3. Threat Model

| Threat | Mechanism | Primary Defense |
|---|---|---|
| **Silent layout corruption on data refresh** | Changing numbers cause colliding ticks, buried reference lines, or overhanging significance stars without raising an exception. | `ogviz.qc` rendered-pixel + geometry checks inside `og.save()` and `og.guard()`. |
| **Colour-vision confusion in legends** | Two series separate under normal vision but merge under deuteranopia/protanopia/tritanopia. | CVD separation checks across shared figure and axes legends. |
| **Cross-OS / matplotlib drift** | Tests pass on local macOS Arial / matplotlib 3.11 and fail on Linux DejaVu Sans / matplotlib 3.10. | Root `pinned_font` fixture, `-W error::DeprecationWarning`, and `just ci` parity. |
| **Wheel bloat or private leakage** | Test modules ship inside the published wheel or private consumer details enter git history. | `ogviz/test_packaging.py` wheel-exclude checks and pre-commit scrub discipline. |

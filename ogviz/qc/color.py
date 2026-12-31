"""Whether two series that separate on your screen separate for your reader.

The one property none of the geometric checks can see. A figure whose two series are a confident red
and green passes every measurement in this package and is a single grey line to about one man in
twelve, and it is the defect an author is least able to catch by looking.
"""

from __future__ import annotations

from collections import Counter
from inspect import signature
from itertools import combinations
from typing import TYPE_CHECKING

import numpy as np

from ogviz.color import (
    CONFUSABLE_DISTANCE,
    apca_contrast,
    indistinguishable_series,
    luminance,
    separation,
)
from ogviz.layout.bounds import figure_levels, figure_text, panel_prefix
from ogviz.layout.collision import _behind, _haloed, quoted
from ogviz.layout.frame import is_color_scale
from ogviz.layout.render import ensure_rendered
from ogviz.require import require

if TYPE_CHECKING:
    from collections.abc import Callable

    from matplotlib.figure import Figure


def _needs_arguments(getter: Callable[..., object]) -> bool:
    """Whether this accessor cannot simply be called."""
    try:
        parameters = signature(getter).parameters
    except (TypeError, ValueError):  # a builtin or C function with no introspectable signature
        return False
    return any(
        parameter.default is parameter.empty
        and parameter.kind in (parameter.POSITIONAL_ONLY, parameter.POSITIONAL_OR_KEYWORD)
        for parameter in parameters.values()
    )


def _handle_color(handle) -> str | None:
    """The one colour a legend handle stands for, or None if it does not stand for one."""
    from matplotlib.colors import to_hex

    for getter in ("get_color", "get_facecolor", "get_markerfacecolor", "get_edgecolor"):
        found = getattr(handle, getter, None)
        if found is None:
            continue
        # A getter that needs arguments is not the accessor we are after; matplotlib has a few whose
        # names collide. Checked by ASKING the signature rather than by calling and swallowing what
        # comes back: `except (TypeError, ValueError): continue` also hid a getter that raised for a
        # real reason, and the check would then quietly stop covering that series.
        if _needs_arguments(found):
            continue
        value = found()
        flat = np.asarray(value, dtype=object).ravel()
        if flat.size == 0:
            continue
        # A fully transparent handle paints nothing, so keep falling through to secondary colours
        # (e.g. hollow `Patch(facecolor="none", edgecolor=...)` or `scatter(facecolors="none")`).
        if flat.size == 4 and isinstance(flat[3], (int, float)) and float(flat[3]) == 0.0:
            continue
        if flat.size in (3, 4) and all(isinstance(v, (int, float)) for v in flat):
            red, green, blue = (float(flat[index]) for index in range(3))
            return to_hex((red, green, blue))
        if flat.size == 1 and isinstance(flat[0], str):
            text = str(flat[0]).strip()
            if text.lower() in ("none", ""):
                continue
            return to_hex(text)
    return None


def legend_colors(fig: Figure) -> dict[str, str]:
    """Every colour this figure asks a reader to tell apart, by the name its legend gives it.

    THE SET, and it exists as its own function because assembling it is the part callers get wrong.
    `color.separated_from` needs one to rank a candidate against, and a project choosing a new
    colour by hand has to guess what belongs in it: guess too small — a palette constant, say — and
    the winner collides with a neutral that constant does not contain; guess too large, every hex
    in a repository, and nothing clears the threshold at all, because that set is far wider than
    any one legend. Neither failure is visible until the figure is rebuilt.

    What belongs in it is what shares a LEGEND, since that is what a reader is asked to distinguish
    and exactly what `series_confusable_under_cvd` compares. Merged across every legend on the
    figure, axes-level and figure-level alike: a colour used in two of them has to clear both.

    Rendering first is the caller's job — the handles do not exist until the legend is built.
    """
    entries: dict[str, str] = {}
    for legend in _legends(fig):
        # Keyed by label text, so one label in two legends keeps the LAST colour seen. The gate
        # (`series_confusable_under_cvd`) works per legend and is unaffected; a caller picking a new
        # colour against this set should know it is the union of labels, not of colours.
        entries.update(_entries(legend))
    return entries


def _legends(fig: Figure) -> list:
    """Axes-level and figure-level. `ax.get_legend()` never returns the latter.

    Figure-level at EVERY level: a `subfig.legend(...)` lives in that subfigure's `legends`, not
    the root's, so a confusable pair in one was never compared. `fig.axes` already covers the axes
    inside subfigures.
    """
    found = [
        legend
        for ax in fig.axes
        if ax.get_visible() and (legend := ax.get_legend()) is not None and legend.get_visible()
    ]
    for level in figure_levels(fig):
        found.extend(legend for legend in level.legends if legend.get_visible())
    return found


def _entries(legend) -> dict[str, str]:
    entries: dict[str, str] = {}
    # NOT `strict=True`. The two are the same length for every legend matplotlib builds, but a
    # checker that raises where it meant to report turns a colour question into a crashed build,
    # and a custom handler is the caller's business rather than a defect in the figure.
    for text, handle in zip(legend.get_texts(), legend.legend_handles, strict=False):
        color = _handle_color(handle)
        if color is not None:
            entries[text.get_text()] = color
    return entries


def series_confusable_under_cvd(fig: Figure) -> list[str]:
    """Legend entries that separate for normal vision and merge under colour-vision deficiency.

    Read off the LEGEND, because that is the set the reader is asked to tell apart. Marks with no
    legend entry are not being distinguished by colour in the first place — a violin's fill and its
    edge are one series in two tones, and reporting them would be noise.

    Advisory in spirit but fails the build like the rest: a pair that merges is a figure a reader
    cannot use, and "add a marker or a dash" is a small change to make while the figure is open.

    EVERY LEGEND ON THE FIGURE, not only the ones an axes owns. A legend attached to the FIGURE
    lives in `fig.legends` and `ax.get_legend()` never returns it — so for as long as this walked
    the axes alone, `legend_pill(fig, ...)`, which this package offers and a grid normally wants,
    produced a legend the check could not see. Measured before the fix: a deliberate red/green pair
    drew "0.16 apart under deuteranopia" through an axes legend and NOTHING through a figure one.
    """
    complaints: list[str] = []
    # PER LEGEND, not against the merged set `legend_colors` returns: two colours that never appear
    # in the same legend are never put to a reader as a pair, and reporting them would be the
    # too-large-set mistake this module warns a caller about, made here.
    for legend in _legends(fig):
        entries = _entries(legend)
        if len(entries) > 1:
            complaints.extend(indistinguishable_series(entries))
    return complaints


def _color_token(handle, attr: str) -> str:
    """Normalised hex or `'none'` for an optional secondary colour accessor on a legend handle."""
    from matplotlib.colors import to_hex

    getter = getattr(handle, attr, None)
    if getter is None or _needs_arguments(getter):
        return ""
    value = getter()
    flat = np.asarray(value, dtype=object).ravel()
    if flat.size == 0:
        return "none"
    if flat.size == 4 and isinstance(flat[3], (int, float)) and float(flat[3]) == 0.0:
        return "none"
    if flat.size in (3, 4) and all(isinstance(v, (int, float)) for v in flat):
        return to_hex((float(flat[0]), float(flat[1]), float(flat[2])))
    if flat.size == 1 and isinstance(flat[0], str):
        text = str(flat[0]).strip()
        if text.lower() in ("none", ""):
            return "none"
        return to_hex(text)
    return str(value)


def _is_hex(token: str) -> bool:
    return token.startswith("#") and len(token) == 7


def _secondary_colors_separate(
    primary_a: str,
    sec_a: tuple[str, str, str],
    primary_b: str,
    sec_b: tuple[str, str, str],
    threshold: float,
    *,
    has_marker: bool = False,
) -> bool:
    """Whether edge or marker colours distinguish two handles whose primary colours are close."""
    for slot, (token_a, token_b) in enumerate(zip(sec_a, sec_b, strict=True)):
        hex_a, hex_b = _is_hex(token_a), _is_hex(token_b)
        # Filled vs hollow markers (`mfc="#2E7CE0"` vs `mfc="none"`) are visually distinct even
        # when the filled marker shares the line's primary colour.
        if slot == 1 and has_marker and hex_a != hex_b:
            return True
        if hex_a and hex_b:
            if separation(token_a, token_b) >= threshold:
                return True
        elif (hex_a and separation(token_a, primary_a) >= threshold) or (
            hex_b and separation(token_b, primary_b) >= threshold
        ):
            return True
    return False


def _linestyle_token(handle) -> object:
    """Capture both named linestyles and custom dash tuples on `Line2D` handles."""
    style = str(getattr(handle, "get_linestyle", lambda: "")())
    dash = getattr(handle, "_dash_pattern", None)
    if isinstance(dash, tuple) and len(dash) == 2 and dash[1] is not None:
        offset, seq = dash
        try:
            return (style, round(float(offset), 3), tuple(round(float(x), 3) for x in seq))
        except (TypeError, ValueError):
            pass
    return style


def _marker_token(handle) -> object:
    """Capture marker shape for both `Line2D` (`get_marker`) and scatter `PathCollection`."""
    getter = getattr(handle, "get_marker", None)
    if callable(getter):
        return str(getter())
    get_paths = getattr(handle, "get_paths", None)
    if callable(get_paths):
        paths = get_paths()
        if isinstance(paths, (list, tuple)) and paths:
            return tuple(
                (
                    tuple(np.round(np.asarray(path.vertices, dtype=float).ravel(), 3).tolist()),
                    None if path.codes is None else tuple(int(c) for c in path.codes),
                )
                for path in paths
            )
    return ""


def _handle_signature(
    handle,
) -> tuple[str, tuple[object, ...], tuple[str, str, str]] | None:
    """`(primary_hex, geometry_style, secondary_colors)` for a painted handle, or None."""
    primary = _handle_color(handle)
    if primary is None or not handle.get_visible():
        return None
    alpha = handle.get_alpha()
    geometry = (
        type(handle).__name__,
        round(float(1.0 if alpha is None else alpha), 2),
        _linestyle_token(handle),
        _marker_token(handle),
        str(getattr(handle, "get_hatch", lambda: "")() or ""),
        bool(getattr(handle, "get_fill", lambda: True)()),
    )
    secondary = (
        _color_token(handle, "get_edgecolor"),
        _color_token(handle, "get_markerfacecolor"),
        _color_token(handle, "get_markeredgecolor"),
    )
    return primary, geometry, secondary


def ambiguous_legend(fig: Figure) -> list[str]:
    """Legend entries a reader with normal vision cannot map uniquely back to the plot.

    Closes the gap `series_confusable_under_cvd` deliberately leaves open:
    `indistinguishable_series` only reports pairs that separate on screen (>= `CONFUSABLE_DISTANCE`,
    0.18) and merge under colour-vision deficiency. Two series handed the same or near-identical
    colour (< 0.18, e.g. `#2E7CE0` vs `#4D8FE3` at 0.14; shipped palettes stay >= 0.287) with the
    same non-colour style, or a loop repeating a label, previously passed the gate in silence.
    """
    ensure_rendered(fig)
    complaints: list[str] = []
    for legend in _legends(fig):
        if not legend.get_visible():
            continue
        pairs = [
            (text.get_text().strip(), handle)
            for text, handle in zip(legend.get_texts(), legend.legend_handles, strict=False)
            if text.get_text().strip() and handle is not None
        ]
        counts = Counter(name for name, _handle in pairs)
        for name, count in counts.items():
            if count > 1:
                complaints.append(
                    f"a legend repeats {quoted(name)!r} {count} times. Label one artist per "
                    "series or deduplicate the handles."
                )
        signed = [
            (name, sig[0], sig[1], sig[2])
            for name, handle in pairs
            if counts[name] == 1 and (sig := _handle_signature(handle)) is not None
        ]
        for (name_a, color_a, geom_a, sec_a), (name_b, color_b, geom_b, sec_b) in combinations(
            signed, 2
        ):
            if geom_a != geom_b:
                continue
            apart = separation(color_a, color_b)
            if apart >= CONFUSABLE_DISTANCE:
                continue
            if _secondary_colors_separate(
                color_a,
                sec_a,
                color_b,
                sec_b,
                CONFUSABLE_DISTANCE,
                has_marker=geom_a[3] not in ("", "None", "none", " "),
            ):
                continue
            if apart < 0.02:
                complaints.append(
                    f"legend entries {quoted(name_a)!r} and {quoted(name_b)!r} share an "
                    f"indistinguishable swatch ({color_a}) and style. Give one a distinct "
                    "colour, marker, dash, or hatch."
                )
            else:
                complaints.append(
                    f"legend entries {quoted(name_a)!r} and {quoted(name_b)!r} are too close "
                    f"in colour ({color_a} vs {color_b}, {apart:.2f} < "
                    f"{CONFUSABLE_DISTANCE:.2f}). Widen the gap or add a marker, dash, or hatch."
                )
    return complaints


# Non-monotonic rainbow colormaps that introduce false perceptual boundaries and fail under CVD.
_NON_PERCEPTUAL_COLORMAPS = frozenset(
    {
        "jet",
        "jet_r",
        "rainbow",
        "rainbow_r",
        "hsv",
        "hsv_r",
        "gist_rainbow",
        "gist_rainbow_r",
        "nipy_spectral",
        "nipy_spectral_r",
        "brg",
        "brg_r",
        "prism",
        "prism_r",
        "flag",
        "flag_r",
    }
)


def non_perceptual_colormap(fig: Figure) -> list[str]:
    """Flag rainbow and non-monotonic colormaps (`jet`, `rainbow`, `hsv`) on quantitative mappables.

    Rainbow colormaps create artificial visual edges where the data are smooth and invert order
    under grayscale or colour-vision deficiency. Switch to a perceptually uniform map (`viridis`,
    `cividis`, `inferno`, `magma`) or diverging map (`RdBu_r`, `coolwarm`).
    """
    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.get_visible() or is_color_scale(ax):
            continue
        reported: set[str] = set()
        for artist in (*ax.images, *ax.collections):
            if not artist.get_visible():
                continue
            get_cmap = getattr(artist, "get_cmap", None)
            if not callable(get_cmap):
                continue
            # Collections without an array (plain scatter/patches with fixed colours) carry a
            # default cmap they never use.
            get_array = getattr(artist, "get_array", None)
            if callable(get_array) and get_array() is None:
                continue
            cmap = get_cmap()
            name = str(getattr(cmap, "name", "") or "")
            if name.lower() in _NON_PERCEPTUAL_COLORMAPS and name not in reported:
                reported.add(name)
                complaints.append(
                    f"{panel_prefix(fig, ax)}uses non-perceptual colormap {name!r} — replace with "
                    "a perceptually uniform map (viridis, cividis, inferno, RdBu_r)"
                )
    return complaints


MIN_APCA_CONTRAST = 45.0  # WCAG 3 APCA Lc floor for readable large/bold labels
MIN_GREYSCALE_DELTA = 0.08  # minimum linear luminance separation for B&W printouts


def low_text_contrast(fig: Figure, *, min_lc: float = MIN_APCA_CONTRAST) -> list[str]:
    """Visible text with insufficient APCA perceptual contrast against its background. Advisory.

    Checks every visible label against its effective backing (opaque `bbox`, backdrop patch, or
    axes/figure canvas). Skips text carrying a `withStroke` halo or overlaid directly on a raster
    image where pixel luminance varies locally.
    """
    from matplotlib.colors import to_rgba

    require(min_lc > 0.0, f"min_lc must be positive, got {min_lc}")
    ensure_rendered(fig)
    complaints: list[str] = []
    for text, owner in figure_text(fig, ticks=True, legend=True):
        content = text.get_text().strip()
        if not content or _haloed(text):
            continue
        fg_r, fg_g, fg_b, fg_a = to_rgba(text.get_color(), text.get_alpha())
        if fg_a <= 0.0:
            continue
        patch = text.get_bbox_patch()
        bg_rgb: tuple[float, float, float] | None = None
        if patch is not None and patch.get_visible():
            br, bg, bb, ba = to_rgba(patch.get_facecolor(), patch.get_alpha())
            if ba >= 0.8:
                bg_rgb = (br, bg, bb)
        if bg_rgb is None:
            if owner is not None and owner.images:
                # Raster slice / heatmap pixels vary spatially; skip labels inside the image box.
                img_boxes = [im.get_window_extent() for im in owner.images if im.get_visible()]
                tbox = text.get_window_extent()
                if any(tbox.overlaps(ibox) for ibox in img_boxes):
                    continue
            candidates = _behind(text)
            if not candidates:
                continue
            # Use the background candidate closest to the text's rendered backdrop (highest contrast
            # among true page/backdrop candidates avoids false alarms on multi-layered panels).
            best_lc = max(
                abs(
                    apca_contrast(
                        (
                            fg_a * fg_r + (1.0 - fg_a) * bg[0],
                            fg_a * fg_g + (1.0 - fg_a) * bg[1],
                            fg_a * fg_b + (1.0 - fg_a) * bg[2],
                        ),
                        bg,
                    )
                )
                for bg in candidates
            )
            if best_lc < min_lc:
                prefix = panel_prefix(fig, owner) if owner is not None else ""
                complaints.append(
                    f"{prefix}{quoted(content)!r} has low perceptual contrast "
                    f"(APCA Lc {best_lc:.0f} < {min_lc:.0f}) — darken ink or lighten its backing"
                )
            continue

        effective_fg = (
            fg_a * fg_r + (1.0 - fg_a) * bg_rgb[0],
            fg_a * fg_g + (1.0 - fg_a) * bg_rgb[1],
            fg_a * fg_b + (1.0 - fg_a) * bg_rgb[2],
        )
        lc = abs(apca_contrast(effective_fg, bg_rgb))
        if lc < min_lc:
            prefix = panel_prefix(fig, owner) if owner is not None else ""
            complaints.append(
                f"{prefix}{quoted(content)!r} has low perceptual contrast "
                f"(APCA Lc {lc:.0f} < {min_lc:.0f}) — darken the ink or lighten its backing"
            )
    return complaints


def series_confusable_in_greyscale(
    fig: Figure, *, min_delta: float = MIN_GREYSCALE_DELTA
) -> list[str]:
    """Legend entries that collapse to near-identical grey on black-and-white printouts. Advisory.

    Only flags pairs that share the same non-colour style (identical linestyle, marker, and hatch),
    so series already separated by dashes or markers are left alone.
    """
    require(min_delta > 0.0, f"min_delta must be positive, got {min_delta}")
    ensure_rendered(fig)
    complaints: list[str] = []
    for legend in _legends(fig):
        if not legend.get_visible():
            continue
        signed: list[tuple[str, str, tuple[object, ...]]] = []
        for text, handle in zip(legend.get_texts(), legend.legend_handles, strict=False):
            name = text.get_text().strip()
            if not name or handle is None:
                continue
            sig = _handle_signature(handle)
            if sig is not None:
                color_hex, non_color_style, _secondary = sig
                signed.append((name, color_hex, non_color_style))
        for (name_a, color_a, style_a), (name_b, color_b, style_b) in combinations(signed, 2):
            if style_a != style_b:
                continue
            delta = abs(luminance(color_a) - luminance(color_b))
            if delta < min_delta:
                complaints.append(
                    f"legend entries {quoted(name_a)!r} and {quoted(name_b)!r} have nearly "
                    f"identical luminance (delta Y = {delta:.2f}) and will merge in greyscale — "
                    "vary lightness, dash pattern, or marker"
                )
    return complaints


_GRAYSCALE_CMAPS = frozenset({"gray", "gray_r", "greys", "greys_r", "gist_gray", "binary"})


def _panel_scalar_mappables(ax) -> list:
    """Visible scalar-mapped artists on `ax` (ignoring pre-coloured RGBA overlays)."""
    from matplotlib.cm import ScalarMappable

    found = []
    for image in ax.images:
        if not image.get_visible():
            continue
        arr = image.get_array()
        if arr is not None and np.asarray(arr).ndim >= 3:
            continue  # pre-coloured RGB/RGBA image, not scalar-mapped
        found.append(image)
    for collection in ax.collections:
        if not collection.get_visible() or not isinstance(collection, ScalarMappable):
            continue
        if collection.get_array() is None:
            continue
        if getattr(collection, "colors", None) is not None:
            continue  # fixed-colour contour overlay, not colormap-mapped
        found.append(collection)
    return found


def _limits_close(a: tuple[float, float], b: tuple[float, float]) -> bool:
    span = max(abs(a[1] - a[0]), abs(b[1] - b[0]), 1.0)
    tol = 1e-6 * span
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


def shared_colorbar_scale_mismatch(fig: Figure) -> list[str]:
    """Sibling image or heatmap panels sharing one colourbar whose `vmin`/`vmax` or colormap drift.

    When a figure draws a single colourbar for a colormap, every panel using that colormap is read
    against that colourbar's range. If another panel silently auto-scales to a different `(vmin,
    vmax)` (or uses a different non-grayscale colormap under a single figure colourbar), the
    colourbar mislabels the data. Panels with their own dedicated colourbars and grayscale
    anatomical underlays beneath coloured quantitative overlays are left alone.
    """
    from ogviz.layout.frame import is_color_scale

    ensure_rendered(fig)
    by_cmap: dict[str, list] = {}
    all_cbs: list = []
    for ax in fig.axes:
        if not ax.get_visible() or not is_color_scale(ax):
            continue
        cb = getattr(ax, "_colorbar", None)
        if cb is None or cb.mappable is None:
            continue
        cmap_name = str(cb.mappable.get_cmap().name)
        by_cmap.setdefault(cmap_name, []).append(cb)
        all_cbs.append(cb)
    if not all_cbs:
        return []

    unique_cbs = {name: group[0] for name, group in by_cmap.items() if len(group) == 1}
    single_cb = all_cbs[0] if len(all_cbs) == 1 else None
    single_cmap = str(single_cb.mappable.get_cmap().name) if single_cb is not None else None

    complaints: list[str] = []
    for ax in fig.axes:
        if not ax.get_visible() or is_color_scale(ax):
            continue
        mappables = _panel_scalar_mappables(ax)
        non_gray = [
            mappable
            for mappable in mappables
            if str(mappable.get_cmap().name).lower() not in _GRAYSCALE_CMAPS
        ]
        for mappable in mappables:
            cmap_name = str(mappable.get_cmap().name)
            cb = unique_cbs.get(cmap_name)
            if cb is not None:
                ref_norm = cb.mappable.norm
                own_norm = mappable.norm
                if type(own_norm) is not type(ref_norm):
                    complaints.append(
                        f"{panel_prefix(fig, ax)}uses {type(own_norm).__name__} ({cmap_name}) "
                        f"while the shared colourbar uses {type(ref_norm).__name__}. "
                        "Pass a shared norm or give each panel its own colourbar."
                    )
                    continue
                ref_vmin = ref_norm.vmin
                ref_vmax = ref_norm.vmax
                vmin = own_norm.vmin
                vmax = own_norm.vmax
                if ref_vmin is None or ref_vmax is None or vmin is None or vmax is None:
                    continue
                ref_pair = (float(ref_vmin), float(ref_vmax))
                own_pair = (float(vmin), float(vmax))
                if not _limits_close(ref_pair, own_pair):
                    complaints.append(
                        f"{panel_prefix(fig, ax)}uses colour scale [{own_pair[0]:g}, "
                        f"{own_pair[1]:g}] ({cmap_name}) while the shared colourbar shows "
                        f"[{ref_pair[0]:g}, {ref_pair[1]:g}]. Pass shared vmin/vmax or give each "
                        "panel its own colourbar."
                    )
                    continue
                ref_center = getattr(ref_norm, "vcenter", None)
                own_center = getattr(own_norm, "vcenter", None)
                if (
                    ref_center is not None
                    and own_center is not None
                    and not _limits_close(
                        (float(ref_center), float(ref_center)),
                        (float(own_center), float(own_center)),
                    )
                ):
                    complaints.append(
                        f"{panel_prefix(fig, ax)}uses centre {float(own_center):g} ({cmap_name}) "
                        f"while the shared colourbar centres on {float(ref_center):g}. "
                        "Pass a shared norm or give each panel its own colourbar."
                    )
            elif (
                single_cb is not None
                and single_cmap is not None
                and len(non_gray) == 1
                and mappable is non_gray[0]
                and single_cmap.lower() not in _GRAYSCALE_CMAPS
            ):
                complaints.append(
                    f"{panel_prefix(fig, ax)}uses colormap {cmap_name!r} while the figure's sole "
                    f"colourbar uses {single_cmap!r}. Align colormaps or draw a second colourbar."
                )
    return complaints

import matplotlib.pyplot as plt

from ogviz import (
    Series,
    bar_panel,
    bracket_stack,
    finish,
    save,
    scale_ticks,
    style_axis_text,
    use_house_style,
)

use_house_style()
fig, ax = plt.subplots(figsize=(8.2, 5.6))
bar_panel(
    ax,
    [
        Series(
            "Accuracy",
            [64.2, 71.8, 76.5, 85.9],
            ["#C9C6BB", "#8FA9C9", "#5C82B5", "#2E7CE0"],
            errors=[3.8, 3.5, 3.1, 2.7],
        ),
    ],
    ["Baseline", "Variant A", "Variant B", "Combined"],
    rounded=True,
    emphasis=3,
    reference=(75.0, "target"),
    reference_side="right",
)
ax.set_yticks(scale_ticks(100))
ax.set_ylim(0.0, 114.0)
bracket_stack(
    ax,
    [(0, 3, 0.0004)],
    start=105.0,
    span=100.0,
)
ax.set_ylabel("Accuracy (%)")
style_axis_text(ax, "Method")
finish(
    fig,
    "Accuracy by method",
    subtitle="mean and 95% interval across 120 cases",
)
save(fig, "figures", "accuracy")

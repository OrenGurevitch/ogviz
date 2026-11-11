"""The README's first example, kept as a file so that it is run rather than trusted.

`generate_readme.py` pastes everything below the marker into the README, and the gallery runs this
file as plate 00, so the gate that guards every other plate guards the code a new reader copies
first. It was prose in the README until a check added later refused it: the snippet named no
category axis title, and nothing ran the snippet to find out.
"""

# --8<-- README
import matplotlib.pyplot as plt
import numpy as np

from ogviz import (
    fit_under_header,
    group_violins,
    save,
    style_axis_text,
    titled,
    use_house_style,
    value_ticks,
)

rng = np.random.default_rng(0)
control = rng.normal(10.0, 2.0, 40)  # your data: one array per group
treated = rng.normal(12.0, 2.0, 40)

use_house_style()
fig, ax = plt.subplots(figsize=(7, 8))
group_violins(
    ax,
    [  # where on the axis, the values, fill colour, edge colour
        (0.0, control, "#E8A838", "#B97C10"),
        (1.0, treated, "#7C9A6E", "#4A6136"),
    ],
    comparisons=[(0.0, 1.0, 0.003)],  # the two positions, and YOUR p-value
)
ax.set_xticks([0, 1], ["Control", "Treated"])
style_axis_text(ax, "Group")  # the gate refuses group names with no axis title
ax.set_ylabel("Measurement (units)")
value_ticks(ax, count=4)
fit_under_header(fig, titled(fig, "Two groups"))  # titled returns where the header ends
save(fig, "figures", "two_groups")  # runs the gate, then writes figures/two_groups.png and .svg

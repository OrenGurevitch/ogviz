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
    finish,
    group_violins,
    save,
    style_axis_text,
    use_house_style,
)

rng = np.random.default_rng(0)
control = rng.normal(10.0, 2.0, 40)  # your data: one array per group
treated = rng.normal(12.0, 1.8, 40)

use_house_style()
fig, ax = plt.subplots(figsize=(7, 8))
group_violins(
    ax,
    [  # where on the axis, the values, fill colour, edge colour
        (0.0, control, "#EFA607", "#AC7805"),
        (1.0, treated, "#14A97C", "#0E7A59"),
    ],
    comparisons=[(0.0, 1.0, 0.003)],  # the two positions, and YOUR p-value
)
ax.set_xticks([0, 1], ["Control", "Treated"])
style_axis_text(ax, "Group")  # the gate refuses group names with no axis title
ax.set_ylabel("Measurement (units)")
finish(fig, "Two groups", subtitle="invented sample, n = 40 per group")
save(fig, "figures", "two_groups")  # runs the gate, then writes figures/two_groups.png and .svg

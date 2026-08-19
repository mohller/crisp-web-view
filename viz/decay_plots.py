from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from crisp_adapter.decays import DecayInfo
from crisp_adapter.nuclides import nuclide_label
from viz.theme import CATEGORICAL, STATUS_GOOD, TEXT_MUTED, apply_layout, equal_aspect_grid_size


def branching_figure(info: DecayInfo) -> go.Figure:
    fig = go.Figure()
    if info.is_stable or not info.channels:
        apply_layout(fig, title="No decay channels: stable in this table", height=200)
        fig.add_annotation(
            text=f"{nuclide_label(info.z, info.a)} is stable", showarrow=False,
            font=dict(size=16, color=STATUS_GOOD), xref="paper", yref="paper", x=0.5, y=0.5,
        )
        return fig

    labels = [
        nuclide_label(*ch.daughter) if ch.daughter else "β⁻/EC (no tracked fragment)"
        for ch in info.channels
    ]
    values = [ch.branching_ratio for ch in info.channels]
    colors = [CATEGORICAL[i % len(CATEGORICAL)] for i in range(len(values))]

    fig.add_trace(go.Bar(
        x=values, y=labels, orientation="h",
        marker=dict(color=colors),
        hovertemplate="→ %{y}<br>branching ratio = %{x:.1%}<extra></extra>",
    ))
    apply_layout(
        fig,
        title=f"Decay channels: {nuclide_label(info.z, info.a)}",
        x_title="Branching ratio", y_title="",
        height=120 + 40 * len(values),
    )
    fig.update_xaxes(tickformat=".0%", range=[0, 1])
    fig.update_layout(hovermode="closest")
    return fig


def segre_chart_figure(all_nuclides: list[tuple[int, int]], stable: set[tuple[int, int]],
                        selected: tuple[int, int]) -> go.Figure:
    """Every selectable nuclide on an N-vs-Z grid, colored by stability. A
    go.Heatmap rather than scatter markers, for the same reason as the
    propagation composition chart: cells are exactly 1x1 in (N, Z) data
    units by construction, so ~450 nuclides tile edge-to-edge without
    overlap regardless of how wide the N/Z range is, and equal axis scaling
    keeps them square. The selected nuclide keeps its true stable/unstable
    fill color and gets a highlighted outline on top, rather than a third
    "selected" color -- that way the map never hides what the selection
    actually is.
    """
    neutron_numbers = [a - z for z, a in all_nuclides]
    proton_numbers = [z for z, _ in all_nuclides]
    n_min, n_max = min(neutron_numbers), max(neutron_numbers)
    z_min, z_max = min(proton_numbers), max(proton_numbers)

    n_axis = list(range(n_min, n_max + 1))
    z_axis = list(range(z_min, z_max + 1))
    grid = np.full((len(z_axis), len(n_axis)), np.nan)
    label_grid = np.full((len(z_axis), len(n_axis)), "", dtype=object)
    for z, a in all_nuclides:
        n = a - z
        zi, ni = z - z_min, n - n_min
        grid[zi, ni] = 1.0 if (z, a) in stable else 0.0
        label_grid[zi, ni] = nuclide_label(z, a)

    fig = go.Figure(go.Heatmap(
        x=n_axis, y=z_axis, z=grid, customdata=label_grid,
        colorscale=[[0.0, TEXT_MUTED], [0.4999, TEXT_MUTED], [0.5, STATUS_GOOD], [1.0, STATUS_GOOD]],
        zmin=0.0, zmax=1.0, xgap=1, ygap=1, hoverongaps=False, showscale=False,
        hovertemplate="%{customdata}<br>Z=%{y}, N=%{x}<extra></extra>",
    ))

    sz, sa = selected
    sn = sa - sz
    fig.add_shape(
        type="rect", x0=sn - 0.5, x1=sn + 0.5, y0=sz - 0.5, y1=sz + 0.5,
        line=dict(width=3, color=CATEGORICAL[1]), fillcolor="rgba(0,0,0,0)",
    )

    # Heatmap traces don't populate a legend on their own -- add invisible
    # marker traces purely so the stable/unstable/selected key still shows.
    for color, name, symbol in [
        (TEXT_MUTED, "Unstable", "square"),
        (STATUS_GOOD, "Stable", "square"),
        (CATEGORICAL[1], f"Selected: {nuclide_label(*selected)}", "square-open"),
    ]:
        fig.add_trace(go.Scatter(
            x=[None], y=[None], mode="markers", name=name,
            marker=dict(color=color, size=10, symbol=symbol,
                        line=dict(width=2, color=color) if symbol == "square-open" else None),
            hoverinfo="skip",
        ))

    width, height, margin = equal_aspect_grid_size(n_max - n_min, z_max - z_min, has_colorbar=False)
    apply_layout(
        fig, title="Segrè chart (Z vs. neutron number N)",
        x_title="Neutron number N = A − Z", y_title="Proton number Z",
        height=height,
    )
    fig.update_yaxes(scaleanchor="x", scaleratio=1)
    # width/margin from equal_aspect_grid_size, matching the propagation
    # composition chart -- see viz/theme.py's docstring for why this needs
    # an explicit box rather than width="stretch" to avoid empty gutters.
    fig.update_layout(hovermode="closest", width=width, margin=margin)
    return fig

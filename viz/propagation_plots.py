from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from crisp_adapter.propagation import ArrivalResult, CompositionResult
from viz.theme import CATEGORICAL, SEQUENTIAL_BLUE, TEXT_MUTED, apply_layout, equal_aspect_grid_size

# Log-scale color floor for the nuclide chart: population fractions below
# this read as "negligible" (darkest ramp step) rather than stretching the
# color scale out to whatever double-precision noise floor a given query
# happens to produce.
NUCLIDE_CHART_LOG_FLOOR = -6.0

_SEQUENTIAL_BLUE_COLORSCALE = [
    [i / (len(SEQUENTIAL_BLUE) - 1), step] for i, step in enumerate(SEQUENTIAL_BLUE)
]

_SUPERSCRIPT_DIGITS = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def _power_of_ten_label(exponent: int) -> str:
    return "1" if exponent == 0 else f"10{str(exponent).translate(_SUPERSCRIPT_DIGITS)}"


def arrival_pdf_figure(result: ArrivalResult) -> go.Figure:
    """The actual object the user asked for: f(L), the probability density
    that the source first becomes a member of the target group at distance
    L -- plotted over an L-range chosen adaptively per source/target/energy
    (see compute_arrival), never a fixed window.
    """
    color = CATEGORICAL[0]
    fig = go.Figure(go.Scatter(
        x=result.l_grid_mpc, y=result.pdf,
        mode="lines", fill="tozeroy",
        line=dict(width=2, color=color),
        fillcolor=_to_rgba(color, 0.18),
        hovertemplate="L = %{x:,.2f} Mpc<br>density = %{y:.4g} Mpc⁻¹<extra></extra>",
    ))
    apply_layout(
        fig,
        title=f"P(distance to first become {result.target.label()}), injected as {result.source.label()}",
        x_title="Distance L (Mpc), window chosen to contain the 0.5–99.5th percentile of arrival probability",
        y_title="Probability density (Mpc⁻¹)",
        log_x=True,
    )
    return fig


def _to_rgba(hex_color: str, alpha: float) -> str:
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def composition_nuclide_chart_figure(
    result: CompositionResult, l_mpc: float, source: tuple[int, int],
) -> go.Figure:
    """Every tracked species at one distance, laid out on an A-vs-Z nuclide
    chart and colored (log scale) by population fraction -- the actual
    shape of the cascade at that distance, not just its top few members.

    A real go.Heatmap, not scatter markers with a guessed pixel size: each
    cell is exactly 1x1 in (A, Z) data units by construction, so cells tile
    edge-to-edge and never overlap regardless of how wide the tracked A/Z
    range is, and equal axis scaling (scaleanchor) keeps them square rather
    than stretched. A scatter-marker version could only ever approximate
    this (marker size is in pixels, not data units).
    """
    population, escaped = result.snapshot_at(l_mpc)
    species = result.species_labels
    a_values = [a for _, a in species]
    z_values = [z for z, _ in species]
    a_min, a_max = min(a_values), max(a_values)
    z_min, z_max = min(z_values), max(z_values)

    a_axis = list(range(a_min, a_max + 1))
    z_axis = list(range(z_min, z_max + 1))
    grid = np.full((len(z_axis), len(a_axis)), np.nan)
    population_grid = np.full((len(z_axis), len(a_axis)), np.nan)
    for (z, a), p in zip(species, population):
        zi, ai = z - z_min, a - a_min
        population_grid[zi, ai] = p
        grid[zi, ai] = np.log10(np.clip(p, 10 ** NUCLIDE_CHART_LOG_FLOOR, 1.0))

    # go.Heatmap doesn't support Plotly's selectedpoints mechanism at all --
    # plotly_click fires fine, but plotly_selected (what Streamlit's
    # on_select bridge actually listens for) always comes back empty for a
    # heatmap cell, click or box-drag alike, regardless of dragmode. Worse,
    # a Heatmap trace always wins hover/click hit-testing over a Scatter
    # trace at the same point regardless of trace array order or DOM
    # stacking (tried both). All verified directly in a live browser, not
    # assumed. The fix: give the heatmap hoverinfo="skip" so Plotly no
    # longer considers it for hit-testing at all, and move the interactive
    # role (hover tooltip + click/selection) onto a transparent Scatter
    # marker per tracked species, sitting at the same data-unit position
    # the heatmap cell occupies.
    fig = go.Figure(go.Heatmap(
        x=a_axis, y=z_axis, z=grid,
        colorscale=_SEQUENTIAL_BLUE_COLORSCALE, zmin=NUCLIDE_CHART_LOG_FLOOR, zmax=0.0,
        xgap=2, ygap=2,
        colorbar=dict(
            title=dict(text="Population<br>fraction", font=dict(color="#c3c2b7")),
            tickvals=list(range(int(NUCLIDE_CHART_LOG_FLOOR), 1)),
            ticktext=[_power_of_ten_label(v) for v in range(int(NUCLIDE_CHART_LOG_FLOOR), 1)],
            tickfont=dict(color="#898781"), outlinewidth=0,
        ),
        hoverinfo="skip",
    ))

    fig.add_trace(go.Scatter(
        x=a_values, y=z_values, mode="markers",
        # A fully-transparent (alpha=0) marker gets no hit-testing at all --
        # opacity just above zero keeps it invisible to the eye while
        # staying a "real" clickable/hoverable element.
        marker=dict(size=28, color=CATEGORICAL[0], opacity=0.002),
        customdata=list(population),
        hovertemplate="Z=%{y}, A=%{x}<br>population fraction = %{customdata:.3g}"
                      "<br><i>click to set as target</i><extra></extra>",
        showlegend=False,
    ))

    if source in species:
        sz, sa = source
        fig.add_shape(
            type="rect", x0=sa - 0.5, x1=sa + 0.5, y0=sz - 0.5, y1=sz + 0.5,
            line=dict(width=3, color=CATEGORICAL[1]), fillcolor="rgba(0,0,0,0)",
        )

    width, height, margin = equal_aspect_grid_size(
        a_max - a_min, z_max - z_min, has_colorbar=True,
    )
    apply_layout(
        fig,
        title=f"Composition at L = {l_mpc:,.0f} Mpc: click a nuclide to set it as the target above",
        x_title="Mass number A", y_title="Proton number Z",
        height=height,
    )
    fig.update_yaxes(scaleanchor="x", scaleratio=1)
    # Two separate Plotly layout knobs, both needed for a plain click (no
    # drag) to populate plotly_selected -- which is what Streamlit's
    # on_select bridge actually listens for, plotly_click alone isn't
    # enough. dragmode="select" governs drag gestures; clickmode
    # defaults to "event" (fires plotly_click only) and needs
    # "event+select" to also register a stationary click as a selection.
    # Both requirements found by directly instrumenting plotly_click/
    # plotly_selected listeners in a live browser, not from docs alone.
    # width/margin come from equal_aspect_grid_size: rendered with
    # width="content" (not "stretch") in screens/propagation.py so this
    # explicit box -- already matching the data's aspect ratio -- is what
    # Plotly actually draws into, instead of an arbitrary stretched
    # container it would otherwise have to pad to stay square.
    fig.update_layout(hovermode="closest", dragmode="select", clickmode="event+select",
                       width=width, margin=margin)
    if escaped > 1e-4:
        fig.add_annotation(
            text=f"+ {escaped:.1%} disintegrated below the tracked mass range",
            xref="paper", yref="paper", x=0.0, y=1.08, showarrow=False,
            font=dict(size=12, color=TEXT_MUTED), align="left",
        )
    return fig

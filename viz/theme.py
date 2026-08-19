"""Shared Plotly styling for every demo page. The app runs in Streamlit's
dark theme (see .streamlit/config.toml), so this targets the dark surface
only rather than a light/dark switch. Surface/text/accent tokens match
leonel-morejon.org's dark palette (its styles.css @media
(prefers-color-scheme: dark) block) for brand consistency; the categorical
hue *order* otherwise still follows the dataviz skill's colorblind-validated
reference palette, with slot 1 swapped to the site's own accent blue.
"""

from __future__ import annotations

import plotly.graph_objects as go

SURFACE = "#1e293b"       # site --bg-alt (dark)
PAGE_PLANE = "#0f172a"    # site --bg (dark)
TEXT_PRIMARY = "#e2e8f0"  # site --text (dark)
TEXT_SECONDARY = "#94a3b8"  # site --text-muted (dark)
TEXT_MUTED = "#94a3b8"
GRIDLINE = "#334155"      # site --border (dark)
AXIS_LINE = "#334155"

# Fixed categorical order -- never cycle/reassign by rank. Slot 1 is the
# site's own accent blue; the rest keep the dataviz skill's validated
# ordering/hues so multi-series charts (e.g. the cross-section overlay)
# stay distinguishable.
CATEGORICAL = [
    "#60a5fa",  # 1 blue -- site accent
    "#d95926",  # 2 orange
    "#199e70",  # 3 aqua
    "#c98500",  # 4 yellow
    "#d55181",  # 5 magenta
    "#9085e9",  # 7 violet (skip green: reserved for "good/stable" status below)
    "#e66767",  # 8 red
]

STATUS_GOOD = "#0ca30c"     # e.g. "stable" in the decay explorer
STATUS_CRITICAL = "#d03b3b"  # e.g. very short-lived

# Sequential blue ramp, light->dark step, for magnitude encodings (e.g.
# half-life coloring on the Segre chart, population fraction on the nuclide
# chart). Endpoints follow the site accent (#60a5fa) rather than the
# dataviz skill's default blue.
SEQUENTIAL_BLUE = ["#dbeafe", "#93c5fd", "#60a5fa", "#2563eb", "#1e3a8a"]


def apply_layout(fig: go.Figure, *, title: str | None = None, x_title: str = "", y_title: str = "",
                  log_x: bool = False, log_y: bool = False, height: int = 420) -> go.Figure:
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor=PAGE_PLANE,
        plot_bgcolor=SURFACE,
        font=dict(family="Inter, system-ui, -apple-system, sans-serif", color=TEXT_PRIMARY, size=13),
        title=dict(text=title, font=dict(size=15, color=TEXT_PRIMARY)) if title else None,
        legend=dict(bgcolor="rgba(0,0,0,0)", bordercolor="rgba(0,0,0,0)", font=dict(color=TEXT_SECONDARY)),
        hovermode="x unified",
        hoverlabel=dict(bgcolor=SURFACE, font=dict(color=TEXT_PRIMARY), bordercolor=AXIS_LINE),
        margin=dict(l=10, r=10, t=40 if title else 10, b=10),
        height=height,
    )
    # `type` is only ever passed to force "log" -- otherwise it's omitted
    # entirely so Plotly auto-detects it ("-"). Forcing "linear"
    # unconditionally here used to break any categorical (text) axis, e.g.
    # the decay-channel bar chart's species labels: Plotly coerced them to
    # numeric and the bars silently vanished. Caught by actually rendering
    # the page, not by the headless widget-level tests, which don't render
    # Plotly output at all.
    x_axis = dict(
        title=dict(text=x_title, font=dict(color=TEXT_SECONDARY)),
        gridcolor=GRIDLINE, linecolor=AXIS_LINE, zerolinecolor=AXIS_LINE,
        tickfont=dict(color=TEXT_MUTED),
    )
    if log_x:
        x_axis["type"] = "log"
    fig.update_xaxes(**x_axis)

    y_axis = dict(
        title=dict(text=y_title, font=dict(color=TEXT_SECONDARY)),
        gridcolor=GRIDLINE, linecolor=AXIS_LINE, zerolinecolor=AXIS_LINE,
        tickfont=dict(color=TEXT_MUTED),
    )
    if log_y:
        y_axis["type"] = "log"
    fig.update_yaxes(**y_axis)
    return fig


def equal_aspect_grid_size(
    x_range: float, y_range: float, *, cell_px: float = 20, has_colorbar: bool = False,
    min_width: int = 480, max_width: int = 1100,
) -> tuple[int, int, dict]:
    """(width, height, margin) for a square-celled grid chart (nuclide chart,
    Segre chart) whose y-axis uses scaleanchor="x" to force equal aspect.

    Equal-aspect scaling only avoids padding one axis out to empty space if
    the figure's *own* pixel box already has the same aspect ratio as the
    data -- st.plotly_chart(..., width="stretch") stretches to fill
    whatever the container happens to be, which almost never matches, so
    Plotly pads the wider/shorter axis to compensate (confirmed by
    rendering both charts and seeing exactly that gutter). Computing an
    explicit width/height here from the actual data range, then rendering
    with width="content" instead of "stretch", means the box handed to
    Plotly already matches -- nothing left to pad.
    """
    left, top, bottom = 60, 50, 60
    right = 190 if has_colorbar else 20

    plot_w = max(x_range, 1) * cell_px
    plot_h = max(y_range, 1) * cell_px
    total_w = plot_w + left + right
    if total_w > max_width:
        cell_px *= (max_width - left - right) / plot_w
        plot_w, plot_h = max(x_range, 1) * cell_px, max(y_range, 1) * cell_px
        total_w = max_width
    total_w = max(total_w, min_width)

    return int(total_w), int(plot_h + top + bottom), dict(l=left, r=right, t=top, b=bottom)

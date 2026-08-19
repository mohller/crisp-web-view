from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from crisp_adapter.nuclides import nuclide_label
from viz.theme import CATEGORICAL, apply_layout


def cross_section_figure(
    z: int, a: int, curves: dict[str, tuple[np.ndarray, np.ndarray]], weighted: bool = False,
) -> go.Figure:
    """curves: {model_name: (eps_MeV, sigma_mb)}. Linear y-axis, not log: the
    giant-dipole peak is the physically interesting feature here and reads
    far more legibly on a linear scale than compressed into a log decade;
    the curve is zero or near-zero outside the resonance anyway, so a log
    axis mostly just wastes space showing that."""
    fig = go.Figure()
    for i, (model_name, (eps, sigma)) in enumerate(curves.items()):
        color = CATEGORICAL[i % len(CATEGORICAL)]
        fig.add_trace(go.Scatter(
            x=eps, y=sigma,
            mode="lines", name=model_name,
            line=dict(width=2, color=color),
            hovertemplate=f"{model_name}<br>ε = %{{x:.2f}} MeV<br>{'g' if weighted else 'σ'} = %{{y:.3f}} mb<extra></extra>",
        ))
    apply_layout(
        fig,
        title=f"{'Energy-weighted photodisintegration cross section' if weighted else 'Photodisintegration cross section'}: {nuclide_label(z, a)}",
        x_title="Photon energy ε (MeV, nucleus rest frame)",
        y_title="g(ε) = (2/ε²)∫₀^ε ε′σ(ε′)dε′ (mb)" if weighted else "Cross section σ (mb)",
    )
    return fig

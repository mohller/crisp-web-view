from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from crisp_adapter.nuclides import nuclide_label
from viz.theme import CATEGORICAL, apply_layout


def cross_section_figure(z: int, a: int, curves: dict[str, tuple[np.ndarray, np.ndarray]]) -> go.Figure:
    """curves: {model_name: (eps_MeV, sigma_mb)}"""
    fig = go.Figure()
    for i, (model_name, (eps, sigma)) in enumerate(curves.items()):
        color = CATEGORICAL[i % len(CATEGORICAL)]
        fig.add_trace(go.Scatter(
            x=eps, y=np.clip(sigma, 1e-6, None),
            mode="lines", name=model_name,
            line=dict(width=2, color=color),
            hovertemplate=f"{model_name}<br>ε = %{{x:.2f}} MeV<br>σ = %{{y:.3f}} mb<extra></extra>",
        ))
    apply_layout(
        fig,
        title=f"Photodisintegration cross section: {nuclide_label(z, a)}",
        x_title="Photon energy ε (MeV, nucleus rest frame)",
        y_title="Cross section σ (mb)",
        log_y=True,
    )
    return fig

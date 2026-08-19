"""Small Streamlit UI helpers shared across screens/*.py. Streamlit-only
(no crisp import) -- crisp_adapter/nuclides.py stays pure lookup data.
"""

from __future__ import annotations

from collections import defaultdict

import streamlit as st

from crisp_adapter.nuclides import ELEMENT_SYMBOLS, nuclide_option_label


def nuclide_picker(label: str, options: list[tuple[int, int]], key: str) -> tuple[int, int]:
    """A popover containing one row per element (Z) and one button per
    tracked mass number (A) in that row -- reads like a compact nuclide
    chart, so picking from dozens or hundreds of nuclides needs a glance
    and a click instead of scrolling a single-column dropdown list.

    Bound directly to st.session_state[key] (same pattern as everywhere
    else in this app -- see PLAN.md's note on Streamlit's
    keyed-widget-owns-its-state gotcha): an external writer (a preset
    button, a click handler) can move the selection just by setting that
    key before this function runs.
    """
    st.session_state.setdefault(key, options[0])
    if st.session_state[key] not in options:
        st.session_state[key] = options[0]
    current = st.session_state[key]

    by_z: dict[int, list[int]] = defaultdict(list)
    for z, a in options:
        by_z[z].append(a)

    with st.popover(f"{label}: {nuclide_option_label(*current)}", width="stretch"):
        for z in sorted(by_z):
            symbol = ELEMENT_SYMBOLS.get(z, f"Z{z}")
            a_list = sorted(by_z[z])
            row = st.columns([1.1] + [1] * len(a_list))
            row[0].markdown(f"**{symbol}**")
            for col, a in zip(row[1:], a_list):
                is_selected = (z, a) == current
                if col.button(
                    str(a), key=f"{key}_opt_{z}_{a}", width="stretch",
                    type="primary" if is_selected else "secondary",
                    help=nuclide_option_label(z, a),
                ):
                    st.session_state[key] = (z, a)
                    st.rerun()

    return st.session_state[key]
